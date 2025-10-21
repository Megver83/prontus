#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ---------------------------------------------------------------

# -----------------------COMENTARIO GLOBAL-----------------------
# ---------------------------------------------------------------
# PROPOSITO
# ---------
# Indica el estado de una transcodificacion.
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Como cgi, usando metodo GET o POST. Los parametros son:
# video  - Path relativo al video a transcodificar.
#
# Retorna 'None', 'Busy' o 'Ready'
#
# Ejemplo:
#
# /cgi-cpn/prontus_videoxcodestatus.cgi?video=prontus_proto/site/artic/20100531/mmedia/multimedia_video120100531182447.wmv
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
    # Para dejar disponibles las librerias de prontus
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

# Contenido del formulario de invocacion.
our %FORM = ();
our $MODO_CLI = 0;

main: {
    lib_utils::setUp();
    glib_cgi_05::new();
    $FORM{'video'} = glib_cgi_05::param('video');
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('prontus_id');

    if ($ENV{'SERVER_NAME'} eq '' ||  scalar @ARGV > 0) {
        $MODO_CLI = 1;
        $FORM{'video'} = $ARGV[0];
        $prontus_varglb::PRONTUS_ID = $ARGV[1];
    }

    # Valida datos de entrada
    my $msg_err;
    my $destfile = $FORM{'video'};
    $destfile =~ s/\.\w+$/\.mp4/;

    $msg_err = lib_lang::get_message("global_invalid_int") if (! lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID));
    glib_html_03::print_json_result(0, lib_lang::get_interpolated_message("global_simple_error_int", $msg_err)) if ($msg_err);

    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    if ($FORM{'video'} =~ /(\/site\/\w+\/\d+\/mmedia\/multimedia_video\w+\d{14}\.\w+)$/i) {
        $FORM{'video'} = "/$prontus_varglb::PRONTUS_ID$1";
    } else {
        glib_html_03::print_json_result(0, lib_lang::get_message("video_invalid_file"));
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

    my ($status, $msg) = &video_xcode_status();

    glib_html_03::print_json_result($status, $msg);
}

# Verifica el estado de la transcodificacion.
sub video_xcode_status {
    my ($cmd,$destino);
    my $origen = $FORM{'video'};

    if (substr($origen, 0, 1) eq '/') {
        $origen = $prontus_varglb::DIR_SERVER . $origen;
    } else {
        $origen = $prontus_varglb::DIR_SERVER .'/'. $origen;
    }

    # Verifica si el transcoding esta en ejecucion.
    my $res = qx/ps auxww |grep 'prontus_videodoxcode.pl $origen'|grep -v grep/;

    if ($res ne '') {
        return (1, 'busy');
    }

    # Forma el nombre de la pelicula destino sustituyendo la extension.
    $destino = $origen;
    $destino =~ s/\.\w+$/\.mp4/;

    # Ve si el destino esta en el XML
    my $esta_en_xml = 0;
    my $ts;
    lib_stdlog::print_err("destino[$destino]\n");
    if ($origen =~ /(.+)\/(.*?)\/\d{8}\/mmedia\/(multimedia_video\w+)(\d{8})(\d{6})\.(\w+)$/) {
        my $path = $1 . $prontus_varglb::DIR_ARTIC . '/'. $4 .'/xml/'. $4 . $5 . '.xml';
        my $marca = $3;
        my $filename = "$3$4$5";
        my $extension = $6;
        $ts = "$4$5";
        lib_stdlog::print_err("[$path][$filename][$extension]\n");
        my $buffer = glib_fildir_03::read_file($path);
        if ($buffer =~ /<$marca>$filename\.mp4<\/$marca>/s) {
            $esta_en_xml = 1;
        }
    }

    # revisamos si se generó un archivo de error.
    my $file = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/procs/xcoding/xcoding_status_$ts.txt";
    my $buffer = glib_fildir_03::read_file($file);
    unlink $file;

    lib_stdlog::print_err( "esta_en_xml[$esta_en_xml]\n");
    if ((-s $destino > 0) && ($esta_en_xml)) {
        if ($buffer ne '') {
            lib_stdlog::print_err(lib_lang::get_interpolated_message("global_simple_error_int", $buffer)."\n");
            return (0, $buffer);
        }
        return (1, 'ready');
    } elsif ((not -s $destino) && ($esta_en_xml)){
        my $msg = lib_lang::get_interpolated_message("videoxcodestatus_xcoding_failed", $buffer);
        glib_html_03::print_json_result(0, $msg);
    } else {
        # Si no esta el archivo en disco ni en el xml, se ejecutará de nuevo la transcodificación, a menos que haya error.
        return (0, $buffer) if $buffer ne '';
        return (1, 'none');
    }
}
