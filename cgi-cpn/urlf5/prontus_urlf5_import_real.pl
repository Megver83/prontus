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
# Importar tags a Prontus, desde un archivo xml que debe encontrarse en
# $prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/urlf5_import.csv

# El formato del archivo es el sgte:
# <destino>, <url_friendly>, <codigo>
# destino: archivo_real o url
# codigo: 200, 301, 302
# url_friendly: url sin extensión
#
# Si el código se omite, se usara 301 por defecto
# si el destino es un archivo real el código efectivo a usar será 200
# el código 200 solo se usa cuando el destino es una rchivo real

# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
# No registra.
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Via system desde prontus_urlf5_import.cgi
# ---------------------------------------------------------------
# PLANTILLAS HTML UTILIZADAS.
# ----------------------------
# No utiliza.
# ---------------------------------------------------------------
# ---------------------------------------------------------------
# TABLAS UTILIZADAS.
# -------------------
# URLF5 (BD prontus)
# ---------------------------------------------------------------

# -------------------------------BEGIN SCRIPT---------------
# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ------------------------
use utf8;
use strict;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibsProntus = $Bin;
    unshift(@INC,$pathLibsProntus);
    $pathLibsProntus =~ s/\/[^\/]+$//;
    unshift(@INC,$pathLibsProntus);
}

##libs##
use lib_stdlog;
lib_stdlog::set_stdlog($0, 51200);
use prontus_varglb;
prontus_varglb::init();

use DBI;
use Digest::MD5;
use File::Copy;
use JSON;
use LockFile::Simple;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_str_03;
use lib_bd;
use lib_friendly;
use lib_lang;
use lib_lock;
use lib_logproc;
use lib_prontus;
use lib_tags;
use lib_tax;
use lib_urlf5;
use lib_utils;
##/libs##

main:{
    my ($TOT_REGS, $OK_REGS) = (0, 0);
    my $LOCK_FILE;

    lib_utils::setUp();

    if ($ARGV[0]) {
        $prontus_varglb::PRONTUS_ID = $ARGV[0];
    } else {
        print lib_lang::get_interpolated_message("urlf5_import_real_use", $0);
        exit;
    }

    if (!-d $prontus_varglb::DIR_SERVER) {
        print STDERR lib_lang::get_message("global_error_invalid_dir");
        exit;
    }

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        print STDERR "$msg_load\n";
        exit;
    }

    my $overwrite = $ARGV[1] || 0;

    $lib_logproc::LOG_FILE = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/prontus_urlf5_import_log.html";
    $lib_logproc::JS_FILE  = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/result_urlf5_import.json";

    lib_logproc::log_init();

    # Bloqueo
    my $dir_semaf = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID$prontus_varglb::DIR_CPAN_DATA/semaforos";
    glib_fildir_03::check_dir($dir_semaf);
    $LOCK_FILE = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID$prontus_varglb::DIR_CPAN_DATA/semaforos/urlf5_import";

    # Detecta semaforo.
    my $lock_obj = &lib_lock::lock_file($LOCK_FILE);
    if (!ref $lock_obj) { # si ya tiene un bloqueo anterior, aborta.
        lib_logproc::finishLoading(lib_lang::get_message('global_previous_import'));
        lib_logproc::handle_error(lib_lang::get_message('global_previous_import'));
    }

    # Mysql
    my ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (!ref($BD)) {
        lib_logproc::finishLoading($msg_err_bd);
        lib_logproc::handle_error($msg_err_bd);
    }

    lib_logproc::writeRule();
    lib_logproc::add_to_log_count(lib_lang::get_message('global_import_starting'));

    my @vistas = (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}});
    lib_friendly::init($prontus_varglb::DIR_SERVER, $prontus_varglb::DIR_FRIENDLY5, \@vistas);

    lib_logproc::add_to_log_count(lib_lang::get_message('global_import_processing_file') );

    my $data_file = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/urlf5_import.csv";
    open(my $fh, '<', $data_file);
    binmode $fh, ':encoding(UTF-8)';
    while(<$fh>) {
        $TOT_REGS++;

        $_ =~ s/\s+//g;
        $_ =~ s|//+|/|g;
        my ($file, $url, $code) = split (/,/, $_);
        # elimina caracteres no validos para urls
        $file =~ s/[^a-zA-Z0-9\-\/_.]+//g;
        $url =~ s/[^a-zA-Z0-9\-\/_.]+//g;

        if (substr($file, 0, 1) ne '/') {
            $file = '/'. $file;
        }
        if (substr($url, 0, 1) ne '/') {
            $url = '/'. $url;
        }

        # codigo por defecto si no viene en el listado
        if ($code !~ /^200|301|302$/) {
            $code = 301;
        }
        $url = lc($url);
        if (!$file || !$url) {
            &saltar_reg(lib_lang::get_interpolated_message("urlf5_import_real_invalid_row", $TOT_REGS, $_));
            next;
        }

        if (lib_urlf5::existe_url($BD, $url)) {
            if ($overwrite) {
                my $data = lib_urlf5::get_url_data($BD, $url);
                if ($data->{'urlf5_type'} ne 'redirect') {
                    &saltar_reg(lib_lang::get_interpolated_message("urlf5_import_real_error_saving_url_invalid", $TOT_REGS, $_));
                    next;
                }

                # si ya existe una url asociada la borramos
                &lib_friendly::deleteFriendly($url);

                my %options = (
                    'type'          => 'redirect',
                    'url'           => $url
                );

                my $msg = lib_urlf5::borrar_url($BD, \%options);
                if ($msg ne '') {
                    &saltar_reg(lib_lang::get_interpolated_message('urlf5_import_real_error_saving', $TOT_REGS). " [".lib_friendly::get_message($msg)."] " . $_);
                    next;
                }
            } else {
                &saltar_reg(lib_lang::get_interpolated_message("urlf5_import_real_error_saving_url_exists", $TOT_REGS, $_));
                next;
            }
        }

        my $type = 'redirect';
        if ($file =~ /([^\/]+)\/site\/edic\/([^\/]+)\/port/) {
            $type = 'port';
            $code = 'port';
        }

        my $stamp = 0;
        if ($type eq 'redirect') {
            $stamp = glib_hrfec_03::get_dtime_pack4();
        }

        my ($success, $msg) = lib_urlf5::guardar_url($BD, $url, $file, $type, $code, $stamp, $prontus_varglb::PRONTUS_ID);
        if (!$success) {
            &saltar_reg(lib_lang::get_interpolated_message('urlf5_import_real_error_saving', $TOT_REGS)." [$msg] " . $_);
            next;
        }

        # Total de reg. insertados correctamente
        $OK_REGS++;
    }

    lib_logproc::add_to_log_count(lib_lang::get_message('global_import_ending'));
    lib_logproc::writeRule();

    $TOT_REGS = '0' if ($TOT_REGS eq '');
    $OK_REGS = '0' if ($OK_REGS eq '');

    lib_logproc::add_to_log(lib_lang::get_interpolated_message('global_processed_status_correct', $TOT_REGS, $OK_REGS));
    lib_logproc::add_to_log_finish(lib_lang::get_message('global_finalized'));

    $BD->disconnect;

    lib_logproc::finishLoading('');

    lib_prontus::send_signal('reset_url_cache');
    # Elimina el bloqueo y termina ejecucion.
    &lib_lock::unlock_file($lock_obj, $LOCK_FILE);

} # main

# ---------------------------------------------------------------
# SUB-RUTINAS.
# ---------------------------------------------------------------

sub saltar_reg {
    my $registro = $_[0];
    lib_logproc::add_to_log_count(lib_lang::get_interpolated_message('global_import_registry_error', $registro));
}
