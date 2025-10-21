#!/usr/bin/perl
use cPanelUserConfig;

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ---------------------------------------------------------------
use strict;
use utf8;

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

use Artic;
use DBI;
use Digest::MD5;
use File::Copy;
use GD::Image;
use HTML::Entities;
use Image::ExifTool;
use JSON;
use POSIX;
use Session;
use URI::Escape;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_encodes;
use lib_lang;
use lib_profile;
use lib_prontus;
use lib_thumb;
use lib_upload;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

our %FORM = ();

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();
    # Parametros del editor.
    $FORM{'foto'}           = glib_cgi_05::param('foto');
    $FORM{'srcX'}           = glib_cgi_05::param('srcX');
    $FORM{'srcY'}           = glib_cgi_05::param('srcY');
    $FORM{'width'}          = glib_cgi_05::param('width');
    $FORM{'height'}         = glib_cgi_05::param('height');
    $FORM{'rotate'}         = glib_cgi_05::param('rotate');
    $FORM{'aspectRatio'}    = glib_cgi_05::param('aspectRatio');
    $FORM{'zoomRatio'}      = glib_cgi_05::param('zoomRatio');
    $FORM{'ts'}             = glib_cgi_05::param('ts');
    $FORM{'fotow'}          = glib_cgi_05::param('fotow'); # fotofija
    $FORM{'fotoh'}          = glib_cgi_05::param('fotoh'); # fotofija
    $FORM{'only_resize'}    = glib_cgi_05::param('only_resize'); # indica que solo debe aplicar resize.

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # user check
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    if (!lib_profile::check_profile_access('art_publish')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    # valida imag
    if (!(-f $prontus_varglb::DIR_SERVER . $FORM{'foto'})) {
        glib_html_03::print_json_result(0, lib_lang::get_message('editor_imag_guardar_error_image_invalid'));
    }

    if (!$FORM{'only_resize'}) { # continua normal.
        &valida_parametros();
    }

    # Directorio de trabajo: /cpan/procs/imgedit
    my $prontus_id = $prontus_varglb::PRONTUS_ID;
    my $reldir_imgedit = "/$prontus_id/cpan/procs/imgedit";
    glib_fildir_03::check_dir("$prontus_varglb::DIR_SERVER$reldir_imgedit");
    # Garbage
    &garbage_work_images("$prontus_varglb::DIR_SERVER$reldir_imgedit");

    my $relpath_img_dst;
    my $nom_orig_foto;

    # Determinar si la imagen es la original o una tmp y segun eso determinar el path de la imagen de trabajo
    if ($FORM{'foto'} =~ /^\/$prontus_id\/site\/[^\/]+\/[0-9]{8}\/imag\/foto_([0-9]+)\_*([a-zA-Z0-9\_\-\.]*?)\.(\w+)$/) {
        my $random = glib_str_03::random_string(12);
        # id + ts = uid
        my $uid = $1;
        my $ext = $3; # sin punto
        $nom_orig_foto = "$2.$ext"; # nombre original de la foto para friendly url de imagenes.

        $relpath_img_dst = "$reldir_imgedit/foto_$uid" . '_' . "$random.$ext";
        while (-f "$prontus_varglb::DIR_SERVER$relpath_img_dst") {
            $random = glib_str_03::random_string(12);
            $relpath_img_dst = "$reldir_imgedit/foto_$uid" . '_' . "$random.$ext";
        }
        # genera imagen nueva tmp para trabajar sobre ella
        File::Copy::copy($prontus_varglb::DIR_SERVER . $FORM{'foto'}, "$prontus_varglb::DIR_SERVER$relpath_img_dst");
    }  else {
        # Invalida.
        glib_html_03::print_json_result(0, lib_lang::get_message('editor_imag_guardar_error_image_invalid'));
    }

    my $path_img_dst = "$prontus_varglb::DIR_SERVER$relpath_img_dst";

    if ($FORM{'only_resize'}) { # es solo resize de foto.
        &aplicar_resize($nom_orig_foto, $path_img_dst, $relpath_img_dst);
    }

    # Rotar antes de hacer crop.
    if ($FORM{'rotate'}) {
        my $degrees = $FORM{'rotate'};
        # cropper.js lo entrega asi. hay que ajustarlo.
        $degrees = 270 if ($degrees == -90);
        $degrees = 180 if ($degrees == -180);
        $degrees = 90 if ($degrees == -270);

        my $binfoto = lib_thumb::make_rotate($degrees, $path_img_dst);
        # si es gif , se genera png
        $path_img_dst =~ s/\.gif$/\.png/i if($path_img_dst =~ /\.gif$/i);

        lib_thumb::write_image($path_img_dst, $binfoto);
    }

    if (!$FORM{'width'}) {
        glib_html_03::print_json_result(0, lib_lang::get_message("editor_imag_guardar_error_width_missing"));
    }

    if (!$FORM{'height'}) {
        glib_html_03::print_json_result(0, lib_lang::get_message("editor_imag_guardar_error_height_missing"));
    }

    # Cropper
    my ($binfoto, $final_w, $final_h, $error) = lib_thumb::make_crop($FORM{'srcX'}, $FORM{'srcY'}, $FORM{'width'}, $FORM{'height'}, $path_img_dst);
    if ($final_h eq '' && $final_w eq '') {
        glib_html_03::print_json_result(0, $error);
    }
    lib_thumb::write_image($path_img_dst, $binfoto);

    # Se redimensiona al tamaño de la fotofija real, ya que el crop lo deja mas grande.
    # Si es libre, no se hace nada.
    if ($FORM{'fotow'} && $FORM{'fotoh'}) {
        my ($binfoto, $anchofinal, $altofinal) = lib_thumb::make_resize($FORM{'fotow'}, $FORM{'fotoh'}, $path_img_dst);
        lib_thumb::write_image($path_img_dst, $binfoto);
    }

    my ($fotonum, $relpath_foto, $wfoto, $hfoto) = &agregar_art($relpath_img_dst, $nom_orig_foto, $path_img_dst);

    glib_html_03::print_json_result(1, "$relpath_foto;$fotonum;$wfoto;$hfoto");
}

sub agregar_art {
    my ($relpath_img_dst, $nom_orig_foto, $path_img_dst) = @_;

    my $artic_obj;
    unless($artic_obj = Artic->new(
                'document_root'     => $prontus_varglb::DIR_SERVER,
                'prontus_id'        => $prontus_varglb::PRONTUS_ID,
                'public_server_name'=> $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
                'cpan_server_name'  => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
                'ts'                => $FORM{'ts'})) {

        lib_stdlog::print_err("[error] ", lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR), "\n");
        unlink $path_img_dst; # se elimina foto generada.
        glib_html_03::print_json_result(0, "[error] ". lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR));
    };

    my ($status, $msg, $fotonum, $relpath_foto, $wfoto, $hfoto) = &lib_upload::agrega_foto_artic($relpath_img_dst, $nom_orig_foto, $artic_obj, $path_img_dst);

    if ($status == 0) {
        glib_html_03::print_json_result(0, $msg);
    }

    # Todo OK. Se escribe el XML.
    $artic_obj->_flush_xml();

    return ($fotonum, $relpath_foto, $wfoto, $hfoto);
}

sub aplicar_resize {
    my $nom_orig_foto = $_[0];
    my $path_img_dst = $_[1];
    my $relpath_img_dst = $_[2];

    if ($FORM{'fotow'} && $FORM{'fotoh'}) {
        my ($binfoto, $anchofinal, $altofinal) = &lib_thumb::make_resize($FORM{'fotow'}, $FORM{'fotoh'}, $path_img_dst);
        &lib_thumb::write_image($path_img_dst, $binfoto);

        my ($fotonum, $relpath_foto, $wfoto, $hfoto) = &agregar_art($relpath_img_dst, $nom_orig_foto, $path_img_dst);

        glib_html_03::print_json_result(1, "$relpath_foto;$fotonum;$wfoto;$hfoto");
    } else {
        glib_html_03::print_json_result(0, lib_lang::get_message("editor_imag_guardar_error_dimensions_missing"));
    }
}

sub valida_parametros {
    if ($FORM{'srcX'} eq '' || $FORM{'srcY'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message("editor_imag_guardar_error_insufficient_params_crop"));
    }

    if ($FORM{'width'} eq '' || $FORM{'height'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message("editor_imag_guardar_error_insufficient_params_crop"));
    }


    if ($FORM{'rotate'} && $FORM{'rotate'} !~ /[0-9]+/) {
        glib_html_03::print_json_result(0, lib_lang::get_message("editor_imag_guardar_error_angle_invalid"));
    }

    if ($FORM{'zoomRatio'} && $FORM{'zoomRatio'} !~ /[0-9]+/) {
        glib_html_03::print_json_result(0, lib_lang::get_message("editor_imag_guardar_error_zoom_ratio"));
    }

    if (!$FORM{'ts'}) {
        glib_html_03::print_json_result(0, lib_lang::get_message("editor_imag_guardar_error_ts_missing"));
    } elsif ($FORM{'ts'} && $FORM{'ts'} !~ /[0-9]+/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_ts'));
    }
}

sub garbage_work_images {
    my $dir = shift;
    my $segs_antig = 14400; # 4hrs
    # Lee el contenido del directorio.
    my @lisdir = glib_fildir_03::lee_dir($dir);
    @lisdir = grep !/^\./, @lisdir; # Elimina directorios . y ..

    # Borra archivos con mas $segs_antig de antiguedad, por fecha de ult modif.
    foreach my $entry (@lisdir) {
        next if (!-f "$dir/$entry");
        my @stats = stat "$dir/$entry";
        # print $stats[10] . ' ';
        if ($stats[9] < (time - $segs_antig)) {
            unlink "$dir/$entry";
        }
    }
}
