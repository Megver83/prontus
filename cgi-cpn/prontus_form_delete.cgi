#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ---------------------------------------------------------------
# -----------------------COMENTARIO GLOBAL-----------------------
# ---------------------------------------------------------------
# PROPOSITO
# ---------
# Elimina el archivo de datos de respaldo de un formulario Prontus.
#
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
use glib_hrfec_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_profile;
use lib_prontus;
use lib_users;
use lib_utils;
use lib_waitlock;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();
    glib_cgi_05::new();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');
    my $TS = glib_cgi_05::param('_ts');

    if ($prontus_varglb::PRONTUS_ID eq '') { # Muestra pagina en blanco.
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_prontus_id'));
    }

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Se chequean los permisos
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();


    if (!lib_profile::check_profile_access('form_delete')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }


    if ($TS eq '') { # Muestra pagina en blanco.
        glib_html_03::print_json_result(0, lib_lang::get_message('form_delete_form_not_specified'));
    }

    lib_utils::write_log(lib_lang::get_message('form_delete_label'), lib_lang::get_message('form_global_label'), "TS[$TS]", $prontus_varglb::USERS_USR);

    my $dirForm = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/procs/form/$TS";
    if(-d $dirForm) {
        glib_fildir_03::borra_dir($dirForm);
    } else {
        glib_html_03::print_json_result(0, lib_lang::get_message('form_delete_error_directory_not_deleted'));
    }

    glib_html_03::print_json_result(1, lib_lang::get_message('form_delete_backup_file_deleted'));
}
