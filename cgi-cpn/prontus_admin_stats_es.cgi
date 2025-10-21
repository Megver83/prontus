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
# Presentar el listado de log files de ElasticSearch.
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Desde el web sin parametros o pasando por parametro el dir.,
# relativo a la raiz del publicador, que se quiere examinar.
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

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(1);
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('maintenance', 'elasticsearch')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
    }


    # Generar pagina final
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_logs_es.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    # eliminamos eventuales logs de más de 2 meses de antigüedad
    lib_stats::rota_logs();

    # Se analizan los logs de elasticsearch
    # si se evalúa el día: se muestran las búsquedas por hora.
    # si se evalúa la semana o mes: se muestran las búsquedas por día.
    my $datos = lib_stats::parsea_log_mas_reciente();

    my $json_result = JSON::encode_json($datos->{queries});
    utf8::decode($json_result);

    my $texto_fechas = '';
    if ($datos->{fecha_ini} eq $datos->{fecha_fin}) {
        $texto_fechas = "el $datos->{fecha_ini}";
    } else {
        $texto_fechas = "entre el $datos->{fecha_ini} y el $datos->{fecha_fin}";
    }

    $pagina =~ s/%%fecha_reciente%%/$datos->{fecha_fin}/g;
    $pagina =~ s/%%texto_fechas%%/$texto_fechas/g;
    $pagina =~ s/%%busquedas_populares%%/$datos->{busquedas_populares}/g;
    $pagina =~ s/%%queries%%/$json_result/g;
    $pagina =~ s/%%total%%/$datos->{total}/g;

    lib_utils::print_html($pagina);
}
