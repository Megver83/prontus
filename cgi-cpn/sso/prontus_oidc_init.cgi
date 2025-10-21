#!/usr/bin/perl

# -----------------------COMENTARIO GLOBAL-----------------------
# ---------------------------------------------------------------
# PROPOSITO
# ---------
# Iniciar requests de autenticación con un provider de openid connect.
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
#
# Retorna:
# un hash JSON en caso de error {'status', 'msg'}.
#
# En caso de éxito redirige al resto del flujo de login.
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

use File::Copy;
use JSON;
use LWP::UserAgent;
use glib_cgi_05;
use glib_fildir_03;
use glib_str_03;
use lib_cookies;
use lib_lang;
use lib_parser;
use lib_utils;
##/libs##

main: {
    lib_utils::setUp();

    my $error_label = lib_lang::get_message('global_error_label');
    my $STATE = 'state-'.glib_str_03::random_string(30);

    # Rescatar parametros recibidos
    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # Valida datos de entrada
    my $msg_err;
    $msg_err = lib_lang::get_message("oidc_invalid_prontus_id") if (! lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID));

    lib_utils::print_pag_result($error_label, $msg_err) if ($msg_err);

    # Path conf y load config de prontus
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result($error_label, $msg_load);
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_HABILITADO'} ne 'SI') {
        my $msg_disabled = lib_lang::get_message('oidc_disabled');
        lib_stdlog::print_err("[". scalar localtime. "] $msg_disabled\n");
        lib_utils::print_pag_result($error_label, "$msg_disabled");
    }

    my $CLIENT_ID = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_CLIENT_ID'};
    my $ISSUER = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_ENDPOINT_URI'};

    if ($CLIENT_ID eq '' or $ISSUER eq '') {
        lib_stdlog::print_err("[". scalar localtime. "] ". lib_lang::get_message('oidc_params_missing'));
        lib_utils::print_pag_result($error_label, lib_lang::get_message('oidc_disabled'));
    }

    my $ua = LWP::UserAgent->new();
    $ua->agent();
    $ua->timeout(10);
    $ua->env_proxy;

    # URL que recibirá el code a intercambiar por los tokens
    my $redirect_uri = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_PROTOCOLO_CPAN'}://$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'}/cgi-cpn/sso/prontus_oidc_callback.cgi?_prontus_id=$prontus_varglb::PRONTUS_ID";

    # Endpoint de la API para estas requests.
    my $authorize_endpoint = "$ISSUER/v1/authorize?";
    my $authorize_request  = $authorize_endpoint."client_id=$CLIENT_ID&response_type=code&scope=".uri_escape("openid offline_access email")."&redirect_uri=$redirect_uri&state=$STATE";

    # guardamos esta string en una cookie para reverificar durante el flujo.
    my %cookie_params = (
        'name'  => "prontus_oidc_state_$prontus_varglb::PRONTUS_ID",
        'value' => $STATE,
        'httponly' => 1,
        'samesite' => 'Lax',
        'close_headers' => 1,
        'return_cookie' => 1,
    );
    # Redirigimos a la página de login del provider. De ahí se redirigirá a /cgi-cpn/sso/prontus_oidc_callback.cgi.
    print "Status: 303 See Other\r\n";
    print "Location: $authorize_request\r\n";
    print lib_cookies::set_cookie(\%cookie_params);
    exit;
}
