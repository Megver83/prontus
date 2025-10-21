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
# Obtiene los tokens del flujo OAUTH2 de autenticación con Dropbox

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
use lib_dropbox;
use lib_lang;
use lib_profile;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Se chequean los permisos
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('config')) {
        glib_html_03::print_json_result(0, 'La funcionalidad requerida no está disponible para su usuario.');
    }

    # posibles valores para los códigos y tokens pasados por GET.
    my $authorization_code_get = glib_cgi_05::param('auth_code');
    my $refresh_token_get = glib_cgi_05::param('refresh_token');
    my $token_a_obtener = glib_cgi_05::param('token');

    if ($token_a_obtener ne 'refresh' && $token_a_obtener ne 'oauth') {
        glib_html_03::print_json_result(0, 'Debe especificar si necesita obtener el DROPBOX_REFRESH_TOKEN o el DROPBOX_OAUTH_TOKEN.');
    }

    # obtuvimos el authorization code inicial con una llamada como esta:
    # https://api.dropbox.com/oauth2/token -d code=[auth_code] -d grant_type = []?client_id=MY_CLIENT_ID&token_access_type=offline&response_type=code
    # my $authorization_code = '';

    # si viene el auth_code como parámetro, intento usarlo.
    my $authorization_code = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DROPBOX_AUTHORIZATION_CODE'};
    if ($authorization_code_get) {
        $authorization_code = $authorization_code_get;
    }

    # tenemos un código de autorización, pero no un refresh_token, intentamos obtenerlo.
    if ($token_a_obtener eq 'refresh' && $authorization_code) {
        my $resp = lib_dropbox::getRefreshToken($authorization_code);

        if ($resp) {
            glib_html_03::print_json_result(1, "refresh_token:$resp");
        } else {
            glib_html_03::print_json_result(0, "No se pudo obtener el DROPBOX_REFRESH_TOKEN. Intenta obteniendo nuevamente el DROPBOX_AUTHORIZATION_CODE.");
        }
    } elsif (!$authorization_code) {
        glib_html_03::print_json_result(0, "No se pudo obtener el DROPBOX_REFRESH_TOKEN. Debes incluir el DROPBOX_AUTHORIZATION_CODE.");
    }

    my $refresh_token = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DROPBOX_REFRESH_TOKEN'};
    if ($refresh_token_get) {
        $refresh_token = $refresh_token_get;
    }
    # tenemos un refresh_token, intentamos obtener el access_token
    if ($token_a_obtener eq 'oauth' && $refresh_token) {
        my $access_token = lib_dropbox::getAccessToken($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DROPBOX_CLIENT_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DROPBOX_CLIENT_SECRET'}, $refresh_token);

        if ($access_token) {
            glib_html_03::print_json_result(1, "oauth_token:$access_token");
        }
    } elsif (!$refresh_token) {
        glib_html_03::print_json_result(0, "Debes obtener o renovar el DROPBOX_REFRESH_TOKEN.");
    }
}
