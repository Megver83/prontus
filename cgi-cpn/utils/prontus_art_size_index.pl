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
# Indexa el tamaño ocupado de los artículos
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

use Artic;
use DBI;
use Digest::MD5;
use File::Copy;
use HTML::Entities;
require HTTP::Headers;
use HTTP::Request;
use JSON;
use LWP::UserAgent;
use Net::Amazon::S3;
use Net::Amazon::S3::Client;
use POSIX;
use Time::Local;
use URI::Escape;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_str_03;
use lib_bd;
use lib_encodes;
use lib_friendly;
use lib_helper;
use lib_lang;
use lib_mam;
use lib_maxrunning;
use lib_parser;
use lib_prontus;
use lib_s3;
use lib_tags;
use lib_tax;
use lib_urlf5;
use lib_utils;
use lib_waitlock;
##/libs##

my $LOCK = '';
my $LOCKFH;
my $S3_ENABLED = 0;
my $BUCKET;

main: {
    lib_utils::setUp();
    if (scalar @ARGV < 1) {
        print lib_lang::get_message('global_use_instructions');
        print "perl $0 <prontus_id> <force>\n\n";
        print "force 0 | 1\n";
        exit;
    }

    if (lib_maxrunning::myselfRunningArgs() > 1) {
        print lib_lang::get_message('global_already_running'). "\n";
        exit;
    }

    $prontus_varglb::PRONTUS_ID = $ARGV[0];
    my $force_all = $ARGV[1] || 0;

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

    if (lib_s3::check_config_s3()) {
        $S3_ENABLED = 1;
        my ($result, $msg_err) = lib_prontus::get_url("https://".$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'S3_ENDPOINT'}, 10);
        if ($msg_err) {
            print STDERR lib_lang::get_interpolated_message('s3_error_connecting', $msg_err);
            exit;
        }

        lib_s3::connect_s3();
        $BUCKET = lib_s3::connect_bucket();
    } else {
        print STDERR lib_lang::get_message("s3_disabled");
    }

    # actualizar todo
    if ($force_all) {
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
    } else {
        # actualizar solo los que tienen valor 0
        my $art_table = lib_utils::get_table('art');
        my $sql = "select art_id from $art_table where art_total_size=0";
        my $art_id;
        my $salida = glib_dbi_03::ejecutar_sql_bind($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID}, $sql, \($art_id));
        while ($salida->fetch) {
            &update_artic($art_id);
        }
        $salida->finish;

    }
}

# ---------------------------------------------------------------
sub procesa_files {
    # Lee todos los articulos del directorio y agrega la info a la bd.
    my ($ruta_dir_xml, $base) = @_;

    my @lisfile = glib_fildir_03::lee_dir($ruta_dir_xml);

    foreach my $k_xml (@lisfile) {
        if ((-s "$ruta_dir_xml/$k_xml") && ($k_xml =~ /^(\d{14})\.(xml)$/) && (! -d "$ruta_dir_xml/$k_xml")) {
            &update_artic($1);
        }
    }
}

sub update_artic {
    my $ts = $_[0];

    # se asegura el xml mientras se edita y guarda
    $LOCK = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_LOCKS'}/$ts.mutex";
    my ($status, $data);
    ($status, $LOCKFH, $data) = lib_waitlock::lock_file($LOCK);
    if (!$status) {
        # LOCKFH contiene string en caso de error
        print STDERR lib_lang::get_message($LOCKFH). $data , "\n";
        return;
    }

    my $artic_obj;
    # se instancia el articulo
    unless($artic_obj = Artic->new('prontus_id'         => $prontus_varglb::PRONTUS_ID,
                                    'public_server_name' => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
                                    'cpan_server_name'   => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
                                    'document_root'      => $prontus_varglb::DIR_SERVER,
                                    'ts'                 => $ts)
        ) {
        print STDERR lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR) . "\n";
        return;
    }

    $artic_obj->{xml_data} = glib_fildir_03::read_file($artic_obj->{fullpath_xml});

    # archivo no tiene el tamaño total, asi que se calcula y actualiza
    # calculamos desde el disco para obtener un dato preciso
    my ($disk_size, $imag_size, $asset_size, $media_size) = $artic_obj->get_disk_size();

    my ($s3_size, $s3_media_size, $s3_asset_size) = (0, 0, 0);
    if ($S3_ENABLED) {
        ($s3_media_size, $s3_asset_size) = lib_s3::get_art_size($ts, $BUCKET);
        $s3_size = $s3_media_size + $s3_asset_size;
    }

    my $total_size = $s3_size + $disk_size;
    $artic_obj->update_art_size($total_size, $disk_size, $imag_size, $asset_size, $media_size);
    $artic_obj->update_s3_size($s3_size, $s3_media_size, $s3_asset_size);

    glib_fildir_03::write_file($artic_obj->{fullpath_xml}, $artic_obj->{xml_data});

    # xml de articulo ya se actualizó, se libera el mutex
    my $result;
    ($status, $result, $data) = lib_waitlock::unlock_file($LOCK, $LOCKFH);
    if (!$status) {
        print STDERR lib_lang::get_message($result). $data, "\n";
    }

    # actualizamos la tabla de artículos
    my $res = $artic_obj->art_update_bd($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID});
    if (!$res) {
        print STDERR lib_lang::get_interpolated_message("global_bd_error_updating", 'ART', '', $Artic::ERR) , "\n";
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
