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
# PROPOSITO
# ---------------------------------------------------------------
# Subir archivos desde el FID.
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
use Time::HiRes;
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
use lib_waitlock;
use prontus_auth;
##/libs##

our %FORM = ();
our $LOCK = '';
our $LOCKFH;

main: {
    lib_utils::setUp();
    glib_cgi_05::new();

    $FORM{'_archivo'} = glib_cgi_05::param('_archivo');
    $FORM{'_archivo_campo'} = glib_cgi_05::param('_archivo_campo');
    $FORM{'_type'} = glib_cgi_05::param('_type');
    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');
    $FORM{'_ts'} = glib_cgi_05::param('_ts');
    $FORM{'_asignar_galeria'} = glib_cgi_05::param('_asignar_galeria'); # TODO

    $FORM{'_ts'} = '' if (!defined($FORM{'_ts'}));

    my $msg_load = lib_utils::load_config_by_id($FORM{'_prontus_id'});

    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }
    if (!lib_profile::check_profile_access('art_publish')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    &valida_invocacion();

    $LOCK = '';
    if ($FORM{'_ts'} ne '') {
        &check_artic_access($FORM{'_ts'});

        $LOCK = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_LOCKS'}/$FORM{'_ts'}.mutex";

        my ($status, $data);
        ($status, $LOCKFH, $data) = lib_waitlock::lock_file($LOCK);
        if (!$status) {
            # LOCKFH contiene string en caso de error
            glib_html_03::print_json_result(0, lib_lang::get_message($LOCKFH). $data);
        }
    }

    if ($FORM{'_type'} eq 'foto') {
        &upload_foto();
    } elsif ($FORM{'_type'} eq 'multimedia') {
        &upload_multimedia();
    } elsif ($FORM{'_type'} eq 'foto_zip') {
        # zip se procesa en segundo plano
        lib_utils::call_system_and_location('prontus_art_upload_zip.pl', "$prontus_varglb::PRONTUS_ID $FORM{'_archivo'} $FORM{'_ts'}");
        $FORM{'_archivo'} =~ /\/(\w+)\.\w+$/;
        my $id = $1;
        my $response;
        $response->{'status'} = 1;
        $response->{'msg'} = lib_lang::get_message('artic_upload_zip_ready');
        $response->{'id'} = $id;
        &tareas_salida();
        glib_html_03::print_json_result_hash($response);
    } elsif ($FORM{'_type'} eq 'archivo') {
        &upload_archivo();
    } elsif ($FORM{'_type'} eq 'subtitle') {
        &upload_subtitle();
    } else {
        &tareas_salida();
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_file'));
    }
}

sub upload_foto {
    if ($FORM{'_archivo'} =~ /[^\/\\]+?(\.\w+)$/) {
        my $ext = lc $1; # ext con punto

        if ($ext !~ /\.(jpg|jpeg|png|gif|svg|webp)$/i) {
            &tareas_salida();
            glib_html_03::print_json_result(0, lib_lang::get_message('artic_upload_img_invalid_ext'));
        }

        my ($msg_size, $wfoto, $hfoto, $orientation) = lib_prontus::dev_tam_img($FORM{'_archivo'});
        my $img_type = lib_thumb::get_imag_extension($FORM{'_archivo'});

        if ($msg_size) {
            &tareas_salida();
            lib_stdlog::print_err(lib_lang::get_interpolated_message('edit_error_get_resolution', $msg_size), "\n");
            glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('edit_error_get_resolution', $msg_size));
        }

        if (lib_prontus::can_edit_img($img_type)) {
            # corrige la rotacion de la imagen de acuerdo al exif
            if ($img_type eq 'jpg' && $orientation > 1) {
                my $binfoto = lib_thumb::apply_orientation_jpg($FORM{'_archivo'}, $orientation);
                lib_thumb::write_image($FORM{'_archivo'}, $binfoto);
            }
            # Redimensiona la foto al limite establecido si es que lo supera.
            if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FOTO_MAX_PIXEL'} ne '') { # si no está vacio se reduce calidad de jpg, si corresponde.
                my ($wmax, $hmax) = split("x", $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FOTO_MAX_PIXEL'});

                if ($wfoto > $wmax || $hfoto > $hmax) {
                    my ($wnew, $hnew) = lib_thumb::calcular_proporcion_img($wfoto, $hfoto, $wmax, $hmax);
                    my ($binfoto, $wfoto, $hfoto) = lib_thumb::make_resize($wnew, $hnew, $FORM{'_archivo'});
                    # si es gif, se genera png
                    if ($FORM{'_archivo'} =~ /\.gif$/i) {
                    unlink $FORM{'_archivo'}; # se borra la foto original.
                        $FORM{'_archivo'} =~ s/\.gif$/\.png/i;
                }
                    lib_thumb::write_image($FORM{'_archivo'}, $binfoto) if ($binfoto);
                }
            } elsif ($img_type eq 'jpg' && $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'REDUCIR_CALIDAD_JPEGS'} eq 'SI') {
                # Si es un JPEG, y está habilitada la reducción de calidad de las imágenes, lo guardamos con la calidad especificada en prontus_varglb::NIVEL_OPTIMIZACION_JPG.
                    my ($ancho, $alto, $ratio) = lib_thumb::get_propiedades($FORM{'_archivo'});
                    my ($binfoto, $wfoto, $hfoto) = lib_thumb::make_resize($ancho, $alto, $FORM{'_archivo'});
                    # Se reemplaza el path por el de la foto redimensionada. Si el redimensionado fue exitoso
                    if ($binfoto) {
                        # se borra la foto original.
                        unlink $FORM{'_archivo'};
                        # se reemplaza con la foto "optimizada"
                        lib_thumb::write_image($FORM{'_archivo'}, $binfoto);
                    }
                }
            }

        if (-f $FORM{'_archivo'}) {
            my $foto_realname = glib_cgi_05::real_paths('_archivo');
            my $relpath = $FORM{'_archivo'};
            $relpath =~ s/$prontus_varglb::DIR_SERVER//sg;
            #lib_stdlog::print_err("relpath[$relpath] foto_realname[$foto_realname]\n");

            if ($FORM{'_ts'} eq '') { # Es nuevo. Devuelve la ruta relativa al archivo temporal.
                &tareas_salida();
                glib_html_03::print_json_result(1, "$relpath;$foto_realname");
            } else {
                my $artic_obj;
                unless($artic_obj = Artic->new(
                            'document_root'         => $prontus_varglb::DIR_SERVER,
                            'prontus_id'            => $prontus_varglb::PRONTUS_ID,
                            'public_server_name'    => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
                            'cpan_server_name'      => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
                            'ts'                    => $FORM{'_ts'})) {

                    &tareas_salida();
                    lib_stdlog::print_err("[error] ", lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR), "\n");
                    glib_html_03::print_json_result(0, "[error] ". lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR));
                }

                # la foto cargada a traves de este metodo es original
                my ($status, $msg, $fotonum, $relpath_foto, $wfoto, $hfoto) = lib_upload::agrega_foto_artic($relpath, $foto_realname, $artic_obj, 1);

                if ($status == 0) {
                    glib_html_03::print_json_result(0, $msg);
                }

                # Todo OK. Se escribe el XML.
                $artic_obj->_flush_xml();

                # se borra la foto original.
                unlink $FORM{'_archivo'};

                &tareas_salida();
                glib_html_03::print_json_result(1, "$relpath_foto;$fotonum;$wfoto;$hfoto");
            }
        } else {
            &tareas_salida();
            glib_html_03::print_json_result(0, lib_lang::get_message('global_file_not_exist'));
        }
    } else {
        &tareas_salida();
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_filename'));
    }
}

sub upload_archivo {
    if ($FORM{'_archivo'} =~ /[^\/\\]+?\.\w+$/) {
        my $realname = glib_cgi_05::real_paths('_archivo');
        $realname = lib_prontus::strip_text($realname);

        if (-f $FORM{'_archivo'}) {
            if ($FORM{'_ts'} ne '') {
                my ($nom_arch, $relpath, $size) = &agrega_archivo_artic();
                &tareas_salida();
                glib_html_03::print_json_result(1, "$nom_arch;$relpath;$size");
            } else {
                &tareas_salida();
                glib_html_03::print_json_result(0, lib_lang::get_message('artic_upload_no_ts'));
            }
        } else {
            &tareas_salida();
            glib_html_03::print_json_result(0, lib_lang::get_message('artic_upload_temp_file_not_found'));
        }
    } else {
        &tareas_salida();
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_filename'));
    }
}

sub upload_subtitle {
    if ($FORM{'_archivo'} =~ /[^\/\\]+?\.\w+$/) {
        my $realname = glib_cgi_05::real_paths('_archivo');
        $realname = lib_prontus::strip_text($realname);

        if (-f $FORM{'_archivo'}) {
            if ($FORM{'_ts'} ne '') {
                my ($nom_arch, $relpath, $size) = &agrega_subtitle_artic();
                &tareas_salida();
                glib_html_03::print_json_result(1, "$nom_arch;$relpath;$size");
            } else {
                &tareas_salida();
                glib_html_03::print_json_result(0, lib_lang::get_message('artic_upload_no_ts'));
            }
        } else {
            &tareas_salida();
            glib_html_03::print_json_result(0, lib_lang::get_message('artic_upload_temp_file_not_found'));
        }
    } else {
        &tareas_salida();
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_filename'));
    }
}

sub upload_multimedia {
    if ($FORM{'_archivo'} =~ /[^\/\\]+?\.\w+$/) {
        if (-f $FORM{'_archivo'}) {
            if ($FORM{'_ts'} ne '') {
                my ($nom_arch, $relpath, $size) = &agrega_multimedia_artic();
                &tareas_salida();
                glib_html_03::print_json_result(1, "$nom_arch;$relpath;$size");
            } else {
                &tareas_salida();
                glib_html_03::print_json_result(0, lib_lang::get_message('artic_upload_no_ts'));
            }
        } else {
            &tareas_salida();
            glib_html_03::print_json_result(0, lib_lang::get_message('artic_upload_temp_file_not_found'));
        }
    } else {
        &tareas_salida();
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_filename'));
    }
}

sub valida_invocacion {
    if ($FORM{'_archivo'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message('artic_upload_no_file'));
    }

    if ($FORM{'_type'} !~ /foto|multimedia|archivo|subtitle|foto_zip/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('artic_sbmit_type_invalid'));
    }

    # Se verifica el TS del articulo si viene
    if ($FORM{'_ts'} ne '') {
        if ($FORM{'_ts'} =~ /^(\d{8})\d{6}/) {
            my $xml_artic = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}/artic/$1/xml/$FORM{'_ts'}.xml";
            for (my $i = 0;$i <5;$i++) {
                Time::HiRes::usleep(500);
                if (-s $xml_artic) {
                    return;
                }
            }
            if (!-s $xml_artic) {
                lib_stdlog::print_err(lib_lang::get_message('artic_not_found_invalid_ts'), "[$xml_artic]\n");
                glib_html_03::print_json_result(0, lib_lang::get_message('artic_not_found_invalid_ts'));
            }
        } else {
            glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_ts'));
        }
    }
}

sub agrega_multimedia_artic {
    my $archivo = $FORM{'_archivo'};
    my $real_path = glib_cgi_05::real_paths('_archivo');
    my $nom_campo = lc $FORM{'_archivo_campo'};
    my $artic_obj;

    unless($artic_obj = Artic->new(
                'document_root'         => $prontus_varglb::DIR_SERVER,
                'prontus_id'            => $prontus_varglb::PRONTUS_ID,
                'public_server_name'    => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
                'cpan_server_name'      => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
                'ts'                    => $FORM{'_ts'})) {

        &tareas_salida();
        lib_stdlog::print_err("[error] ", lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR), "\n");
        glib_html_03::print_json_result(0, "[error] ". lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR));
    };

    $artic_obj->{xml_data} = glib_fildir_03::read_file($artic_obj->{fullpath_xml});
    my $buff_xml_data   = lib_prontus::get_xml_data($artic_obj->{fullpath_xml});
    my %campos_xml = lib_prontus::getCamposXml($buff_xml_data);

    my $val_campo = $campos_xml{$nom_campo};
    my $dst_dir = $artic_obj->{'dst_multimedia'};
    my ($nom_arch, $dst_file);

    glib_fildir_03::check_dir($dst_dir);

    $nom_arch = $artic_obj->_get_newnom_arch('multimedia',  $nom_campo, $real_path);
    # Nuevo archivo para el campo.
    $dst_file = "$dst_dir/$nom_arch";
    # lib_stdlog::print_err("dst_file[$dst_file]\n");

    my $nom_sin_ext = $nom_arch;
    $nom_sin_ext =~ s/\.\w*$//;

    my @archivos_rel = glob("$dst_dir/$nom_sin_ext*");
    foreach my $archivo_rel (@archivos_rel) {
        if (-d $archivo_rel) {
            glib_fildir_03::borra_dir($archivo_rel);
        } else {
            unlink $archivo_rel;
        }
    }

    # borramos thumbnails y screenshots si existen
    @archivos_rel = glob("$artic_obj->{'dst_mm_thumbs'}/$nom_sin_ext*");
    foreach my $archivo_rel (@archivos_rel) {
        if (-d $archivo_rel) {
            glib_fildir_03::borra_dir($archivo_rel);
        } else {
            unlink $archivo_rel;
        }
    }

    if ($nom_campo =~ /multimedia_(\w+)\d+/) {
        my $type = uc($1);
        my $archivo_subido = glib_cgi_05::param('_archivo');
        if ($archivo_subido ne '') {
            lib_utils::write_log(lib_lang::get_message('global_upload_file_label'). " $type", lib_lang::get_message('artic_label'), "TS[$artic_obj->{'ts'}] [$nom_campo] $type"."TEMP[$archivo_subido]", $prontus_varglb::USERS_USR);
        }
    }

    File::Copy::move($archivo, $dst_file);

    $artic_obj->{xml_data} = lib_prontus::replace_in_xml($artic_obj->{xml_data}, $nom_campo, $nom_arch, 0);

    my $size = -s $dst_file;
    $artic_obj->{xml_data} = lib_prontus::replace_in_xml($artic_obj->{xml_data}, "$nom_campo.bytes", $size, 0);
    $artic_obj->{xml_data} = lib_prontus::replace_in_xml($artic_obj->{xml_data}, "$nom_campo.total", $size, 0);
    $artic_obj->{xml_data} = lib_prontus::replace_in_xml($artic_obj->{xml_data}, "$nom_campo.s3", '', 0);
    $artic_obj->{xml_data} = lib_prontus::replace_in_xml($artic_obj->{xml_data}, '_s3', 0, 0);
    $artic_obj->{xml_data} = lib_prontus::replace_in_xml($artic_obj->{xml_data}, "_modtime", time, 0);

    # actualizamos tamaño del artículo
    # este dato solo se puede obtener desde el xml
    my $s3_size = 0;
    if ($artic_obj->{xml_data} =~ /<_s3_size>(\d+)<\/_s3_size>/) {
        $s3_size = $1;
    }

    my ($disk_size, $imag_size, $asset_size, $media_size) = $artic_obj->get_disk_size();
    my $total_size = $artic_obj->{campos}->{'_s3_size'} + $disk_size;
    $artic_obj->update_art_size($total_size, $disk_size, $imag_size, $asset_size, $media_size);

    $artic_obj->_flush_xml();

    my ($bd, $msg) = lib_bd::conectar_prontus_bd();
    if (!ref($bd)) {
        &tareas_salida();
        glib_html_03::print_json_result(0, $msg);
    }
    $artic_obj->art_update_bd($bd);

    my $relpath = $dst_file;
    $relpath =~ s/$prontus_varglb::DIR_SERVER//sg;

    return ($nom_arch, $relpath, $size);
}

sub agrega_archivo_artic {
    my $archivo = $FORM{'_archivo'};
    my $real_path = glib_cgi_05::real_paths('_archivo');
    my $nom_campo = lc $FORM{'_archivo_campo'};
    my $artic_obj;

    unless($artic_obj = Artic->new(
                'document_root'         => $prontus_varglb::DIR_SERVER,
                'prontus_id'            => $prontus_varglb::PRONTUS_ID,
                'public_server_name'    => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
                'cpan_server_name'      => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
                'ts'                    => $FORM{'_ts'})) {
        &tareas_salida();
        lib_stdlog::print_err("[error] ", lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR), "\n");
        glib_html_03::print_json_result(0, "[error] ". lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR));
    }

    $artic_obj->{xml_data} = glib_fildir_03::read_file($artic_obj->{fullpath_xml});
    my $buff_xml_data   = lib_prontus::get_xml_data($artic_obj->{fullpath_xml});
    my %campos_xml = lib_prontus::getCamposXml($buff_xml_data);
    my $val_campo = $campos_xml{$nom_campo};
    my $dst_dir = $artic_obj->{'dst_asocfile'};
    my ($nom_arch, $dst_file);

    glib_fildir_03::check_dir($dst_dir);

    if ($val_campo ne '') {
        $nom_arch = $artic_obj->_get_nom_asocfile($real_path, $val_campo);
        $dst_file = "$dst_dir/$nom_arch";
        # lib_stdlog::print_err("nom_arch[$nom_arch]\n");
        File::Copy::move($archivo, $dst_file);

        $artic_obj->{xml_data} = lib_prontus::replace_in_xml($artic_obj->{xml_data}, $nom_campo, $nom_arch, 0);
    } else {
        # Nuevo archivo para el campo.
        $nom_arch = $artic_obj->_get_nom_asocfile($real_path, '');
        $dst_file = "$dst_dir/$nom_arch";
        # lib_stdlog::print_err("dst_file[$dst_file]\n");
        File::Copy::move($archivo, $dst_file);

        $artic_obj->{xml_data} = lib_prontus::replace_in_xml($artic_obj->{xml_data}, $nom_campo, $nom_arch, 0);
    }

    my $size = -s $dst_file;
    $artic_obj->{xml_data} = lib_prontus::replace_in_xml($artic_obj->{xml_data}, "$nom_campo.bytes", $size, 0);
    $artic_obj->{xml_data} = lib_prontus::replace_in_xml($artic_obj->{xml_data}, "$nom_campo.s3", '', 0);
    $artic_obj->{xml_data} = lib_prontus::replace_in_xml($artic_obj->{xml_data}, '_s3', 0, 0);
    $artic_obj->{xml_data} = lib_prontus::replace_in_xml($artic_obj->{xml_data}, "_modtime", time, 0);

    # actualizamos tamaño del artículo
    # este dato solo se puede obtener desde el xml
    my $s3_size = 0;
    if ($artic_obj->{xml_data} =~ /<_s3_size>(\d+)<\/_s3_size>/) {
        $s3_size = $1;
    }

    my ($disk_size, $imag_size, $asset_size, $media_size) = $artic_obj->get_disk_size();
    my $total_size = $artic_obj->{campos}->{'_s3_size'} + $disk_size;
    $artic_obj->update_art_size($total_size, $disk_size, $imag_size, $asset_size, $media_size);

    $artic_obj->_flush_xml();

    my ($bd, $msg) = lib_bd::conectar_prontus_bd();
    if (!ref($bd)) {
        &tareas_salida();
        glib_html_03::print_json_result(0, $msg);
    }
    $artic_obj->art_update_bd($bd);

    my $relpath = $dst_file;
    $relpath =~ s/$prontus_varglb::DIR_SERVER//sg;

    return ($nom_arch, $relpath, $size);
}

sub agrega_subtitle_artic {
    my $archivo = $FORM{'_archivo'};
    my $real_path = glib_cgi_05::real_paths('_archivo');
    my $nom_campo = lc $FORM{'_archivo_campo'};
    my $artic_obj;

    unless($artic_obj = Artic->new(
                'document_root'         => $prontus_varglb::DIR_SERVER,
                'prontus_id'            => $prontus_varglb::PRONTUS_ID,
                'public_server_name'    => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
                'cpan_server_name'      => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
                'ts'                    => $FORM{'_ts'})) {

        &tareas_salida();
        lib_stdlog::print_err("[error] ", lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR), "\n");
        glib_html_03::print_json_result(0, "[error] ". lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR));
    }

    $artic_obj->{xml_data} = glib_fildir_03::read_file($artic_obj->{fullpath_xml});
    my $buff_xml_data = $artic_obj->{xml_data};
    $buff_xml_data =~ s|</?_private>||g;
    $buff_xml_data =~ s|</?_public>||g;
    my %campos_xml = lib_prontus::getCamposXml($buff_xml_data);
    my $val_campo = $campos_xml{$nom_campo};
    my $dst_dir = $artic_obj->{'dst_multimedia'};
    my ($nom_arch, $dst_file);

    glib_fildir_03::check_dir($dst_dir);

    my $nom_campo_clean = $nom_campo;
    $nom_campo_clean =~ s/_subtitle//g;
    my $nom_arch_clean = "$nom_campo_clean$FORM{'_ts'}_subtitle.vtt";
    if ($val_campo ne '') {
        $nom_arch = "$nom_campo$FORM{'_ts'}.vtt";
        $dst_file = "$dst_dir/$nom_arch_clean";
        #lib_stdlog::print_err("archivo[$archivo] nom_arch[$nom_arch]\n");
        &File::Copy::move($archivo, $dst_file);

        $artic_obj->{xml_data} = lib_prontus::replace_in_xml($artic_obj->{xml_data}, $nom_campo, $nom_arch_clean, 0);
    } else {
        # Nuevo archivo para el campo.
        $nom_arch = "$nom_campo$FORM{'_ts'}.vtt";
        $dst_file = "$dst_dir/$nom_arch_clean";
        #lib_stdlog::print_err("dst_file[$dst_file]\n");
        &File::Copy::move($archivo, $dst_file);

        $artic_obj->{xml_data} = lib_prontus::replace_in_xml($artic_obj->{xml_data}, $nom_campo, $nom_arch_clean, 0);
    }

    $artic_obj->_flush_xml();

    my $size = -s $dst_file;

    my $relpath = $dst_file;
    $relpath =~ s/$prontus_varglb::DIR_SERVER//sg;

    # Actualizar JSON de media info.
    my $multimedia_nom_campo = $nom_campo_clean;
    my $json_file = "$dst_dir/$multimedia_nom_campo$FORM{'_ts'}.json";

    #lib_stdlog::print_err("json_file[$json_file]\n");

    if (-e $json_file) {
        my $buffer = glib_fildir_03::read_file($json_file);
        my $jsonObj = &JSON::from_json($buffer);
        $jsonObj->{'subtitle'} = $relpath;

        $buffer = &JSON::to_json($jsonObj);

        glib_fildir_03::write_file($json_file, $buffer);
    }

    return ($nom_arch, $relpath, $size);
}

sub check_artic_access {
    my $ts = $_[0];
    my $artic_obj;
    unless($artic_obj = Artic->new(
                'document_root'         => $prontus_varglb::DIR_SERVER,
                'prontus_id'            => $prontus_varglb::PRONTUS_ID,
                'public_server_name'    => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
                'cpan_server_name'      => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
                'ts'                    => $ts)) {

        &tareas_salida();
        lib_stdlog::print_err("[error] ", lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR), "\n");
        glib_html_03::print_json_result(0, "[error] ". lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR));
    }

    $artic_obj->get_xml_content();

    # chequea si usuario tiene acceso a este tipo de fid
    if (!lib_profile::check_profile_access('art_view_all')) {
        my %art_tipos = lib_helper::get_valid_art_types();
        if (!defined($art_tipos{$artic_obj->{xml_content}->{'_fid'}})) {
            &tareas_salida();
            glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('artic_access_denied', $artic_obj->{xml_content}->{'_fid'}));
        }
    }
}

sub tareas_salida {
    if ($LOCK ne '') {
        my ($status, $result, $data) = lib_waitlock::unlock_file($LOCK, $LOCKFH);
        if (!$status) {
            lib_stdlog::print_err(lib_lang::get_message($result). $data, "\n");
        }
    }
}

END {
    &tareas_salida();
}
