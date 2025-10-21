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
# Presentar el listado de log files.
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Desde el web sin parametros o pasando por parametro el dir., relativo a la raiz del publicador, que se quiere examinar.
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

    if (!lib_profile::check_profile_access('system')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
    }

    # Generar pagina final
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_logs.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    # Se parsean los logs de operacion
    $pagina = &parsea_logs($pagina);

    lib_utils::print_html($pagina);
}

# ------------------------------------------------------------------------------
sub parsea_logs {
    my $pagina = shift;
    my $fecha = shift;
    my $dir_logs = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/log";

    $pagina =~ s/%%path_logs%%/$dir_logs/;

    # generamos las opciones para el selector | calendario de logs.
    $pagina =~ /<!--LOOP_FECHAS-->(.*?)<!--\/LOOP_FECHAS-->/s;
    my $buffer = $1;
    my $buffer_total;
    my $ultimo_log; # log más reciente, a presentar si no recibimos el parámetro fecha.
    my $ultimo_log_existe; # flag para marcar que ya obtuvimos el nombre del log más reciente.

    glib_fildir_03::check_dir($prontus_varglb::DIR_SERVER . $dir_logs);

    my @dirs = glib_fildir_03::lee_dir($prontus_varglb::DIR_SERVER . $dir_logs);
    my @fechas_con_log;
    my $fechas_con_log;

    foreach my $item (reverse sort @dirs) {
        next unless (-f ($prontus_varglb::DIR_SERVER.$dir_logs . '/' . $item));
        next unless $item =~ /${prontus_varglb::PRONTUS_ID}_/;

        $ultimo_log = $item if ! $ultimo_log_existe;
        $ultimo_log_existe = 1 if ! $ultimo_log_existe;

        if ($item =~ /(\d{4})(\d{2})(\d{2}).txt$/) {
            my $buffer_temp = $buffer;
            push(@fechas_con_log, "$1-$2-$3");
        }
    }

    if ($#dirs >= 0) {
        $pagina =~ s/<!--LOOP_FECHAS-->.*?<!--\/LOOP_FECHAS-->/$buffer_total/sg;
    } else {
        $pagina =~ s/<!--LOOP_FECHAS-->.*?<!--\/LOOP_FECHAS-->//sg;
    }

    my $texto_log;
    my $path_log = "$prontus_varglb::DIR_SERVER$dir_logs/$ultimo_log"; # tomo el path del log más reciente por defecto. Este path ya está validado.

    $texto_log .= glib_fildir_03::read_file($path_log);
    $pagina =~ s/%%texto_log%%/$texto_log/g;
    $fechas_con_log = JSON::encode_json(\@fechas_con_log); # transformo array a str json.
    $pagina =~ s/%%fechas_con_log%%/$fechas_con_log/g;

    return $pagina;
}
