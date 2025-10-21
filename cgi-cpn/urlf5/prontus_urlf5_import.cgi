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
# Dispara importacion de redirecciones friendly urls 5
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
    my $overwrite = glib_cgi_05::param('overwrite') || 0;

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    # Control de usuarios obligatorio
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();

    # user no valido
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'),$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}, 1);
    }

    my $error_label = lib_lang::get_message('global_error_label');

    if (!lib_profile::check_profile_access('urlf5')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
    }

    my $FILE1 = glib_cgi_05::param('FILE1');

    if (!defined($FILE1) || $FILE1 eq '') {
        lib_utils::print_pag_result($error_label,lib_lang::get_message('global_select_file'));
    }

    my $file_csv = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/urlf5_import.csv";

    File::Copy::copy($FILE1, $file_csv);
    unlink($FILE1);

    if ((! -f $file_csv) or (! -s $file_csv)) {
        lib_utils::print_pag_result($error_label,lib_lang::get_message('global_unable_upload'));
    }

    my $result_file = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/result_urlf5_import.json";
    my $msg = '{"status":0, "msg": "'. lib_lang::get_message('global_in_progress') .'"}';
    glib_fildir_03::write_file("$prontus_varglb::DIR_SERVER$result_file", $msg);

    lib_utils::call_system_and_location('prontus_urlf5_import_real.pl', "$prontus_varglb::PRONTUS_ID $overwrite");

    my $buffer = lib_utils::load_cpan_core_plt("core/prontus_loading_urlf5_import.html");
    $buffer = lib_parser::parse_globals($buffer, '');
    $buffer = lib_utils::parser_language_function($buffer);
    lib_utils::print_html($buffer);
}
