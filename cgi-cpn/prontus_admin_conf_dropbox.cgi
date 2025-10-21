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
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_conf_dropbox.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    # Se parsean las vars de configuracion.
    $pagina = &parseaVarsDropbox($pagina);

    # limpiamos otras marcas
    $pagina =~ s/%%.*?\/%%//sg;

    lib_utils::print_html($pagina);
}

sub parseaVarsDropbox {
    my $pagina = $_[0];
    my ($loop, $buffer, $temp);

    $buffer = '';
    $temp = '';
    $loop = '';
    $pagina =~ /<!--LOOP_DROPBOX_CUSTOMDIR-->(.*?)<!--\/LOOP_DROPBOX_CUSTOMDIR-->/s;
    $loop = $1;

    foreach my $customdir (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DROPBOX_CUSTOM_DIR'}}) {
        $temp = $loop;
        $temp =~ s/%%customdir%%/$customdir/g;
        $buffer = $buffer . $temp;
    }

    $pagina =~ s/<!--LOOP_DROPBOX_CUSTOMDIR-->.*?<!--\/LOOP_DROPBOX_CUSTOMDIR-->/$buffer/sg;

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DROPBOX'} eq 'SI') {
        $pagina =~ s/%%dropbox_si%%/ checked="checked"/g;
        $pagina =~ s/%%dropbox_no%%//g;
    } else {
        $pagina =~ s/%%dropbox_si%%//g;
        $pagina =~ s/%%dropbox_no%%/ checked="checked"/g;
        $pagina =~ s/<!--DROPBOX-->(.*?)<!--\/DROPBOX-->//sg;
    }

    $pagina =~ s/%%dropbox_filext_exclude%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DROPBOX_FILEXT_EXCLUDE'}/g;
    $pagina =~ s/%%dropbox_appname%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DROPBOX_APPNAME'}/g;
    $pagina =~ s/%%dropbox_client_id%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DROPBOX_CLIENT_ID'}/g;
    $pagina =~ s/%%dropbox_client_secret%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DROPBOX_CLIENT_SECRET'}/g;
    $pagina =~ s/%%dropbox_authorization_code%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DROPBOX_AUTHORIZATION_CODE'}/g;
    $pagina =~ s/%%dropbox_refresh_token%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DROPBOX_REFRESH_TOKEN'}/g;

    return $pagina;
}
