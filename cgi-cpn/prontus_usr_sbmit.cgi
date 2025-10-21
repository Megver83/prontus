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
use utf8;
use strict;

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
use lib_ports;
use lib_profile;
use lib_prontus;
use lib_users;
use lib_utils;
use lib_waitlock;
use prontus_auth;
##/libs##

our %FORM = ();

# Agrega un usuario de Prontus
# Recibe los parámetros
# _prontus_id
# USERS_ID
# NOMUSR
# PSW1
# PSW2
# EMAIL
# EXP_DAYS
# 2FA: 1(SI) | 0(NO)
# RENEW_PSW 1(SI) | 0(NO)
# CMB_PERFIL 1(A) | 2(E) | 3(R)
# arts[]
# ports[]
main: {
    lib_utils::setUp();

    # Rescatar parametros recibidos
    glib_cgi_05::new();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    $FORM{'USERS_ID'} = glib_cgi_05::param('USERS_ID');
    $FORM{'NOM'} = glib_cgi_05::param('NOM');
    $FORM{'USR'} = glib_cgi_05::param('USR');
    $FORM{'PSW1'} = glib_cgi_05::param('PSW1');
    $FORM{'PSW2'} = glib_cgi_05::param('PSW2');
    $FORM{'EMAIL'} = glib_cgi_05::param('EMAIL');
    $FORM{'CMB_LANG'} = glib_cgi_05::param('CMB_LANG');
    $FORM{'EXP_DAYS'} = glib_cgi_05::param('EXP_DAYS');
    $FORM{'2FA'} = glib_cgi_05::param('2FA');
    $FORM{'2FA'} = 0 if ($FORM{'2FA'} != 1);  # 1(SI) | 0(NO)
    $FORM{'OIDC'} = glib_cgi_05::param('OIDC'); # forzar single sign-on usando OpenID Connect
    $FORM{'OIDC'} = 0 if ($FORM{'OIDC'} != 1);  # 1(SI) | 0(NO)
    $FORM{'RENEW_PSW'} = glib_cgi_05::param('RENEW_PSW');
    $FORM{'RENEW_PSW'} = 0 if ($FORM{'RENEW_PSW'} != 1);  # 1(SI) | 0(NO)
    $FORM{'CMB_PERFIL'} = glib_cgi_05::param('CMB_PERFIL'); # 1(A) | 2(E) | 3(R)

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

    $FORM{'USERS_ID'} =~s/[^0-9]//g;

    my $msg = &validar_usr();
    # Termina si hubo un error de validación.
    glib_html_03::print_json_result(0, $msg) if ($msg);

    if ($FORM{'USERS_ID'} == 1 && $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} != 1) {
        glib_html_03::print_json_result(0, 'La funcionalidad requerida no está disponible para su usuario.');
    }

    # carga datos de todos los usuarios para validaciones al guardar
    my ($res, $err_msg) = lib_users::load_all_user_data();
    if (!$res) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('global_error_user_data', $err_msg));
    }

    $msg = &guardar_usr();
    glib_html_03::print_json_result(0, $msg) if ($msg);

    # Borra cache de lista de articulos
    lib_ports::borrar_json_artic_pubs();

    # Recargar usuarios.
    lib_users::load_all_user_data();

    # cambio de clave admin
    if (($FORM{'USERS_ID'} eq '1') && ($FORM{'PSW1'})) {
        glib_html_03::print_json_result(1, 'Tus datos han sido guardados correctamente.');
    } else {
        glib_html_03::print_json_result_hash({'status'=> 1, 'msg' => lib_lang::get_message("usr_sbmit_data_saved"), 'id' => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USR_ID_REL'}{$FORM{'USR'}}});
    }
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# ---------------------------------------------------------------
sub guardar_usr {
    my @prontus_list;
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO'} eq 'SI') {
        @prontus_list = lib_prontus::get_prontus_sso_dirs();
    } else {
        @prontus_list = ($prontus_varglb::PRONTUS_ID);
    }

    # Nuevo registro
    if ($FORM{'USERS_ID'} eq '') {
        if (defined($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USR_ID_REL'}{$FORM{'USR'}})) {
            return lib_lang::get_interpolated_message("usr_sbmit_error_user_exists_new", $FORM{'USR'});
        }

        my $new_id = 'new_user';
        $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$new_id}{'USERS_NOM'} = $FORM{'NOM'};
        $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$new_id}{'USERS_USR'} = $FORM{'USR'};
        $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$new_id}{'USERS_PERFIL'} = $FORM{'CMB_PERFIL'};
        $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$new_id}{'USERS_EMAIL'} = $FORM{'EMAIL'};
        $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$new_id}{'USERS_LANG'} = $FORM{'CMB_LANG'};
        $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$new_id}{'USERS_EXP_DAYS'} = $FORM{'EXP_DAYS'};
        $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$new_id}{'USERS_RENEW_PSW'} = $FORM{'RENEW_PSW'};
        $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$new_id}{'USERS_2FA'} = $FORM{'2FA'};
        $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$new_id}{'USERS_OIDC'} = $FORM{'OIDC'};

        if ($FORM{'EXP_DAYS'} == 0) {
            $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$new_id}{'USERS_FEC_EXP'} = 0;
        } else {
            $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$new_id}{'USERS_FEC_EXP'} = time + (int($FORM{'EXP_DAYS'}) * 86400);
        }
        $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USR_ID_REL'}{$FORM{'USR'}} = $new_id;

        foreach my $prontus (@prontus_list) {
            &insert_artusers($new_id, $prontus);
            &insert_portusers($new_id, $prontus);
            &insert_prontus_users($new_id, $prontus);
        }

        my ($id, $change_result) = prontus_auth::save_new_password($new_id, $FORM{'PSW1'}, $FORM{'EMAIL'});
        if ($id == 0) {
            glib_html_03::print_json_result(0, $change_result);
        }
        ($id, $change_result) = lib_users::save_user_permissions($new_id, $id);

    } else { # Actualizar registro
        if (defined($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USR_ID_REL'}{$FORM{'USR'}}) && $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USR_ID_REL'}{$FORM{'USR'}} != $FORM{'USERS_ID'}) {
            return lib_lang::get_interpolated_message("usr_sbmit_error_user_exists_update", $FORM{'USR'});
        }

        # actualiza fecha de expiracion si se cambian los dias
        if ($prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_EXP_DAYS'} != $FORM{'EXP_DAYS'}) {
            $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_EXP_DAYS'} = $FORM{'EXP_DAYS'};

            if ($FORM{'EXP_DAYS'} == 0) {
                $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_FEC_EXP'} = 0;
            } else {
                $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_FEC_EXP'} = time + (int($FORM{'EXP_DAYS'}) * 86400);
            }
        }

        # Actualiza registro.
        if ($FORM{'USERS_ID'} ne '1') {
            # Actualiza hash USERS
            $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_NOM'} = $FORM{'NOM'};
            $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_PERFIL'} = $FORM{'CMB_PERFIL'};
            $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_LANG'} = $FORM{'CMB_LANG'};
            $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_EMAIL'} = $FORM{'EMAIL'};
            $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_USR'} = $FORM{'USR'};
            $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_RENEW_PSW'} = $FORM{'RENEW_PSW'};
            $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_2FA'} = $FORM{'2FA'};
            $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_OIDC'} = $FORM{'OIDC'};
            $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USR_ID_REL'}{$FORM{'USR'}} = $FORM{'USERS_ID'};

            foreach my $prontus (@prontus_list) {
                # Actualiza hash ARTUSERS, eliminando para ello los registros previos del usr correspondiente y luego insertando los nuevos.
                delete $prontus_varglb::CONFIG{$prontus}{'ARTUSERS'}{$FORM{'USERS_ID'}};
                &insert_artusers($FORM{'USERS_ID'}, $prontus);

                # Actualiza hash PORTUSERS, eliminando para ello los registros previos del usr correspondiente y luego insertando los nuevos.
                delete $prontus_varglb::CONFIG{$prontus}{'PORTUSERS'}{$FORM{'USERS_ID'}};
                &insert_portusers($FORM{'USERS_ID'}, $prontus);

                # Actualiza hash PRONTUS_USERS, eliminando para ello los registros previos del usr correspondiente y luego insertando los nuevos.
                delete $prontus_varglb::CONFIG{$prontus}{'PRONTUS_USERS'}{$FORM{'USERS_ID'}};
                &insert_prontus_users($FORM{'USERS_ID'}, $prontus);
            }
        } else { # Especial para usuario admin, sin actualizacion de articulos y portadas asociadas.
            # Actualiza hash USERS
            $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_NOM'} = $FORM{'NOM'};
            $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_PERFIL'} = $FORM{'CMB_PERFIL'};
            $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_EMAIL'} = $FORM{'EMAIL'};
            $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_LANG'} = $FORM{'CMB_LANG'};
            $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_USR'} = $FORM{'USR'};
            $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_EXP_DAYS'} = 0;
            $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_FEC_EXP'} = 0;
            $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_RENEW_PSW'} = 1;
            $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_2FA'} = $FORM{'2FA'};
            $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_OIDC'} = $FORM{'OIDC'};
            $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USR_ID_REL'}{$FORM{'USR'}} = $FORM{'USERS_ID'};
        }

        if ($FORM{'PSW1'}) {
            # actualiza fecha de expiracion si se cambia la clave del usuario
            my ($id, $change_result) = prontus_auth::save_new_password($FORM{'USERS_ID'}, $FORM{'PSW1'}, $FORM{'EMAIL'});
            my $label = lib_lang::get_message('usr_sbmit_pwd_change');
            if ($id == 0) {
                lib_utils::write_log($label, lib_lang::get_interpolated_message('usr_sbmit_pwd_change_msg_fail', $FORM{'USR'}));
                glib_html_03::print_json_result(0, $change_result);
            }
            lib_utils::write_log($label, lib_lang::get_interpolated_message('usr_sbmit_pwd_change_msg_ok', $FORM{'USR'}));
        } else {
            my ($new_id, $error) = lib_users::save_user_data($FORM{'USERS_ID'});
            if (!$new_id) {
                lib_stdlog::print_err($error, "\n");
                return lib_lang::get_message("usr_sbmit_error_db");
            }
        }
        # actualiza permisos del usuario
        lib_users::save_user_permissions($FORM{'USERS_ID'});
    }

    return '';
}

# ---------------------------------------------------------------
sub insert_portusers {
    my ($id_usr, $prontus_id) = @_;

    my @Lst_PORTASOC = glib_cgi_05::param('ports_'.$prontus_id.'[]'); # es un array

    foreach my $port (@Lst_PORTASOC) {
        if ($port ne '') {
            $prontus_varglb::CONFIG{$prontus_id}{'PORTUSERS'}{$id_usr}{$port} = 1;
        }
    }
}

# ---------------------------------------------------------------
sub insert_artusers {
    my ($id_usr, $prontus_id) = @_;

    my @Lst_ARTASOC = glib_cgi_05::param('arts_'.$prontus_id.'[]'); # es un array
    foreach my $tipo_art (@Lst_ARTASOC) {
        if ($tipo_art ne '') {
            $prontus_varglb::CONFIG{$prontus_id}{'ARTUSERS'}{$id_usr}{$tipo_art} = 1;
        }
    }
}

sub insert_prontus_users {
    my ($id_usr, $prontus_id) = @_;
    my $access = glib_cgi_05::param('access_'.$prontus_id);
    if ($access) {
        $prontus_varglb::CONFIG{$prontus_id}{'PRONTUS_USERS'}{$id_usr}{$prontus_id} = 1;
    }
}

sub validar_usr {
    if (($FORM{'NOM'} eq '') or ($FORM{'USR'} eq '') or ($FORM{'EMAIL'} eq '')) {
        return lib_lang::get_message('usr_sbmit_input_required_fields');
    }

    if ($FORM{'NOM'} ne '' && length($FORM{'NOM'}) > 48) {
        return lib_lang::get_interpolated_message('usr_sbmit_field_invalid_length', 'Nombre completo', 48);
    }

    if ($FORM{'USR'} ne '' && length($FORM{'USR'}) > 32) {
        return lib_lang::get_interpolated_message('usr_sbmit_field_invalid_length', 'Usuario', 32);
    }

    if ($FORM{'EMAIL'} ne '' && length($FORM{'EMAIL'}) > 250) {
        return lib_lang::get_interpolated_message('usr_sbmit_field_invalid_length', 'Email', 250);
    }

    if ($FORM{'EMAIL'} !~ /^[a-zA-Z\_\-\.0-9]+@[a-zA-Z\_\-0-9]+\.[0-9a-zA-Z\.\-\_]+$/) {
        return lib_lang::get_message('usr_sbmit_invalid_email');
    }

    if ($FORM{'USR'} !~ /^[a-z\_\-\.0-9@]+$/) {
        return lib_lang::get_message('usr_sbmit_invalid_user');
    }

    if ($FORM{'USERS_ID'} eq '') {
        if (!$FORM{'PSW1'}) {
            return lib_lang::get_message('usr_sbmit_input_pwd');
        }

        if (!$FORM{'PSW2'}) {
            return lib_lang::get_message('usr_sbmit_input_pwd2');
        }
    }

    if ($FORM{'PSW1'}) {
        if ($FORM{'PSW1'} ne $FORM{'PSW2'}) {
            return lib_lang::get_message( "usr_sbmit_pwd_pwd2_differ");
        }
        # validacion final de nueva pass
        my $valid_msg = prontus_auth::is_valid_password($FORM{'PSW1'});
        if ($valid_msg ne '') {
            return $valid_msg;
        }
    }

    return '';
}
