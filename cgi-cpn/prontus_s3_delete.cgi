#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ---------------------------------------------------------------
# ---------------------------------------------------------------
# PROPOSITO .
# -----------
# Listar archivos pertenecientes a un Prontus y articulo en un almacenamiento S3
#
use strict;
use warnings;
use utf8;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibsProntus = $Bin;
    unshift(@INC, $pathLibsProntus);
    $pathLibsProntus =~ s/\/[^\/]+\/?$//;
    unshift(@INC,$pathLibsProntus);
}

##lib##
require HTTP::Headers;
use Net::Amazon::S3;
use JSON;
# Captura STDERR
use lib_stdlog;
&lib_stdlog::set_stdlog();
use prontus_varglb; &prontus_varglb::init();
use mime_types;
use glib_fildir_03;
use glib_html_03;
use lib_prontus;
use lib_s3;
use lib_lang;
use lib_profile;
##/lib##

# use Data::Dumper;

main: {
    lib_utils::setUp();

    # Rescatar parametros recibidos.
    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');
    my $path = glib_cgi_05::param('file') || '';
    # elimina caracteres no validos de urls
    $path =~ s/[^\w\-\.\/]+//g;
    # elimina / inicial
    $path =~ s|^/||g;

    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    if (!lib_s3::check_config_s3()) {
        glib_html_03::print_json_result(0, lib_lang::get_message("s3_disabled"));
    }

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    my ($result, $msg_err) = lib_prontus::get_url("https://".$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'S3_ENDPOINT'}, 10);
    if ($msg_err) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message("s3_error_connecting", $msg_err));
    }

    lib_s3::connect_s3();
    my $bucket = lib_s3::connect_bucket();

    if (lib_s3::delete_file_key($bucket, $path)) {
        glib_html_03::print_json_result(1, lib_lang::get_message("s3_delete_route_deleted"));
    } else {
        glib_html_03::print_json_result(0, lib_lang::get_message("s3_delete_route_error"));
    }
}
