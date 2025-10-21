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
# PROPOSITO .
# -----------
# Para ser linkeado desde el CPAN. Muestra el XML desde el Prontus
# para facilitar el soporte y revision de sistemas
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
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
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

main: {
    # Rescatar parametros recibidos.
    lib_utils::setUp();
    glib_cgi_05::new();

    my %FORM;
    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');
    $FORM{'_ts'} = glib_cgi_05::param('_ts');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($FORM{'_prontus_id'});

    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(1);
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'),$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}, 1);
    }
    if (!lib_profile::check_profile_access('art_publish')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
    }

    # Validaciones
    if ($FORM{'_ts'} !~ /^\d{14}$/) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message('global_invalid_ts'));
    }

    my $fechac = substr($FORM{'_ts'}, 0, 8);
    my $path_final_xml =   $prontus_varglb::DIR_SERVER .
                        $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} .
                        $prontus_varglb::DIR_ARTIC .
                        '/' . $fechac .
                        '/xml/' .
                        $FORM{'_ts'} .
                        '.xml';

    if (!-f $path_final_xml) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message('artic_not_found_invalid_ts') . "[$path_final_xml]");
    }

    my $xml = glib_fildir_03::read_file($path_final_xml);

    lib_utils::print_xml($xml);
}
