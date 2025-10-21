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
# Elimina el inicio o el final de un video.
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
# Lee el video lo vuelve a escribir recortado.
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Como cgi, usando metodo GET o POST. Los parametros son:
# video  - Path relativo al video a recortar.
# t1 - Inicio del fragmento a cortar.
# t2 - Fin del fragmento a cortar.
#
# Retorna 'OK' o 'Error: <mensaje de error>';
#
# Ejemplo:
#
# /cgi-cpn/prontus_videocut.cgi?video=prontus_proto/site/artic/20100531/mmedia/tele1.flv&t1=0&t2=10
#
# ---------------------------------------------------------------
# PLANTILLAS HTML UTILIZADAS.
# ------------------------
#  No usa plantillas.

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

use DBI;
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
use lib_users;
use lib_utils;
use lib_xcoding;
use prontus_auth;
##/libs##

our %FORM = ();        # Contenido del formulario de invocacion.
our $ARTIC_ts_articulo = '';

main: {
    lib_utils::setUp();
    lib_xcoding::init();

    glib_cgi_05::new();
    $FORM{'video'} = glib_cgi_05::param('video');
    $FORM{'t1'} = glib_cgi_05::param('t1');
    $FORM{'t2'} = glib_cgi_05::param('t2');
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('prontus_id');

    # Se valida el nombre del prontus
    if (! lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        glib_html_03::print_json_result(0, lib_lang::get_message("global_invalid_prontus_id"));
    }

    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # User check
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }



    if (!lib_profile::check_profile_access('art_publish')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    if ($FORM{'video'} =~ /(\/site\/\w+\/\d+\/mmedia\/multimedia_video\w+\d{14}\.\w+)$/i) {
        $FORM{'video'} = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID$1";
    } else {
        glib_html_03::print_json_result(0, lib_lang::get_message('video_invalid_file'));
    }

    $FORM{'t1'} =~ s/[^0-9\.]//g;
    $FORM{'t2'} =~ s/[^0-9\.]//g;

    if ($FORM{'video'} =~ /(.+)\/(\d{8})\/mmedia\/(multimedia_video\w+(\d{6}))\.(\w+)$/) {
        $ARTIC_ts_articulo = $2 . $4;
    } else {
        my $msg = lib_lang::get_interpolated_message("video_info_not_available_int", $FORM{'video'});
        lib_stdlog::print_err("$msg\n");
        glib_html_03::print_json_result(0, $msg);
    }

    $FORM{'video'} =~ /\/mmedia\/(multimedia_video\w+)\d{14}\.(\w+)$/i;
    my $marca = $1;

    my $destino = $FORM{'video'};
    $destino =~ s/(.+)\.(\w+)/$1\.cut\.$2/;
    unlink $destino;

    lib_utils::get_path_nice();
    $lib_xcoding::PATHNICE = "$prontus_varglb::PATHNICE -n19 " if ($prontus_varglb::PATHNICE);

    my $res = &cortar_video($FORM{'video'}, $destino, $FORM{'t1'}, $FORM{'t2'});

    if ($res eq 'OK') {
        # Cortar los videos alternativos si es que existen ...
        my $subres = &cortar_versiones_video($marca, $FORM{'video'});
        $res = $subres if ($subres);
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'GEN_HLS'} eq 'SI') {
        # regeneramos el hls para los videos cortados
        my $cmd = "$lib_xcoding::PATHNICE /usr/bin/perl $prontus_varglb::DIR_SERVER/$prontus_varglb::DIR_CGI_CPAN/prontus_videoxcodehls.cgi $FORM{'video'} $prontus_varglb::PRONTUS_ID";
        lib_stdlog::print_err(lib_lang::get_interpolated_message("videocut_generating_hls", $FORM{'video'}, $cmd));
        system("$cmd >/dev/null 2>&1 &");
    }
    if ($res eq 'OK') {
        glib_html_03::print_json_result(1, $res);
    } else {
        glib_html_03::print_json_result(0, $res);
    }
}

sub cortar_video {
    my $origen = $_[0];
    my $destino = $_[1];
    my $t1 = $_[2];
    my $t2 = $_[3];
    my $source = $_[4];
    my $duracion = $t2 - $t1;
    my ($cmd, $res);

    if ($source) {
        $origen = $source;
    };

    $cmd = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_FFMPEG'}/ffmpeg -ss $t1 -t $duracion -i $origen -y -vcodec copy -acodec copy -movflags +faststart $destino";
    lib_stdlog::print_err(lib_lang::get_interpolated_message("videocut_cutting_cmd", $cmd));
    $res = qx/$cmd 2>&1/;
    lib_stdlog::print_err("cmd result: [$res][$?][$!]\n");
    return lib_lang::get_message("videocut_cutting_fail") if ($? != 0);

    $cmd = "/usr/bin/perl $prontus_varglb::DIR_SERVER/$prontus_varglb::DIR_CGI_CPAN/xcoding/qtfaststart.pl $destino";
    lib_stdlog::print_err(lib_lang::get_interpolated_message("videocut_adjusting_cmd", $cmd));
    $res = qx/$cmd 2>&1/;

    lib_stdlog::print_err(lib_lang::get_interpolated_message("videocut_adjusting_failed_int", $!, $res)) if ($? != 0);
    return lib_lang::get_message('video_adjusting_failed') if ($? != 0);
    # Elimina el archivo de origen si es que el destino se genero ok

    if (-s $destino > 0) {
        unlink $origen;
        rename $destino ,$origen;
        return 'OK';
    } else {
        my $msg_err_usr = lib_lang::get_message('videocut_error_cutting');
        lib_stdlog::print_err(lib_lang::get_interpolated_message('videocut_error_cutting_int', $msg_err_usr, $destino));
        return $msg_err_usr;
    }
}

# ---------------------------------------------------------------
sub cortar_versiones_video {
    my $marca = $_[0];
    my $origen = $_[1];
    my %formatos;

    lib_stdlog::print_err(lib_lang::get_interpolated_message("videocut_versioning", $marca));

    %formatos = lib_xcoding::get_formatos($marca);

    foreach my $key (keys(%formatos)) {
        # lib_stdlog::print_err("key[$key] formato[$formatos{$key}]\n");
        my $flags = $formatos{$key};
        $key =~ /(.*?)\.(.*?)$/i;
        my $code = lc $2;
        $key =~ s/\./$ARTIC_ts_articulo/sg;
        $key = lc $key;
        lib_stdlog::print_err("version[$key]\n");
        my $new_origen = $origen;
        $new_origen =~ s/\/multimedia_video\w+\d{14}\.(\w+)$/\/$key\.mp4/is;
        next if (!-f $new_origen);
        my $new_destino = $origen;
        $new_destino =~ s/(.+)\.(\w+)/$1\.$code\.cut\.$2/;
        # lib_stdlog::print_err("new_destino[$new_destino]\n");

        if (-f $new_destino) {
            unlink $new_destino;
        }

        my $ret = &cortar_video($new_origen, $new_destino, $FORM{'t1'}, $FORM{'t2'});
        if ($ret ne 'OK') {
          # si hay error, hasta aqui nomas llegamos.
          return $ret;
        }
    }
}
