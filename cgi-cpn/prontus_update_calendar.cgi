#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# https://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ---------------------------------------------------------------

# -------------------------------COMENTARIO GLOBAL---------------
# ---------------------------------------------------------------
# SCRIPT.
# -----------
# prontus_update_calendar.cgi.
#
# ---------------------------------------------------------------
# UBICACION.
# -----------
# /cgi-cpn/.
#
# ---------------------------------------------------------------
# PROPOSITO.
# -----------
# Ejecutar la actualización de calendarios invocando al proceso que
# se ejecuta en segundo plano.
#
# ---------------------------------------------------------------
# LLAMADAS A SCRIPTS.
# ------------------------------
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# -------------------------------BEGIN SCRIPT---------------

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
use lib_logproc;
use lib_profile;
use lib_prontus;
use lib_users;
use lib_utils;
use lib_waitlock;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();
    glib_cgi_05::new();

    my %FORM;
    $FORM{'prontus'} = glib_cgi_05::param('_prontus_id');
    $prontus_varglb::PRONTUS_ID = $FORM{'prontus'};

    # valida el identificador de prontus
    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_id'));
    }

    $FORM{'year'} = glib_cgi_05::param('anio');
    $FORM{'month'} = glib_cgi_05::param('mes');

    $FORM{'excludefids'} = glib_cgi_05::param('excludefids'); # lista separada por comas de los fids a excluir ej: "fid_link,fid_rotulo"
    $FORM{'includefids'} = glib_cgi_05::param('includefids'); # lista separada por comas de los fids a incluir ej: "fid_noticia,fid_video"

    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::write_log(lib_lang::get_message('update_calendar_prontus_config'), lib_lang::get_interpolated_message('global_simple_error_int', $msg_load), '');
        lib_stdlog::print_err("$msg_load\n");
        exit;
    }

    # Control de usuarios obligatorio
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    if (!lib_profile::check_profile_access('maintenance')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    $lib_logproc::LOG_FILE = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/prontus_update_calendar_log.html";
    $lib_logproc::JS_FILE  = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/result_prontus_update_calendar.json";
    lib_logproc::log_init(lib_lang::get_message('update_calendar_label'), lib_lang::get_message("update_calendar_progress"));

    lib_utils::write_log(lib_lang::get_message('update_calendar_update_label'), lib_lang::get_message('update_calendar_user_starts'), '');
    my $params = "";

    if ($FORM{'excludefids'}) {
        $params .= " -x $FORM{'excludefids'}";
    }
    if ($FORM{'includefids'}) {
        $params .= " -i $FORM{'includefids'}";
    }

    if ($FORM{'year'} && $FORM{'year'} !~ /^\d{4}$/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('update_calendar_error_year_format'));
    }
    if ($FORM{'month'} && $FORM{'month'} !~ /^\d{2}$/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('update_calendar_error_month_format'));
    }

    # Si viene año pero no mes, procesamos todos los meses del año.
    if ($FORM{'year'} && ! $FORM{'month'}) {
        lib_utils::call_system_and_location('prontus_update_calendar_real.pl', "$params $prontus_varglb::PRONTUS_ID $FORM{'year'}");
    } elsif ($FORM{'year'} && $FORM{'month'}) { # procesamos el año y mes especificados
        lib_utils::call_system_and_location('prontus_update_calendar_real.pl', "$params $prontus_varglb::PRONTUS_ID $FORM{'year'} $FORM{'month'}");
    } else { # procesamos el año y mes actuales.
        lib_utils::call_system_and_location('prontus_update_calendar_real.pl', "$params $prontus_varglb::PRONTUS_ID");
    }

    glib_html_03::print_json_result(1 , lib_lang::get_message('update_calendar_start'));
}
