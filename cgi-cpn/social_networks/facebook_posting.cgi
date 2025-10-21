#!/usr/bin/perl

# -------------------------------COMENTARIO GLOBAL---------------
# ---------------------------------------------------------------
# SCRIPT.
# -----------
# facebook_posting.cgi

# ---------------------------------------------------------------
# UBICACION.
# -----------
# /cgi-cpn/
# ---------------------------------------------------------------
# PROPOSITO.
# -----------
# Ejecuta la publicación a Facebook de los datos de un artículo.
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# via web.
# -------------------------------BEGIN SCRIPT--------------------
# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
use utf8;
use strict;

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

use Artic;
use DBI;
use Encode;
use File::Copy;
use JSON;
use MIME::Base64;
use POSIX;
use Session;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_parser;
use lib_profile;
use lib_prontus;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();

    # Rescatar parametros recibidos
    glib_cgi_05::new();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');
    # valida el identificador de prontus
    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_prontus_id'));
    }

    # Carga variables de configuracion.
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

    my $ts = glib_cgi_05::param('_ts');
    my $descripcion = glib_cgi_05::param('bajada');
    my $usar_imagen = glib_cgi_05::param('usar_imagen');

    &facebook_posting($ts, $descripcion, $usar_imagen);

    glib_html_03::print_json_result(1, lib_lang::get_interpolated_message("posting_publishing", 'Facebook'));
}

# ---------------------------------------------------------------
# Generar publicaciones en Facebook
# Esta sub llama a un script PHP porque usa la API FB mediante un SDK en PHP.
sub facebook_posting {
    my $ts = shift;
    my $descripcion = shift;
    my $usar_imagen = shift;

    # cargamos la ruta de nice
    my $pathnice = lib_utils::get_path_nice();
    $pathnice = "$pathnice -n19 " if ($pathnice);

    my $ARTIC_OBJ = Artic->new(
                'prontus_id'         => $prontus_varglb::PRONTUS_ID,
                'public_server_name' => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
                'cpan_server_name'   => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
                'document_root'      => $prontus_varglb::DIR_SERVER,
                'ts'                 => $ts,
                'no_check_dirs'      => 1);
    if (!$ARTIC_OBJ) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR));
    }
    # Artic->new por sí solo no rellena los campos {xml_content}
    # llama a $ARTIC_OBJ->get_xml_content();
    my $friendly_url = $ARTIC_OBJ->get_friendly_url();

    my $fotofija_fb = '';
    if ($usar_imagen ne 'false') {
        my $marca_fotofija_fb = lc $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FB_PICTURE_WALL'};
        $fotofija_fb = $ARTIC_OBJ->{xml_content}->{$marca_fotofija_fb};
    }

    if (! $fotofija_fb) {
        $fotofija_fb = 'none'; # texto default para evitar problemas al pasar como parámetro por shell.
    }

    my $descripcion_64 = MIME::Base64::encode_base64(Encode::encode('UTF-8', $descripcion), '');
    my $fotofija_fb_64 = MIME::Base64::encode_base64($fotofija_fb, '');

    my $fechac = substr($ts, 0, 8);
    my $facebook_logdir = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/procs/facebook_post/$ts";

    glib_fildir_03::check_dir($facebook_logdir);

    my $facebook_logfile = $facebook_logdir."/log.json";

    my $cmd = "$pathnice /usr/bin/php $prontus_varglb::DIR_SERVER/prontus/cpan/facebook_post/facebook_post.php $friendly_url $descripcion_64 $fotofija_fb_64 $prontus_varglb::PRONTUS_ID $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_PROTOCOLO_FRONTEND'} $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'} $prontus_varglb::DIR_SERVER > $facebook_logfile 2>/dev/null &";
    lib_stdlog::print_err("[" . glib_hrfec_03::get_dtime_pack4() . "]$cmd\n");
    system $cmd;
}
