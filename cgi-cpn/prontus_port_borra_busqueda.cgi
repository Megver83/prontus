#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ---------------------------------------------------------------

# -------------------------------COMENTARIO GLOBAL---------------
# ---------------------------------------------------------------
# PROPOSITO.
# -----------
# Carga el listado de Mis Busquedas con Ajax
# ---------------------------------------------------------------
use strict;
use utf8;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibsProntus = $Bin;
    unshift(@INC, $pathLibsProntus);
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
use glib_hrfec_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_profile;
use lib_search;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    # Recibe parametros.
    lib_utils::setUp();
    glib_cgi_05::new();
    my %FORM;
    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($FORM{'_prontus_id'});
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Se lee el ID de la busqueda a borrar
    $FORM{'_id_busqueda'} = glib_cgi_05::param('_id_busqueda');

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(1);

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    # Permiso de acceso
    if (!lib_profile::check_profile_access('ports')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_function_unavailable'));
    }

    my $file = lib_search::get_file_mis_busquedas($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $FORM{'_id_busqueda'});

    if (-f $file) {
        unlink($file);

        if (-f $file) {
            glib_html_03::print_json_result(0, lib_lang::get_message("port_borra_busqueda_search_not_deleted"));
        }
    }

    my $arrayref = lib_search::get_listado_mis_busquedas($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'});
    my $response;
    $response->{'status'} = 1;
    $response->{'msg'}    = "";
    $response->{'data'}   = $arrayref;

    glib_html_03::print_json_result_hash($response);
}
