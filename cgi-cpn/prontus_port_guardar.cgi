#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ---------------------------------------------------------------

# ---------------------------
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
use lib_waitlock;
use prontus_auth;
##/libs##

our %FORM = ();
our $DST_SEC = '';
our $DIR_TEMPLATE = '';
our $DST_XML = '';

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();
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

    # Permiso de acceso
    if (!lib_profile::check_profile_access('ports')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_function_unavailable'));
    }

    # Validar quota
    my $msg_err_quota = lib_quota::check_quota_suficiente();
    glib_html_03::print_json_result(0, $msg_err_quota) if ($msg_err_quota);

    # nombre de la vista a previsualizar, o nada.
    $FORM{'_vista'} = glib_cgi_05::param('_vista');
    if ($FORM{'_vista'} !~ /^\w+$/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('port_guardar_invalid_view')) if ($FORM{'_vista'} ne '');
    }

    # Edicion
    $FORM{'_edic'} = glib_cgi_05::param('_edic');
    if ($FORM{'_edic'} eq '') {
        $FORM{'_edic'} = $prontus_varglb::DIR_BASEEDIC;
        $FORM{'_edic'} =~ s/^\///;
    } else {
        if ($FORM{'_edic'} ne 'base' and $FORM{'_edic'} !~ /^\d{4}_\d{2}_\d{2}_\d+$/) {
            glib_html_03::print_json_result(0, lib_lang::get_message('port_guardar_invalid_edition'));
        }
    }

    # Publicar o no la portada. Al no publicar no se guardan los htmls.
    $FORM{'_no_write'} = glib_cgi_05::param('_no_write');

    if ($FORM{'_no_write'} eq '') {
        $FORM{'_no_write'} = 0;
    }

    # Arch. de tpl. de portada. , con extension y sin path. (El Nombre del archivo correspondiente a la portada publicada es el mismo)
    $FORM{'_port'} = glib_cgi_05::param('_port');
    if ($FORM{'_port'} !~ /^[\w\-]+\.\w+$/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('port_guardar_invalid_homepage'));
    }

    # Arma dirs de trabajo
    if (!&set_dirs_save()) {
        glib_html_03::print_json_result(0, lib_lang::get_message('port_guardar_error_composing_dirs'));
    }

    lib_stdlog::print_err("[". glib_hrfec_03::get_dtime_pack4()."][$prontus_varglb::USERS_USR][Save][$FORM{'_port'}]\n");
    my @campos    = glib_cgi_05::param();
    foreach my $campo (sort @campos) {
        lib_stdlog::print_err("[$campo => $glib_cgi_05::FORM{$campo}]\n");
    }

    my $xml_path = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_EDIC . "/$FORM{'_edic'}/xml/$FORM{'_port'}";
    $xml_path =~ s/\.\w+$/\.xml/;

    my $lock = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_LOCKS'}/$FORM{'_port'}";
    $lock =~ s/\.\w+$//;
    $lock = "$lock.mutex";

    my ($status, $fh, $data) = lib_waitlock::lock_file($lock);
    if (!$status) {
        glib_html_03::print_json_result(0, lib_lang::get_message($fh). $data);
    }

    lib_tags::clear_tags_hash();

    # Area y orden
    my $totartics = &procesa_articulos_portada();

    # Primero para la vista por defecto (o sea, sin vista)
    my $mv = '';
    lib_ports::make_portada("$DST_SEC/$FORM{'_port'}", $DIR_TEMPLATE . "/$FORM{'_port'}", $prontus_varglb::DIR_SERVER, $prontus_varglb::PRONTUS_ID, $mv, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'}, $FORM{'_edic'}, '', $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CONTROL_FECHA'}, '', $FORM{'_no_write'});

    # xml leido y escrito no necesita lock
    my $result;
    ($status, $result, $data) = lib_waitlock::unlock_file($lock, $fh);
    if (!$status) {
        glib_html_03::print_json_result(0, lib_lang::get_message($result). $data);
    }

    # Ahora proceso multivistas
    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        lib_ports::make_portada("$DST_SEC/$FORM{'_port'}", $DIR_TEMPLATE . "/$FORM{'_port'}", $prontus_varglb::DIR_SERVER, $prontus_varglb::PRONTUS_ID, $mv, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'}, $FORM{'_edic'}, '1', $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CONTROL_FECHA'}, '', $FORM{'_no_write'});
    }

    &exec_postproceso();

    lib_utils::write_log(lib_lang::get_message('port_guardar_label'), lib_lang::get_message('port_guardar_homepage'), "$DST_SEC/$FORM{'_port'} (Articulos: $totartics)");

    # Dropbox.
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DROPBOX'} eq 'SI') {
        lib_prontus::dropbox_backup("port;$FORM{'_edic'}/$FORM{'_port'}");
    }

    my $modtime = 0;
    if (-f $xml_path) {
        $modtime = (stat($xml_path))[9];
    }

    # devolvemos el md5 para comparaciones de integridad.
    my $md5_xml = lib_prontus::get_md5sum_xml_port($FORM{'_port'});

    # refrescamos el listado de artículos publicados
    lib_ports::borrar_json_artic_pubs();

    lib_prontus::end_tasks();

    my $resp;
    $resp->{'status'}  = 1;
    $resp->{'msg'}     = "";
    $resp->{'modtime'} = $modtime;
    $resp->{'md5_xml'} = $md5_xml;

    glib_html_03::print_json_result_hash($resp);
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# ---------------------------------------------------------------
# ---------------------------------------------------------------
sub procesa_articulos_portada {
    # Recopila areas, prioridades e identificadores de articulos a insertar
    # en la portada (AREA_id,ORDEN_id). id es el nombre del archivo del articulo con extension y sin path.
    my $prontus = $prontus_varglb::PRONTUS_ID;
    my $port = $FORM{'_port'};
    %lib_ports::AREA = ();
    %lib_ports::ORDEN = ();
    %lib_ports::VB = ();

    my @campos    = glib_cgi_05::param();
    my $totartics = 0;
    foreach my $cod (@campos) {
        if ($cod =~ m/^_area_(\d{14})/) {
            my $ts = $1;
            $lib_ports::AREA{$prontus}{$port}{$ts} = glib_cgi_05::param($cod);            # Asocia area a id del articulo.
            $lib_ports::ORDEN{$prontus}{$port}{$ts} = glib_cgi_05::param("_orden_$ts");    # Asocia prioridad correspondiente.
            $lib_ports::VB{$prontus}{$port}{$ts} = glib_cgi_05::param("_vb_$ts");
            my $is_corrupt = glib_cgi_05::param("_corrupt_$ts");           # '1' | ''

            # Si no se especifica area o prioridad, los articulos no se publican en la portada
            if (   ($lib_ports::ORDEN{$prontus}{$port}{$ts} eq '')
                || ($lib_ports::ORDEN{$prontus}{$port}{$ts} eq '0')
                || ($lib_ports::AREA{$prontus}{$port}{$ts} eq '')
                || ($lib_ports::AREA{$prontus}{$port}{$ts} eq '0')
                || ($is_corrupt == 1))
            {
                $lib_ports::AREA{$prontus}{$port}{$ts} = '';
                $lib_ports::ORDEN{$prontus}{$port}{$ts} = '';
                $lib_ports::VB{$prontus}{$port}{$ts}   = '';
            }
            # lib_stdlog::print_err("ts[$ts] area[$lib_ports::AREA{$ts}] orden[$lib_ports::ORDEN{$ts}]\n");
            # Validar que para areas y prioridades se especifiquen solo digitos.
            if (($lib_ports::AREA{$prontus}{$port}{$ts} !~ /^[0-9]+$/) ||
                ($lib_ports::ORDEN{$prontus}{$port}{$ts} !~ /^[0-9]+$/)) {
                $lib_ports::AREA{$prontus}{$port}{$ts} = '';
                $lib_ports::ORDEN{$prontus}{$port}{$ts} = '';
            }

            $totartics++ if ($lib_ports::AREA{$prontus}{$port}{$ts});
        }
    }
    return $totartics;
}

# POST-PROCESO
# Una vez escrito la portada, ubica el nombre del script de post-proceso (con extension y con path absoluto completo) y lo ejecuta.
# Script de postproceso es optativo y puede ir en cualquier parte de la portada
sub exec_postproceso {
    # LEE PORT
    my $buffer = glib_fildir_03::read_file("$DIR_TEMPLATE/$FORM{'_port'}");
    $buffer =~ s/\r/\n/sg;

    my $dir_macros = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/plantillas/edic/nroedic/macros";
    $buffer = lib_parser::add_macros($buffer, $dir_macros);

    my @postProcesos = ();
    while ($buffer =~ /<!--POST_PROCESO=(.+?)-->/sg) {
        push(@postProcesos, $1);
    }

    my $rutaScript = "$prontus_varglb::DIR_SERVER/$prontus_varglb::DIR_CGI_CPAN";

    # Ejecuta en bground el proceso pasandole x param. el path completo a la portada.
    foreach my $pp (@postProcesos) {
        # para que sea un script valido debe ubicarse en el mismo dir. de cgi del prontus
        # quita ../, no se pueden usar directorios relativos hacia arriba
        $pp =~ s/\.\.\///g;
            $pp =~ s/[#;&<>|~]+//g;
        if ($pp =~ /^\w/) {
            my $cmd = "$rutaScript/$pp $DST_SEC/$FORM{'_port'} $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'} >/dev/null 2>&1 &";
            lib_stdlog::print_err("[" . glib_hrfec_03::get_dtime_pack4() . "]$cmd\n");
            system $cmd;
        }
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'LIST_PORT_PPROC'} eq 'SI') {
        my $pathnice = lib_utils::get_path_nice();
        $pathnice = "$pathnice -n19 " if ($pathnice);
        my $cmd = "$pathnice $rutaScript/prontus_cron_list.pl $prontus_varglb::PRONTUS_ID >/dev/null 2>&1 &";
        lib_stdlog::print_err("[" . glib_hrfec_03::get_dtime_pack4() . "]$cmd\n");
        system $cmd;
    }
}
# verifica y/o crea directorios donde se guardara la portada generada y sus vistas
sub set_dirs_save {
    # Directorio de portadas existentes
    $DST_SEC = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_EDIC . "/$FORM{'_edic'}$prontus_varglb::DIR_PORT";

    # Directorio de destino de los xml de port
    $DST_XML = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_EDIC . "/$FORM{'_edic'}/xml";

    # Path absoluto al dir. donde residen los templates de portadas.
    $DIR_TEMPLATE = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'} . $prontus_varglb::DIR_EDIC . $prontus_varglb::DIR_NROEDIC . $prontus_varglb::DIR_PORT;

    # Chequea la existencia de los directorios.
    if (!(glib_fildir_03::check_dir($DST_SEC))) { return 0; }
    if (!(glib_fildir_03::check_dir($DST_XML))) { return 0; }
    if (!(glib_fildir_03::check_dir($DIR_TEMPLATE))) { return 0; }

    return 1;
}
