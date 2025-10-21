#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ---------------------------------------------------------------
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

use DBI;
use File::Copy;
use JSON;
use Session;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_encodes;
use lib_lang;
use lib_profile;
use lib_prontus;
use lib_urlf5;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos.
    glib_cgi_05::new();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Control de usuarios obligatorio, aca se realiza la conexion a bd
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} ne '5') {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_function_unavailable'));
    }

    if (!lib_profile::check_profile_access('art_publish','urlf5')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    my %FORM;
    $FORM{'_titular'} = glib_cgi_05::param('_titular') || '';
    $FORM{'_seccion'} = glib_cgi_05::param('_seccion') || '';
    $FORM{'_tema'} = glib_cgi_05::param('_tema') || '';
    $FORM{'_subtema'} = glib_cgi_05::param('_subtema') || '';
    $FORM{'_ts'} = glib_cgi_05::param('_ts') || '';

    if ($FORM{'_titular'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message('urlf5_make_art_url_tile_required'));
    }

    my $url = lib_urlf5::make_url($FORM{'_titular'}, $FORM{'_seccion'}, $FORM{'_tema'}, $FORM{'_subtema'});

    # Conectar a BD
    my ($bd, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (!ref($bd)) {
        glib_html_03::print_json_result(0, $msg_err_bd);
    }

    if (defined($FORM{'_ts'}) and $FORM{'_ts'} ne '') {
        my $temp_url = lib_urlf5::get_url_artic($bd, $FORM{'_ts'});
        if ($temp_url eq $url) {
            glib_html_03::print_json_result(1, $url);
        }
    }

    $url = lib_urlf5::verifica_url($bd, $url);
    $url = lc($url);

    glib_html_03::print_json_result(1, $url);
}
