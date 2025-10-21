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
# Dispara importacion de Tags Jerárquicos Prontus.
# ---------------------------------------------------------------

# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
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
use Session;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_logproc;
use lib_parser;
use lib_profile;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# -------------
main: {
    lib_utils::setUp();
    glib_cgi_05::new(); # Rescata parametros del formulario.

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('prontus_id');
    # lib_stdlog::print_err("Prontus_id: [".$prontus_varglb::PRONTUS_ID."]\n");

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result("Error: Configuración no encontrada [$msg_load]\n");
    }
    # Control de usuarios obligatorio
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();

    # user no valido
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'),$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    if (!lib_profile::check_profile_access('multitag')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'), lib_lang::get_message('global_access_restricted_message'));
    }

    my $FILE1 = glib_cgi_05::param('FILE1');

    if (!defined($FILE1) || $FILE1 eq '') {
        lib_utils::print_pag_result("ERROR",lib_lang::get_message('global_select_file'));
    }
    # lib_stdlog::print_err("FILE[$FORM{'FILE1'}][$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN_DATA'}/multitags_import.xml]\n");

    File::Copy::copy($FILE1, "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/multitags_import.xml");

    if ((! -f "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/multitags_import.xml") or (! -s "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/multitags_import.xml")) {
        lib_utils::print_pag_result("ERROR",lib_lang::get_message('global_unable_upload'));
    }

    $lib_logproc::LOG_FILE = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/prontus_multitags_import_log.html";
    lib_logproc::log_init();

    my $result_file = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/result_multitags_import.json";
    my $msg = '{"status":0, "msg": "'. lib_lang::get_message('global_in_progress') .'"}';
    glib_fildir_03::write_file("$prontus_varglb::DIR_SERVER$result_file", $msg);

    lib_utils::call_system_and_location('prontus_multitag_import_real.pl', $prontus_varglb::PRONTUS_ID);

    my $buffer = lib_utils::load_cpan_core_plt("core/prontus_loading_multitags_import.html");
    $buffer = lib_parser::parse_globals($buffer, '');
    $buffer = lib_utils::parser_language_function($buffer);
    lib_utils::print_html($buffer);
}
