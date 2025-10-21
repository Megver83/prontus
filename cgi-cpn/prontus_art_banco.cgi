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
# PROPOSITO .
# -----------
# Desplegar las fotos faltantes del banco de imagenes
#
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
# No registra.
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
#
# ---------------------------------------------------------------
# PLANTILLAS HTML UTILIZADAS.
# ------------------------
# macro_banco_imagenes.html
#
# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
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
use lib_prontus;
use lib_thumb;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# -------------
main: {
    lib_utils::setUp();

    my $DIR_FECHA = '';
    my %FORM = ();

    # Rescatar parametros recibidos.
    glib_cgi_05::new();
    $FORM{'_ts'} = glib_cgi_05::param('_ts');
    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');

    my $msg_load = lib_utils::load_config_by_id($FORM{'_prontus_id'});

    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(1);

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }
    if (!lib_profile::check_profile_access('art_publish')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    # Se chequea el TS del articulo
    if ($FORM{'_ts'} =~ /^(\d{8})\d{6}$/) {
        $DIR_FECHA = $1;
    } else {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_ts'));
    }

    # Cargar xml del articulo.
    my $path_xml = $prontus_varglb::DIR_SERVER .$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . "$prontus_varglb::DIR_ARTIC/$DIR_FECHA/xml/$FORM{'_ts'}.xml";
    my $xml_data = lib_prontus::get_xml_data($path_xml);
    if ($xml_data eq '') {
        lib_stdlog::print_err(lib_lang::get_message('global_no_xml_file') . "$path_xml\n");
        glib_html_03::print_json_result(0, lib_lang::get_message('global_no_xml_file'));
    }

    my $base_path = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_ARTIC . "/$DIR_FECHA";
    my $relbase_path = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_ARTIC . "/$DIR_FECHA";
    my %fotos_controls;

    # se lee plantilla para banco de imágenes
    my $moldeBancoImg   = lib_utils::load_cpan_core_plt("fid/macro_banco_imagenes.html");
    # localización de textos de la plantilla
    $moldeBancoImg = lib_utils::parser_language_function($moldeBancoImg);
    my $vtxt_image_size_limit = int($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'VTXT_IMAGE_SIZE_LIMIT'});

    while ($xml_data =~ /<(\w+?)>(.+?)<\/\1>/sg) {
        my $nom_campo = $1;
        my $valor_campo = $2;

        # ----------
        # Rescatar solo las Fotografias.
        next unless(substr($nom_campo, 0, 5) eq 'foto_');

        my $wfoto;
        my $hfoto;
        my $bfoto;

        # Rescatar anchos de fotos
        if ($valor_campo =~ /<(_w$nom_campo)>(.+?)<\/_w$nom_campo>/) {
            $wfoto = $2;
        }

        # Rescatar altos de fotos.
        if ($valor_campo =~ /<(_h$nom_campo)>(.+?)<\/_h$nom_campo>/) {
            $hfoto = $2;
        }

        # Rescatar tamaño de fotos.
        if ($valor_campo =~ /<(_b$nom_campo)>(.+?)<\/_b$nom_campo>/) {
            $bfoto = $2;
        }

        if ($valor_campo =~ /<(_nom$nom_campo)>(.+?)<\/_nom$nom_campo>/) {
            my $nom_foto = $2;

            my $bytes_foto;
            if (defined($bfoto)) {
                $bytes_foto = $bfoto;
            } else {
                $bytes_foto = -s $base_path . $prontus_varglb::DIR_IMAG . "/$nom_foto";
            }

            my $kbytes_foto = glib_str_03::bytes2kb($bytes_foto);
            my $relpath_foto = $relbase_path . $prontus_varglb::DIR_IMAG . "/" . $nom_foto;
            my $path_friendly_foto = $relpath_foto;
            $path_friendly_foto =~ s/(.*\/foto_\d+)\_(.*)$/$1\/$2/;

            # Se parsean los campos principales
            my $bufferBancoImg = $moldeBancoImg;
            $bufferBancoImg =~ s/%%nom_campo%%/$nom_campo/g;
            $bufferBancoImg =~ s/%%nom_foto%%/$nom_foto/g;
            $bufferBancoImg =~ s/%%relpath_foto%%/$relpath_foto/g;
            $bufferBancoImg =~ s/%%path_friendly_foto%%/$path_friendly_foto/g;
            $bufferBancoImg =~ s/%%wfoto%%/$wfoto/g;
            $bufferBancoImg =~ s/%%hfoto%%/$hfoto/g;

            if ($vtxt_image_size_limit > 0 && $bytes_foto > $vtxt_image_size_limit * 1024) {
                $bufferBancoImg =~ s/%%size_limit_alert%%/size_limit_alert/g;
                $bufferBancoImg =~ s/%%size_limit_alert_container%%/nextred/g;
            } else {
                $bufferBancoImg =~ s/%%size_limit_alert%%//g;
                $bufferBancoImg =~ s/%%size_limit_alert_container%%//g;
            }

            my $img_type = lib_thumb::get_imag_extension($relpath_foto);
            if (lib_prontus::can_edit_img($img_type)) {
                $bufferBancoImg =~ s/%%disable_edit%%//g;
            } else {
                $bufferBancoImg =~ s/%%disable_edit%%/disabled/g;
            }

            $nom_foto =~ /(.+?)\.(\w+)$/;
            my $nom_foto_wo_ext = $1;
            my $foto_ext = $2;

            $bufferBancoImg =~ s/%%nom_foto_wo_ext%%/$nom_foto_wo_ext/g;
            $bufferBancoImg =~ s/%%foto_ext%%/$foto_ext/g;
            $bufferBancoImg =~ s/%%tamano%%/$kbytes_foto/g;

            if ($xml_data=~ /$relpath_foto/i && $xml_data=~ /$path_friendly_foto/) {
                $bufferBancoImg =~ s/<!--FOTO_SIN_USAR-->.*?<!--\/FOTO_SIN_USAR-->//s;
            }

            # Se guarda el loop
            $fotos_controls{$nom_campo} = $bufferBancoImg;
        }
    } # while

    # Reemplaza fotos en el banco de imagenes
    my $buffer = lib_utils::load_cpan_core_plt("fid/macros_reservadas/_banco_imagenes_fotos.html");

    my $nro_fotos_banco = 0;
    # Rescata loop para fotos
    my $loop_fotos_result = '';
    foreach my $nom_campo (sort { $b cmp $a } keys %fotos_controls) {
        # lib_stdlog::print_err("nom_campo[$nom_campo]\n");
        $loop_fotos_result .= $fotos_controls{$nom_campo};
        $nro_fotos_banco++;
    }

    $buffer =~ s|%%loop_fotos%%|$loop_fotos_result|s;
    $buffer =~ s|<!--VERMAS IMAGENES-->(.*?)<!--\/VERMAS IMAGENES-->||sg;
    # Finalmente se borra el Hidden
    $buffer =~ s/%%_hidden_fotos%%//g;
    # borra comentarios
    $buffer =~ s/<!--.*?-->//g;
    # borra lineas vacias
    $buffer =~ s/>(\n +)+</>\n</g;

    glib_html_03::print_json_result(1, $buffer);
}
