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
# Exportar multitags de Prontus, hacia un archivo XML.
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
# No registra.
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Via system desde prontus_multitag_export.cgi
# ---------------------------------------------------------------
# PLANTILLAS HTML UTILIZADAS.
# ----------------------------
# No utiliza.
# ---------------------------------------------------------------
# ---------------------------------------------------------------
# TABLAS UTILIZADAS.
# -------------------
# multitag_s, _t, _st (BD prontus)
# ---------------------------------------------------------------

# -------------------------------BEGIN SCRIPT---------------
# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ------------------------
use strict;
use utf8;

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
use File::Copy;
use JSON;
use LockFile::Simple;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_str_03;
use lib_bd;
use lib_encodes;
use lib_lang;
use lib_lock;
use lib_logproc;
use lib_utils;
##/libs##

# ------------------------------------------------------------------------------
# MAIN.
# -------------
my $PRONTUS_ID;
my ($BD, $LOCK_FILE);
my ($TOT_REGS, $OK_REGS) = (0, 0);

main:{
    lib_utils::setUp();
    if (scalar @ARGV < 1) {
        print lib_lang::get_message('global_use_instructions');
        print "perl $0 <prontus_id>\n";
        exit;
    }

    $PRONTUS_ID = $ARGV[0];

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($PRONTUS_ID);
    if ($msg_load ne '') {
        print STDERR "$msg_load\n";
        exit;
    }

    # Para el manejo del log de procesamiento
    $lib_logproc::LOG_FILE = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/prontus_multitags_export_log.html";
    $lib_logproc::JS_FILE  = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/result_multitags_export.json";

    # Bloqueo
    $LOCK_FILE = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/semaforo_multitags_export";

    # Detecta semaforo.
    my $lock_obj = &lib_lock::lock_file($LOCK_FILE);
    if (!ref $lock_obj) { # si ya tiene un bloqueo anterior, aborta.
        lib_logproc::finishLoading(lib_lang::get_message('global_previous_export'));
        lib_logproc::handle_error(lib_lang::get_message('global_previous_export'));
    }

    # Mysql
    my ($msg_err_bd);
    ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (! ref($BD)) {
        lib_logproc::finishLoading($msg_err_bd);
        lib_logproc::handle_error($msg_err_bd);
    }

    # Se realiza el proceso y se escribe al Log
    lib_logproc::writeRule();
    lib_logproc::add_to_log_count(lib_lang::get_message('global_export_starting'));
    my $registros = &multitags_export();
    lib_logproc::add_to_log_count(lib_lang::get_message('global_export_ending'));
    lib_logproc::writeRule();

    $TOT_REGS = '0' if ($TOT_REGS eq '');
    glib_fildir_03::write_file("$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/prontus_multitags_export.xml", $registros);
    sleep 1;

    my $msg = lib_lang::get_interpolated_message('global_export_download_message', $TOT_REGS) .
        "<a href=\"$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/prontus_multitags_export.xml\" download> " .
        lib_lang::get_message('global_export_download_message_link') .'</a>';
    lib_logproc::add_to_log($msg);
    lib_logproc::add_to_log_finish(lib_lang::get_message('global_finalized'));

    $BD->disconnect;

    # Elimina el bloqueo y termina ejecucion.
    &lib_lock::unlock_file($lock_obj, $LOCK_FILE);

    # Se termina + el link para descargar
    lib_logproc::finishLoading('');
}

# ------------------------------------------------------------------------------
# SUB-RUTINAS.
# ------------------------------------------------------------------------------
# rotulos multitags
sub multitags_export {
    my $registros = "<?xml version='1.0' encoding='utf-8'?>\n<multitagsdata>\n";
    lib_logproc::add_to_log_count(lib_lang::get_message("global_export_preparing_data"));

    my $multitag_s_table = lib_utils::get_table('multitag_s');
    my $sql = "select multitag_s_id, multitag_s_nombre, multitag_s_nom4vistas, multitag_s_friendly, multitag_s_estado from $multitag_s_table order by multitag_s_id asc";
    my ($id, $nom, $friendly, $estado, $nom4vistas);
    my $salida = glib_dbi_03::ejecutar_sql_bind($BD, $sql, \($id, $nom, $nom4vistas, $friendly, $estado));

    lib_logproc::add_to_log_count(lib_lang::get_message("global_export_export_started"));
    lib_logproc::writeRule();
    while ($salida->fetch) {
        # secciones
        glib_str_03::correct_encode_utf8_string($nom);
        $nom = lib_encodes::escape_xml($nom);
        $registros .= "<multitag_s id='$id'>\n  <nom>$nom</nom>\n";

        my $obj;
        if ($nom4vistas) {
            utf8::encode($nom4vistas);
            $obj = eval {JSON::decode_json($nom4vistas)};
        }

        foreach my $vista ( keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
            my $nom_mv = '';
            if (defined($obj->{$vista})) {
                $nom_mv = $obj->{$vista};
                lib_encodes::escape_xml($nom_mv);
            }
            $registros .= "  <nom-$vista>$nom_mv</nom-$vista>\n";
        }

        $registros .= "  <friendly>$friendly</friendly>\n"
        . "  <estado>$estado</estado>\n"
        . "</multitag_s>\n";

        $TOT_REGS++;
    }
    $salida->finish;

    my $multitag_t_table = lib_utils::get_table('multitag_t');
    $sql = "select multitag_t_id, multitag_t_nombre, multitag_t_nom4vistas, multitag_t_friendly, multitag_t_estado from $multitag_t_table order by multitag_t_id asc";
    $salida = glib_dbi_03::ejecutar_sql_bind($BD, $sql, \($id, $nom, $nom4vistas, $friendly, $estado));

    while ($salida->fetch) {
        # temas
        glib_str_03::correct_encode_utf8_string($nom);
        $nom = lib_encodes::escape_xml($nom);
        $registros .= "<multitag_t id='$id'>\n  <nom>$nom</nom>\n";

        my $obj;
        if ($nom4vistas) {
            utf8::encode($nom4vistas);
            $obj = eval {JSON::decode_json($nom4vistas)};
        }

        foreach my $vista ( keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
            my $nom_mv = '';
            if (defined($obj->{$vista})) {
                $nom_mv = $obj->{$vista};
                lib_encodes::escape_xml($nom_mv);
            }
            $registros .= "  <nom-$vista>$nom_mv</nom-$vista>\n";
        }

        $registros .= "  <friendly>$friendly</friendly>\n"
        . "  <estado>$estado</estado>\n"
        . "</multitag_t>\n";
        $TOT_REGS++;
    }
    $salida->finish;

    my $multitag_st_table = lib_utils::get_table('multitag_st');
    $sql = "select multitag_st_id, multitag_st_nombre, multitag_st_nom4vistas, multitag_st_friendly, multitag_st_estado from $multitag_st_table order by multitag_st_id asc";
    $salida = glib_dbi_03::ejecutar_sql_bind($BD, $sql, \($id, $nom, $nom4vistas, $friendly, $estado));

    while ($salida->fetch) {
        # temas
        glib_str_03::correct_encode_utf8_string($nom);
        $nom = lib_encodes::escape_xml($nom);
        $registros .= "<multitag_st id='$id'>\n  <nom>$nom</nom>\n";

        my $obj;
        if ($nom4vistas) {
            utf8::encode($nom4vistas);
            $obj = eval {JSON::decode_json($nom4vistas)};
        }

        foreach my $vista ( keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
            my $nom_mv = '';
            if (defined($obj->{$vista})) {
                $nom_mv = $obj->{$vista};
                lib_encodes::escape_xml($nom_mv);
            }
            $registros .= "  <nom-$vista>$nom_mv</nom-$vista>\n";
        }

        $registros .= "  <friendly>$friendly</friendly>\n"
        . "  <estado>$estado</estado>\n"
        . "</multitag_st>\n";
        $TOT_REGS++;
    }
    $salida->finish;
    $registros .= "</multitagsdata>";
    lib_logproc::add_to_log_count(lib_lang::get_interpolated_message("global_export_exported_records", $TOT_REGS));

    return ($registros);
}
