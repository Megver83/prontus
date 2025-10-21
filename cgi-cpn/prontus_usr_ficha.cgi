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
# -----------
# Carga la ficha del usuario desde BD, usando 3 tablas: USERS, PORT_USERS, ART_USERS;
# ---------------------------------------------------------------

# ---------------------------------------------------------------
# DECLARACIONES GLOBALES.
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

use DBI;
use File::Copy;
use JSON;
use Session;
use URI::Escape;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_parser;
use lib_profile;
use lib_prontus;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# -------------
our $LIMITE_CHARS_NAME = 28;
our %FORM = ();

main: {
    lib_utils::setUp();
    my ($value, $cmb_perfil, $lst_artasoc, $lst_artdisp, $dir_tpl_seccs, $lst_portasoc, $lst_portdisp);
    # Rescatar parametros recibidos
    glib_cgi_05::new();
    $FORM{'USERS_ID'} = glib_cgi_05::param('USERS_ID');
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    $FORM{'USERS_ID'} =~ s/[^0-9]//g; # solo se permiten numeros

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    my ($USERS_NOM, $USERS_USR, $USERS_PSW, $USERS_PERFIL, $USERS_EMAIL, $USERS_LANG, $USERS_EXP_DAYS, $USERS_FEC_EXP, $USERS_FEC_CREACION, $USERS_RENEW_PSW, $USERS_2FA, $USERS_OIDC) = ('', '', '', '', '', '', '', '', '', '', '');

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    if (!lib_profile::check_profile_access('users')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'),lib_lang::get_message('global_access_restricted_message'));
    }

    if ($FORM{'USERS_ID'} == 1 && $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} != 1) {
        lib_utils::print_pag_result('Error','La funcionalidad requerida no está disponible para su usuario.');
    }

    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_usr_ficha.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    # Si se trata de editar
    if ($FORM{'USERS_ID'} ne '') {
        my ($res, $err_msg) = lib_users::load_user_data($FORM{'USERS_ID'}, 1);
        if (!$res) {
            lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_interpolated_message('global_error_user_data', $err_msg));
        }
        if (defined($prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}) &&
            defined($prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_PSW'})) {
            $USERS_NOM          = $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_NOM'};
            $USERS_USR          = $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_USR'};
            $USERS_PSW          = $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_PSW'};
            $USERS_PERFIL       = $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_PERFIL'};
            $USERS_EMAIL        = $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_EMAIL'};
            $USERS_LANG         = $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_LANG'};
            $USERS_EXP_DAYS     = $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_EXP_DAYS'};
            $USERS_FEC_EXP      = $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_FEC_EXP'};
            $USERS_FEC_CREACION = $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_FEC_CREACION'};
            $USERS_RENEW_PSW    = $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_RENEW_PSW'};
            $USERS_2FA          = $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_2FA'};
            if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_HABILITADO'} eq "SI") {
                $USERS_OIDC      = $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$FORM{'USERS_ID'}}{'USERS_OIDC'};
            }

            ($res, $err_msg) = lib_users::load_user_template_access($USERS_USR);
            if (!$res) {
                lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_interpolated_message('global_error_user_permissions', $err_msg));
            }
        }
    }

    # perfiles de usuarios
    lib_profile::load_profiles();
    $pagina =~ m|<!--PROFILE_OPTION-->(.+?)<!--/PROFILE_OPTION-->|s;
    my $loop_profile = $1;
    my $options = '';

    my $prontus_id = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO_MANAGER_ID'};
    foreach my $profile_id (sort keys %{$prontus_varglb::PROFILES{$prontus_id}}) {
        my $aux = $loop_profile;
        if ($USERS_PERFIL eq $profile_id) {
            $aux =~ s/%%profile_selected%%/selected="selected"/;
        } else {
            $aux =~ s/%%profile_selected%%//;
        }
        $aux =~ s/%%profile_name%%/$prontus_varglb::PROFILES{$prontus_id}{$profile_id}{'name'}/;
        $aux =~ s/%%profile_id%%/$profile_id/;
        $options .= $aux;
    }

    $pagina =~ s|<!--PROFILE_OPTION-->.+?<!--/PROFILE_OPTION-->|$options|s;

    $dir_tpl_seccs = $prontus_varglb::DIR_SERVER .
                   $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'} .
                   $prontus_varglb::DIR_EDIC .
                   $prontus_varglb::DIR_NROEDIC .
                   $prontus_varglb::DIR_PORT;

    $USERS_EXP_DAYS = '0' if (!$USERS_EXP_DAYS);

    $pagina =~ s/%%users_id%%/$FORM{'USERS_ID'}/g;
    $pagina =~ s/%%email%%/$USERS_EMAIL/g;
    $pagina =~ s/%%nom%%/$USERS_NOM/g;
    $pagina =~ s/%%usr%%/$USERS_USR/g;
    $pagina =~ s/%%exp_days%%/$USERS_EXP_DAYS/g;
    if ($USERS_LANG eq 'es') {
        $pagina =~ s/%%es_selected%%/selected="selected"/g;
    } elsif ($USERS_LANG eq 'en') {
        $pagina =~ s/%%en_selected%%/selected="selected"/g;
    }

    if ($USERS_RENEW_PSW) {
        $pagina =~ s/%%renew_psw_checked%%/checked=\"checked\"/g;
    }
    if ($USERS_2FA) {
        $pagina =~ s/%%2fa_checked%%/checked=\"checked\"/g;
    }
    if ($USERS_OIDC) {
        $pagina =~ s/%%oidc_checked%%/checked=\"checked\"/g;
    }
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_HABILITADO'} eq 'SI') {
        # Habilitar opción de forzar login con Single Sign-On OpenID Connect.
        $pagina =~ s/<!--OIDC_DISABLED-->.*?<!--\/OIDC_DISABLED-->//sg;
    } else {
        $pagina =~ s/<!--OIDC_ENABLED-->.*?<!--\/OIDC_ENABLED-->//sg;
    }

    if ($FORM{'USERS_ID'} eq '1') { # admin
        # no mostrar listas de seleccion de tipos de articulos y portadas.
        $pagina =~ s/<!--LISTAS-->.*?<!--\/LISTAS-->//sg;
        $pagina =~ s/<!--EXP_PSW-->.*?<!--\/EXP_PSW-->//sg;
        $pagina =~ s/<!--PERFIL-->.*?<!--\/PERFIL-->/<input type="hidden" name="CMB_PERFIL" value="1">/sg;
    } else {
        if ($pagina !~ /<!--LISTAS-->(.*?)<!--\/LISTAS-->/s) {
            lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message("usr_ficha_missing_loop_art_port"));
        }
        my $loop = $1;

        if ($pagina !~ /%%loop_artics%%(.*?)%%\/loop_artics%%/s) {
            lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message("usr_ficha_missing_loop_art"));
        }
        my $artic_loop = $1;

        # Se procesan los checks de Portada
        if ($pagina !~ /%%loop_ports%%(.*?)%%\/loop_ports%%/s) {
            lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message("usr_ficha_missing_loop_port"));
        }
        my $port_loop = $1;

        my @prontus_list;
        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO'} eq 'SI') {
            @prontus_list = lib_prontus::get_prontus_sso_dirs();
        } else {
            @prontus_list = ($prontus_varglb::PRONTUS_ID);
        }
        my $result = '';

        my $master_id = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO_MANAGER_ID'};
        foreach my $prontus (@prontus_list) {
            $msg_load = lib_utils::load_config_by_id($prontus);
            if ($msg_load ne '') {
                lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
            }

            $result .= $loop;
            # Se procesan los checks de Tipo de Artículo
            $lst_artdisp = &get_lst_tipoart($artic_loop, $prontus);
            $result =~ s/%%loop_artics%%(.*?)%%\/loop_artics%%/$lst_artdisp/s;

            # Se procesan los checks de Portada
            $lst_portdisp = &get_lst_port($port_loop, $prontus);
            $result =~ s/%%loop_ports%%(.*?)%%\/loop_ports%%/$lst_portdisp/s;

            $result =~ s/%%_prontus%%/$prontus/g;

            if ($prontus_varglb::CONFIG{$master_id}{'PRONTUS_USERS'}{$FORM{'USERS_ID'}}{$prontus}) {
                $result =~ s/%%checked_access_prontus%%/checked=\"checked\"/g;
            } else {
                $result =~ s/%%checked_access_prontus%%//g;
            }
        }

        $pagina =~ s/<!--LISTAS-->(.*?)<!--\/LISTAS-->/$result/gs;

        if ($FORM{'USERS_ID'} ne '') {
            # deshabilitar ingreso o modif. de campo usr.
            $pagina =~ s/<!--SOLONEW-->.*?<!--\/SOLONEW-->//sg;
        } else {
            $pagina =~ s/<!--SOLOEDIT-->.*?<!--\/SOLOEDIT-->//sg;
        }
    }

    $pagina = &parsea_perfiles($pagina, $USERS_PERFIL);

    $pagina =~ s/<!--\/?\w+-->//g;
    $pagina =~ s/%%.*?%%//sg;

    lib_utils::print_html($pagina);
}

# arma select con pefiles de usuarios disponibles en prontus, y marca el seleccionado
sub parsea_perfiles {
    my ($pagina, $selected) = @_;

    $pagina =~ /%%loop_profiles%%(.*?)%%\/loop_profiles%%/is;
    my $loop = $1;
    my $output = '';
    my $prontus_id = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO_MANAGER_ID'};
    foreach my $profile_id (keys %{$prontus_varglb::PROFILES{$prontus_id}}) {
        my $tmp = $loop;

        $tmp =~ s/%%profile_id%%/$profile_id/sg;
        $tmp =~ s/%%profile_name%%/$prontus_varglb::PROFILES{$prontus_id}{$profile_id}{'name'}/sg;

        if ($profile_id == $selected) {
            $tmp =~ s/%%selected%%/selected="selected"/sg;
        } else {
            $tmp =~ s/%%selected%%//sg;
        }

        $output .= $tmp;
    }

    $pagina =~ s/%%loop_profiles%%(.*?)%%\/loop_profiles%%/$output/is;

    return $pagina;
}

# ---------------------------------------------------------------
sub get_lst_tipoart {
    my ($loop, $prontus) = @_;
    my ($looptot, $looptmp) = ('', '');

    foreach my $fid (sort keys %{$prontus_varglb::CONFIG{$prontus}{'FORM_PLTS'}}) {
        my $checked;
        my $label_class;
        if (defined $prontus_varglb::CONFIG{$prontus}{'ARTUSERS'}{$FORM{'USERS_ID'}}{$fid}) {
            $checked = "checked=\"checked\"";
            $label_class = "class=\"checked\"";
        }
        my $val_display_short = &procesar_nombre($fid);

        $looptmp = $loop;
        $looptmp =~ s/%%clave%%/$fid/g;
        $looptmp =~ s/%%val_display%%/$fid/g;
        $looptmp =~ s/%%val_display_short%%/$val_display_short/g;
        $looptmp =~ s/%%checked%%/$checked/g;
        $looptmp =~ s/%%label_class%%/$label_class/g;

        $looptot = $looptot . $looptmp;
    }

    return $looptot;
}

# ---------------------------------------------------------------
sub get_lst_port {
    my ($loop) = @_;
    my ($looptot, $looptmp);

    foreach my $clave (sort keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}}) {
        my $nombre = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$clave}{'label'};
        my $checked = '';

        if (defined($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORTUSERS'}{$FORM{'USERS_ID'}}{$clave})) {
            $checked = "checked=\"checked\"";
        }

        my $val_display_short = &procesar_nombre($nombre);
        my $val_display =  lib_lang::get_message('global_file_label') . " $clave";

        $looptmp = $loop;
        $looptmp =~ s/%%clave%%/$clave/g;
        $looptmp =~ s/%%val_display%%/$val_display/g;
        $looptmp =~ s/%%val_display_short%%/$val_display_short/g;
        $looptmp =~ s/%%checked%%/$checked/g;

        $looptot = $looptot . $looptmp;
    }

    return $looptot;
}
# ---------------------------------------------------------------
sub procesar_nombre {
    my $nombre = $_[0];
    if (length ($nombre) > $LIMITE_CHARS_NAME) {
        my $newname = substr($nombre, 0, $LIMITE_CHARS_NAME - 3);
        $nombre = $newname . '...';
    }
    return $nombre;
}
