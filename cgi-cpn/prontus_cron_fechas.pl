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
# Actualiza portadas, taxports, tagports y listas segun fechas de publicacion y expiración de los articulos,
# Regenera vistas de artículos al cumplirse la fecha de publicación
# Elimina vistas de artículos al cumplirse la fecha de despublicación
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# perl /var/www/misitio.cl/web/cgi-cpn/prontus_cron_fechas.pl mi_prontus port1/port2/port3
#
# port1/port2/port3 => parametro opcional, si viene se procesan solo estas portadas
# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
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
use Time::Local;
use URI::Escape;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_str_03;
use lib_artic;
use lib_bd;
use lib_encodes;
use lib_friendly;
use lib_helper;
use lib_lang;
use lib_mam;
use lib_parser;
use lib_ports;
use lib_prontus;
use lib_quota;
use lib_tags;
use lib_tax;
use lib_urlf5;
use lib_utils;
use lib_waitlock;
##/libs##

# Debug
# use Data::Dumper;

# ---------------------------------------------------------------
# DECLARACIONES GLOBALES.
# ---------------------------------------------------------------
my $EDIC;
my $DST_SEC;
my $DST_TSEC;

my %FORM;
my $DB;
my %TAX_REG = (); # contendrán las taxonómicas, tagonómicas y listados a regenerar.
my %LIST_REG = ();
my %TAGS_REG = ();
# ---------------------------------------------------------------
# MAIN.
# -------------
main : {
    lib_utils::setUp();

    $FORM{'prontus'} = $ARGV[0];
    $FORM{'ports'} = $ARGV[1];
    if ($FORM{'prontus'} eq '') {
        print lib_lang::get_message('global_wrong_arguments'). "\n";
        print "prontus_cron_fechas.pl <prontus_id> port1/port2/port3\n";
        exit;
    }

    # Validar quota antes que nada.
    my $msg_err_quota = lib_quota::check_quota_suficiente();
    if ($msg_err_quota) {
        print lib_lang::get_interpolated_message('global_simple_error_int', $msg_err_quota)."\n";
        exit;
    }

    &valida_param();

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($FORM{'prontus'});
    if ($msg_load ne '') {
        print STDERR "$msg_load\n";
        exit;
    }

    my $msg_err_bd;
    ($DB, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (! ref($DB)) {
        print STDERR $msg_err_bd, "\n";
        exit;
    }

    &check_prontus();

    &publicar_articulos();

    &despublicar_articulos();

    my $pathnice = lib_utils::get_path_nice();
    $pathnice = "$pathnice -n19 " if($pathnice);
    my $path_cgicpn = $prontus_varglb::DIR_SERVER. '/'. $prontus_varglb::DIR_CGI_CPAN;

    # regeneramos portadas taxonomicas
    foreach my $regen (keys %TAX_REG) {
        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXPORT_DINAMICAS'} eq 'NO') {
            my $cmd = "$pathnice $path_cgicpn/prontus_cron_taxport.pl $prontus_varglb::PRONTUS_ID $regen >/dev/null 2>&1";
            print STDERR "[" . glib_hrfec_03::get_dtime_pack4() . "]$cmd\n";
            system $cmd;
        } else {
            lib_tax::borrar_taxport($regen);
        }
    }

    # regeneramos portadas lista
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'LIST_PROCESO_INTERNO'} eq 'SI') {
        foreach my $regen (keys %LIST_REG) {
            my $cmd = "$pathnice $path_cgicpn/prontus_cron_list.pl $prontus_varglb::PRONTUS_ID $regen >/dev/null 2>&1";
            print STDERR "[" . glib_hrfec_03::get_dtime_pack4() . "]$cmd\n";
            system $cmd;
        }
    }

    # regeneramos portadas tagonomicas
    foreach my $regen (keys %TAGS_REG) {
        my $cmd = "$pathnice $path_cgicpn/prontus_tags_ports.pl $prontus_varglb::PRONTUS_ID $regen >/dev/null 2>&1";
        print STDERR "[" . glib_hrfec_03::get_dtime_pack4() . "]$cmd\n";
        system $cmd;
    }
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# -------------
sub valida_param {
    if ( (! -d "$prontus_varglb::DIR_SERVER/$FORM{'prontus'}") || ($FORM{'prontus'} eq '') || ($FORM{'prontus'} =~ /^\//) ) {
        print "\n".lib_lang::get_message('global_error_invalid_dir');
    }
}

# ---------------------------------------------------------------
sub check_prontus {
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CONTROL_FECHA'} ne 'SI') {
        print "\n" .lib_lang::get_message('cron_fechas_disabled')."\n";
        exit;
    }

    # Chequea ediciones.
    # procesa edicion vigente, la ultima y la base.
    my (@ediciones) = lib_ports::get_edics4update();
    foreach my $entry (@ediciones) {
        $EDIC = $entry;
        &get_main_data();
        &check_portadas();
    };
    # Borra cache de listas de articulos del cpan
    lib_ports::borrar_json_artic_pubs();
}

# Obtiene datos principales del formulario.
sub get_main_data {
    # Directorio de Secciones existentes
    $DST_SEC = $prontus_varglb::DIR_SERVER .
             $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} .
             $prontus_varglb::DIR_EDIC .
             "/$EDIC" .
             $prontus_varglb::DIR_PORT;

    # Path absoluto al dir. donde residen los templates de portadas.
    $DST_TSEC = $prontus_varglb::DIR_SERVER .
                $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'} .
                $prontus_varglb::DIR_EDIC .
                $prontus_varglb::DIR_NROEDIC .
                $prontus_varglb::DIR_PORT;
}

sub is_base_port {
    my $port = $_[0];
    foreach my $bport (@{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'BASE_PORTS'}}) {
        if ($port eq $bport) {
            return 1;
        }
    }
    return 0;
}

# Regenera todas las portadas publicadas.
sub check_portadas {
    my @ports = split(/\//, $FORM{'ports'});

    my $dir_plt_tax = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}
                    . $prontus_varglb::DIR_TAXPORT . '/';

    # Deduce del path completo de la portada, el del xml.
    my $pathdir_seccs_xml = $DST_SEC;
    $pathdir_seccs_xml =~ s/\/port$/\/xml/;

    my @entries = glib_fildir_03::lee_dir($pathdir_seccs_xml);
    # print "pathdir_seccs_xml[$pathdir_seccs_xml]\n";
    # Recorre las secciones publicadas
    foreach my $entry (@entries) {
        if (($entry !~ /^\./) and ($entry !~ /^preview/i) and ($entry =~ /\.xml$/i)) {
            my $procesar_port = 1; # por omision las procesa todas
            # si esta el param correspondiente, procesa solo las portadas especificadas

            if ($#ports >= 0) {
                $procesar_port = 0;
                foreach my $specific_port (@ports) {
                    if ($entry eq "$specific_port.xml") {
                        $procesar_port = 1;
                        last;
                    }
                }
            }
            next if (!$procesar_port);

            my $xml_path = "$pathdir_seccs_xml/$entry";

            if ((-f $xml_path) and (-s $xml_path)) {
                $entry = &get_nom_port($entry); # obtener nombre de la portada a re-escribir

                # si no este xml no esta configurado como portada se mueve
                if ($entry eq '') {
                    # print STDERR "2 arch_seccion $xml_path\n";
                    if ($xml_path =~ /^(.*?)\/([^\/]+)$/) {
                        my $dirxml = $1;
                        my $namexml = $2;
                        glib_fildir_03::check_dir("$dirxml/bak/cron_fechas");
                        File::Copy::move($xml_path, "$dirxml/bak/cron_fechas/$namexml");
                        print lib_lang::get_interpolated_message('cron_fechas_moving_xml',$xml_path)."\n";
                    } else {
                        print lib_lang::get_interpolated_message('cron_fechas_moving_xml',$xml_path)."\n";
                    }
                }

                if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTI_EDICION'} eq 'SI') {
                # solo para multi-edicion: si la edicion es la base, actualiza solo las portadas declaradas como BASE_PORTS
                    if (($EDIC eq 'base') && (! &is_base_port($entry))) {
                        %lib_ports::AREA = ();
                        %lib_ports::ORDEN = ();
                        %lib_ports::VB = ();
                        next;
                    }
                }

                # se hace lock al guardar portada para evitar que sea escrito o modificado mientras se actualiza el contenido
                my $lock = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_LOCKS'}/$entry";
                $lock =~ s/\.\w+$//;
                $lock = "$lock.mutex";
                my ($status, $fh, $data) = lib_waitlock::lock_file($lock);
                if (!$status) {
                    print lib_lang::get_message($fh). $data , "\n";
                    next;
                }

                my $buffer_port_xml = glib_fildir_03::read_file($xml_path);
                my $port_pub = lib_ports::get_port_pub($buffer_port_xml);
                # por defecto no_write desactivado.
                my $no_write = 0;
                # Si la portada no esta publicada se activa el no_write.
                $no_write = 1 if ($port_pub eq '0');

                my $actualizar_port = 0;
                # Rescatar la info de c/artic de la seccion correspondiente
                my $totartics = 0;
                my %rowartics = lib_ports::get_rowartics($buffer_port_xml);

                # Rescatar la info de c/artic de la port actual
                foreach my $art (keys %rowartics) {
                    # si cambio el estado de publicacion debemos realizar operaciones de actualización
                    my $art_pub_status = lib_prontus::get_status_pub($art, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CONTROL_FECHA'}, $DB);
                    if ($rowartics{$art}{'pub'} ne $art_pub_status) {
                        my $xml_data = lib_prontus::get_xml_data("$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}/artic/".substr($art, 0,8)."/xml/$art.xml");
                        my %campos_xml = lib_prontus::getCamposXml($xml_data);

                        my $filtro_fid = '';
                        if (-e $dir_plt_tax . $campos_xml{'_fid'}) {
                            $filtro_fid = $campos_xml{'_fid'};
                        }

                        # chequeamos la taxonomia a regenerar
                        for (my $i = 1; $i < 4; $i++) {
                            if ($campos_xml{"_seccion$i"} ne '') {
                                $campos_xml{"_seccion$i"} = 0 if ($campos_xml{"_seccion$i"} eq '');
                                $campos_xml{"_tema$i"} = 0 if ($campos_xml{"_tema$i"} eq '');
                                $campos_xml{"_subtema$i"} = 0 if ($campos_xml{"_subtema$i"} eq '');

                                $TAX_REG{$filtro_fid.'/'.$campos_xml{"_seccion$i"}.'/'.$campos_xml{"_tema$i"}.'/'.$campos_xml{"_subtema$i"}} = 1;
                                $LIST_REG{$campos_xml{'_fid'}.'/'.$campos_xml{"_seccion$i"}.'/'.$campos_xml{"_tema$i"}.'/'.$campos_xml{"_subtema$i"}} = 1;
                            }
                        }

                        # si hay tags agregamos las tagonomicas a regenerar
                        if ($campos_xml{'_tags'} ne '') {
                            $campos_xml{'_tags'} =~ s/\,/\//g;
                            $TAGS_REG{$campos_xml{'_tags'}." $filtro_fid"} = 1;
                        }

                        # agregamos las listas a regenerar por taxonomia
                        if (!($campos_xml{'_seccion1'} || $campos_xml{'_seccion2'} || $campos_xml{'_seccion3'})) {
                            $LIST_REG{$campos_xml{'_fid'} . '///'} = 1;
                        }

                        # se debe actualizar esta portada, en la que esta publicado el articulo
                        $actualizar_port = 1;
                    }

                    # Asocia area al articulo.
                    $lib_ports::AREA{$prontus_varglb::PRONTUS_ID}{$entry}{$art} = $rowartics{$art}{'area'};
                    # Asocia prioridad correspondiente.
                    $lib_ports::ORDEN{$prontus_varglb::PRONTUS_ID}{$entry}{$art} = $rowartics{$art}{'ord'};
                    # Asocia VoBo correspondiente.
                    $lib_ports::VB{$prontus_varglb::PRONTUS_ID}{$entry}{$art} = $rowartics{$art}{'vb'};

                    $totartics++ if($lib_ports::AREA{$prontus_varglb::PRONTUS_ID}{$entry}{$art});
                }

                if ($actualizar_port) {
                    # Primero para la vista por defecto
                    my $mv = '';
                    my $sin_regen_xml = 0;
                    my $ts_preview = '';
                    my $resp;
                    $resp = lib_ports::make_portada("$DST_SEC/$entry", $DST_TSEC . "/$entry", $prontus_varglb::DIR_SERVER, $prontus_varglb::PRONTUS_ID,
                                       $mv, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
                                       $EDIC, $sin_regen_xml, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CONTROL_FECHA'}, $ts_preview, $no_write);
                    print STDERR "$resp\n" if $resp;

                    # Ahora proceso multivistas
                    $sin_regen_xml = 1; # para no reescribir el xml
                    $resp = '';
                    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
                        $resp = '';
                        $resp = lib_ports::make_portada("$DST_SEC/$entry", $DST_TSEC . "/$entry", $prontus_varglb::DIR_SERVER, $prontus_varglb::PRONTUS_ID,
                                         $mv, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
                                         $EDIC, $sin_regen_xml, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CONTROL_FECHA'}, $ts_preview, $no_write);
                        print STDERR "$resp\n" if $resp;
                    }

                    lib_utils::write_log(lib_lang::get_message('cron_fechas_update'), lib_lang::get_message('cron_fechas_port'), "$DST_SEC/$entry ".lib_lang::get_interpolated_message('cron_fechas_artics', $totartics), lib_lang::get_message('cron_fechas_control_fecha'));
                }

                %lib_ports::AREA = ();
                %lib_ports::ORDEN = ();
                %lib_ports::VB = ();

                # xml actualizado se libera el lock
                my $result;
                ($status, $result, $data) = lib_waitlock::unlock_file($lock, $fh);
                if (!$status) {
                    print lib_lang::get_message($result). $data , "\n";
                }
            }
        }
    }
}

# ---------------------------------------------------------------
# Obtiene de la lista de tpls. de portadas la primera cuyo nombre sin extension coincida con el q viene por param.
sub get_nom_port {
    my $port_xml = $_[0];
    # quita . y extension xml
    $port_xml =~ s/\.xml$//;

    foreach my $entry (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}}) {
        if ($entry =~ /^$port_xml\.\w+$/) {
            if ((-s "$DST_TSEC/$entry") and (! -d "$DST_TSEC/$entry")) {
            # print STDERR "entry[$entry] - port_xml[$port_xml]\n";
                return $entry;
            }
        }
    }

    return '';
}

sub exec_postproceso_artborrar {
    my $ts = $_[0];
    my $post_proceso = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'POST_PROCESO'}{'ART-BORRAR'};

    my $rutaScript = "$prontus_varglb::DIR_SERVER/$prontus_varglb::DIR_CGI_CPAN";
    # para que sea un script valido debe ubicarse en el mismo dir. de cgi del prontus o a lo mas un nivel hacia arriba.
    if ( ($post_proceso =~ /^\w/) || ($post_proceso =~ /^\.\.(\/|\\)\w/) ) {
        my $cmd = "$rutaScript/$post_proceso $ts $prontus_varglb::PRONTUS_ID $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'}";
        print STDERR "[" . glib_hrfec_03::get_dtime_pack4() . "]$cmd\n";
        system $cmd;
    }
}

# revisa la tabla art_publicar. para cada artículo ahí con fecha <= $fecha_actual
# regenera las vistas que corresponda, y lo saca de la tabla.
sub publicar_articulos {
    # 1. Obtenemos los artículos con fechaphorap <= actual.
    my @articulos_pub = lib_artic::get_articulos_pub_exp($DB, 'pub');
    my @publicados_a_borrar; #para limpieza posterior.

    # 2. Regeneramos las vistas que correspondan.
    for my $ts (@articulos_pub) {
        $lib_artic::ARTIC_OBJ = lib_artic::genera_obj_artic($ts);
        unless($lib_artic::ARTIC_OBJ) {
            lib_stdlog::print_err(lib_lang::get_message('global_invalid_article'));
            next;
        }

        my %campos_xml = $lib_artic::ARTIC_OBJ->get_xml_content();
        $lib_prontus::ARTICS{$prontus_varglb::PRONTUS_ID}{$lib_artic::ARTIC_OBJ->{ts}} = $lib_artic::ARTIC_OBJ;

        lib_artic::update_views($lib_artic::ARTIC_OBJ->{xml_content}->{'_fid'});
        # actualiza las vistas de los artículos

        lib_prontus::dropbox_backup("art;".$ts.";".$campos_xml{'_seccion1'}.";".$campos_xml{'_tema1'}.";". $campos_xml{'_subtema1'});

        if ($campos_xml{'_alta'}) {
            &rellena_arrays_tax_tag_list(%campos_xml);
        }

        # agregamos a los artículos a quitar de art_publicar.
        push(@publicados_a_borrar, $ts);
    }

    # 3. borramos de la tabla art_publicar.
    lib_artic::delete_articulos_pub_exp_db($DB, 'pub', @publicados_a_borrar);
    return '';
}

# Revisa la tabla ART_DESPUBLICAR. Para cada artículo ahí con fecha <= $fecha_actual,
# elimina las vistas que corresponda, y lo saca de la tabla.
sub despublicar_articulos {

    # 1. Obtenemos los artículos con fechaehorae <= actual.
    my @articulos_exp = lib_artic::get_articulos_pub_exp($DB, 'exp');
    my @expirados_a_borrar;

    # 2. Eliminamos las vistas que correspondan.
    my ($artic_obj, %campos_xml, $resp);
    for my $ts (@articulos_exp) {
        $artic_obj = lib_artic::genera_obj_artic($ts);
        unless($artic_obj) {
            lib_stdlog::print_err(lib_lang::get_message('global_invalid_article'));
            next;
        }

        %campos_xml = $artic_obj->get_xml_content();

        $resp = $artic_obj->borra_pags_artic($DB);

        if ($campos_xml{'_alta'}) {
            &rellena_arrays_tax_tag_list(%campos_xml);
        }

        if ($resp) { # si hubo error, no eliminamos el artículo de la tabla ART_DESPUBLICAR.
            lib_utils::write_log(lib_lang::get_message('cron_fechas_'), lib_lang::get_message('artic_label'), $ts);
            #print "<br>$resp<br>";
        } else {
            lib_utils::write_log(lib_lang::get_message('global_label_delete_error'), lib_lang::get_message('artic_label'), $ts);
            push (@expirados_a_borrar, $ts);
        }
    }
    # 3. Otras acciones...

    # 4. Borramos de la tabla ART_DESPUBLICAR.
    lib_artic::delete_articulos_pub_exp_db($DB, 'exp', @expirados_a_borrar);

    return '';
}

sub rellena_arrays_tax_tag_list {
    my (%campos_xml) = @_;

    # chequeamos la taxonomia a regenerar
    my $dir_plt_tax = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}
                    . $prontus_varglb::DIR_TAXPORT . '/';
    my $filtro_fid = '';
    if (-e $dir_plt_tax . $campos_xml{'_fid'}) {
            $filtro_fid = $campos_xml{'_fid'};
    }
    for (my $i = 1; $i < 4; $i++) {
        if ($campos_xml{"_seccion$i"} ne '') {
            $campos_xml{"_seccion$i"} = 0 if ($campos_xml{"_seccion$i"} eq '');
            $campos_xml{"_tema$i"} = 0 if ($campos_xml{"_tema$i"} eq '');
            $campos_xml{"_subtema$i"} = 0 if ($campos_xml{"_subtema$i"} eq '');

            $TAX_REG{$filtro_fid.'/'.$campos_xml{"_seccion$i"}.'/'.$campos_xml{"_tema$i"}.'/'.$campos_xml{"_subtema$i"}} = 1;
            $LIST_REG{$campos_xml{'_fid'}.'/'.$campos_xml{"_seccion$i"}.'/'.$campos_xml{"_tema$i"}.'/'.$campos_xml{"_subtema$i"}} = 1;
        }
    }

    # si hay tags agregamos las tagonomicas a regenerar
    if ($campos_xml{'_tags'} ne '') {
        $campos_xml{'_tags'} =~ s/\,/\//g;
        $TAGS_REG{$campos_xml{'_tags'}." $filtro_fid"} = 1;
    }

    # agregamos las listas a regenerar por taxonomia
    if (!($campos_xml{'_seccion1'} || $campos_xml{'_seccion2'} || $campos_xml{'_seccion3'})) {
        $LIST_REG{$campos_xml{'_fid'} . '///'} = 1;
    }
}
