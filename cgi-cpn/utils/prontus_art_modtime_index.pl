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
# PROPOSITO.
# -----------
# Indexa solo los tiempos de modificación de los artículos
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Por linea de comando
# ---------------------------------------------------------------

# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
use utf8;
use strict;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibsProntus = $Bin;
    unshift(@INC,$pathLibsProntus);
    $pathLibsProntus =~ s/\/[^\/]+\/?$//;
    unshift(@INC,$pathLibsProntus);
}

END {
    &tareas_salida();
}

use sigtrap 'handler' => \&signal_catch, 'INT';
use sigtrap 'handler' => \&signal_catch, 'TERM';
use sigtrap 'handler' => \&signal_catch, 'KILL';

##libs##
use lib_stdlog;
lib_stdlog::set_stdlog($0, 51200);
use prontus_varglb;
prontus_varglb::init();

use DBI;
use File::Copy;
use JSON;
use glib_dbi_03;
use glib_fildir_03;
use lib_bd;
use lib_encodes;
use lib_lang;
use lib_maxrunning;
use lib_prontus;
use lib_utils;
use lib_waitlock;
##/libs##

my $LOCK = '';
my $LOCKFH;

main: {
    lib_utils::setUp();
    if (scalar @ARGV < 1) {
        print lib_lang::get_message('global_use_instructions');
        print "perl $0 <prontus_id>\n\n";
        exit;
    }

    if (lib_maxrunning::myselfRunningArgs() > 1) {
        print STDERR lib_lang::get_interpolated_message('global_already_running', "$0 $ARGV[0]") , "\n";
        exit;
    }

    $prontus_varglb::PRONTUS_ID = $ARGV[0];

    if (!lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        print lib_lang::get_message("global_invalid_prontus_id");
        exit;
    }

    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        print "Error: $msg_load\n";
        exit;
    }

    my $msg_err_bd = '';
    ($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID}, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (! ref($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID})) {
        print "$msg_err_bd\n";
        exit;
    }

    my $ruta_dir = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_ARTIC;

    my @lisdir = glib_fildir_03::lee_dir($ruta_dir);
    @lisdir = grep !/^\./, @lisdir; # Elimina directorios . y ..

    # Para cada dirfecha
    foreach my $dirfecha (@lisdir) {
        print STDERR lib_lang::get_interpolated_message("global_processing_artics", "[$prontus_varglb::PRONTUS_ID][$dirfecha/xml]")."\n";
        if (-d "$ruta_dir/$dirfecha/xml") {
            &procesa_files("$ruta_dir/$dirfecha/xml", $prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID});
        }
    }
}

# ---------------------------------------------------------------
sub procesa_files {
    # Lee todos los articulos del directorio y agrega la info a la bd.
    my $ruta_dir_xml = $_[0];
    my $base = $_[1];

    my @lisfile = glib_fildir_03::lee_dir($ruta_dir_xml);

    foreach my $k_xml (@lisfile) {
        if ((-s "$ruta_dir_xml/$k_xml") && ($k_xml =~ /^(\d{14})\.(xml)$/) && (! -d "$ruta_dir_xml/$k_xml")) {
            my $ts = $1;

            # se asegura el xml mientras se edita y guarda
            $LOCK = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_LOCKS'}/$ts.mutex";
            my ($status, $data);
            ($status, $LOCKFH, $data) = lib_waitlock::lock_file($LOCK);
            if (!$status) {
                # LOCKFH contiene string en caso de error
                print STDERR lib_lang::get_message($LOCKFH). $data , "\n";
                next;
            }

            my $xml = glib_fildir_03::read_file("$ruta_dir_xml/$k_xml");

            my $modtime = 0;
            if ($xml =~ /<_modtime>(\d+)<\/_modtime>/) {
                $modtime = $1;
            } else {
                $modtime = (stat("$ruta_dir_xml/$k_xml"))[9];
                $xml = lib_prontus::replace_in_xml($xml, "_modtime", $modtime, 0);
                glib_fildir_03::write_file("$ruta_dir_xml/$k_xml", $xml);
            }

            # xml de articulo ya se actualizó, se libera el mutex
            my $result;
            ($status, $result, $data) = lib_waitlock::unlock_file($LOCK, $LOCKFH);
            if (!$status) {
                print STDERR lib_lang::get_message($result). $data, "\n";
            }

            # ingresamos el nuevo dato a la tabla
            my $art_table = lib_utils::get_table('art');
            my $sql = "update $art_table set art_modtime = ? where art_id = ?";
            my @params = ($modtime, $ts);
            my $res = glib_dbi_03::ejecutar_sql_param($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID}, $sql, \@params);

            if (!$res) {
                print STDERR lib_lang::get_interpolated_message("global_bd_error_updating", 'ART', $sql, $!) , "\n";
            }
        }
    }
}

# ---------------------------------------------------------------
# funcion para capturar las señales INT y TERM y logearlas
sub signal_catch {
    print STDERR lib_lang::get_interpolated_message('global_ended_by_signal', "@_");
    exit(0);
}

sub tareas_salida {
    if ($LOCK ne '') {
        my ($status, $result, $data) = lib_waitlock::unlock_file($LOCK, $LOCKFH);
        if (!$status) {
            print STDERR lib_lang::get_message($result). $data, "\n";
        }
    }
}
