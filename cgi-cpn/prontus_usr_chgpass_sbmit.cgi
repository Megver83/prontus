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

use Crypt::Eksblowfish::Bcrypt;
use DBI;
use Digest::MD5;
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

    $FORM{'pwd_actual'} = glib_cgi_05::param('pwd_actual');
    $FORM{'pwd_nuevo'} = glib_cgi_05::param('pwd_nuevo');
    $FORM{'pwd_confirm'} = glib_cgi_05::param('pwd_confirm');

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

    # Validar datos del formulario.
    my $error_validacion = &validate_user_pass_change();
    if ($error_validacion ne '') {
        glib_html_03::print_json_result(0, $error_validacion);
    }

    # Realizar cambio de contraseña.
    my ($id, $change_result) = prontus_auth::save_new_password($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $FORM{'pwd_nuevo'});
    if ($id == 0) {
        lib_utils::write_log('PWD Change',"FAIL for $prontus_varglb::USERS_USR");
        glib_html_03::print_json_result(0, $change_result);
    }
    lib_utils::write_log('PWD Change', "OK for $prontus_varglb::USERS_USR");
    glib_html_03::print_json_result(1, lib_lang::get_message("usr_chgpass_sbmit_password_changed"));
}

sub validate_user_pass_change {
    if (!$FORM{'pwd_actual'}) {
        return lib_lang::get_message('usr_chgpass_sbmit_input_password');
    }

    if (!prontus_auth::check_password($FORM{'pwd_actual'}, $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}}{'USERS_PSW'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'})) {
        return lib_lang::get_message('usr_chgpass_sbmit_wrong_current_password');
    }

    if (!$FORM{'pwd_nuevo'}) {
        return lib_lang::get_message('usr_chgpass_sbmit_input_new_password');
    }

    if ($FORM{'pwd_actual'} eq $FORM{'pwd_nuevo'}) {
        return lib_lang::get_message('usr_chgpass_sbmit_error_same_passwords');
    }

    if (!$FORM{'pwd_confirm'}) {
        return lib_lang::get_message('usr_chgpass_sbmit_input_confirm');
    }

    if ($FORM{'pwd_nuevo'} ne $FORM{'pwd_confirm'}) {
        return lib_lang::get_message('usr_chgpass_sbmit_error_different_passwords');
    }

    # validacion final de nueva pass
    return prontus_auth::is_valid_password($FORM{'pwd_nuevo'});
}
