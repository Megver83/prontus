#!/usr/bin/perl
use cPanelUserConfig;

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
# -----------
# Procesar cambio de clave, se usa para clave expirada u olvidada
# ---------------------------------------------------------------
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
use Digest::SHA;
use File::Copy;
use JSON;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_lang;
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

    $FORM{'_usr'} = glib_cgi_05::param('_usr');
    $FORM{'_psw'} = glib_cgi_05::param('_psw');
    $FORM{'_new_psw'} = glib_cgi_05::param('_new_psw');
    $FORM{'_new_psw_confirm'} = glib_cgi_05::param('_new_psw_confirm');
    $FORM{'_email'} = glib_cgi_05::param('_email');
    $FORM{'_token'} = glib_cgi_05::param('_token');

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_prontus_id'));
    }
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # carga datos de todos los usuarios para validaciones
    my ($res, $err_msg) = lib_users::load_all_user_data();
    if (!$res) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('global_error_user_data', $err_msg));
    }

    # Cambio de contraseña por recuperación.
    if ($FORM{'_token'} ne '' && $FORM{'_usr'} ne '') {
        if (&validate_token_change_pass()) {
            my $msg = &validate_pass_change();
            if ($msg) {
                glib_html_03::print_json_result(0, $msg);
            }

            if (prontus_auth::is_user_valido($FORM{'_usr'})) {
                my ($id, $change_result) = prontus_auth::save_new_password($prontus_auth::USERS_USR_ID, $FORM{'_new_psw'}, $FORM{'_email'});

                if ($id == 0) {
                    lib_utils::write_log('PWD Change', "FAIL for $FORM{'_usr'}");
                    glib_html_03::print_json_result(0, $change_result);
                }

                lib_utils::write_log('PWD Change', "OK for $FORM{'_usr'}");

                unlink "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID$prontus_varglb::DIR_CPAN_DATA/recordarpass/$FORM{'_usr'}.cfg";

                glib_html_03::print_json_result(1, lib_lang::get_message('auth_psw_change_ok'));
            } else {
                lib_utils::write_log('PWD Change', "FAIL for $FORM{'_usr'}");

                glib_html_03::print_json_result(0, lib_lang::get_message('auth_invalid_user'));
            }
        } else {
            lib_utils::write_log('PWD Change', "FAIL for $FORM{'_usr'}");

            glib_html_03::print_json_result(0, lib_lang::get_message('auth_invalid_token'));
        }
    }

    # cambio de pass para admin
    my $msg = &validate_pass_change();
    if ($msg) {
        glib_html_03::print_json_result(0, $msg);
    }

    my $login = prontus_auth::check_valid_login($FORM{'_usr'}, $FORM{'_psw'});
    if ($login  >= 1) {
        my ($id, $change_result) = prontus_auth::save_new_password($prontus_auth::USERS_USR_ID, $FORM{'_new_psw'}, $FORM{'_email'});
        if ($id == 0) {
            lib_stdlog::print_err("[$err_msg]\n");
            lib_utils::write_log('PWD Change', "FAIL for $FORM{'_usr'}");
            glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('global_error_user_permissions', $err_msg));
        }

        lib_utils::write_log('PWD Change', "OK for $FORM{'_usr'}");

        glib_html_03::print_json_result(1, '');
    } else {
        lib_utils::write_log('PWD Change', "FAIL for $FORM{'_usr'}");

        glib_html_03::print_json_result(0, lib_lang::get_message('auth_invalid_previous_psw_user'));
    }
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# -------------
sub validate_pass_change {
    if ($FORM{'_token'} eq '' && (($FORM{'_usr'} eq '') or ($FORM{'_psw'} eq ''))) {
        return lib_lang::get_message('global_invalid_request');
    }

    if ( ($FORM{'_new_psw'} eq '') or ($FORM{'_new_psw_confirm'} eq '') ) {
        return lib_lang::get_message('auth_new_psw_required');
    }

    if ($FORM{'_new_psw'} ne $FORM{'_new_psw_confirm'}) {
        return lib_lang::get_message('auth_invalid_new_psw');
    }

    if ($FORM{'_expired'} eq '1' && $FORM{'_new_psw'} eq $FORM{'_psw'}) {
        return lib_lang::get_message('auth_new_psw_repeated');
    }

    if ($FORM{'_expired'} eq '' && $FORM{'_token'} eq ''  && $FORM{'_email'} !~ /^[a-zA-Z\_\-\.0-9\+]+@[a-zA-Z\_\-0-9]+\.[0-9a-zA-Z\.\-\_]+$/) {
        return lib_lang::get_message('auth_invalid_mail');
    }

    return prontus_auth::is_valid_password($FORM{'_new_psw'});
}
# ---------------------------------------------------------------
sub validate_token_change_pass {
    my $token_file = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID$prontus_varglb::DIR_CPAN_DATA/recordarpass/$FORM{'_usr'}.cfg";

    if (!-f $token_file) {
        return 0;
    } else {
        my $token = glib_fildir_03::read_file($token_file);
        $token =~ s/[\n\r]+//s;

        if (Digest::SHA::sha1_base64($FORM{'_token'}) ne $token) {
            return 0;
        }
    }

    return 1;
}
