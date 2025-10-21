#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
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
use lib_helper;
use lib_lang;
use lib_parser;
use lib_profile;
use lib_prontus;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();

    # Recibe parametros.
    glib_cgi_05::new();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message('global_invalid_prontus_id'));
    }
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    my $msgCheck = lib_prontus::check_dirs();
    if ($msgCheck ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msgCheck);
    }

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(1);

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_simple_error'), $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    my $art_asigned = scalar lib_helper::get_valid_art_types();
    if (!lib_profile::check_profile_access('art_list') or $art_asigned == 0) {
        lib_prontus::redirect_home();
    }

    # Conectar a BD
    my ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (! ref($BD)) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_err_bd);
    }

    my $buffer = lib_utils::load_cpan_core_plt("core/prontus_art_list.html");
    $buffer = lib_utils::set_coreplt_ppal($buffer);

    $buffer = lib_helper::parse_fids($buffer);
    $buffer = lib_helper::parse_secciones($buffer, $BD);
    $buffer = lib_helper::parse_multitag($buffer, 'S', $BD);
    $buffer = lib_helper::parse_multitag($buffer, 'T', $BD);
    $buffer = lib_helper::parse_multitag($buffer, 'ST', $BD);

    lib_utils::print_html($buffer);
}
