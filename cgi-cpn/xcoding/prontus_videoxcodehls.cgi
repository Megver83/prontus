#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ---------------------------------------------------------------

#
# -----------------------COMENTARIO GLOBAL-----------------------
# ---------------------------------------------------------------
# PROPOSITO
# ---------
# Genera el HLS de las versiones de videos, despues de ser cortados
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
# Usa ffmpeg
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Por linea de comandos.
# Los parametros son:
# 0- Path absoluto al video.
# 1- prontus id
#
# /usr/bin/perl prontus_videoxcodehls.cgi /sites/prontus_lab/web/prontus_proto/site/artic/20100531/mmedia/multimedia_video120100531182139.avi prontus_proto
# my $cmd = "$pathnice /usr/bin/perl $Bin/prontus_videoxcodehls.cgi $origen $prontus_id";
#
# ---------------------------------------------------------------
# PLANTILLAS HTML UTILIZADAS.
# ------------------------
#  No usa plantillas.
#
# ---------------------------------------------------------------
use strict;
use utf8;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibsProntus = $Bin;
    unshift(@INC,$pathLibsProntus);
    $pathLibsProntus =~ s/\/[^\/]+\/?$//;
    unshift(@INC,$pathLibsProntus); # Para dejar disponibles las librerias de prontus
}

##libs##
use lib_stdlog;
lib_stdlog::set_stdlog($0, 51200);
use prontus_varglb;
prontus_varglb::init();

use File::Copy;
use JSON;
use glib_fildir_03;
use glib_hrfec_03;
use lib_lang;
use lib_prontus;
use lib_utils;
use lib_xcoding;
##/libs##
#~ use Data::Dumper;

my $ORIGEN = $ARGV[0];
my $PRONTUS_ID = $ARGV[1];
my $ARTIC_ts_articulo;
my $ARTIC_filename;
my %FORMATOS_VERSIONES; # hash que guarda los formatos de las versiones del video
my $MARCA; # nombre de la marca prontus del video

# ---------------------------------------------------------------
main: {
    lib_utils::setUp();
    lib_xcoding::init();

    lib_xcoding::die_stderr(lib_lang::get_message("video_invalid_origin"), "") if ((!-f "$ORIGEN") || (!-s "$ORIGEN"));
    lib_xcoding::die_stderr(lib_lang::get_message("global_invalid_prontus_id"), "") if (! lib_utils::valida_prontus($PRONTUS_ID));

    my ($start, $total, $segundos);
    $start = time; # tiempo inicial para medir la duracion del proceso

    # Deduce ubicacion del xml del articulo.
    if ($ORIGEN =~ /(.+)\/(.*?)\/(\d{8})\/mmedia\/(multimedia_video.+?(\d{6}))\.(\w+)$/) {
        $ARTIC_ts_articulo = $3 . $5;
        $ARTIC_filename = $4;
    } else {
        lib_xcoding::die_stderr(lib_lang::get_message("video_info_not_available"), "");
    }

    $ORIGEN =~ /\/mmedia\/(multimedia_video\w+)\d{14}\.(\w+)$/i;
    $MARCA = $1;

    my $msg_load = lib_utils::load_config_by_id($PRONTUS_ID);
    if ($msg_load ne '') {
        lib_stdlog::print_err("$msg_load\n");
        exit;
    }

    lib_stdlog::print_err("[".glib_hrfec_03::fecha_human()." ". glib_hrfec_03::hora_human()."] ". lib_lang::get_interpolated_message('videoxcodehls_start', $ARTIC_filename));

    # inicializamos los valores de la libreria
    lib_utils::get_path_nice();
    $lib_xcoding::PATHNICE = "$prontus_varglb::PATHNICE -n19 " if ($prontus_varglb::PATHNICE);

    # regeneramos hls para el video principal
    lib_xcoding::generar_HLS($ORIGEN);

    # cargamos los formatos para esta marca
    my %formatos_versiones = lib_xcoding::get_formatos($MARCA);

    foreach my $key (sort keys(%formatos_versiones)) {
        #~ lib_stdlog::print_err("Generando HLS para [$key] [$ARTIC_ts_articulo]\n");
        my $new_name = $key;
        $new_name =~ s/\./$ARTIC_ts_articulo/sg;
        $new_name = lc $new_name;
        my $new_origen = $ORIGEN;
        $new_origen =~ s/\/multimedia_video\w+\d{14}\.(\w+)$/\/$new_name\.mp4/i;
        lib_xcoding::generar_HLS($new_origen);
    }

    $total = time - $start;
    $segundos = $total % 60;
    $segundos = $segundos < 10? '0'.$segundos : $segundos;
    lib_stdlog::print_err(lib_lang::get_interpolated_message("videoxcodehls_total_cut_time", $ARTIC_filename, int($total/60), $segundos));

    # Dropbox.
    lib_prontus::call_dropbox_backup("art;$ARTIC_ts_articulo");
}
