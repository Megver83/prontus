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
# PROPOSITO .
# ---------------------------------------------------------------

# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ------------------------
use strict;
use utf8;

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
use lib_prontus;
use lib_users;
use lib_utils;
use lib_waitlock;
use prontus_auth;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# -------------

# Borra un usuario de Prontus
# Recibe los parámetros _prontus_id, _id (el id del usuario) y _recover (para reactivar un usuario).
main: {
    lib_utils::setUp();

    # Rescatar parametros recibidos
    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');
    my $recover = glib_cgi_05::param('_recover') || 0;

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # user check
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    if (!lib_profile::check_profile_access('users')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    my $id = int(glib_cgi_05::param('_id'));
    if ($id < 2) {
        glib_html_03::print_json_result(0, lib_lang::get_message('usr_borrar_invalid_id'));
    }

    my ($user_id, $user_name, $user_perfil) = lib_users::check_user_simple('id', $id, 'all');
    if ($recover) {
        my ($res, $msg) = lib_users::undelete_user($id);
        # logueamos la acción
        my $action = lib_lang::get_message('usr_borrar_reactivate');
        $action .= lib_lang::get_message("usr_borrar_failed") if !$res;
        lib_utils::write_log($action, $user_name, '');
        glib_html_03::print_json_result(0, $msg) if ! $res;
    } else {
        my ($res, $msg) = lib_users::delete_user($id);
        # logueamos la acción
        my $action = lib_lang::get_message('usr_borrar_deactivate');
        $action .= lib_lang::get_message("usr_borrar_failed") if !$res;
        lib_utils::write_log($action, $user_name, '');
        glib_html_03::print_json_result(0, $msg) if ! $res;
    }

    glib_html_03::print_json_result(1, lib_lang::get_message('usr_borrar_end'));
};
