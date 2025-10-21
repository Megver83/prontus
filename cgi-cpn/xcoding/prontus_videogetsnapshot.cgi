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
# Obtiene una imagen (snapshot) de un video.
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
# Lee el video y extrae el snapshot de el. El archivo de destino se llama igual que el video, pero con extension .jpg
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Como cgi, usando metodo GET o POST. Los parametros son:
# video  - Path relativo al video a transcodificar.
# t - Tiempo en segundos (con decimales) de donde sacar el snapshot.
# w - ancho de la pelicula final.
# h - alto de la pelicula final.
#
# Retorna 'OK' o 'Error: <mensaje de error>';
#
# Ejemplo:
#
# /cgi-cpn/prontus_videogetsnapshot.cgi?video=prontus_proto/site/artic/20100531/mmedia/tele1.flv&w=320&h=240&t=5.2
#
# ---------------------------------------------------------------
# PLANTILLAS HTML UTILIZADAS.
# ------------------------
#  No usa plantillas.
#
# ---------------------------------------------------------------
# -------------------------------BEGIN SCRIPT--------------------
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
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();
    glib_cgi_05::new();

    my %FORM;        # Contenido del formulario de invocacion.
    $FORM{'t'} = glib_cgi_05::param('t');
    $FORM{'video'} = glib_cgi_05::param('video');
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('prontus_id');

    # Valida datos de entrada
    my $msg_err;
    $msg_err = lib_lang::get_interpolated_message("videogetsnapshot_invalid_video_param", $FORM{'video'}) if ((!-f "$prontus_varglb::DIR_SERVER$FORM{'video'}") || (!-s "$prontus_varglb::DIR_SERVER$FORM{'video'}"));
    $msg_err = lib_lang::get_message('global_invalid_prontus_id') if (! lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID));
    glib_html_03::print_json_result(0, "Error: $msg_err") if ($msg_err);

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
        $FORM{'video'} = "/$prontus_varglb::PRONTUS_ID$1";
    } else {
        glib_html_03::print_json_result(0, lib_lang::get_message("videogetsnapshot_invalid_file"));
    }

    my $video = $FORM{'video'};
    $video = $prontus_varglb::DIR_SERVER . $video;
    $video =~ s/\/\/+/\//g;

    my $tiempo = $FORM{'t'};
    $tiempo =~ s/\,/\./;
    $tiempo =~ s/[^0-9\.]//g;

    my $destino = $video;
    if (!($destino =~ s/(.+)\.\w+/$1\.jpg/) ) {
        glib_html_03::print_json_result(0, lib_lang::get_message("videogetsnapshot_error_image_name"));
    }

    my $cmd = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_FFMPEG'}/ffmpeg -ss $tiempo -i $video -y -vframes 1 -f image2 $destino";
    lib_stdlog::print_err("Snapshot cmd[$cmd]\n");
    my $res = `$cmd 2>&1`;

    if (-f $destino) {
        my $nom_img;
        $destino =~ /\/([^\/]+\.jpg)$/;
        $nom_img = $1;
        glib_fildir_03::check_dir("$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/procs/imgedit/");
        lib_stdlog::print_err("move[$destino][$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/procs/imgedit/$nom_img]\n");
        File::Copy::move($destino, "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/procs/imgedit/$nom_img");
        glib_html_03::print_json_result(1, 'OK');
    } else {
        my $msg_err_usr = lib_lang::get_interpolated_message("videogetsnapshot_image_gen", $destino);
        lib_stdlog::print_err("$msg_err_usr\n");
        glib_html_03::print_json_result(0, $msg_err_usr);
    }
}
