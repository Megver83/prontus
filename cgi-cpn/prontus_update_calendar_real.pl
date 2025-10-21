#!/usr/bin/perl

# Este script se ejecuta por línea de comando y ejecuta
# las veces necesarias al script prontus_cron_taxcalend.pl.
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# como cron, con lo sgtes. params:
# $ARGV[0] : Nombre del Prontus (ej. prontus_noticias)
# $ARGV[1] : aaaamm : mes a procesar, si no se indica, se asume el actual.
# lee aparte opciones de la línea de comandos:
# -i fid1,fid2 o --includefids fid1,fid2 : fids a procesar específicamente
# -x fid1,fid2 o --excludefids fid1,fid2 : fids a excluir del procesamiento.
# NOTA: la opción -i implica incluir solamente los fids especificados en el proceso,
#   por lo que usar la opción x en ese caso es redundante.
# Ejemplos:
#       perl prontus_update_calendar_real.pl -i fid_noticia,fid_video prontus_minrel
#       perl prontus_update_calendar_real.pl -i fid_noticia,fid_video prontus_minrel 201403
#       perl prontus_update_calendar_real.pl -x fid_link,fid_rotulo prontus_minrel
#       perl prontus_update_calendar_real.pl -x fid_link prontus_minrel 201202
use utf8;
use strict;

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

use File::Copy;
use JSON;
use glib_cgi_05;
use glib_fildir_03;
use glib_hrfec_03;
use glib_html_03;
use lib_lang;
use lib_loading;
use lib_logproc;
use lib_utils;
##/libs##
use Getopt::Long;

main:{
    lib_utils::setUp();
    # chequeamos si es intento de invocación via web.
    glib_cgi_05::new();
    if (scalar @ARGV < 1) {
        print lib_lang::get_message('global_insufficient_arguments');
        exit;
    }

    my @excludefids;
    my @includefids;
    GetOptions("excludefids|x=s" => \@excludefids, "includefids|i=s" => \@includefids); # .cgi -x fa,fb -i f1,f2 prontus_test
    my $excludefids = join(',', @excludefids); #por ej si se pasa -x fid_link -x fid_noticia,fid_general
    my $includefids = join(',', @includefids);

    my $prontus = $ARGV[0];
    my $year    = $ARGV[1];
    my $month   = $ARGV[2];
    $prontus_varglb::PRONTUS_ID = $prontus;

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        my $msg_err = lib_lang::get_message('update_calendar_real_error_params');
        lib_logproc::add_to_log_finish($msg_err);
        &lib_loading::finish_loading(0, $msg_err);
        glib_html_03::print_json_result(0, $msg_load);
    }

    my $ret = &lib_loading::init('result_prontus_update_calendar.json');
    unless($ret) {
        my $msg_err = lib_lang::get_message('update_calendar_real_error_writing_response');
        &lib_loading::finish_loading(0, $msg_err);
        glib_html_03::print_json_result(0, $msg_err);
    }

    # Para el manejo del log de procesamiento
    $lib_logproc::LOG_FILE = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/prontus_update_calendar_log.html";
    $lib_logproc::JS_FILE  = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/loading/result_prontus_update_calendar.json";
    lib_logproc::add_to_log_count(lib_lang::get_message('update_calendar_real_validating'));

    if ($excludefids ne '' && $excludefids !~ /^[\w\,]+$/) {
        my $msg_err = lib_lang::get_message('update_calendar_real_error_params_exclude');
        lib_logproc::add_to_log_count($msg_err);
        &lib_loading::finish_loading(0, $msg_err);
        exit;
    }

    if ($includefids ne '' && $includefids !~ /^[\w\,]+$/) {
        my $msg_err = lib_lang::get_message('update_calendar_real_error_params_include');
        lib_logproc::add_to_log_count($msg_err);
        &lib_loading::finish_loading(0, $msg_err);
        exit;
    }

    lib_logproc::add_to_log_count(lib_lang::get_message('update_calendar_real_validated'));

    my $cgi = "prontus_cron_taxcalend.pl";

    my $options = '';
    $options .= "-x $excludefids" if ($excludefids ne '');
    $options .= "-i $includefids" if ($includefids ne '');

    # Si viene el mes, se hace solo el mes.

    if ($year && $year =~ /^\d{4}$/) {
        if ($month && $month =~ /^\d{2}$/) {
            lib_logproc::add_to_log_count(lib_lang::get_interpolated_message("update_calendar_real_processing_date", "$year$month", $options));
            lib_utils::call_system_and_location($cgi, "$options $prontus $year$month");
            lib_logproc::add_to_log_count(lib_lang::get_message('update_calendar_real_process_ok'));

        # Si no viene el mes, se hacen todos los meses de ese año
        } else {
            for (my $i=1; $i <=12 ; $i++) {
                my $strmonth = $i;
                $strmonth = '0'.$strmonth if ($i < 10);
                lib_logproc::add_to_log_count(lib_lang::get_interpolated_message("update_calendar_real_processing_date", "$year$strmonth", $options));
                lib_utils::call_system_and_location($cgi, "$options $prontus $year$strmonth");
                lib_logproc::add_to_log_count(lib_lang::get_message('update_calendar_real_process_ok'));
            }
        }
    } else {
        lib_logproc::add_to_log_count(lib_lang::get_interpolated_message("update_calendar_real_processing_months", $options));
        lib_utils::call_system_and_location($cgi, "$options $prontus");
        lib_logproc::add_to_log_count(lib_lang::get_message('update_calendar_real_process_ok'));
    }

    &lib_loading::update_loading(100, 100);
    lib_logproc::add_to_log_finish(lib_lang::get_message('update_calendar_real_dates_processed'));
    lib_logproc::updateStatus(1,  lib_lang::get_message('global_process_finished'), 1);
    glib_html_03::print_json_result(1, lib_lang::get_message('update_calendar_real_process_end'));
}
