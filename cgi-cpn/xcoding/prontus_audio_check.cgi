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
# Revisa si el archivo subido es un mp3 o no, para procesarlo posteriormente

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
use POSIX;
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
use lib_prontus;
use lib_users;
use lib_utils;
use lib_xcoding;
use prontus_auth;
##/libs##

our @INDICES = ();
our $FILE = '';
our $VERSIONES = 0;
our $MODO_CLI = 0;

main: {
    lib_utils::setUp();
    lib_xcoding::init();

    # Rescatar parametros recibidos
    glib_cgi_05::new();
    my $audio = glib_cgi_05::param('audio');
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('prontus_id');

    if ($ENV{'SERVER_NAME'} eq '' ||  scalar @ARGV > 0) {
        $MODO_CLI = 1;
        $audio = $ARGV[0];
        $prontus_varglb::PRONTUS_ID = $ARGV[1];
    }

    # Valida datos de entrada
    my $msg_err;
    if ((!-f "$prontus_varglb::DIR_SERVER$audio") || (!-s "$prontus_varglb::DIR_SERVER$audio")) {
        $msg_err = lib_lang::get_interpolated_message('xcoding_audio_invalid_param', $audio)
    }
    $msg_err = lib_lang::get_message('global_invalid_prontus_id'). " [$prontus_varglb::PRONTUS_ID]" if (! lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID));

    glib_html_03::print_json_result(0, "Error: $msg_err") if ($msg_err);

    # Path conf y load config de prontus
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    if ($audio =~ /(\/site\/\w+\/\d+\/mmedia\/multimedia_audio\w+\d{14}\.\w+)$/i) {
        $audio = "/$prontus_varglb::PRONTUS_ID$1";
    } else {
        glib_html_03::print_json_result(0, lib_lang::get_message('xcoding_audio_invalid_file'));
    }

    if (!$MODO_CLI) {
    # User check
        ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
            glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
        }
        if (!lib_profile::check_profile_access('art_publish')) {
            glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
        }
    }

    my $infile = $audio;
    if ($infile !~ /\.mp3$/i) {
        glib_html_03::print_json_result(0, lib_lang::get_message('xcoding_audio_error_no_mp3'));
    }
    $infile = $prontus_varglb::DIR_SERVER .'/'. $infile;
    $infile =~ s/\/\/+/\//g;

    if ($infile eq '' || !(-f $infile)) {
        glib_html_03::print_json_result(0, lib_lang::get_message('xcoding_missing_file'));
    }

    $FILE = $infile;

    # debemos generar la metadata si pesa menos de 30 bytes(o no existe) o si no existe el poster
    my $path_json = $infile;
    $path_json =~ s/\.\w+$/\.json/g;
    if (-s $path_json < 30) {
        # si el json es muy chico y el poster está, regeneramos metadata
        lib_xcoding::genera_info_media_audio($infile);
    }

    &checkStatusAudio($infile);

    my ($ancho, $alto, $vcodec, $acodec, $vbitrate, $abitrate) = lib_xcoding::get_info_media($infile);
    # lib_stdlog::print_err("($ancho, $alto, $vcodec, $acodec, $vbitrate, $abitrate)\n");
    # si el bitrate de audio es muy alto se debe re-encodear
    if ($abitrate > $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MAX_AUDIO_BITRATE'}) {
        glib_html_03::print_json_result(1, 'RECODE');
    }

    glib_html_03::print_json_result(1, 'OK');
}
# -------------------------------------------------------------------#
# Verifica si se esta corrigiendo el archivo mp4
sub checkStatusAudio {
    my $origen = $_[0];

    # Verifica si el transcoding esta en ejecucion.
    my $res = qx/ps auxww |grep 'prontus_audio_do_xcode.pl $origen'|grep -v grep/;

    if ($res ne '') {
        glib_html_03::print_json_result(1, "XCODING");
    }

    # Ve si el destino esta en el XML
    if ($origen =~ /(.+)\/(.*?)\/\d{8}\/mmedia\/(multimedia_audio\w+)(\d{8})(\d{6})\.(\w+)$/) {
        my $path = $1 . $prontus_varglb::DIR_ARTIC . '/'. $4 .'/xml/'. $4 . $5 . '.xml';
        my $marca = $3;
        my $filename = "$3$4$5";
        my $extension = $6;
        #~ lib_stdlog::print_err("[$path][$filename][$extension]\n");
        my $buffer = glib_fildir_03::read_file($path);
        if ($buffer =~ /<$marca>$filename\.mp3<\/$marca>/s) {
            return;
        }
    }
    glib_html_03::print_json_result(0, lib_lang::get_message('xcoding_audio_mp3_not_in_xml'));
}
