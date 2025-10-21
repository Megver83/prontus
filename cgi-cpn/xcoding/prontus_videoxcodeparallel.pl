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
# Realiza en paralelo la transcodificacion de un video de avi, wmv, mp4, mpeg, rm y otros a mp4.
# Cuando termina, deduce donde esta el xml del articulo Prontus y modifica las variables.
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
# Al terminar elimina el video original y sustituye el nombre en el xml del articulo Prontus.
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Por linea de comandos.
# Los parametros son:
# 0- Path absoluto al video a transcodificar.
# 1- prontus id
# 2- Versión
# /usr/bin/perl prontus_videoxcodeparallel.pl /sites/prontus_lab/web/prontus_proto/site/artic/20100531/mmedia/multimedia_video120100531182139.avi prontus_proto MULTIMEDIA_VIDEO1.B
# my $cmd = "$pathnice /usr/bin/perl $Bin/prontus_videoxcodeparallel.pl $origen $prontus_id $key";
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
use POSIX;
use glib_fildir_03;
use lib_lang;
use lib_prontus;
use lib_utils;
use lib_xcoding;
##/libs##

my $ORIGEN = $ARGV[0];
my $PRONTUS_ID = $ARGV[1];
my $FORMATO  = $ARGV[2];
my $RUTA_PRONTUS = $ARGV[3]; # ruta de la carpeta prontus donde esta el video en casa de no usar ruta temporal, se obtiene desde la invocacion
my $ARTIC_ts_articulo;
my $ARTIC_filename;

# ---------------------------------------------------------------
main: {
    lib_utils::setUp();
    lib_xcoding::init();

    lib_xcoding::die_stderr(lib_lang::get_message("video_invalid_origin"), "") if ((!-f "$ORIGEN") || (!-s "$ORIGEN"));
    lib_xcoding::die_stderr(lib_lang::get_message("global_invalid_prontus_id"), "") if (! lib_utils::valida_prontus($PRONTUS_ID));
    # ejemplo de formato MULTIMEDIA_VIDEO1.B
    lib_xcoding::die_stderr(lib_lang::get_message("videoxcodeparallel_invalid_format"), "") if ($FORMATO !~ /(multimedia_video\d+)\.(\w+)/i);
    lib_xcoding::die_stderr(lib_lang::get_message("videoxcodeparallel_invalid_prontus_path"), "") if (!-d $RUTA_PRONTUS);

    # Deduce ubicacion datos asociados del video.
    if ($ORIGEN =~ /(.*?)\/(multimedia_video.+?(\d{8})(\d{6}))\.(\w+)$/) {
        #~ print STDERR "[$1] [$2] [$3] [$4] [$5]\n";
        $ARTIC_ts_articulo = $3 . $4;
        $ARTIC_filename = $2;
    } else {
        lib_xcoding::die_stderr(lib_lang::get_message("video_info_not_available"), "");
    }

    # obtenemos el nombre de la marca
    $ORIGEN =~ /.*?\/((multimedia_video\w+)\d{14})\.(\w+)$/i;
    my $marca = $2;

    # armamos la ruta de destino usando el path prontus y el nombre del archivo
    my $destino = $RUTA_PRONTUS . $1 .".mp4";

    my $msg_load = lib_utils::load_config_by_id($PRONTUS_ID);
    if ($msg_load ne '') {
        print STDERR "$msg_load\n";
        exit;
    }

    # inicializamos los valores de la libreria
    lib_utils::get_path_nice();
    $lib_xcoding::PATHNICE = "$prontus_varglb::PATHNICE -n19 " if ($prontus_varglb::PATHNICE);
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'GEN_HLS'} eq 'SI') {
        $lib_xcoding::HLS = 1;
    }
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRECISION_HLS'} eq 'SI') {
        $lib_xcoding::PRECISION_HLS = 1;
    }
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MODO_PARALELO'} eq 'SI') {
        $lib_xcoding::MODO_PARALELO = 1;
    }
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USAR_LIB_FDK'} eq 'SI') {
        $lib_xcoding::FDK = 1;
    }
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'N_THREADS'} =~ /^\d+$/) {
        $lib_xcoding::N_THREADS = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'N_THREADS'};
    }
    $lib_xcoding::MAX_PIXEL = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'XCODE_MAX_PIXEL'};
    $lib_xcoding::MAX_VRATE = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MAX_VIDEO_BITRATE'};
    $lib_xcoding::MAX_ARATE = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MAX_AUDIO_BITRATE'};
    $lib_xcoding::RUTA_TEMPORAL = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'RUTA_TEMPORAL_XCODING'};
    $lib_xcoding::RUTA_PRONTUS = $RUTA_PRONTUS;
    $lib_xcoding::ARTIC_filename = $ARTIC_filename;
    $lib_xcoding::ARTIC_ts_articulo = $ARTIC_ts_articulo;

    my ($start, $total, $segundos);
    $start = time;

    # se obtienen los datos del video original
    ($lib_xcoding::ANCHO, $lib_xcoding::ALTO, $lib_xcoding::VCODEC, $lib_xcoding::ACODEC, $lib_xcoding::VBITRATE, $lib_xcoding::ABITRATE) = lib_xcoding::get_info_media($ORIGEN);

    # cargamos los formatos para la marca generar la version
    my %formatos_versiones = lib_xcoding::get_formatos($marca);

    # generamos la version
    &crear_version_video($marca, $ORIGEN, $destino, \%formatos_versiones, $FORMATO);

    $total = time - $start;
    $segundos = $total % 60;
    $segundos = $segundos < 10? '0'.$segundos : $segundos;
    print STDERR lib_lang::get_interpolated_message("videoxcodeparallel_total_version_time", $ARTIC_filename, $FORMATO, int($total/60), $segundos);
    exit;
}

# ---------------------------------------------------------------
sub crear_version_video {
    my $marca = $_[0];
    my $origen = $_[1];
    my $destino = $_[2];
    my %formatos = %{$_[3]};
    my $key = $_[4];

    my $new_name = $key;
    $new_name =~ s/\./$ARTIC_ts_articulo/sg;
    $new_name = lc $new_name;

    $destino =~ s/\/multimedia_video\w+\d{14}\.(\w+)$/\/$new_name\.mp4/i;
    # print STDERR "Procesando formato [$key] => [$destino]\n";

    if (-f $destino) {
        unlink $destino;
    }

    &do_xcode($origen, $destino, 1, $formatos{$key}, $marca, $key);
    # para obtener la carpeta prontus relativa del video
    $destino =~ /\/.*(\/.*?\/site\/\w+\/\d{8}\/mmedia\/multimedia_video.*\d{6}\S?\.\w+)$/;
    # purgeamos el archivo
    lib_prontus::purge_cache($1);
    # segmentamos el video para generar HLS
    if ($lib_xcoding::HLS) {
        lib_xcoding::generar_HLS($destino);
    }
}

# ---------------------------------------------------------------
sub do_xcode {
    my $origen = $_[0];
    my $destino = $_[1];
    my $no_borr_origen = $_[2];
    my $formato = $_[3];
    my $marca = $_[4];
    my $key = $_[5];

    # obtenemos y guardamos el nombre de la marca
    if ($key =~ /\.(\w+)$/) {
        $key = lc $1;
    }

    my ($cmd, $res, $nd_pass, $start, $end, $total, $segundos);

    $destino =~ /\/\d{8}\/mmedia\/(multimedia_video.*\d{6}\S?\.mp4)$/;
    my $archivo_destino = $1;
    $archivo_destino =~ s/\.mp4$/\.tmp/;

    ($cmd,$nd_pass) = lib_xcoding::get_cmd_ffmpeg($origen, $archivo_destino, 0, \%{$formato});

    # se determina la ubicacion del archivo de estadisticas
    my $stats_file = '';
    if ($lib_xcoding::RUTA_TEMPORAL eq '')  {
        $stats_file = "$RUTA_PRONTUS$ARTIC_filename.log";
    } else {
        $stats_file = "$lib_xcoding::RUTA_TEMPORAL$ARTIC_filename.log";
    }

    # cargamos el formato por defecto de la marca para verificar si se cambio el profile
    # si el profile no es main se debe hacer los 2 pasos al transcodificar
    my %formato_defecto = lib_xcoding::get_formatos($marca, 1);

    my $perfil_defecto = 'main'; # por defecto se usa main
    if (defined($formato_defecto{'h264profile'}) && $formato_defecto{'h264profile'} ne 'main')  {
        $perfil_defecto = $formato_defecto{'h264profile'};
    }

    # verificamos si es main o no
    my $perfil_formato = 'main'; # por defecto se usa main
    if (defined($formato->{'h264profile'}) && $formato->{'h264profile'} ne 'main')  {
        $perfil_formato = $formato->{'h264profile'};
    }

    my $paso_1 = 0;
    # si el perfil de la version principal es distinto al de la version general se debe hacer el paso 1
    if ($perfil_defecto ne $perfil_formato) {
        print STDERR lib_lang::get_interpolated_message("videoxcodeparallel_error_different_profile", uc("$marca.$key"), $perfil_defecto, $perfil_formato);
        $paso_1 = 1;
    }

    my $nuevolog = 0;
    # si no hay que hacer 2 pasos se procesa siempre
    # o si hay que hacer 2 pasos y ya existe el log de estadisticas nos saltamos el paso 1
    # $stats_file-0.log es el log que genera ffmpeg 1
    # $paso_1 indica nque el paso 1 debe hacerse sin importar las otras condiciones
    if ((!$nd_pass || !($nd_pass && (-s $stats_file || -s "$stats_file-0.log"))) || $paso_1) {
        # si no existe el archivo de estadisticas debemos crear uno unico para este proceso
        if (!-s $stats_file || $paso_1) {
            # cambiamos el nombre del log en el comando
            $cmd =~ s/\.log/\.log$key/g;
            # hay que usar este log para el paso 2 tambien
            $nuevolog = 1;
        }
        print STDERR lib_lang::get_interpolated_message("videoxcodeparallel_step1", $cmd);

        $start = time;
        # Ejecuta la transcodificacion redirigiendo stderr to stdout.
        # Por ahora no se analiza la salida del ffmpeg. La redireccion del stderr al stdout es porque ffmpeg imprime su salida al stderr en vez de al stdout
        $res = `$cmd 2>&1`;
        print STDERR lib_lang::get_interpolated_message("videoxcodeparallel_cmd", $cmd);

        $end = time;
        $total = $end - $start;
        $segundos = $total % 60;
        $segundos = $segundos < 10? '0'.$segundos : $segundos;
        print STDERR lib_lang::get_interpolated_message('xcoding_ffmpeg_time', $ARTIC_filename, int($total/60), $segundos);
        lib_xcoding::die_stderr(lib_lang::get_message("xcoding_failed"), "[$!][$res].") if ($? != 0);
    }

    # se hace el segundo paso si es necesario
    if ($nd_pass) {
        ($cmd,$nd_pass) = lib_xcoding::get_cmd_ffmpeg($origen, $archivo_destino, 1, \%{$formato});
        if ($nuevolog) {
            # cambiamos el nombre del log en el comando
            $cmd =~ s/\.log/\.log$key/g;
        }
        print STDERR lib_lang::get_interpolated_message("videodoxcode_pass_2", $cmd);
        $start = time;
        $res = `$cmd 2>&1`;

        $end = time;
        $total = $end - $start;
        $segundos = $total % 60;
        $segundos = $segundos < 10? '0'.$segundos : $segundos;
        print STDERR lib_lang::get_interpolated_message('xcoding_ffmpeg_time', $ARTIC_filename, int($total/60), $segundos);
        lib_xcoding::die_stderr(lib_lang::get_message("xcoding_failed"), "[$!][$res].") if ($? != 0);
    }

    #si el archivo de destino existe, lo borramos
    if (-f $destino) {
        unlink $destino;
    }

    #si existe ruta temporal de trabajo se mueve el archivo a su destino final
    my $fail_msg = lib_lang::get_message('videocut_adjusting_failed');
    if ($lib_xcoding::RUTA_TEMPORAL ne '')  {
        #se ajusta el mp4
        $cmd = "/usr/bin/perl $Bin/qtfaststart.pl $lib_xcoding::RUTA_TEMPORAL$archivo_destino";
        $res = `$cmd 2>&1`;

        lib_xcoding::die_stderr("1 $fail_msg", "[$!][$res][$cmd]") if ($? != 0);

        # se mueve el mp4 a su destino final
        File::Copy::move("$lib_xcoding::RUTA_TEMPORAL$archivo_destino",$destino);
    } else {
        #se ajusta el mp4
        $cmd = "/usr/bin/perl $Bin/qtfaststart.pl $RUTA_PRONTUS$archivo_destino";
        $res = `$cmd 2>&1`;

        lib_xcoding::die_stderr("2 $fail_msg", "[$!][$res][$cmd]") if ($? != 0);

        #sino se renombra de tmp a mp4
        File::Copy::move("$RUTA_PRONTUS$archivo_destino",$destino);
    }

    if (-f $destino) {
        #se borra el original si no es mp4, si es mp4 en esta etapa ya es el destino
        unlink $ORIGEN if (!$no_borr_origen && $ORIGEN !~ /\.mp4$/i );
    } else {
        lib_xcoding::die_stderr(lib_lang::get_message("video_endfile_not_generated"), "");
    }
}
