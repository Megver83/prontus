#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ---------------------------------------------------------------

#
# -----------------------COMENTARIO GLOBAL-----------------------
# ---------------------------------------------------------------
# PROPOSITO
# ---------
# Lista los archivos del CSV de respaldo de un formulario Prontus.
#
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

use DBI;
use File::Copy;
use JSON;
use Session;
use URI::Escape;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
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

our $DIRFORM = '';

main: {
    lib_utils::setUp();

    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');
    my $TS = glib_cgi_05::param('_ts');
    $TS =~ s/[^0-9]+//g;

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    # Se chequean los permisos
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    if (!lib_profile::check_profile_access('form_view')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_function_unavailable'), 1, 1, 1, 'nolink');
    }

    my $PLANTILLA = lib_utils::load_cpan_core_plt("core/prontus_form_list.html");
    $PLANTILLA = lib_utils::set_coreplt_ppal($PLANTILLA);

    if ($TS eq '') {
        $PLANTILLA =~ s/%%error_msg%%/Formulario no especificado./g;
        $PLANTILLA =~ s/<!--RESULT_SUCCESS-->.*?<!--\/RESULT_SUCCESS-->//s;

        lib_utils::print_html($PLANTILLA);
    }

    # Se revisa que el archivo de "orden" exista
    $DIRFORM     = "/$prontus_varglb::PRONTUS_ID/cpan/procs/form/$TS";
    my $ORDERFILE  = "order.json";
    my $BACKUPFILE  = "backup.csv";

    if (-d "$prontus_varglb::DIR_SERVER$DIRFORM" && -f "$prontus_varglb::DIR_SERVER$DIRFORM/$ORDERFILE") {
        # Se lee el archivo de orden
        my $jsonorder = glib_fildir_03::read_file_bin("$prontus_varglb::DIR_SERVER$DIRFORM/$ORDERFILE");

        # decodifica datos de json
        my $orderhashref;
        eval { $orderhashref = JSON::decode_json($jsonorder); };
        if ($@) {
            print STDERR lib_lang::get_interpolated_message('global_json_file_decode_error', $@,
                "$prontus_varglb::DIR_SERVER$DIRFORM/$ORDERFILE", $jsonorder), "\n";
        }

        my %orderhash = %$orderhashref;
        # Se agregan las 3 primeras columnas fijas
        my @orderreal;
        push(@orderreal, '_fecha');
        push(@orderreal, '_hora');
        push(@orderreal, '_ip');

        foreach my $index (sort { $a <=> $b} keys %orderhash) {
            push(@orderreal, $orderhash{$index});
        }

        # Se determinan los loops de fila e item
        $PLANTILLA =~ /%%loop_row%%(.*?)%%\/loop_row%%/s;
        my $origStr = $1;

        $origStr =~ /%%loop_item%%(.*?)%%\/loop_item%%/s;
        my $itemLoop = $1;

        my $totalStr;
        my $tempStr;
        my $tempStr2;
        my $sumrow;
        my $counter = 0;

        # Se leen los archivos de json (los nuevos primero)
        my @files =  glib_fildir_03::lee_dir("$prontus_varglb::DIR_SERVER$DIRFORM");

        foreach my $file (sort {$b <=> $a} @files) {
            next unless($file =~ /\d{14}\.json/);

            my $json = glib_fildir_03::read_file_bin("$prontus_varglb::DIR_SERVER$DIRFORM/$file");

            # decodifica datos de json
            my $jsonhashref;
            eval { $jsonhashref = JSON::decode_json($json); };
            if ($@) {
                print STDERR lib_lang::get_interpolated_message('global_json_file_decode_error', $@,
                "$prontus_varglb::DIR_SERVER$DIRFORM/$file", $json), "\n";
                next;
            }

            my %jsonhash = %$jsonhashref;
            my @CSV_ROW;

            # Se recorren según el orden
            foreach my $name (@orderreal) {
                push (@CSV_ROW, $jsonhash{$name});
                delete $jsonhash{$name};
            }

            # Lo que no estaba antes, se agrega ahora y se agrega al orden
            foreach my $name (sort keys %jsonhash) {
                next if $name eq '_files'; # si es archivo, lo dejamos para el final.
                push (@CSV_ROW, $jsonhash{$name});
                push(@orderreal, $name);
            }

            # limpiamos los archivos.
            if (defined $jsonhash{'_files'}) {
                while (my ($tmp_header, $tmp_name) = each(%{$jsonhash{'_files'}})) { # puede ser uno o más archivos adjuntos, agregamos cada uno.
                    $tmp_name =~ s/^.*(file_.*)$/$1/i;
                    push @CSV_ROW, $tmp_name;
                    push @orderreal, $tmp_header;
                }
            }

            # Una vez que tenemos la fila CSV, se arma la tabla
            my $tempStr = &procesarFila($itemLoop, @CSV_ROW);

            $tempStr2 = $origStr;
            $tempStr2 =~ s/%%loop_item%%.*?%%\/loop_item%%/$tempStr/gs;
            $totalStr = $totalStr . $tempStr2;

            $counter++;

            last if($counter >= $lib_form::MAX_ROWS);
        }

        # Cuando recorremos todos los archivos reemplazamos
        $PLANTILLA =~ s/%%loop_row%%.*?%%\/loop_row%%/$totalStr/s;

        # Se procesa el header ordenado y recortado
        splice(@orderreal, 0, 3, 'Fecha','Hora','IP');

        $PLANTILLA = &procesarHeader($PLANTILLA, @orderreal);
        $PLANTILLA =~ s/%%_rows_order%%/&uacute;ltimas/g;

    } elsif (-d "$prontus_varglb::DIR_SERVER$DIRFORM" && -f "$prontus_varglb::DIR_SERVER$DIRFORM/$BACKUPFILE") {
        open(my $BACKUP, '<', $prontus_varglb::DIR_SERVER.$DIRFORM.'/'.$BACKUPFILE);

        # Se procesa el header
        my $row = <$BACKUP>;
        my @hash = &strToArray($row);

        $PLANTILLA = &procesarHeader($PLANTILLA, @hash);
        # Se procesan las filas
        $PLANTILLA =~ /%%loop_row%%(.*?)%%\/loop_row%%/s;

        my $origStr = $1;
        $origStr =~ /%%loop_item%%(.*?)%%\/loop_item%%/s;

        my $itemLoop = $1;
        my $totalStr;
        my $tempStr;
        my $tempStr2;
        my $sumrow;
        my $counter = 0;

        while(<$BACKUP>) {
            my $newrow = $_;

            if ($newrow =~ /";\s*$/) {
                $newrow = $sumrow . $newrow;

                my @hash = &strToArray($newrow);
                my $tempStr = &procesarFila($itemLoop, @hash);

                $tempStr2 = $origStr;
                $tempStr2 =~ s/%%loop_item%%.*?%%\/loop_item%%/$tempStr/gs;
                $totalStr = $totalStr . $tempStr2;
                $sumrow = '';
                $counter++;

                last if($counter >= $lib_form::MAX_ROWS);
            } else {
                $sumrow = $sumrow . $newrow;
            }
        }

        $PLANTILLA =~ s/%%loop_row%%.*?%%\/loop_row%%/$totalStr/s;
        $PLANTILLA =~ s/%%_rows_order%%/primeras/g;
    } else {
        # Si ningun archivo existe, se arroja error
        $PLANTILLA =~ s/%%_max_rows%%/$lib_form::MAX_ROWS/g;
        $PLANTILLA =~ s/%%_ts%%//g;
        $PLANTILLA =~ s/%%file_backup%%//g;
        $PLANTILLA =~ s/%%title%%/Administrar Archivo de Datos/g;
        $PLANTILLA =~ s/%%error_msg%%/El archivo de datos está vacío o no existe./g;
        $PLANTILLA =~ s/<!--RESULT_SUCCESS-->.*?<!--\/RESULT_SUCCESS-->//s;

        lib_utils::print_html($PLANTILLA);
    }

    # Se parsean los datos comunes
    $PLANTILLA =~ s/%%_max_rows%%/$lib_form::MAX_ROWS/g;
    $PLANTILLA =~ s/%%_ts%%/$TS/g;
    $PLANTILLA =~ s/%%file_backup%%/$DIRFORM\/$BACKUPFILE/g;
    $PLANTILLA =~ s/%%title%%/Administrar Archivo de Datos/g;
    $PLANTILLA =~ s/<!--RESULT_ERROR-->.*?<!--\/RESULT_ERROR-->//s;

    lib_utils::print_html($PLANTILLA);
}

sub procesarHeader {
    my ($plantilla, @hash) = (@_);

    $plantilla =~ /%%loop_head%%(.*?)%%\/loop_head%%/s;

    my $plt = $1;
    my $totalStr;
    my $tempStr;
    my $count;

    foreach my $item (@hash) {
        $tempStr = $plt;
        $tempStr =~ s/%%head_name%%/$item/g;
        $tempStr =~ s/_/ /g;
        $totalStr = $totalStr . $tempStr;
        $count++;

        last if($count >= $lib_form::MAX_COLS);
    }

    $tempStr = $plt;
    $tempStr =~ s/%%head_name%%/Archivos Descargables/g;
    $totalStr = $totalStr . $tempStr;
    $plantilla =~ s/%%loop_head%%.*?%%\/loop_head%%/$totalStr/s;

    my $colspan = $count + 1;

    $plantilla =~ s/%%_colspan%%/$colspan/gs;
    $plantilla =~ s/%%_max_cols%%/$count/gs;

    return $plantilla;
}

# --------------------------------------------------------------------------------------------------
sub procesarFila {
    my ($plt, @hash) = (@_);
    my @files;
    my $totalStr;
    my $tempStr;
    my $count;

    foreach my $item (@hash) {
        $count++;

        if ($count <= $lib_form::MAX_COLS) {
            $tempStr = $plt;

            my $item_ajustado = lib_prontus::ajusta_nchars($item, 17, 1);

            $tempStr =~ s/%%item_value%%/$item_ajustado/g;
            $totalStr = $totalStr . $tempStr;
        }

        my $bfile = &is_valid_file($item);

        if ($bfile) {
            push @files, $item;
        }
    }

    my $strFiles;

    foreach my $f (@files) {
        my $name = $f;
        $name =~ s/file_\d+\-\-//;
        $strFiles = $strFiles . '&raquo; <a href="'.$DIRFORM.'/'.$f.'">'.$name.'</a><br/>';
    }

    $tempStr = $plt;
    $tempStr =~ s/%%item_value%%/$strFiles/g;
    $totalStr = $totalStr . $tempStr;

    return $totalStr;
}

# --------------------------------------------------------------------------------------------------
sub strToArray {
    my $row = $_[0];
    my @hash;

    while ($row =~ /"(.*?)";/g) {
        push @hash, $1;
    }

    return @hash;
}

# --------------------------------------------------------------------------------------------------
sub is_valid_file {
    my $item = $_[0];

    if ($item =~ /file_[\d\.]+\-\-[^\/\\]+?\.\w+/
        && -f $prontus_varglb::DIR_SERVER.$DIRFORM.'/'.$item) {
        return 1;

    }

    return 0;
}
