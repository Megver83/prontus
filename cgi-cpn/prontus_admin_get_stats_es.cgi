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
# Devolver información de un log de ES dada una fecha especificada.
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Desde el web pasando el parámetro prontus_id y el parámetro
# fecha en formato aaaa-mm-dd.
# ---------------------------------------------------------------
# PLANTILLAS HTML UTILIZADAS.
# ----------------------------
#
# ---------------------------------------------------------------
# ---------------------------------------------------------------
# TABLAS UTILIZADAS.
# -------------------
#
# ---------------------------------------------------------------
# -------------------------------BEGIN SCRIPT---------------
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
use DateTime;
use File::Copy;
use JSON;
use Session;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_profile;
use lib_stats;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();

    # Rescatar parametros recibidos
    glib_cgi_05::new();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');
    my $fecha_fin = glib_cgi_05::param('fecha'); # viene en formato aaaa-mm-dd
    if ($fecha_fin eq '' || $fecha_fin !~ /^\d{4}-\d{2}-\d{2}$/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('admin_stats_wrong_date_format'));
    }

    my $periodo = glib_cgi_05::param('periodo') || 'last_day';
    my $fecha_inicio = lib_stats::get_fecha_anterior($fecha_fin, $periodo);

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, 'Error', $msg_load);
    }

    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(1);
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('elasticsearch', 'system')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }
    my ($status, $result);
    if ($periodo eq 'last_day') {
        ($status, $result) = lib_stats::parsea_log_mas_reciente();
        $result = $result->{queries};
    } else {
        ($status, $result) = lib_stats::parsea_logs_fechas($fecha_inicio, $fecha_fin);
    }

    if ($status == 0) {
        glib_html_03::print_json_result(0, lib_lang::get_message('admin_stats_unable_process_data'));
    }

    glib_html_03::print_json_result_hash($result);
}
