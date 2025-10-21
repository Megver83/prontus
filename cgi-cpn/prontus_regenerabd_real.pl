#!/usr/bin/env perl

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
# Regenerar BD de articulos prontus a partir de los archivos html correspondientes a éstos.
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

use Artic;
use DBI;
use File::Copy;
use JSON;
use POSIX;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_str_03;
use lib_bd;
use lib_lang;
use lib_logproc;
use lib_ports;
use lib_prontus;
use lib_setbd;
use lib_utils;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# -------------
my ($LOG_FILE, $PRONTUS_ID);
my $NOM_BD_PRONTUS = '';
my $USER_BD = '';
my $PWD_BD = '';
my $SERVER_BD = '';
my ($TOT_REGS, $OK_REGS) = (0, 0);
my ($DIRFECHA_INI); # DIR FECHA A PARTIR DEL CUAL EL SCRIPT DEBE PROCESAR
main:{
    lib_utils::setUp();
    if ($ARGV[0]) {
        $prontus_varglb::PRONTUS_ID = $ARGV[0];
        $DIRFECHA_INI = $ARGV[1] if ($ARGV[1] =~ /^[0-9]{8}$/);
    } else {
        print lib_lang::get_message('global_wrong_arguments'). "\n";
        exit;
    }

    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        print STDERR "$msg_load\n";
        print "Error: $msg_load\n";
        exit;
    }

    # Establece log file
    $lib_logproc::LOG_FILE = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/prontus_art_regenbd_log.html";
    $lib_logproc::JS_FILE  = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/result_bd_regen.json";

    my ($base, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (! ref($base)) {
        lib_logproc::finishLoading($msg_err_bd);
        lib_logproc::handle_error($msg_err_bd);
    }

    lib_logproc::writeRule();
    lib_logproc::add_to_log_count(lib_lang::get_message("regenerabd_real_starting"));

    # Antes de regenerar, borrar toda la tabla.
    my ($sql, $ret);
    my $art_table = lib_utils::get_table('art');
    if ($DIRFECHA_INI eq '' && lib_setbd::existe_tabla($base, $art_table)) {
        # ART
        $sql = "drop table $art_table";
        glib_dbi_03::ejecutar_sql($base, $sql);
        if ($base->errstr) {
            print STDERR lib_lang::get_message('global_error_table_delete') ." art [$sql][$!][".$base->errstr."]\n";
            $ret = 0;
        } else {
            $ret = 1;
        }
    } else {
        $ret = 1;
    }

    if ($ret) {
        if ($DIRFECHA_INI eq '' ) {
            lib_logproc::add_to_log(lib_lang::get_interpolated_message(lib_lang::get_interpolated_message('regenerabd_real_deleted_tables'), 'artic'));
            lib_logproc::showProgress(lib_lang::get_interpolated_message('regenerabd_real_deleted_tables', 'artic'));

            # Re-crear estructura de la tabla art, siempre existe
            my ($msg_ret, $hay_err) = lib_setbd::crear_tabla_art($base);
            lib_logproc::add_to_log(lib_lang::get_message($msg_ret));
            if ($hay_err) {
                lib_logproc::finishLoading(lib_lang::get_interpolated_message('regenerabd_real_fail_creating_structure', 'artículos'));
                lib_logproc::handle_error(lib_lang::get_interpolated_message("regenerabd_real_fail_creating_structure", 'artículos'));
            }

            $ret = 0;
            # borramos la tabla de tagsart
            my $tagsart_table = lib_utils::get_table('tagsart');
            if (lib_setbd::existe_tabla($base, $tagsart_table)) {
                $sql = "drop table $tagsart_table";
                glib_dbi_03::ejecutar_sql($base, $sql);
                if ($base->errstr) {
                    print STDERR lib_lang::get_message('global_error_table_delete') ." $tagsart_table [$sql][$!][".$base->errstr."]\n";
                    $ret = 0;
                } else {
                    $ret = 1;
                }
            } else {
                $ret = 1;
            }

            if ($ret) {
                # Re-crear estructura de la tabla tagsart
                my ($msg_ret, $hay_err) = lib_setbd::crear_tabla_tagsart($base);
                lib_logproc::add_to_log(lib_lang::get_message($msg_ret));
                if ($hay_err) {
                    lib_logproc::finishLoading(lib_lang::get_interpolated_message('regenerabd_real_fail_creating_structure', 'TAGSART'));
                    lib_logproc::handle_error(lib_lang::get_interpolated_message('regenerabd_real_fail_creating_structure', 'TAGSART'));
                }
            }

            if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
                $ret = 0;
                my $urlf5_table = lib_utils::get_table('urlf5');
                # urlf5 - Solo se crea si no existe.
                if (!lib_setbd::existe_tabla($base, $urlf5_table)) {
                    $ret = 1;
                } else {
                    # si existe borramos las urls asociadas a artículos
                    $sql = "delete from $urlf5_table where urlf5_type = ? and urlf5_prontus = ?";
                    my @params = ('artic', $prontus_varglb::PRONTUS_ID);
                    glib_dbi_03::ejecutar_sql_param($base, $sql, \@params);
                    if ($base->errstr) {
                        print STDERR lib_lang::get_message('global_error_table_delete') ." urlf5 [$sql][$!][".$base->errstr."]\n";
                    }
                }

                if ($ret) {
                    # Re-crear estructura de la tabla urlf5
                    my ($msg_ret, $hay_err) = lib_setbd::crear_tabla_urlf5($base, $prontus_varglb::URL_MAX_LENGTH);
                    print STDERR "($msg_ret, $hay_err)\n";
                    lib_logproc::add_to_log(lib_lang::get_message($msg_ret));

                    if ($hay_err && $msg_ret ne 'db_exists_urlf5') {
                        lib_logproc::finishLoading(lib_lang::get_interpolated_message('regenerabd_real_fail_creating_structure', 'Friendly URLs v5'));
                        lib_logproc::handle_error(lib_lang::get_interpolated_message('regenerabd_real_fail_creating_structure', 'Friendly URLs v5'));
                    }
                }
            }

            $ret = 0;
            # se dropea la tabla de multitag, multitag_art_s
            my $multitag_art_s_table = lib_utils::get_table('multitag_art_s');
            if (lib_setbd::existe_tabla($base, $multitag_art_s_table)) {
                $sql = "drop table $multitag_art_s_table";
                glib_dbi_03::ejecutar_sql($base, $sql);
                if ($base->errstr) {
                    print STDERR lib_lang::get_message('global_error_table_delete') ." multitag_art_s [$sql][$!][".$base->errstr."]\n";
                    $ret = 0;
                } else {
                    $ret = 1;
                }
            } else {
                $ret = 1;
            }

            if ($ret) {
                # Re-crear estructura de la tabla
                my ($msg_ret, $hay_err) = lib_setbd::crear_tabla_multitag_art_s($base);
                lib_logproc::add_to_log(lib_lang::get_message($msg_ret));
                if ($hay_err) {
                    lib_logproc::finishLoading(lib_lang::get_interpolated_message('regenerabd_real_fail_creating_structure', 'multitag_art_s'));
                    lib_logproc::handle_error(lib_lang::get_interpolated_message('regenerabd_real_fail_creating_structure', 'multitag_art_s'));
                }
                lib_logproc::showProgress($msg_ret);
            }

            $ret = 0;
            # se dropea la tabla de multitag, multitag_art_t
            my $multitag_art_t_table = lib_utils::get_table('multitag_art_t');
            if (lib_setbd::existe_tabla($base, $multitag_art_t_table)) {
                $sql = "drop table $multitag_art_t_table";
                glib_dbi_03::ejecutar_sql($base, $sql);
                if ($base->errstr) {
                    print STDERR lib_lang::get_message('global_error_table_delete') ." multitag_art_t [$sql][$!][".$base->errstr."]\n";
                    $ret = 0;
                } else {
                    $ret = 1;
                }
            } else {
                $ret = 1;
            }

            if ($ret) {
                # Re-crear estructura de la tabla
                my ($msg_ret, $hay_err) = lib_setbd::crear_tabla_multitag_art_t($base);
                lib_logproc::add_to_log(lib_lang::get_message($msg_ret));
                if ($hay_err) {
                    lib_logproc::finishLoading(lib_lang::get_interpolated_message('regenerabd_real_fail_creating_structure', 'multitag_art_t'));
                    lib_logproc::handle_error(lib_lang::get_interpolated_message('regenerabd_real_fail_creating_structure', 'multitag_art_t'));
                }
                lib_logproc::showProgress($msg_ret);
            }

            $ret = 0;
            # se dropea la tabla de multitag, multitag_art_st
            my $multitag_art_st_table = lib_utils::get_table('multitag_art_st');
            if (lib_setbd::existe_tabla($base, $multitag_art_st_table)) {
                $sql = "drop table $multitag_art_st_table";
                glib_dbi_03::ejecutar_sql($base, $sql);
                if ($base->errstr) {
                    print STDERR lib_lang::get_message('global_error_table_delete') ." multitag_art_st [$sql][$!][".$base->errstr."]\n";
                    $ret = 0;
                } else {
                    $ret = 1;
                }
            } else {
                $ret = 1;
            }

            if ($ret) {
                # Re-crear estructura de la tabla
                my ($msg_ret, $hay_err) = lib_setbd::crear_tabla_multitag_art_st($base);
                lib_logproc::add_to_log(lib_lang::get_message($msg_ret));
                if ($hay_err) {
                    lib_logproc::finishLoading(lib_lang::get_interpolated_message('regenerabd_real_fail_creating_structure', 'multitag_art_st'));
                    lib_logproc::handle_error(lib_lang::get_interpolated_message('regenerabd_real_fail_creating_structure', 'multitag_art_st'));
                }
                lib_logproc::showProgress($msg_ret);
            }
        }

        # Repoblar tablas
        lib_logproc::add_to_log('- ' . lib_lang::get_message("regenerabd_real_repopulating"));
        lib_logproc::showProgress(lib_lang::get_message("regenerabd_real_repopulating"));
        lib_logproc::writeRule();

        &regenera_base($base);

        lib_logproc::writeRule();
        $TOT_REGS = 0 if ($TOT_REGS eq '');
        $OK_REGS = 0 if ($OK_REGS eq '');
        lib_logproc::add_to_log_count(lib_lang::get_message("regenerabd_real_end"));
        lib_logproc::writeRule();
        lib_logproc::add_to_log(lib_lang::get_interpolated_message('regenerabd_real_processed_files', $TOT_REGS, $OK_REGS));
        lib_logproc::add_to_log_finish(lib_lang::get_interpolated_message('regenerabd_real_end_public'));
    } else {
        my $error = lib_lang::get_message('artic_regen_error_delete_artic');
        lib_logproc::finishLoading($error);
        lib_logproc::handle_error($error);
    }

    lib_logproc::finishLoading(lib_lang::get_message('regenerabd_real_regeneration_ended'));
    $base->disconnect;

    # Borra cache de lista de articulos
    lib_ports::borrar_json_artic_pubs();

} # main

# ---------------------------------------------------------------
# SUB-RUTINAS.
# ---------------------------------------------------------------

sub regenera_base {
    # Recorre todos los articulos via file system y repobla la BD.
    my $base = $_[0];
    my ($ruta_dir) = $prontus_varglb::DIR_SERVER
                   . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}
                   . $prontus_varglb::DIR_ARTIC;

    my @lisdir = glib_fildir_03::lee_dir($ruta_dir);
    @lisdir = grep !/^\./, @lisdir; # Elimina directorios . y ..

    # Para cada dirfecha
    foreach my $dirfecha (@lisdir) {
        if ($DIRFECHA_INI ne '' ) {
            next if ($dirfecha < $DIRFECHA_INI);
        }
        print STDERR lib_lang::get_interpolated_message("global_processing_artics", "[$dirfecha/xml]")."\n";
        if (-d "$ruta_dir/$dirfecha/xml") {
            lib_logproc::add_to_log_count(lib_lang::get_interpolated_message("global_processing_artics", "[$dirfecha/xml]"));
            &procesa_files("$ruta_dir/$dirfecha/xml", $base);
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

            my $artic_obj = Artic->new(
                            'prontus_id'         => $prontus_varglb::PRONTUS_ID,
                            'public_server_name' => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
                            'cpan_server_name'   => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
                            'document_root'      => $prontus_varglb::DIR_SERVER,
                            'ts'                 => $ts,
                            'no_check_dirs'      => 1) || &registra_artic_error(lib_lang::get_interpolated_message('global_error_artic_init', "$Artic::ERR TS[$ts]"));

            next if (!ref($artic_obj));

            my $regenerar_registro = 1;
            my $ret = $artic_obj->art_insert_bd($base);

            if ($ret) {
                if (!$artic_obj->tags2bd($base, 0)) {
                    lib_logproc::add_to_log("\t\t\tError: $Artic::ERR");
                    next;
                }
                if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
                    if (!$artic_obj->friendly_v5_2bd($base)) {
                        lib_logproc::add_to_log("\t\t\tError: $Artic::ERR");
                        next;
                    }
                }
                if (!$artic_obj->multitags2bd($base, 0)) {
                    lib_logproc::add_to_log("\t\t\tError: $Artic::ERR");

                    next;
                }
                $OK_REGS++;  # Total de reg. insertados normalmente
            } else {
                lib_logproc::add_to_log("\t\t\tError: $Artic::ERR");
            }

            $TOT_REGS++;  # Total de archivos procesados.
        }
    }
}

# ---------------------------------------------------------------
sub registra_artic_error {
    my $msg = $_[0];
    lib_logproc::add_to_log($msg);
}
