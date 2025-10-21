#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ---------------------------------------------------------------

# ---------------------------------------------------------------
# SCRIPT
# ---------------------------------------------------------------
# prontus_garbage_collector.pl
#
# ---------------------------------------------------------------
# PROPOSITO
# ---------------------------------------------------------------
# Borra los archivos muy antiguos de un directorio
# primero elimina los archivos mas antiguos que el limite indicado
# si aun hay mas archivos que el maximo admitido, se eliminan los
# mas antiguos hasta que el maximo no se sobrepase
#
# ---------------------------------------------------------------
# LLAMADAS A OTROS PROGRAMAS
# ---------------------------------------------------------------
# Ninguno
#
# ---------------------------------------------------------------
# LIBRERIAS NECESARIAS
# ---------------------------------------------------------------
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS
# ---------------------------------------------------------------
# Como script, requiere como parametros:
# 1: carpeta del cache a revisar
# 2: tiempo de expiracion
# 3: numero maximo de archivos en la carpeta
# ---------------------------------------------------------------
# ARCHIVOS DE ENTRADA
# ---------------------------------------------------------------
# Ninguno
#
# ---------------------------------------------------------------
# ARCHIVOS DE SALIDA
# ---------------------------------------------------------------
# Ninguno
# ---------------------------------------------------------------
# BASES DE DATOS
# ---------------------------------------------------------------
# No utiliza
#
# ---------------------------------------------------------------
use strict;
use utf8;

BEGIN {
    use FindBin qw($Bin);
    unshift(@INC,$Bin);
}

##libs##
use lib_stdlog;
lib_stdlog::set_stdlog($0, 51200);

use File::Copy;
use JSON;
use glib_fildir_03;
use lib_lang;
use lib_maxrunning;
use lib_utils;
##/libs##

my $DEBUG = 0;
my $DATADIR = "";
my $NOMODIFY_TIME = 1800; # segundos de antiguedad
my $MAX_FILES = 2000; # maximo de archivos en una carpeta
# ----------------------------------------------------------------------------- #
main: {
    lib_utils::setUp();
    my $args = scalar @ARGV;
    if ($args < 1) {
        print lib_lang::get_message('global_insufficient_arguments');
        exit;
    }

    if (lib_maxrunning::myselfRunningArgs() > 1) {
        print STDERR lib_lang::get_interpolated_message('global_already_running', $0) if $DEBUG;
        exit;
    }

    my $mtime;
    my @files;
    my @all_files;
    my $time = time;
    my $file_age = 0;
    my $total_files;
    my $erase_files;
    my $counter = 0;

    $DATADIR = $ARGV[0];
    # se valida el directorio
    if (!(-d $DATADIR)) {
        print STDERR lib_lang::get_interpolated_message('garbage_collector_datadir_missing', $DATADIR)."\n";
        print lib_lang::get_interpolated_message('garbage_collector_datadir_missing', $DATADIR)."\n";
        exit;
    }

    # si no viene vacio usamos el valor
    if ($ARGV[1] =~ /^\d+$/ ) {
        $NOMODIFY_TIME = $ARGV[1];
    }
    # si no viene vacio usamos el valor
    if ($ARGV[2] =~ /^\d+$/ ) {
        $MAX_FILES = $ARGV[2];
    }

    if (opendir(DIR, $DATADIR)) {
        @files = readdir(DIR);
        closedir DIR;
    } else {
        print STDERR lib_lang::get_interpolated_message('garbage_collector_datadir_unreadable', $DATADIR), "\n";
        exit;
    }

    foreach my $file (@files) {
        next if ($file eq '.' or $file eq '..');
        # tipos de archivo que no se borraran
        next if ($file =~ /\.(cgi|pl|pm|cfg|xml|js|sst)$/);
        # archivos que no se borran
        next if ($file =~ /(robots\.txt|index\.html)$/);
        next if (-d "$DATADIR/$file");
        $mtime = (stat("$DATADIR/$file"))[9];

        $file_age = 0;
        $file_age = $time - $mtime;
        print localtime($mtime) . "|$file\n" if $DEBUG;
        # se borran todos los archivos que tienen mas de $NOMODIFY_TIME
        # segundos de antiguedad
        if ($file_age > $NOMODIFY_TIME ) {
            unlink("$DATADIR/$file");
            $counter++;
            next;
        }
        # si no se borran se guardan en un arreglo para borrar si se sobrepasa el limite de archivos
        push(@all_files, {mtime => $mtime, filename => $file});
    }

    $total_files = scalar @all_files;

    print STDERR lib_lang::get_interpolated_message('garbage_collector_total_deleted', $counter)."\n" if $DEBUG;
    print STDERR lib_lang::get_interpolated_message('garbage_collector_total_not_deleted', $total_files)."\n" if $DEBUG;

    # si hay muchos archivos se borran los mas antiguos
    if ($total_files >= $MAX_FILES) {
        $erase_files = $total_files - $MAX_FILES;
        print STDERR lib_lang::get_interpolated_message('garbage_collector_other_deleted', $erase_files, $total_files)."\n" if $DEBUG;
        @all_files = sort { $a->{'mtime'} cmp $b->{'mtime'} } @all_files;

        for (my $i = 0; $i < $erase_files; $i++) {
            # tipos de archivo que no se borraran
            if ($all_files[$i]->{'filename'} =~ /\.(cgi|pl|pm|cfg|xml)$/) { next;};
            next if (-d "$DATADIR/$all_files[$i]->{'filename'}");

            print STDERR "delete: $DATADIR/$all_files[$i]->{'filename'}\n" if $DEBUG;
            unlink("$DATADIR/$all_files[$i]->{'filename'}");
            $counter++;
        }
        print STDERR lib_lang::get_interpolated_message('garbage_collector_total_deleted', $counter)."\n" if $DEBUG;
        print STDERR lib_lang::get_interpolated_message('garbage_collector_total_not_deleted', ($total_files - $erase_files))."\n" if $DEBUG;
    }
}
