#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ---------------------------------------------------------------
# PROPOSITO
# ---------------------------------------------------------------
# Obtiene los tokens para poder publicar en youtube

use utf8;
use strict;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibsProntus = $Bin;
    unshift(@INC,$pathLibsProntus);
}

##libs##
use lib_stdlog;
lib_stdlog::set_stdlog($0, 51200);
use prontus_varglb;
prontus_varglb::init();

use DBI;
use File::Copy;
use JSON;
use LWP::UserAgent;
use Session;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_profile;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

our $YOUTUBE_URL_OAUTH_TOKEN = 'https://accounts.google.com/o/oauth2/token';
our $YOUTUBE_REDIRECT_URI = 'urn:ietf:wg:oauth:2.0:oob';

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
        exit;
    }

    # Se chequean los permisos
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    if (!lib_profile::check_profile_access('config')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    # posibles valores para los códigos y tokens pasados por GET.
    my $authorization_code_get = glib_cgi_05::param('auth_code');

    my $refresh_token_get = glib_cgi_05::param('refresh_token');

    my $token_a_obtener = glib_cgi_05::param('token');

    if ($token_a_obtener ne 'refresh' && $token_a_obtener ne 'oauth') {
        glib_html_03::print_json_result(0, lib_lang::get_message('get_youtube_tokens_specify_token'));
    }

    #~ https://accounts.google.com/o/oauth2/auth?scope=https://www.googleapis.com/auth/youtube.upload&redirect_uri=urn:ietf:wg:oauth:2.0:oob&response_type=code&client_id=780639318985-nai88cq1tcg3at94lfrm4ipoev2ouoqe.apps.googleusercontent.com
    #~ my $authorization_code = '4/bwD72WWT6zAVpK2cs3lYDz2DOdEoi7opjuPG-o_o8Ts.UuJnT4o8ZFUVJvIeHux6iLYzSF2AmwI';

    # si viene el auth_code como parámetro, intento usarlo.
    my $authorization_code = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_AUTHORIZATION_CODE'};
    if ($authorization_code_get) {
        $authorization_code = $authorization_code_get;
    }

    # tenemos un código de autorización, pero no un refresh_token, intentamos obtenerlo.
    if ($token_a_obtener eq 'refresh' && $authorization_code) {
        my $resp = &youtube_approval($authorization_code);

        if ($resp) {
            glib_html_03::print_json_result(1, "refresh_token:$resp");
        } else {
            glib_html_03::print_json_result(0, lib_lang::get_message("get_youtube_tokens_refresh_token_not_found_retry_auth_code"));
        }
    } elsif (!$authorization_code) {
        glib_html_03::print_json_result(0, lib_lang::get_message("get_youtube_tokens_auth_code_missing"));
    }

    my $refresh_token = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_REFRESH_TOKEN'};
    if ($refresh_token_get) {
        $refresh_token = $refresh_token_get;
    }
    # tenemos un refresh_token, intentamos obtener el access_token
    if ($token_a_obtener eq 'oauth' && $refresh_token) {
        my $access_token = &get_access_token($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_CLIENT_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_CLIENT_SECRET'}, $refresh_token);

        if ($access_token) {
            glib_html_03::print_json_result(1, "oauth_token:$access_token");
        }
    } elsif (!$refresh_token) {
        glib_html_03::print_json_result(0, lib_lang::get_message("get_youtube_tokens_get_refresh_token"));
    }
}

# ---------------------------------------------------------------
sub youtube_approval {
    my $code = $_[0];
    # code          El código de autorización que Google mostró en el redirect_uri en el paso 3.
    # client_id     El ID de cliente de OAuth 2.0 para la aplicación. Este valor aparece en la Google APIs console.
    # client_secret El secreto de cliente asociado con el ID de cliente. Este valor aparece en la Google APIs console.
    # redirect_uri  Un redirect_uri registrado para el ID de cliente.
    # grant_type    Establece este valor en authorization_code.

    my %form = (
        code => $code,
        client_id => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_CLIENT_ID'},
        client_secret => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_CLIENT_SECRET'},
        redirect_uri => $YOUTUBE_REDIRECT_URI,
        grant_type => 'authorization_code'
    );

    my $strjson = &post_http_youtube($YOUTUBE_URL_OAUTH_TOKEN, \%form);
    if ($strjson) {
        utf8::encode($strjson);
        my $hashtemp = JSON::decode_json($strjson);

        if (defined $hashtemp->{'refresh_token'}) {
            return $hashtemp->{'refresh_token'};
        }
    }

    return;
}

# ---------------------------------------------------------------
sub post_http_youtube {
    my $url = $_[0];
    my $form = $_[1];
    my $access_token = $_[2];
    my $conten_type = $_[3];
    my $ua = LWP::UserAgent->new();

    if ($access_token) {
        $ua->default_header('Authorization' => "Bearer $access_token");
    }

    if ($conten_type) {
        $ua->default_header('Content-Type' => $conten_type);
    }

    $ua->timeout(60);

    my $response = $ua->post($url, $form);

    lib_stdlog::print_err("RESPONSE[".$response->as_string."]\n");

    if ($response->is_success) {
        #print "[$url] status_line[" . $response->status_line . "]\n";
        return $response->decoded_content;  # or whatever
    } else {
        lib_stdlog::print_err("ERROR: [$url] status_line[" . $response->status_line. "]\n");
        return '';
    }
}

# ---------------------------------------------------------------
sub get_access_token {
    my $client_id = $_[0];
    my $client_secret = $_[1];
    my $refresh_token = $_[2];

    my %form = (
        client_id => $client_id,
        client_secret => $client_secret,
        refresh_token => $refresh_token,
        grant_type => 'refresh_token'
    );

    my $strjson = &post_http_youtube($YOUTUBE_URL_OAUTH_TOKEN, \%form);

    if ($strjson) {
        utf8::encode($strjson);
        my $hashtemp = JSON::decode_json($strjson);

        if (defined $hashtemp->{'access_token'}) {
            # guardamos los datos en un archivo json para uso del upload.
            $hashtemp->{'refresh_token'} = $refresh_token;
            my $rootdir = $prontus_varglb::DIR_SERVER . "/$prontus_varglb::PRONTUS_ID/cpan/data/youtube_post/_token/";
            glib_fildir_03::check_dir($rootdir);
            my $json = JSON::encode_json($hashtemp);
            utf8::decode($json);
            glib_fildir_03::write_file($rootdir."access_token.json", $json);

            return $hashtemp->{'access_token'};
        }
    }

    return;
}
