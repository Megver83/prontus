#!/usr/bin/perl

# -----------------------COMENTARIO GLOBAL-----------------------
# ---------------------------------------------------------------
# PROPOSITO
# ---------
# Obtener keys para decriptación de tokens desde un provider de openid connect.
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Desde CLI exclusivamente.
#
# Retorna:
#
# Ejemplo:
# perl /[webroot]/cgi-cpn/sso/prontus_oidc_get_keys.pl [nombre_prontus]
# ---------------------------------------------------------------
#
#--------------------BEGIN SCRIPT--------------------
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
use glib_fildir_03;
use glib_str_03;
use lib_lang;
use lib_utils;
##/libs##

main: {
    lib_utils::setUp();
    my $error_title = lib_lang::get_message('global_error_title');

    my $STATE = 'state-'.glib_str_03::random_string(30);

    my $PRONTUS_ID = $ARGV[0];
    $prontus_varglb::PRONTUS_ID = $PRONTUS_ID;

    # Valida datos de entrada
    if (scalar @ARGV < 1) {
        print lib_lang::get_message('global_insufficient_arguments');
        print "perl $0 {prontus_id}\n";
        exit;
    }

    $prontus_varglb::PRONTUS_ID = $ARGV[0];

    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        print STDERR lib_lang::get_interpolated_message('global_simple_error_int', $msg_load) . "\n";
        print lib_lang::get_message("oidc_get_keys_generic_error");
        exit;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_HABILITADO'} ne 'SI') {
        print STDERR "[". scalar localtime. "] ". lib_lang::get_message('oidc_disabled');
        print $error_title. " " . lib_lang::get_message('oidc_disabled');
        exit;
    }

    my $CLIENT_ID = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_CLIENT_ID'};
    my $ISSUER = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_ENDPOINT_URI'};

    if ($CLIENT_ID eq '' or $ISSUER eq '') {
        my $error = lib_lang::get_message('oidc_params_missing');
        print STDERR "[". scalar localtime. "] $error";
        print "$error_title $error";
        exit;
    }

    # creamos el directorio para guardar el archivo de keys, si no existe.
    my $base_dir = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/data/";
    my $keys_dir = 'oidc_keys';
    glib_fildir_03::crea_dir($base_dir, $keys_dir) if ! -d $keys_dir;

    my $ua = LWP::UserAgent->new();
    $ua->agent();
    $ua->timeout(10);
    $ua->env_proxy;

    # conseguimos las keys para validar los tokens.
    my $response = $ua->get("$ISSUER/v1/keys?client_id=$CLIENT_ID");
    my $content = JSON::decode_json($response->decoded_content);

    if (!defined ($content->{'keys'}) or defined ($content->{'errorCode'})) {
        my $msg = lib_lang::get_interpolated_message('oidc_get_keys_missing_keys', $content->{'errorCode'}, $content->{'errorSummary'});
        print STDERR "[". scalar localtime. "]". $msg;
        print "$error_title $msg";
        exit;
    }

    my $key = $content->{'keys'}[0];
    $key = JSON::encode_json($key);
    glib_fildir_03::write_file("$base_dir$keys_dir/key_file.json", $key);
    exit;
}
