#!/usr/bin/perl

# -----------------------COMENTARIO GLOBAL-----------------------
# ---------------------------------------------------------------
# PROPOSITO
# ---------
# Comprueba la ruta entregada de ffmpeg y revisa la disponibilidad
# de librerias/codecs
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Como cgi, usando metodo GET o POST. Los parametros son:
# path - carpeta en la que se encuentra ffmpeg
#
# ---------------------------------------------------------------
# PLANTILLAS HTML UTILIZADAS.
# ------------------------
#  No usa plantillas.
#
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
    my $path = glib_cgi_05::param('path');
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # valida el identificador de prontus
    if (!lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message('global_invalid_prontus_id'));
    }

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    # User check
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }
    if (!lib_profile::check_profile_access('art_publish')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'), lib_lang::get_message('global_access_restricted_message'));
    }

    my $html = "<!doctype html>\n<head>\n<meta charset='utf-8'>\n </head>\n";
    $html .= "<body>\n<h1>Prontus - ". lib_lang::get_message('xcoding_check_ffmpeg_title'). "</h1>\n";
    $html .= "<pre><strong>". lib_lang::get_message('xcoding_check_ffmpeg_head'). "</strong>";

    my $os = uc $^O; # solo esta en algunas plataformas
    $html .= lib_lang::get_message('xcoding_check_ffmpeg_os'). ": $os\n";

    $html .= sprintf(" * %28s %-12s ", "Directorio $path", '' );
    if (-d $path) {
        $html .= "ok\n";
    } else {
        $html .= "<span class=\"check-error\">";
        $html .= lib_lang::get_message('xcoding_check_ffmpeg_path_error');
        $html .= "</span>\n</pre>";
        lib_utils::print_html($html);
    }
    $html .= "\n";

    my $path_ffmpeg = $path."/ffmpeg";
    $html .= &check_ffmpeg($path_ffmpeg);
    $html .= "</pre></body></html>";

    lib_utils::print_html($html);
}
# -------------------------------------------------------------------#
sub check_ffmpeg {
    my $path_ffmpeg = $_[0];

    my $resp = lib_lang::get_interpolated_message('xcoding_check_ffmpeg_path_check', $path_ffmpeg);
    my $xcoding_ver = '2.1.0';

    if (!-s $path_ffmpeg) {
        $resp .= "FFmpeg... <span class=\"check-error\">";
        $resp .= lib_lang::get_interpolated_message('xcoding_check_ffmpeg_path_not_found', $path_ffmpeg);
        $resp .= "</span>\n";
        return $resp;
    }
    # Primero se chequea la version
    my $ffmpeg_ver = `$path_ffmpeg -version 2>&1`;
    lib_stdlog::print_err('['.$ffmpeg_ver.']');
    if($ffmpeg_ver =~ /^FFmpeg version ([^\s,]+)/i) {
        my $x264 = 0;
        my $aac = 0;
        my $fdk = 0;
        my $ver = $1;
        my $origver = $ver;
        $resp .= sprintf(" * %28s %-12s ", 'FFmpeg', "($xcoding_ver)");

        # eliminamos el texto '.git' si es una version de git, lo reemplazamos por un 0
        $ver =~ s/git/0/;
        # si es una version sin subversion agregamos 0
        $ver =~ s/^(\d+\.\d+)$/$1.0/;
        # deja solo los 3 numeros de la versión
        $ver =~ s/((\d+\.\d+\.\d+).*)/$2/;

        if($ver =~ /\d+\.\d+\.\d+/) {
            my $vok = (lib_utils::vers_cmp($ver,$xcoding_ver) > -1);
            $resp .= ((($vok) ? "ok (found $origver)\n" : "<span class=\"check-error\">error (found $origver)</span>\n"));

        } elsif($resp =~ /(built on .*?) with/) {
            my $built = $1;
            $resp .= "<span class=\"check-error\">";
            $resp .= lib_lang::get_message('xcoding_check_ffmpeg_unable_compare_version');
            $resp .= "</span>\n";
            $resp .= sprintf(" * %42s", '');
            $resp .= "<span class=\"check-error\">($built)</span>\n";
        } else {
            $resp .= "<span class=\"check-error\">";
            $resp .= lib_lang::get_message('xcoding_check_ffmpeg_unable_compare_version');
            $resp .= "($origver)</span>\n";
        }

        # Se comprueba soporte para libx264
        $resp .= sprintf(" * %28s %-12s ", lib_lang::get_message('check_platform_libx264_support'), '');
        my $test = `$path_ffmpeg -codecs 2> /dev/null | grep x264`;
        if ($test ne '') {
            $x264 = 1;
            $resp .= "ok\n";
        } else {
            $resp .= "<span class=\"check-error\">";
            $resp .= lib_lang::get_message('xcoding_check_ffmpeg_not_enabled');
            $resp .= "</span>\n";
        }

        # Se comprueba soporte para aac
        $resp .= sprintf(" * %28s %-12s ", lib_lang::get_message('check_platform_aac_support'), '');
        $test = '';
        $test = `$path_ffmpeg -codecs 2> /dev/null | grep aac`;
        if ($test =~ /\(encoders:.*?aac.*?\)/ || $test =~ /DEA.*?aac/) {
            $aac = 1;
            $resp .= "ok\n";
        } else {
            $resp .= "<span class=\"check-error\">";
            $resp .= lib_lang::get_message('xcoding_check_ffmpeg_not_enabled');
            $resp .= "</span>\n";
        }

        # Se comprueba soporte para libfdk_aac
        $resp .= sprintf(" * %28s %-11s ", lib_lang::get_message('check_platform_libfdk_aac_support'), '');
        $test = '';
        $test = `$path_ffmpeg -codecs 2> /dev/null | grep libfdk_aac`;
        if($test ne '') {
            $fdk = 1;
            $resp .= "ok\n";
        } else {
            $resp .= "<span class=\"check-error\">";
            $resp .= lib_lang::get_message('xcoding_check_ffmpeg_not_enabled');
            $resp .= "</span>\n";
        }

        $resp .= "\n\n";

        if ($x264 && ($aac || $fdk)) {
            if ($fdk && !$aac) {
                $resp .= " <span class=\"check-error\">";
                $resp .= lib_lang::get_message('xcoding_check_ffmpeg_only_lib_fdk');
                $resp .= "</span>\n";
            } elsif ($fdk) {
                $resp .= lib_lang::get_message('xcoding_check_ffmpeg_lib_fdk');
            }
            if (lib_utils::vers_cmp($ver,'1.0.0') > -1) {
                $resp .= lib_lang::get_message('xcoding_check_ffmpeg_hls');
                $resp .= "(FFmpeg version: $origver)\n";
            }
            if (lib_utils::vers_cmp($ver,'1.2.12') > -1) {
                $resp .= lib_lang::get_message('xcoding_check_ffmpeg_hls_precission');
                $resp .= "(FFmpeg version: $origver)\n";
            }
            if (lib_utils::vers_cmp($ver,'2.0.0') < 1) {
                $resp .= lib_lang::get_message('xcoding_check_ffmpeg_old_version');
                $resp .= "(FFmpeg version: $origver)\n";
            }
        } else {
            $resp .= "<span class=\"check-error\">";
            $resp .= lib_lang::get_message('xcoding_check_ffmpeg_no_support');
            $resp .= "</span>\n";
        }

        my $version = $prontus_varglb::VERSION_PRONTUS;
        $version =~ s/^(\d+)\.(\d+)\.(\d+).+$/$1_$2/;
        my $url_manual_desa = $prontus_varglb::URL_MANUAL . '/prontus_desarrollo_v' . $version;

        my $msg = "<u>". lib_lang::get_message('xcoding_check_ffmpeg_important') ."</u> ";
        $msg .= lib_lang::get_message('xcoding_check_ffmpeg_warning_1');
        $msg .= lib_lang::get_message('xcoding_check_ffmpeg_warning_2');
        $msg .= " <a href=\"$url_manual_desa/tutoriales/implementar-carga-de-videos-en-prontus\" target=\"_blank\" title=\"";
        $msg .= lib_lang::get_message('xcoding_check_ffmpeg_warning_3') . '">';
        $msg .= lib_lang::get_message('xcoding_check_ffmpeg_warning_3') . '</a>.';
        $resp .= "<br>".$msg."<br><br>";

    } else {
        $resp .= "FFmpeg... <span class=\"check-error\">";
        $resp .= lib_lang::get_message('xcoding_check_ffmpeg_unable_read_version');
        $resp .= "</span>\n";
        return $resp;
    }
    return $resp;
}
