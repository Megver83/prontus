#!/usr/bin/perl

# --------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# --------------------------------------------------------------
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

our %FORM = ();

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();

    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');

    $FORM{'cmb_lang'} = glib_cgi_05::param('cmb_lang');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($FORM{'_prontus_id'});
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    lib_lang::load_translation_table($prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}}{'USERS_LANG'});

    # Validar datos del formulario.
    if (!$FORM{'cmb_lang'}) {
        glib_html_03::print_json_result(0, lib_lang::get_message('usr_chglang_sbmit_select'));
    }

    # Realizar cambio de idioma.
    # lib_stdlog::print_err("usr_id: [$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}], cmb_lang: [$FORM{'cmb_lang'}]\n");
    my $change_result = lib_users::update_user_language($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $FORM{'cmb_lang'});
    if ($change_result ne '') {
        lib_utils::write_log(lib_lang::get_message('usr_chglang_sbmit_label'),lib_lang::get_interpolated_message("usr_chglang_sbmit_fail", $prontus_varglb::USERS_USR));
        glib_html_03::print_json_result(0, $change_result);
    }
    lib_utils::write_log(lib_lang::get_message('usr_chglang_sbmit_label'), lib_lang::get_interpolated_message("usr_chglang_sbmit_ok", $prontus_varglb::USERS_USR));
    glib_html_03::print_json_result(1, lib_lang::get_message('usr_chglang_sbmit_language_changed'));
}
