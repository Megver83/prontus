#!/usr/bin/perl

# -----------------------COMENTARIO GLOBAL-----------------------
# ---------------------------------------------------------------
# PROPOSITO
# ---------
# Refrescar un token de acceso OpenID Connect.
# Esta implementación del flujo de autorización con OpenID Connect
# está basada en la API de OKTA usada por Chilevisión / Turner Media
# https://developer.okta.com/docs/guides/build-sso-integration/overview/
# En particular, esta CGI implementa
# https://developer.okta.com/docs/guides/refresh-tokens/use-refresh-token/
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Como cgi, usando metodo GET o POST. Los parametros son:
#   _prontus_id
#
# Retorna: un hash JSON {'status', 'msg'}.

# mensaje genérico para mostrar al usuario.
use strict;
use utf8;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibsProntus = $Bin;
    unshift(@INC,$pathLibsProntus);
    $pathLibsProntus =~ s/\/[^\/]+\/?$//;
    unshift(@INC,$pathLibsProntus); # Para dejar disponibles las librerias de prontus
}

##libs##
use lib_stdlog;
lib_stdlog::set_stdlog($0, 51200);
use prontus_varglb;
prontus_varglb::init();

use Crypt::JWT;
use DBI;
use Digest::MD5;
use File::Copy;
use JSON;
use LWP::UserAgent;
use MIME::Base64;
use Session;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_html_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_oidc;
use lib_utils;
##/libs##

my $GENERIC_ERROR;
my $ISSUER;
my $CLIENT_ID;
my $CLIENT_SECRET;

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();

    my $error_title = lib_lang::get_message("global_error_title");

    $GENERIC_ERROR = lib_lang::get_message("oidc_generic_error");

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # Valida datos de entrada
    my $msg_err;
    $msg_err = lib_lang::get_message("oidc_invalid_prontus_id") if (! lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID));

    glib_html_03::print_json_result(0, "$error_title $msg_err") if ($msg_err);

    # Path conf y load config de prontus
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_HABILITADO'} ne 'SI') {
        my $error = lib_lang::get_message('oidc_disabled');
        lib_stdlog::print_err("[". scalar localtime. "] $error");
        glib_html_03::print_json_result(-1, $error);
    }

    # esto es un poco enrevesado, estamos leyendo la sesión prontus para buscar el username,
    # para buscar el user_id,
    # para sacar la sesión oidc...
    my $sess_obj = Session->new('prontus_id'    => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO_MANAGER_ID'},
                                'document_root' => $prontus_varglb::DIR_SERVER
                               )
                    || glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('global_error_session_obj', $Session::ERR));

    my $username = $sess_obj->{'username'};
    my ($user_id, $temp, $temp2) = &lib_oidc::check_user_simple($username);

    # el user_id debe ser numérico.
    if ($user_id !~ /^\d+$/) {
        lib_stdlog::print_err("[". scalar localtime. "] " .lib_lang::get_message('oidc_refresh_userid_non_numeric'));
        glib_html_03::print_json_result(0, lib_lang::get_message('oidc_refresh_invalid_user')) if ($user_id !~ /\d+/);
    }

    # validamos que el referer de esta consulta sea el dominio del ISSUER.
    $ISSUER = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_ENDPOINT_URI'};

    # el AUTH server devuelve la información sobre las keys para decriptar los tokens.
    my $AUTH_SERVER_URI = $ISSUER.'/.well-known/oauth-authorization-server';
    $CLIENT_ID = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_CLIENT_ID'};
    $CLIENT_SECRET = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_APP_SECRET'};

    # lib_stdlog::print_err("USER_ID: $user_id\n");
    my ($code, $sesion_data) = &lib_oidc::get_sesion_oidc($user_id);
    if (!$code) {
        lib_stdlog::print_err("[". scalar localtime. "] ". lib_lang::get_interpolated_message('oidc_refresh_session_code_missing', $sesion_data));
        glib_html_03::print_json_result(0, $GENERIC_ERROR);
    }

    my $refresh_token = $sesion_data->{'OIDC_REFRESH_TOKEN'};

    my $content = &lib_oidc::refrescar_tokens($refresh_token);

    if (!&lib_oidc::basic_token_validation($content)) {
        glib_html_03::print_json_result(0, $GENERIC_ERROR);
    }

    my $decryption_key = &lib_oidc::get_key;

    if ($decryption_key eq '') {
        glib_html_03::print_json_result(0, $GENERIC_ERROR);
    }

    #lib_stdlog::print_err($decryption_key. "\n");
    $decryption_key = JSON::decode_json($decryption_key);
    my $access_token = $content->{access_token};
    my $id_token = $content->{id_token};
    $refresh_token = $content->{refresh_token};

    # decodificamos el id_token
    my $dec_id_token = Crypt::JWT::decode_jwt(token=>$id_token, key=>$decryption_key);
    # Validar los tokens y el acceso del usuario
    if (!&lib_oidc::validate_id_token_local($dec_id_token)) {
        glib_html_03::print_json_result_hash({'status'=> 0, 'msg' => $GENERIC_ERROR, 'logout' => 1});
    }

    my $validated_content = &lib_oidc::validate_id_token_remote($id_token);
    if (!$validated_content) {
        glib_html_03::print_json_result_hash({'status'=> 0, 'msg' => $GENERIC_ERROR, 'logout' => 1});
    }

    # Obtenemos el username, idealmente el email.
    # TODO: hay que verificar que este sea realmente el caso.
    $username = '';
    if ($validated_content->{'email'}) {
        $username = $validated_content->{'email'};
    } elsif ($validated_content->{'sub'}) {
        $username = $validated_content->{'sub'};
    }

    # Validamos que el usuario existe en Prontus
    my ($user_usr, $user_perfil);
    ($user_id, $user_usr, $user_perfil) = &lib_oidc::check_user_simple($username, 'email');
    if (! $user_id) {
        lib_stdlog::print_err("[". scalar localtime. "]".lib_lang::get_interpolated_message("oidc_username_not_found", $username, $user_usr));
        glib_html_03::print_json_result_hash({'status'=> 0, 'msg' => $GENERIC_ERROR, 'logout' => 1});
    }

    # usamos la respuesta con el token validado.
    my $expiracion_ts = $validated_content->{'exp'};
    my $cookie_params = {
        'name'      => "prontus_oidc_session_$prontus_varglb::PRONTUS_ID",
        'value'     => Digest::MD5::md5_hex($id_token),
        'httponly'  => 1,
        'samesite'  => 'lax',
        'expires_ts'   => $expiracion_ts,
    };
    lib_cookies::set_cookie($cookie_params);

    my $user_token_data = {
        'user_id'   => $user_id,
        'token'     => $id_token,
        'expires'   => $expiracion_ts,
        'refresh'   => $refresh_token,
    };
    &lib_oidc::actualizar_sesion_oidc($user_token_data);

    glib_html_03::print_json_result(1, lib_lang::get_message("oidc_refresh_token_renewed"));
}
