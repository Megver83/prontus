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
    my $pathLibsProntus = $Bin;
    unshift(@INC, $pathLibsProntus);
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
use lib_bd;
use lib_cookies;
use lib_encodes;
use lib_lang;
use lib_parser;
use lib_ports;
use lib_profile;
use lib_prontus;
use lib_quota;
use lib_tags;
use lib_tax;
use lib_urlf5;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

our %FORM = ();
our $REL_SEC = '';
our $DST_SEC = '';
our $DST_TSEC = '';
our $DST_XML = '';

main: {
    lib_utils::setUp();
    glib_cgi_05::new();

    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');
    $FORM{'_port'}  = glib_cgi_05::param('_port');
    $FORM{'_edic'}  = glib_cgi_05::param('_edic');
    $FORM{'_vista'} = glib_cgi_05::param('_vista');

    my $msg_load = lib_utils::load_config_by_id($FORM{'_prontus_id'});
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # user check
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    # Permiso de acceso
    if (!lib_profile::check_profile_access('ports')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_function_unavailable'));
    }

    &set_dirs_preview();

    my $ts_preview;

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CONTROL_FECHA'} eq 'SI') {
        $FORM{'_fecha_preview'} = glib_cgi_05::param('_fecha_preview');
        $FORM{'_hora_preview'} = glib_cgi_05::param('_hora_preview');
        $ts_preview = &get_ts_preview($FORM{'_fecha_preview'}, $FORM{'_hora_preview'});
    }

    my $dst_location = $REL_SEC . "/preview_$FORM{'_port'}";
    $dst_location =~ s/\/port\//\/port-$FORM{'_vista'}\// if ($FORM{'_vista'});

    # Verificar si la portada tiene un pre-proceso, ya que este detiene la generación de la portada y el preview.
    my ($no_procesar, $preproc) = lib_ports::check_port_no_procesar("$DST_TSEC/$FORM{'_port'}", $FORM{'_vista'});

    unlink "$prontus_varglb::DIR_SERVER$dst_location";    # borra preview antes de generarlo.

    lib_tags::clear_tags_hash();

    my $totartics = &captura_area_orden();

    if ($no_procesar == 1) {
        # Si la portada tiene un pre-proceso, hace que no se ejecute en segundo plano para evitar carrera critica.
        $lib_ports::PREPROC_NO_BG = 1;

        # Escribe XML de preview antes para poder ser leido por el pre-proceso.
        my $resp = lib_ports::write_xml_port("$DST_SEC/preview_$FORM{'_port'}", lib_ports::generar_rows_xml_port($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CONTROL_FECHA'}, $FORM{'_port'}));
    }

    lib_ports::make_portada("$DST_SEC/preview_$FORM{'_port'}", $DST_TSEC . "/$FORM{'_port'}", $prontus_varglb::DIR_SERVER, $prontus_varglb::PRONTUS_ID, $FORM{'_vista'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'}, $FORM{'_edic'}, '1',  $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CONTROL_FECHA'}, $ts_preview);

    my $random = glib_str_03::random_string(10);

    # Permite previsualizar portada en un arch. contenedor, en caso de estar definido, por ejemplo:
    # PORT_PLTS = '_p_footer.php()()(inicio.php)'
    my $nomport = $FORM{'_port'};
    my $conta   = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS_PREVIEW'}{$nomport};

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS_PREVIEW'}{$FORM{'_port'}} ne '') {
        my $nom_dir_containers = 'preview_containers';
        $nom_dir_containers .= "-$FORM{'_vista'}" if ($FORM{'_vista'});
        my $file_container = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/stat/$nom_dir_containers/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS_PREVIEW'}{$FORM{'_port'}}";

        if (-f $file_container) {
            $dst_location = lib_utils::remove_front_string($file_container, $prontus_varglb::DIR_SERVER);
        }
    }

    if (-s "$prontus_varglb::DIR_SERVER$dst_location") {
        glib_html_03::print_json_result(1, $dst_location . "?filler=$random");
    } else {
        glib_html_03::print_json_result(0, lib_lang::get_message('port_preview_view_missing'));
    }
}

sub set_dirs_preview {
    # Directorio de Portadas existentes
    $DST_SEC = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_EDIC . "/$FORM{'_edic'}" . $prontus_varglb::DIR_PORT;

    # Directorio de destino de los xml de port
    $DST_XML = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_EDIC . "/$FORM{'_edic'}" . '/xml';

    # Path absoluto al dir. donde residen los templates de portadas.
    $DST_TSEC = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'} . $prontus_varglb::DIR_EDIC . $prontus_varglb::DIR_NROEDIC . $prontus_varglb::DIR_PORT;

    # Path relativo (al sitio) hacia directorio de ubicacion de las portadas publicadas.
    $REL_SEC = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_EDIC . "/$FORM{'_edic'}" . $prontus_varglb::DIR_PORT;

    # Chequea la existencia de los directorios.
    if (!(glib_fildir_03::check_dir($DST_SEC))) { return 0; }
    if (!(glib_fildir_03::check_dir($DST_XML))) { return 0; }
    # lib_stdlog::print_err("paso3[$DST_XML]\n");
    if (!(glib_fildir_03::check_dir($DST_TSEC))) { return 0; }
    if (!(glib_fildir_03::check_dir($REL_SEC))) { return 0; }
    # lib_stdlog::print_err("paso4\n");

    return 1;
}

sub get_ts_preview {
    my ($fecha_preview) = $_[0];
    my ($hora_preview) = $_[1];

    if ($fecha_preview =~ /^\d{2}\/\d{2}\/\d{4}$/) {
        my $fprev_iso = glib_hrfec_03::normaliza_fecha($fecha_preview);
        my $hhmm_prev;
        if ($hora_preview =~ /^(\d\d):(\d\d)$/) {
            $hhmm_prev = $1 . $2 . '00';
        } else {
            $hhmm_prev = '000000';
        }
        my $ts_preview = "$fprev_iso$hhmm_prev";
        return $ts_preview;
    } else {
        glib_html_03::print_json_result(0, lib_lang::get_message('port_preview_invalid_date')) if ($fecha_preview ne '');
    }
}

sub captura_area_orden {
    # Recopila areas, prioridades e identificadores de articulos a insertar
    # en la portada (AREA_id,ORDEN_id). id es el nombre del archivo del articulo con extension y sin path.
    %lib_ports::AREA = ();
    %lib_ports::ORDEN = ();
    %lib_ports::VB = ();

    my $port = $FORM{'_port'};
    my $prontus = $prontus_varglb::PRONTUS_ID;

    my @campos    = glib_cgi_05::param();
    my $totartics = 0;
    foreach my $cod (@campos) {
        if ($cod =~ m/^_area_(\d{14})/) {
            my $ts = $1;
            $lib_ports::AREA{$prontus}{$port}{$ts} = &glib_cgi_05::param($cod);      # Asocia area a id del articulo.
            $lib_ports::ORDEN{$prontus}{$port}{$ts} = &glib_cgi_05::param("_orden_$ts"); # Asocia prioridad correspondiente.
            $lib_ports::VB{$prontus}{$port}{$ts} = &glib_cgi_05::param("_vb_$ts");
            my $is_corrupt = glib_cgi_05::param("_corrupt_$ts"); # '1' | ''

            # Si no se especifica area o prioridad, los articulos no se publican en la portada
            if ( ($lib_ports::ORDEN{$prontus}{$port}{$ts} eq '') || ($lib_ports::ORDEN{$prontus}{$port}{$ts} eq '0')
                    || ($lib_ports::AREA{$prontus}{$port}{$ts} eq '') || ($lib_ports::AREA{$prontus}{$port}{$ts} eq '0') || ($is_corrupt == 1)) {
                $lib_ports::AREA{$prontus}{$port}{$ts} = '';
                $lib_ports::ORDEN{$prontus}{$port}{$ts} = '';
                $lib_ports::VB{$prontus}{$port}{$ts} = '';
            }

            # lib_stdlog::print_err("ts[$ts] area[$lib_ports::AREA{$prontus}{$port}{$ts}] orden[$lib_ports::ORDEN{$prontus}{$port}{$ts}]\n");
            # Validar que para areas y prioridades se especifiquen solo digitos.
            if ( ($lib_ports::AREA{$prontus}{$port}{$ts} !~ /^[0-9]+$/) || ($lib_ports::ORDEN{$prontus}{$port}{$ts} !~ /^[0-9]+$/) ) {
                $lib_ports::AREA{$prontus}{$port}{$ts} = '';
                $lib_ports::ORDEN{$prontus}{$port}{$ts} = '';
            }

            $totartics++ if($lib_ports::AREA{$prontus}{$port}{$ts});
        }
    }
    return $totartics;
}
