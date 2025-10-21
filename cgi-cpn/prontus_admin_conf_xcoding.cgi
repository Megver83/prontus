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
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Desde el web pasando el _prontus_id como parametro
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

    if (!lib_profile::check_profile_access('config')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
    }

    # Generar pagina final
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_conf_xcoding.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    # Se parsean las vars de configuracion.
    $pagina = &parseaVarsXcoding($pagina);

    lib_utils::print_html($pagina);
}

sub parseaVarsXcoding {
    my $pagina = $_[0];

    # parametros generales transcodificacion
    $pagina =~ s/%%dir_ffmpeg%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_FFMPEG'}/g;
    $pagina =~ s/%%max_xcoding%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MAX_XCODING'}/g;

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USAR_LIB_FDK'} eq 'SI') {
        $pagina =~ s/%%usar_lib_fdk_si%%/ checked="checked"/g;
        $pagina =~ s/%%usar_lib_fdk_no%%//g;
    } else {
        $pagina =~ s/%%usar_lib_fdk_si%%//g;
        $pagina =~ s/%%usar_lib_fdk_no%%/ checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRECISION_HLS'} eq 'SI') {
        $pagina =~ s/%%precision_hls_si%%/ checked="checked"/g;
        $pagina =~ s/%%precision_hls_no%%//g;
    } else {
        $pagina =~ s/%%precision_hls_si%%//g;
        $pagina =~ s/%%precision_hls_no%%/ checked="checked"/g;
    }

    # -xcoding.cfg
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'LIMIT_BITRATE'} eq 'SI') {
        $pagina =~ s/%%limit_bitrate_si%%/ checked="checked"/g;
        $pagina =~ s/%%limit_bitrate_no%%//g;
    } else {
        $pagina =~ s/%%limit_bitrate_si%%//g;
        $pagina =~ s/%%limit_bitrate_no%%/ checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'GEN_HLS'} eq 'SI') {
        $pagina =~ s/%%gen_hls_si%%/ checked="checked"/g;
        $pagina =~ s/%%gen_hls_no%%//g;
    } else {
        $pagina =~ s/%%gen_hls_si%%//g;
        $pagina =~ s/%%gen_hls_no%%/ checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MODO_PARALELO'} eq 'SI') {
        $pagina =~ s/%%modo_paralelo_si%%/ checked="checked"/g;
        $pagina =~ s/%%modo_paralelo_no%%//g;
    } else {
        $pagina =~ s/%%modo_paralelo_si%%//g;
        $pagina =~ s/%%modo_paralelo_no%%/ checked="checked"/g;
    }

    $pagina =~ s/%%max_video_bitrate%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MAX_VIDEO_BITRATE'}/g;
    $pagina =~ s/%%max_audio_bitrate%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MAX_AUDIO_BITRATE'}/g;
    $pagina =~ s/%%xcode_max_pixel%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'XCODE_MAX_PIXEL'}/g;
    $pagina =~ s/%%ruta_temporal_xcoding%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'RUTA_TEMPORAL_XCODING'}/g;
    $pagina =~ s/%%n_threads%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'N_THREADS'}/g;
    $pagina =~ s/%%xcoding_pproc%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'XCODING_PPROC'}/g;
    $pagina =~ s/%%xcode_max_paralelo%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'XCODE_MAX_PARALELO'}/g;

    # configuracion de transcodificador externo
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USAR_XCODER_EXTERNO'} eq 'SI') {
        $pagina =~ s/%%usar_xcoder_externo_si%%/ checked="checked"/g;
        $pagina =~ s/%%usar_xcoder_externo_no%%//g;
    } else {
        $pagina =~ s/%%usar_xcoder_externo_si%%//g;
        $pagina =~ s/%%usar_xcoder_externo_no%%/ checked="checked"/g;
    }

    $pagina =~ s/%%xcoder_host%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'XCODER_HOST'}/g;
    $pagina =~ s/%%xcoder_port%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'XCODER_PORT'}/g;

    return $pagina;
}
