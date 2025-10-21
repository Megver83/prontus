#!/usr/bin/perl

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
    my $pathLibs = $Bin;
    unshift(@INC,$pathLibs);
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
use HTML::Entities;
use JSON;
use POSIX;
use Session;
use Time::Local;
use URI::Escape;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_html_03;
use glib_str_03;
use lib_artic;
use lib_bd;
use lib_cookies;
use lib_encodes;
use lib_friendly;
use lib_helper;
use lib_lang;
use lib_mam;
use lib_parser;
use lib_ports;
use lib_profile;
use lib_prontus;
use lib_tags;
use lib_tax;
use lib_urlf5;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

our %FORM = ();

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

    # reset hash de articulos
    %lib_prontus::ARTICS =();

    $FORM{'ts'}         = glib_cgi_05::param('quick-edit_ts');
    $FORM{'titular'}    = glib_cgi_05::param('quick-edit_titular');
    $FORM{'seccion1'}   = glib_cgi_05::param('quick-edit_seccion1');
    $FORM{'tema1'}      = glib_cgi_05::param('quick-edit_tema1');
    $FORM{'subtema1'}   = glib_cgi_05::param('quick-edit_subtema1');
    $FORM{'fechapub'}   = glib_cgi_05::param('quick-edit_fechapub');
    $FORM{'alta'}       = glib_cgi_05::param('quick-edit_alta');
    $FORM{'pub'}        = glib_cgi_05::param('quick-edit_fechapub');

    # cpan envia 0 cuando se quita taxonomia
    $FORM{'seccion1'}   = '' if ($FORM{'seccion1'} eq '0');
    $FORM{'tema1'}      = '' if ($FORM{'tema1'} eq '0');
    $FORM{'subtema1'}   = '' if ($FORM{'subtema1'} eq '0');

    my ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (!ref($BD)) {
        lib_stdlog::print_err("[$FORM{'ts'}][$prontus_varglb::PRONTUS_ID] ERROR: $msg_err_bd\n");
        glib_html_03::print_json_result(0, $msg_err_bd);
    }

    lib_tags::clear_tags_hash();

    my $ARTIC_OBJ;
    unless($ARTIC_OBJ = Artic->new('document_root'     => $prontus_varglb::DIR_SERVER,
                                   'prontus_id'        => $prontus_varglb::PRONTUS_ID,
                                   'public_server_name'=> $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
                                   'cpan_server_name'  => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
                                   'ts'                => $FORM{'ts'})
          ){
        lib_stdlog::print_err("[$FORM{'ts'}][$prontus_varglb::PRONTUS_ID][error] ", lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR), "\n");
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR));
    }

    # Se lee el archivo xml y se asigna contenido al objeto artic.
    $ARTIC_OBJ->{xml_data} = glib_fildir_03::read_file($ARTIC_OBJ->{fullpath_xml});
    # obtiene datos actuales del articulo.
    my %campos = lib_prontus::getCamposXml($ARTIC_OBJ->{xml_data}, '_seccion1,_tema1,_subtema1,_alta,_fid,_plt,_tags,_fechap,_horap,_fechae,_horae');

    # chequea si usuario tiene acceso a este tipo de fid
    if (!lib_profile::check_profile_access('art_view_all')) {
        my %art_tipos = lib_helper::get_valid_art_types();
        if (!defined($art_tipos{$campos{'_fid'}})) {
            glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('artic_access_denied', $campos{'_fid'}));
        }
    }

    my %ts_list;
    ($ts_list{'1'}, $ts_list{'2'}, $ts_list{'3'}) = &check_taxport2process_quick(\%campos);

    # Actualiza el titular del articulo.
    $ARTIC_OBJ->{xml_data} = lib_prontus::replace_in_xml($ARTIC_OBJ->{xml_data}, "_txt_titular", $FORM{'titular'}, 1);

    # Se actualiza la fecha de publicacion si corresponde.
    if ($FORM{'pub'} ne '') {
        ($FORM{'fechap'}, $FORM{'horap'}) = split(' ', $FORM{'pub'});

        my ($dd, $mm, $yy) = split('/', $FORM{'fechap'});

        $ARTIC_OBJ->{xml_data} = lib_prontus::replace_in_xml($ARTIC_OBJ->{xml_data}, "_fechap", "$yy$mm$dd", 0);
        $ARTIC_OBJ->{xml_data} = lib_prontus::replace_in_xml($ARTIC_OBJ->{xml_data}, "_horap", "$FORM{'horap'}", 0);
    }

    # La seccion no es vacía
    if ($FORM{'seccion1'} ne '') {
        my $nom_seccion = lib_tax::get_nom_seccion($BD, $FORM{'seccion1'});

        if ($nom_seccion) {
            # Se reemplaza por la nueva seccion.
            $ARTIC_OBJ->{xml_data} = lib_prontus::replace_in_xml($ARTIC_OBJ->{xml_data}, "_seccion1", $FORM{'seccion1'}, 0);
            $ARTIC_OBJ->{xml_data} = lib_prontus::replace_in_xml($ARTIC_OBJ->{xml_data}, "_nom_seccion1", $nom_seccion, 0);

            # El tema no es vacío
            if ($FORM{'tema1'} ne '') {
                my $nom_tema = lib_tax::get_nom_tema($BD, $FORM{'tema1'});

                if ($nom_tema) {
                    # Se reemplaza por el nuevo tema.
                    $ARTIC_OBJ->{xml_data} = lib_prontus::replace_in_xml($ARTIC_OBJ->{xml_data}, "_tema1", $FORM{'tema1'}, 0);
                    $ARTIC_OBJ->{xml_data} = lib_prontus::replace_in_xml($ARTIC_OBJ->{xml_data}, "_nom_tema1", $nom_tema, 0);

                    # subtema no es vacío
                    if ($FORM{'subtema1'} ne '') {
                        my $nom_subtema = lib_tax::get_nom_subtema($BD, $FORM{'subtema1'});

                        if ($nom_subtema) {
                            # Se reemplaza por el nuevo subtema.
                            $ARTIC_OBJ->{xml_data} = lib_prontus::replace_in_xml($ARTIC_OBJ->{xml_data}, "_subtema1", $FORM{'subtema1'}, 0);
                            $ARTIC_OBJ->{xml_data} = lib_prontus::replace_in_xml($ARTIC_OBJ->{xml_data}, "_nom_subtema1", $nom_subtema, 0);
                        }
                    } else {
                        $ARTIC_OBJ->{xml_data} = lib_prontus::replace_in_xml($ARTIC_OBJ->{xml_data}, "_subtema1", '', 0);
                        $ARTIC_OBJ->{xml_data} = lib_prontus::replace_in_xml($ARTIC_OBJ->{xml_data}, "_nom_subtema1", '', 0);
                    }
                }

            } else {
                $ARTIC_OBJ->{xml_data} = lib_prontus::replace_in_xml($ARTIC_OBJ->{xml_data}, "_tema1", '', 0);
                $ARTIC_OBJ->{xml_data} = lib_prontus::replace_in_xml($ARTIC_OBJ->{xml_data}, "_nom_tema1", '', 0);
            }
        }
    } else {
        # seccion vacia, se quita tema y subtema
        $ARTIC_OBJ->{xml_data} = lib_prontus::replace_in_xml($ARTIC_OBJ->{xml_data}, "_seccion1", '', 0);
        $ARTIC_OBJ->{xml_data} = lib_prontus::replace_in_xml($ARTIC_OBJ->{xml_data}, "_nom_seccion1", '', 0);
        $ARTIC_OBJ->{xml_data} = lib_prontus::replace_in_xml($ARTIC_OBJ->{xml_data}, "_tema1", '', 0);
        $ARTIC_OBJ->{xml_data} = lib_prontus::replace_in_xml($ARTIC_OBJ->{xml_data}, "_nom_tema1", '', 0);
        $ARTIC_OBJ->{xml_data} = lib_prontus::replace_in_xml($ARTIC_OBJ->{xml_data}, "_subtema1", '', 0);
        $ARTIC_OBJ->{xml_data} = lib_prontus::replace_in_xml($ARTIC_OBJ->{xml_data}, "_nom_subtema1", '', 0);
    }

    # Se actualiza alta en xml.
    if ($FORM{'alta'} ne $campos{'_alta'}) {
        $ARTIC_OBJ->{xml_data} = lib_prontus::replace_in_xml($ARTIC_OBJ->{xml_data}, "_alta", $FORM{'alta'}, 0);
    }

    my $regenerar_procesos = 1;

    if ($FORM{'alta'} eq '' && ($campos{'_alta'} eq '')) {
        $regenerar_procesos = 0;
    }

    my $pathnice = lib_utils::get_path_nice();
    $pathnice = "$pathnice -n19 " if ($pathnice);

    my $fullpath_artic = $ARTIC_OBJ->get_fullpath_artic($campos{'_plt'});

    my $rutaScript = "$prontus_varglb::DIR_SERVER/$prontus_varglb::DIR_CGI_CPAN";

    # Escribe el nuevo XML en disco.
    $ARTIC_OBJ->_flush_xml();

    # Se fuerza a que se vuelva a cargar el XML del artículo. La función get_xml_content si encuentra vacío este hash, lo carga
    # con los datos del xml del articulo.
    %{$ARTIC_OBJ->{xml_content}} = ();

    # Actualiza la tabla de articulos con los cambios hechos.
    $ARTIC_OBJ->art_update_bd($BD);

    # articulo queda disponible en hash para su uso en lib_custom
    $lib_prontus::ARTICS{$prontus_varglb::PRONTUS_ID}{$ARTIC_OBJ->{ts}} = $ARTIC_OBJ;

    # Las vistas se deben generar solo si el articulo tiene alta.
    if ($FORM{'alta'} eq '1') {
        # Generar vista principal.
        unless($ARTIC_OBJ->generar_vista_art('')) {
            lib_stdlog::print_err("[$FORM{'ts'}][$prontus_varglb::PRONTUS_ID][error] " .lib_lang::get_message('artic_error_creating_main_view')." $Artic::ERR\n");
            glib_html_03::print_json_result(0, "[$FORM{'ts'}][$prontus_varglb::PRONTUS_ID][error] ". lib_lang::get_message('artic_error_creating_main_view') . " $Artic::ERR");
        }

        # Generar vistas secundarias (a partir del xml)
        foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
            unless($ARTIC_OBJ->generar_vista_art($mv)) {
                lib_stdlog::print_err("[$FORM{'ts'}][$prontus_varglb::PRONTUS_ID][error] ". lib_lang::get_message('artic_error_creating_views') ." $Artic::ERR\n");
            }
        }

        # Parsear plantillas paralelas.
        foreach my $plt_paralela (@{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$campos{'_fid'}}{'plt'}}) {
            unless($ARTIC_OBJ->generar_vista_art('', $plt_paralela, 1)) {
                lib_stdlog::print_err("[$FORM{'ts'}][$prontus_varglb::PRONTUS_ID][error] ". lib_lang::get_message('artic_error_creating_parallel_views') ." $Artic::ERR\n");
            }
        }
    } else {
        # Si el articulo queda sin alta, se deben eliminar las vistas.
        my $fullpath_vista_pagpar = $fullpath_artic; #TODO

        foreach my $plt_paralela (@{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$campos{'_fid'}}{'plt'}}) {
            $plt_paralela =~ /(.*?)\.(\w+)$/;
            my $nom_plt     = $1;
            my $ext_plt     = $2;

            $fullpath_vista_pagpar =~ s/\/pags(-.+)?\/($ARTIC_OBJ->{ts})\.(\w+)$/\/pagspar$1\/$2\_$nom_plt.$ext_plt/;

            unlink $fullpath_vista_pagpar if (-f $fullpath_vista_pagpar);
        }

        unlink $fullpath_artic if (-f $fullpath_artic);

        foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
            my $fullpath_vista = $ARTIC_OBJ->get_fullpath_artic($campos{'_plt'}, $mv);
            $fullpath_vista_pagpar = $fullpath_vista;

            unlink $fullpath_vista if (-f $fullpath_vista);

            foreach my $plt_paralela (@{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$campos{'_fid'}}{'plt_paralela'}}) {
                $plt_paralela =~ /(.*?)\.(\w+)$/;
                my $nom_plt     = $1;
                my $ext_plt     = $2;

                $fullpath_vista_pagpar =~ s/\/pags(-.+)?\/($ARTIC_OBJ->{ts})\.(\w+)$/\/pagspar$1\/$2\_$nom_plt.$ext_plt/;
                unlink $fullpath_vista_pagpar if (-f $fullpath_vista_pagpar);
            }
        }
    }

    # Regenerar portadas asociadas al articulo.
    lib_artic::regen_ports($fullpath_artic);

    # Regenerar relacionados.
    &regen_relac(\%campos, $FORM{'ts'}, $ARTIC_OBJ->{dst_pags}, $BD);

    # TODO: regenerar relacionados por tags

    # DAM
    lib_prontus::call_dam2save($fullpath_artic);

    # sitemap pags
    lib_prontus::call_sitemap($ARTIC_OBJ->{ts});

    # Dropbox.
    lib_prontus::call_dropbox_backup("art;".$ARTIC_OBJ->{ts}.";". $campos{'_seccion1'}.";". $campos{'_tema1'}.";".$campos{'_subtema1'});

    my $filtro_fid = $campos{'_fid'};

    if ($regenerar_procesos && !($campos{'_seccion1'} || $campos{'_seccion2'} || $campos{'_seccion3'})) {
        my $param_especif_taxport = $campos{'_fid'} . '///';
        lib_prontus::call_list_regen($param_especif_taxport);
    }

    # Actualiza friendly v5.
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
        # guardamos el titular friendly v5 en la base de datos
        $ARTIC_OBJ->genera_friendly_v5($BD) || glib_html_03::print_json_result(0, $Artic::ERR);
    }

    # Presentar informacion.
    my %data = &get_artic_data_quick($ARTIC_OBJ, $BD);
    my $response;

    $response->{'status'} = 1;
    $response->{'msg'} = '';
    $response->{'data'} = \%data;

    # no se termina el script aqui, ya que se deben ejecutar procesos
    glib_html_03::print_json_result_hash($response, 0);

    # solo para nginx, cierra el stdout para liberar al navegador de esperar la respuesta
    if (defined($ENV{'SERVER_SOFTWARE'}) && $ENV{'SERVER_SOFTWARE'} =~ /nginx/) {
        close STDOUT;
        # espera unos segundos antes de lanzar los postprocesos para permitir al usuario recargar la ficha o cambiar de pagina mas rapido
        sleep 4;
    }

    # Se regenera solo la tripleta 1 de la taxonomia, que fue la que cambió.
    # Tripleta 1
    if ($regenerar_procesos && $campos{'_seccion1'}) {
        my $xml_id_seccion = $campos{'_seccion1'};
        my $xml_id_tema = $campos{'_tema1'};
        my $xml_id_subtema = $campos{'_subtema1'};

        my $id_seccion = $FORM{'seccion1'};
        my $id_tema = $FORM{'tema1'};
        my $id_subtema =  $FORM{'subtema1'};

        # La sección que viene por POST es distinta a la que está guardada en el XML.
        if ($xml_id_seccion ne $id_seccion && $id_seccion ne '') {
            # Se actualiza tax/list para la seccion que viene por POST
            my $param_especif_taxport = $filtro_fid. '/' . $id_seccion. '/' . $id_tema. '/' . $id_subtema;
            lib_prontus::call_taxports_regen($param_especif_taxport, $ts_list{'1'});

            $param_especif_taxport = $campos{'_fid'}. '/' . $id_seccion. '/' . $id_tema. '/' . $id_subtema;
            lib_prontus::call_list_regen($param_especif_taxport);
            # Se actualiza tax/list para la seccion que estaba en el XML (antigua).
            if ($xml_id_seccion ne '') {
                my $param_especif_taxport = $filtro_fid. '/' . $xml_id_seccion. '/' . $xml_id_tema. '/' . $xml_id_subtema;
                lib_prontus::call_taxports_regen($param_especif_taxport, $ts_list{'1'});

                $param_especif_taxport = $campos{'_fid'}. '/' . $xml_id_seccion. '/' . $xml_id_tema. '/' . $xml_id_subtema;
                lib_prontus::call_list_regen($param_especif_taxport);
            }
        } elsif ($xml_id_seccion eq $id_seccion) { # lo que viene es igual a lo que está, se actualiza tax/list.
            my $param_especif_taxport = $filtro_fid. '/' . $id_seccion. '/' . $id_tema. '/' . $id_subtema;
            lib_prontus::call_taxports_regen($param_especif_taxport, $ts_list{'1'});

            $param_especif_taxport = $campos{'_fid'}. '/' . $id_seccion. '/' . $id_tema. '/' . $id_subtema;
            lib_prontus::call_list_regen($param_especif_taxport);
        }

        # El tema que viene por POST es distinto al que está guardado en el XML.
        if ($xml_id_tema ne $id_tema && $id_tema ne '' && $xml_id_tema ne '') {
            my $param_especif_taxport = $filtro_fid. '/' . $xml_id_seccion. '/' . $xml_id_tema. '/' . $xml_id_subtema;
            lib_prontus::call_taxports_regen($param_especif_taxport, $ts_list{'1'});

            $param_especif_taxport = $campos{'_fid'}. '/' . $xml_id_seccion. '/' . $xml_id_tema. '/' . $xml_id_subtema;
            lib_prontus::call_list_regen($param_especif_taxport);
        }

        if ($xml_id_subtema ne $id_subtema && $xml_id_subtema ne '' && $id_subtema ne '') { # si cambia la seccion, generar la nueva y la anterior.
            my $param_especif_taxport = $filtro_fid. '/' . $xml_id_seccion. '/' . $xml_id_tema. '/' . $xml_id_subtema;
            lib_prontus::call_taxports_regen($param_especif_taxport, $ts_list{'1'});

            $param_especif_taxport = $campos{'_fid'}. '/' . $xml_id_seccion. '/' . $xml_id_tema. '/' . $xml_id_subtema;
            lib_prontus::call_list_regen($param_especif_taxport);
        }
    } else {
        my $xml_id_seccion = $campos{'_seccion1'};
        my $xml_id_tema = $campos{'_tema1'};
        my $xml_id_subtema = $campos{'_subtema1'};

        if ($xml_id_seccion ne '') {
            # Se actualiza la seccion, tema, subtema antiguos.
            my $param_especif_taxport = $filtro_fid. '/' . $xml_id_seccion. '/' . $xml_id_tema. '/' . $xml_id_subtema;
            lib_prontus::call_taxports_regen($param_especif_taxport, $ts_list{'1'});

            $param_especif_taxport = $campos{'_fid'}. '/' . $xml_id_seccion. '/' . $xml_id_tema. '/' . $xml_id_subtema;
            lib_prontus::call_list_regen($param_especif_taxport);
        }
    }

    # Regenerar tagonomicas
    if ($regenerar_procesos && $campos{'_tags'}) {
        my $tags_id = $campos{'_tags'};
        $tags_id =~ s/\,/\//g;
        my $param_especif_tagonomicas = $tags_id;
        $param_especif_tagonomicas .= " $filtro_fid" if ($filtro_fid);
        lib_prontus::call_tagonomicas_regen($param_especif_tagonomicas);
    }

    # Post procesos.
    $ARTIC_OBJ->exec_post_proceso_art($fullpath_artic, 0);
}

sub get_artic_data_quick {
    my ($ARTIC_OBJ, $BD) = @_;
    my %campos_xml = $ARTIC_OBJ->get_xml_content();
    my $titulo     = $campos_xml{'_txt_titular'};
    my $corrupto   = 0;
    my $corrupto_msg = '';
    my $corrupto_num = '';
    my $editable   = 1;

    if (!-f $ARTIC_OBJ->{'fullpath_xml'} ) {
        $corrupto = 1;
        $corrupto_msg = lib_lang::get_message('global_no_xml_file');
        $corrupto_num = 0;
    } else {
        my ($status, $msg) = &check_fid_status($campos_xml{'_fid'}, $campos_xml{'_plt'});

        if ($status > 1) {
            $corrupto = 1;
            $corrupto_num = $status;
            $corrupto_msg = $msg;
        }
    }

    $titulo = lib_prontus::get_minitext_value($titulo);
    $titulo = lib_encodes::escape_xml($titulo);

    $campos_xml{'_plt'} =~ /(\.\w+$)/;
    my $extension = $1;

    my $artic_url = $ARTIC_OBJ->get_rel_path_artic($campos_xml{'_plt'});
    my $ts = $ARTIC_OBJ->{ts};
    my $edit_url = "/$prontus_varglb::DIR_CGI_CPAN/prontus_art_ficha.cgi?_ts=$ts&_prontus_id=$prontus_varglb::PRONTUS_ID";

    $campos_xml{'_nom_seccion1'} = lib_tax::get_nom_seccion($BD, $campos_xml{'_seccion1'});
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
        # Arma friendly url
        my %artic_data = (
            'fid' => $campos_xml{'_fid'},
            'url' => $campos_xml{'_url'},
            'ts' => $ARTIC_OBJ->{ts},
            'prontus_id'  => $ARTIC_OBJ->{prontus_id},
            'mv' => '',
            'ext' => lib_utils::get_file_extension($campos_xml{'_plt'})
        );
        $artic_url = lib_prontus::parse_filef('%%_fileurl%%', \%artic_data);
    }

    my $public_server_name = '';
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USAR_PUBLIC_SERVER_NAME_VER_ARTIC'} eq 'SI') {
        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'} !~/^http/i) {
            $public_server_name = 'http://' . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'};
        }

        $artic_url = $public_server_name . $artic_url;
    }

    $campos_xml{'_nom_seccion1'} = "Sin sección" if ($campos_xml{'_nom_seccion1'} eq "");

    my $expiracion = "";

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CONTROL_FECHA'} eq 'SI') {
        if (($campos_xml{'_fechae'}) && ($campos_xml{'_fechae'} ne '9' x 8)) {
            if ($campos_xml{'_horae'} =~ /(\d\d)(\d\d)/) {
                $campos_xml{'_horae'} = $1 . ':' . $2;
            } else {
                $campos_xml{'_horae'} = '00:00';
            }
            $expiracion = glib_hrfec_03::des_normaliza_fecha($campos_xml{'_fechap'}) . ' ' . $campos_xml{'_horae'};
        }
    }

    my $art_forbidden = 1;    # prohibido
    # Periodista o Editor
    if (!lib_profile::check_profile_access('art_view_all')) {
        if (defined($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ARTUSERS'}{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}}{$campos_xml{'_fid'}})) {
            # habilitado (no esta prohibido)
            $art_forbidden = 0;
        }
    } else {
        # habilitado (no esta prohibido)
        $art_forbidden = 0;
    }

    # Ver si corresponde poner link para editar o no.
    # Si el articulo es de otro usuario <> ''
    if (  ($campos_xml{'_users_id'} ne '')
        &&($campos_xml{'_users_id'} ne $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'})
        &&!lib_profile::check_profile_access('art_edit_others')) {
        $editable = 0;
    }

    my $nom_seccion = '';

    # indica si el articulo es publicable segun su fecha de expiracion (si es que tiene);
    my $st_pub = lib_artic::get_potencialpub($campos_xml{'_alta'}, $campos_xml{'_fechap'}, $campos_xml{'_horap'}, $campos_xml{'_fechae'}, $campos_xml{'_horae'});
    $nom_seccion = lib_tax::get_nom_seccion($BD, $campos_xml{'_seccion1'}) if ($campos_xml{'_seccion1'});

    my %data = ('titular'       => $titulo,
                'fechapub'      => glib_hrfec_03::des_normaliza_fecha($campos_xml{'_fechap'}) . ' ' . $campos_xml{'_horap'},
                'fechaexp'      => $expiracion,
                'ts'            => $ts,
                'id'            => int($ts),
                'fid'           => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$campos_xml{'_fid'}}{'label'},
                'fidplt'        => $campos_xml{'_fid'},
                'nom_seccion'   => $nom_seccion,
                'id_seccion'    => int($campos_xml{'_seccion1'}),
                'id_tema'       => int($campos_xml{'_tema1'}),
                'id_subtema'    => int($campos_xml{'_subtema1'}),
                'alta'          => int($campos_xml{'_alta'}),
                'art_url'       => $artic_url,
                'edit_url'      => $edit_url,
                'corrupto'      => $corrupto,
                'corrupto_num'  => $corrupto_num,
                'corrupto_msg'  => $corrupto_msg,
                'st_pub'        => $st_pub,
                'editable'      => $editable
               );

    $data{'autor'} = $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$campos_xml{'_users_id'}}{'USERS_NOM'};

    my $path_artic = $ARTIC_OBJ->get_fullpath_artic($campos_xml{'_plt'});
    if (!-f $path_artic) {
        $data{'ult_modif'} = "";
    } else {
        my $modtime = (stat($path_artic))[9];
        $data{'ult_modif'} = glib_hrfec_03::time2ts($modtime);
    }

    if (lib_prontus::check_fotos_from_ts($ts, $ARTIC_OBJ->{xml_data})) {
        $data{'tiene_fotos'} = 1;
    } else {
        $data{'tiene_fotos'} = 0;
    }

    return %data;
}

sub check_taxport2process_quick {
    my %campos_old = %{$_[0]};
    my ($ts1, $ts2, $ts3) = ('', '', '', '');
    my $ts = $FORM{'ts'};
    my ($fechap, $horap) = split(' ', $FORM{'fechapub'});
    $fechap =~ s/(\d{2})\/(\d{2})\/(\d{4})/$3$2$1/;

    # En este caso no hacemos nada, porque no se regenerarán las taxport
    return ('', '', '') if ($FORM{'alta'} eq '');

    # tampoco regenera taxports si no genera vista. El fid no cambia con el guardado
    return ('', '', '') if (!lib_helper::can_have_view($campos_old{'_fid'}));

    # En este caso no hacemos nada, porque no se regenerarán las taxport
    if ($FORM{'alta'} eq '' && $campos_old{'_alta'} eq '') {
        lib_stdlog::print_err("[taxport2process]" . lib_lang::get_message('artic_tax_no_alta')."\n");
        return ($ts, $ts, $ts);
    }

    # En este caso, regeneraremos todo, por la complejidad de saber si hubo cambio o no
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXPORT_ORDEN_TIPO'} eq 'TITULAR') {
        lib_stdlog::print_err("[taxport2process]" . lib_lang::get_message('artic_tax_title_order')."\n");
        return ('', '', '');
    }

    # Primero chequeamos el alta: Si hubo cambio de alta se regenera todo
    if ($FORM{'alta'} ne $campos_old{'_alta'}) {
        lib_stdlog::print_err("[taxport2process]" . lib_lang::get_message('artic_tax_change_alta')."\n");
        return ('', '', '');
    }

    # Segundo la fecha/hora de Publicacion.
    if ($campos_old{'_fechap'} ne $fechap || $campos_old{'_horap'} ne $horap) {
        lib_stdlog::print_err("[taxport2process]" . lib_lang::get_message('artic_tax_change_publish_date')."\n");
        return ('', '', '');
    }

    # Seguimos con las taxonomias: Primera tripleta

    if($campos_old{'_seccion1'} eq $FORM{'seccion1'} && $campos_old{'_tema1'} eq $FORM{'tema1'} && $campos_old{'_subtema1'} eq $FORM{'subtema1'}) {
        $ts1 = $ts;
    }

    lib_stdlog::print_err("[taxport2process]" . lib_lang::get_message('artic_tax_no_regen_all')." [$ts1, $ts2, $ts3]\n");
    return ($ts1, $ts2, $ts3);
}

sub regen_relac {
    return if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXONOMIA_NIVELES'} == 0);

    my ($campos_ref, $ts, $dst_pags, $BD) = @_;

    my %campos = %{$campos_ref};
    my ($s, $t, $st) = ($FORM{'seccion1'}, $FORM{'tema1'}, $FORM{'subtema1'});

    # Si el articulo tenía s/t/st hay que regenerar los relacionados para que no aparezca.
    if ($campos{'_seccion1'} && !$s) {
        $s = $campos{'_seccion1'};
    }

    if ($campos{'_tema1'} && !$t) {
        $t = $campos{'_tema1'};
    }

    if ($campos{'_subtema1'} && !$st) {
        $st = $campos{'_subtema1'};
    }

    if ($s) {
        lib_tax::generar_relacionados($s, $t, $st, $BD, '');

        # Ahora parsea articulos relacionados para MVs
        foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
            lib_tax::generar_relacionados($s, $t, $st, $BD, $mv);
        }
    }

}

sub check_fid_status {
    my ($fid, $plt) = @_;

    if ($fid eq '') {
        return (3, lib_lang::get_message('artic_error_no_fid'));
    }

    if ($plt eq '' && lib_helper::can_have_view($fid)) {
        return (4, lib_lang::get_message('artic_error_no_template'));
    }

    return (1, '');
}
