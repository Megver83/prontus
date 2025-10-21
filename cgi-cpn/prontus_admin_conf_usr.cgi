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
# Presentar las opciones de configuración
# ---------------------------------------------------------------

# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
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

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(1);
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('config')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
    }

    # Generar pagina final
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_conf_usr.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    # Se parsean las vars de configuracion.
    $pagina = &parseaVarsUsr($pagina);

    lib_utils::print_html($pagina);
}

sub parseaVarsUsr {
    my $pagina = $_[0];
    my ($loop, $buffer, $temp);

    # -------------------------------------------------------------------------------
    # -usr.cfg
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'REDACTOR_VER_ARTICULOS_AJENOS'} eq 'SI') {
        $pagina =~ s/%%redactor_ver_articulos_ajenos_si%%/ checked="checked"/g;
        $pagina =~ s/%%redactor_ver_articulos_ajenos_no%%//g;
    } else {
        $pagina =~ s/%%redactor_ver_articulos_ajenos_si%%//g;
        $pagina =~ s/%%redactor_ver_articulos_ajenos_no%%/ checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'REDACTOR_EDITAR_ARTICULOS_AJENOS'} eq 'SI') {
        $pagina =~ s/%%redactor_editar_articulos_ajenos_si%%/ checked="checked"/g;
        $pagina =~ s/%%redactor_editar_articulos_ajenos_no%%//g;
    } else {
        $pagina =~ s/%%redactor_editar_articulos_ajenos_si%%//g;
        $pagina =~ s/%%redactor_editar_articulos_ajenos_no%%/ checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'EDITOR_VER_ARTICULOS_AJENOS'} eq 'SI') {
        $pagina =~ s/%%editor_ver_articulos_ajenos_si%%/ checked="checked"/g;
        $pagina =~ s/%%editor_ver_articulos_ajenos_no%%//g;
    } else {
        $pagina =~ s/%%editor_ver_articulos_ajenos_si%%//g;
        $pagina =~ s/%%editor_ver_articulos_ajenos_no%%/checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'EDITOR_EDITAR_ARTICULOS_AJENOS'} eq 'SI') {
        $pagina =~ s/%%editor_editar_articulos_ajenos_si%%/ checked="checked"/g;
        $pagina =~ s/%%editor_editar_articulos_ajenos_no%%//g;
    } else {
        $pagina =~ s/%%editor_editar_articulos_ajenos_si%%//g;
        $pagina =~ s/%%editor_editar_articulos_ajenos_no%%/ checked="checked"/g;

    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO'} eq 'SI') {
        $pagina =~ s/%%prontus_sso_si%%/ checked="checked"/g;
        $pagina =~ s/%%prontus_sso_no%%//g;
    } else {
        $pagina =~ s/%%prontus_sso_si%%//g;
        $pagina =~ s/%%prontus_sso_no%%/ checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO_MASTER'} eq 'SI') {
        $pagina =~ s/%%prontus_sso_master_si%%/ checked="checked"/g;
        $pagina =~ s/%%prontus_sso_master_no%%//g;
    } else {
        $pagina =~ s/%%prontus_sso_master_si%%//g;
        $pagina =~ s/%%prontus_sso_master_no%%/ checked="checked"/g;
    }

    $pagina =~ s/%%prontus_sso_master_id%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO_MASTER_ID'}/sg;
    $pagina =~ /<!--LOOP_PRONTUS-->(.*?)<!--\/LOOP_PRONTUS-->/s;
    $loop = $1;

    my @prontus_list = lib_prontus::get_prontus_sso_masters();

    foreach my $prontus (@prontus_list) {
        next if ($prontus eq $prontus_varglb::PRONTUS_ID);

        my $temp = $loop;
        $temp =~ s/%%value%%/$prontus/g;
        $temp =~ s/%%name%%/$prontus/g;

        if ($prontus eq $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO_MASTER_ID'}) {
            $temp =~ s/%%selected%%/ selected="selected"/g;
        } else {
            $temp =~ s/%%selected%%//g;
        }
        $buffer = $buffer . $temp;
    }

    $pagina =~ s/<!--LOOP_PRONTUS-->.*?<!--\/LOOP_PRONTUS-->/$buffer/sg;

    return $pagina;
}
