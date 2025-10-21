#!/usr/bin/perl
# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
#
#
# ---------------------------------------------------------------
# PROPOSITO
# ---------------------------------------------------------------
# Agregar al XML del artículo nuevos campos o modificar existentes.
# También poder agregar fotos y asociarlas a un
# campo de fotofija al sacar screenshot de un video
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
use lib_helper;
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
our $BD = undef;

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();

    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');
    my $msg_load = lib_utils::load_config_by_id($FORM{'_prontus_id'});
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

    my $msg_err_bd;
    ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();

    if (!ref($BD)) {
        lib_stdlog::print_err("[$FORM{'ts'}][$prontus_varglb::PRONTUS_ID] ERROR: $msg_err_bd\n");
        glib_html_03::print_json_result(0, $msg_err_bd);
    }

    # reset hash de articulos
    %lib_prontus::ARTICS =();

    $FORM{'_ts'}       = glib_cgi_05::param('_ts');
    $FORM{'_type'}     = glib_cgi_05::param('_type');
    $FORM{'_procs'}    = glib_cgi_05::param('_procs');

    $FORM{'campo_nombre'}           = lc glib_cgi_05::param('campo_nombre');
    $FORM{'campo_valor'}            = glib_cgi_05::param('campo_valor');
    $FORM{'campo_ctype'}            = glib_cgi_05::param('campo_ctype');
    $FORM{'foto_path'}              = glib_cgi_05::param('foto_path');
    $FORM{'foto_name'}              = glib_cgi_05::param('foto_name');
    $FORM{'foto_borra_temp'}        = glib_cgi_05::param('foto_borra_temp');
    $FORM{'foto_fotofija'}          = lc glib_cgi_05::param('foto_fotofija');
    $FORM{'foto_fotofija_ancho'}    = glib_cgi_05::param('foto_fotofija_ancho');
    $FORM{'foto_fotofija_alto'}     = glib_cgi_05::param('foto_fotofija_alto');
    $FORM{'foto_fotofija_cuadrar'}  = glib_cgi_05::param('foto_fotofija_cuadrar');
    $FORM{'foto_original'}  = glib_cgi_05::param('foto_original') || 0;

    $FORM{'foto_borra_temp'} = 1 if ($FORM{'foto_borra_temp'} eq '');

    # Validar parametros basicos.
    &valida_parametros();

    if (defined($FORM{'foto_name'})) {
        $FORM{'foto_name'} =~ s/[<>\/\\]+//g;
        $FORM{'foto_path'} =~ /(\.\w+)$/;
        if ($FORM{'foto_name'} eq '') {
            $FORM{'foto_name'} = glib_str_03::random_string(5). lc($1);
        } else {
            $FORM{'foto_name'} .= $1;
        }
    } else {
        $FORM{'foto_path'} =~ /(\.\w+)$/;
        $FORM{'foto_name'} = glib_str_03::random_string(5). lc($1);
    }

    my $artic_obj;
    unless($artic_obj = Artic->new(
                'document_root'         => $prontus_varglb::DIR_SERVER,
                'prontus_id'            => $prontus_varglb::PRONTUS_ID,
                'public_server_name'    => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
                'cpan_server_name'      => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
                'ts'                    => $FORM{'_ts'})){

        lib_stdlog::print_err("[$FORM{'_ts'}][$prontus_varglb::PRONTUS_ID][error] ", lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR), "\n");
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR));
    }
    $artic_obj->get_xml_content();

    # chequea si usuario tiene acceso a este tipo de fid
    if (!lib_profile::check_profile_access('art_view_all')) {
        my %art_tipos = lib_helper::get_valid_art_types();
        if (!defined($art_tipos{$artic_obj->{xml_content}->{'_fid'}})) {
            glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('artic_access_denied', $artic_obj->{xml_content}->{'_fid'}));
        }
    }

    # Se lee el archivo xml y se asigna contenido al objeto artic.
    $artic_obj->{xml_data} = glib_fildir_03::read_file($artic_obj->{fullpath_xml});

    &procesar_foto($artic_obj) if ($FORM{'_type'} eq 'foto');
    &procesar_campo($artic_obj) if ($FORM{'_type'} eq 'campo');
}

sub procesar_foto {
    my $artic_obj = $_[0];
    my ($status, $msg, $type) = (1, '', 'foto');
    my ($nomfoto, $relpath_foto, $wfoto, $hfoto);

    ($status, $msg, $nomfoto, $relpath_foto, $wfoto, $hfoto) = lib_upload::agrega_foto_artic($FORM{'foto_path'}, $FORM{'foto_name'}, $artic_obj, $FORM{'foto_original'});

    if ($status == 0) {
        glib_html_03::print_json_result(0, $msg);
    }

    # Se elimina la foto temporal si el usuario lo desea, pero por defecto se borra.
    unlink "$prontus_varglb::DIR_SERVER$FORM{'foto_path'}" if ($FORM{'foto_borra_temp'} == 1);

    if ($FORM{'foto_fotofija'} ne '') {
        $type = 'fotofija';
        $nomfoto =~ /(foto_\w+)$FORM{'_ts'}\.\w+/;
        $artic_obj->{campos}->{'_hidd_' . $1} = $nomfoto; # simular que viene del fid.

        $FORM{'foto_fotofija_cuadrar'} = 'si' if ($FORM{'foto_fotofija_cuadrar'} ne '');

        my ($fotofijaw, $fotofijah, $fotifijanom, $fotofijarel);
        ($msg, $fotofijaw, $fotofijah, $fotifijanom, $fotofijarel) = $artic_obj->_genera_fotofija($nomfoto, $FORM{'foto_fotofija'}, $FORM{'foto_fotofija_ancho'}, $FORM{'foto_fotofija_alto'}, $FORM{'foto_fotofija_cuadrar'});

        &flush_artic($artic_obj);

        if ($msg eq '') { # no hay error.
            # Actualiza los campos.
            my $buff_xml_data   = lib_prontus::get_xml_data($artic_obj->{fullpath_xml});
            my %campos_xml = lib_prontus::getCamposXml($buff_xml_data);

            if (!exists $campos_xml{$FORM{'foto_fotofija'}}) {
                $status = 2;
                $msg = lib_lang::get_message('artic_sbmit_no_tag_img_upload');
            } else {
                ($wfoto, $hfoto, $nomfoto, $relpath_foto) = ($fotofijaw, $fotofijah, $fotifijanom, $fotofijarel);
            }
        } else {
            $status = 0;
        }
    }

    &flush_artic($artic_obj);

    # Ajustar nomfoto:
    if ($nomfoto =~ /^(foto_\d{8})\d{14}/) {
        $nomfoto = $1;
    }

    glib_html_03::print_json_result_hash({
        'status'    => $status,
        'msg'       => $msg,
        'type'      => $type,
        'data'      => "$nomfoto;$relpath_foto;$wfoto;$hfoto"
    });
}

sub procesar_campo {
    my $artic_obj = $_[0];
    my $ctype = 0;
    $ctype = 1 if ($FORM{'campo_ctype'} ne '');

    my %campos_xml = lib_prontus::getCamposXml($artic_obj->{xml_data});

    if (exists $campos_xml{$FORM{'campo_nombre'}}) {
        # Actualizar valor.
        $artic_obj->{xml_data} = lib_prontus::replace_in_xml($artic_obj->{xml_data}, $FORM{'campo_nombre'}, $FORM{'campo_valor'}, $ctype);
    } else {
        # Nuevo campo.
        my $valorcampo = $FORM{'campo_valor'};
        $valorcampo = "<!\[CDATA\[$valorcampo\]\]>" if ($ctype);
        my $nuevocampo = "<$FORM{'campo_nombre'}>\n$valorcampo\n</$FORM{'campo_nombre'}>";

        $artic_obj->{xml_data} =~ s/<_public>/<_public>\n$nuevocampo/s;
    }

    &flush_artic($artic_obj);

    glib_html_03::print_json_result_hash({
        'status'    => 1,
        'msg'       => "",
        'type'      => "campo",
        'data'      => ""
    });
}

sub flush_artic {
    my $artic_obj = $_[0];

    $artic_obj->_flush_xml();

    # Se fuerza a que se vuelva a cargar el XML del artículo. La función get_xml_content si encuentra vacío este hash, lo carga
    # con los datos del xml del articulo.
    %{$artic_obj->{xml_content}} = ();

    # Actualiza la tabla de articulos con los cambios hechos.
    $artic_obj->art_update_bd($BD);
}

sub valida_parametros {
    if ($FORM{'_ts'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message('artic_sbmit_ts_required'));
    }

    if ($FORM{'_ts'} !~ /\d{14}/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_ts'));
    }

    if ($FORM{'_type'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message('artic_sbmit_type_required'));
    }

    if ($FORM{'_type'} !~ /foto|campo/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('artic_sbmit_type_invalid'));
    }

    if ($FORM{'_type'} eq 'foto') {
        if ($FORM{'foto_path'} eq '') {
            glib_html_03::print_json_result(0, lib_lang::get_message('artic_sbmit_img_path_required'));
        }

        if ($FORM{'foto_fotofija'} ne '') {
            if ($FORM{'foto_fotofija_ancho'} eq '') {
                glib_html_03::print_json_result(0, lib_lang::get_message('artic_sbmit_img_width_required'));
            }

            if ($FORM{'foto_fotofija_alto'} eq '') {
                glib_html_03::print_json_result(0, lib_lang::get_message('artic_sbmit_img_height_required'));
            }
        }

        if ($FORM{'foto_path'} !~ /^\/$prontus_varglb::PRONTUS_ID\//i) {
            glib_html_03::print_json_result(0, lib_lang::get_message('artic_sbmit_img_path_not_relative'));
        }

        if ($FORM{'foto_path'} !~ /\.(jpg|jpeg|png|gif|svg|webp)$/i) {
            glib_html_03::print_json_result(0, lib_lang::get_message('artic_sbmit_img_path_invalid'));
        }

        my $realpath = "$prontus_varglb::DIR_SERVER$FORM{'foto_path'}";

        if (!-f $realpath) {
            glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('artic_sbmit_img_not_exists', $FORM{'foto_path'}));
        }

        # Aqui no se validará que el campo de fotofija exista.
    }

    if ($FORM{'_type'} eq 'campo') {
        if ($FORM{'campo_nombre'} eq '') {
            glib_html_03::print_json_result(0, lib_lang::get_message('artic_sbmit_tag_required'));
        }

        if ($FORM{'campo_valor'} eq '') {
            glib_html_03::print_json_result(0, lib_lang::get_message('artic_sbmit_tag_value_required'));
        }
    }
}
