#!/usr/bin/perl

# -----------------------COMENTARIO GLOBAL-----------------------
# ---------------------------------------------------------------
# PROPOSITO
# ---------
# Recibir requests OpenIDConnect.
# Esta implementación del flujo de autorización con OpenID Connect
# está basada en la API de OKTA usada por Chilevisión / Turner Media
# https://developer.okta.com/docs/guides/build-sso-integration/overview/
# En particular se implementó el flujo Authorization Code Flow, descrito en
# https://developer.okta.com/docs/concepts/auth-overview/#openid-connect
# y
# https://developer.okta.com/docs/guides/implement-auth-code/overview/
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Como cgi, usando metodo GET o POST. Los parametros son:
#   _prontus_id
#   code el código de autorización intercambiable por tokens
#   state el string para validación de la comunicación con el provider
#   error: alternativo a code
#   error_description: si viene error, aquí se describe en detalle el problema.
#
# Retorna:
# un hash JSON con código y mensaje.
#
# En caso de éxito redirige a la cgi de login, pasándole los parámetros necesarios para continuar.
use strict;
use utf8;

# mensaje genérico para mostrar al usuario.
my $GENERIC_ERROR;

my $ISSUER;
my $CLIENT_ID;
my $CLIENT_SECRET;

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
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_oidc;
use lib_parser;
use lib_utils;
##/libs##
#use Data::Dumper;

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();

    my $error_label = lib_lang::get_message('global_error_label');

    $GENERIC_ERROR = lib_lang::get_message("oidc_generic_error");
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # Valida datos de entrada
    my $msg_err;
    $msg_err = lib_lang::get_message("oidc_invalid_prontus_id") if (! lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID));

    lib_utils::print_pag_result($error_label, "[". scalar localtime. "] $msg_err") if ($msg_err);

    # Path conf y load config de prontus
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result($error_label, $msg_load);
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_HABILITADO'} ne 'SI') {
        my $msg_disabled = lib_lang::get_message('oidc_disabled');
        lib_stdlog::print_err("[". scalar localtime. "] $msg_disabled");
        lib_utils::print_pag_result($error_label, $msg_disabled);
    }

    # validamos que el referer de esta consulta sea el dominio del ISSUER.
    #my $referer = $ENV{'HTTP_REFERER'};
    $ISSUER = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_ENDPOINT_URI'};

    # Intenté validar el referer, pero no viene seteado.
    # Firefox comenta:
    # Política de referencia:no-referrer
    #
    # lib_stdlog::print_err("Referer: [$referer], issuer: [$ISSUER]\n");
    # if ($referer !~ /$ISSUER/) {
    #     lib_stdlog::print_err("Error: [". scalar localtime. "] El dominio del referer [$referer] no coincide con el del issuer [$ISSUER].\n");
    #     lib_utils::print_pag_result($error_label, $GENERIC_ERROR);
    # }

    # el AUTH server devuelve la información sobre las keys para decriptar los tokens.
    my $AUTH_SERVER_URI = $ISSUER.'/.well-known/oauth-authorization-server';
    $CLIENT_ID = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_CLIENT_ID'};
    $CLIENT_SECRET = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_APP_SECRET'};
    # El provider debe reenviarnos el parámetro code.
    my $code = glib_cgi_05::param('code');
    # El provider debe reenviarnos el parámetro state.
    my $state = glib_cgi_05::param('state');

    # validación inicial de code y state.
    if (!$code) {
        my $error = glib_cgi_05::param('error');
        my $error_msg = glib_cgi_05::param('error_description');
        if ($error || $error_msg) {
            lib_stdlog::print_err(lib_lang::get_message('global_error_title')." [". scalar localtime, "]". lib_lang::get_interpolated_message('oidc_callback_got_error', $error, $error_msg));
            if ($error eq 'access_denied') {
                lib_utils::print_pag_result($error_label, lib_lang::get_message("oidc_callback_error_permissions"));
            }
        } else {
            lib_stdlog::print_err("[". scalar localtime. "] ".lib_lang::get_message('oidc_callback_unknown_error'));
            lib_utils::print_pag_result($error_label, $GENERIC_ERROR);
        }
    }

    my $pattern = '^state-[A-Za-z2-9-]{30}$';
    if ($state eq '' || $state !~ qr/$pattern/) {
        lib_stdlog::print_err("[". scalar localtime. "] ".lib_lang::get_interpolated_message('oidc_callback_error_invalid_state', $state, $pattern));
        lib_utils::print_pag_result($error_label, $GENERIC_ERROR);
    }

    # revisamos cookie de estado, el valor debe coincidir con el generado en prontus_oidc_init.cgi
    my %cookies = lib_cookies::get_cookies;
    my $STATE = $cookies{'prontus_oidc_state_' . $prontus_varglb::PRONTUS_ID};
    #lib_stdlog::print_err("STATE en cookie: [$STATE]\n");
    if ($STATE && $STATE !~ qr/$pattern/) {
        lib_stdlog::print_err("[". scalar localtime. "] ".lib_lang::get_interpolated_message('oidc_callback_error_invalid_state_cookie', $STATE, $pattern));
        lib_utils::print_pag_result($error_label, $GENERIC_ERROR);
    }

    if ($state ne $STATE) {
        lib_stdlog::print_err("[". scalar localtime. "] ".lib_lang::get_interpolated_message('oidc_callback_error_possible_csrf', "prontus_oidc_state_$prontus_varglb::PRONTUS_ID", $STATE, $state));
        lib_utils::print_pag_result($error_label, $GENERIC_ERROR);
    }

    my $content = &lib_oidc::get_tokens($code, '');

    if (!&lib_oidc::basic_token_validation($content)) {
        lib_utils::print_pag_result($error_label, $GENERIC_ERROR);
    }

    my $decryption_key = &lib_oidc::get_key();

    if ($decryption_key eq '') {
        lib_utils::print_pag_result($error_label, $GENERIC_ERROR);
    }

    #lib_stdlog::print_err($decryption_key. "\n");
    $decryption_key = JSON::decode_json($decryption_key);
    #lib_stdlog::print_err(Dumper($content));
    my $access_token = $content->{access_token};
    my $id_token = $content->{id_token};
    my $refresh_token = $content->{refresh_token};

    # la gente de Turner recomienda validar contra el ID token, no el Access token.
    # # decodificamos el access_token
    # my $dec_access_token = Crypt::JWT::decode_jwt(token=>$access_token, key=>$decryption_key);
    # Validar los tokens y el acceso del usuario
    # if (!&lib_oidc::validate_access_token_local($dec_access_token)) {
    #    lib_utils::print_pag_result($error_label, $GENERIC_ERROR);
    #}

    my $dec_id_token = Crypt::JWT::decode_jwt(token=>$id_token, key=>$decryption_key);
    if (!&lib_oidc::validate_id_token_local($dec_id_token)) {
        lib_utils::print_pag_result($error_label, $GENERIC_ERROR);
    }

    my $validated_content = &lib_oidc::validate_id_token_remote($id_token);
    #lib_stdlog::print_err("validated content: ". Dumper($validated_content));
    if (!$validated_content) {
        lib_utils::print_pag_result($error_label, $GENERIC_ERROR);
    }

    # Obtenemos el username, idealmente el email.
    # Esto requiere el scope email para que el dato venga en el ID token
    # De otro modo el dato se encuentra en el parámetro sub del access_token.
    my $username = '';
    if ($validated_content->{'email'}) {
        $username = $validated_content->{'email'};
    } elsif ($validated_content->{'sub'}) {
        $username = $validated_content->{'sub'};
    }

    if (!$username) {
        lib_stdlog::print_err("[". scalar localtime. "] ".lib_lang::get_message('oidc_callback_username_missing'));
        lib_utils::print_pag_result($error_label, $GENERIC_ERROR);
    }

    # Validamos que el usuario existe en Prontus
    my ($user_id, $user_usr, $user_perfil_id) = &lib_oidc::check_user_simple($username, 'email');
    if (! $user_id) {
        lib_stdlog::print_err("[". scalar localtime. "]". lib_lang::get_interpolated_message('oidc_username_not_found', $username, $user_usr));
        lib_utils::print_pag_result($error_label, $GENERIC_ERROR);
    }

    # usamos la respuesta con el token validado.
    my $expiracion_ts = $validated_content->{'exp'};
    my $cookie_params = {
        'name'      => "prontus_oidc_session_$prontus_varglb::PRONTUS_ID",
        'value'     => Digest::MD5::md5_hex($id_token),
        'httponly'  => 1,
        'samesite'  => 'Lax',
        'expires_ts' => $expiracion_ts,
        'close_headers' => 1,
        'return_string' => 1,
    };

    my $user_token_data = {
        'user_id'   => $user_id,
        'token'     => $id_token,
        'expires'   => $expiracion_ts,
        'refresh'   => $refresh_token,
    };

    # Generamos la sesión en DB.
    my ($db_code, $msg) = &lib_oidc::crear_sesion_oidc($user_token_data);
    if (!$db_code) {
        lib_stdlog::print_err("[". scalar localtime. "] ". lib_lang::get_interpolated_message('oidc_callback_error_creating_session', $msg));
        lib_utils::print_pag_result($error_label, $GENERIC_ERROR);
    }

    #my $cookie_str .= "Set-Cookie: prontus_oidc_session_prontus_next=$id_token; SameSite=lax; HttpOnly; path=/; \r\n\r\n";

    # redirigimos a prontus_login.cgi para que genere la sesión Prontus.
    my $login_cgi = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_PROTOCOLO_CPAN'}://$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'}/cgi-cpn/prontus_login.cgi?_prontus_id=$prontus_varglb::PRONTUS_ID&_sso=openid_connect";
    print "Status: 303 See Other\r\n";
    print "Location: $login_cgi\r\n";
    print lib_cookies::set_cookie($cookie_params);
    exit;
}
