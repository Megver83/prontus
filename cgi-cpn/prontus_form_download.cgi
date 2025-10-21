#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ---------------------------------------------------------------

#
# -----------------------COMENTARIO GLOBAL-----------------------
# ---------------------------------------------------------------
# PROPOSITO
# ---------
# CGI encargada de descargar el CSV de respaldo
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
    # Lee formulario de invocacion y valida las variables.
    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID   = glib_cgi_05::param('_prontus_id');
    my $TS        = glib_cgi_05::param('_ts');
    my $ENCODING  = glib_cgi_05::param('_encoding') || 'utf-8';
    my $filter_date  = glib_cgi_05::param('_date_filter') || 0;
    my $start_date  = glib_cgi_05::param('_date_start') || 0;
    my $end_date  = glib_cgi_05::param('_date_end') || 0;

    # elimina caracteres no numericos
    $start_date =~ s/[^\d]+//g;
    $end_date =~ s/[^\d]+//g;

    lib_utils::setUp();

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Se comprueba que venga el TS del artículo
    if ($TS !~ /\d{14}/) {
        glib_html_03::print_json_result(0, lib_lang::get_message("form_download_invalid_ts"));
    }

    # Se chequean los permisos
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
        exit;
    }


    if (!lib_profile::check_profile_access('form_view')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_function_unavailable'));
    }

    lib_utils::write_log(lib_lang::get_message('form_download_label'), lib_lang::get_message('form_global_label'), "TS[$TS]", $prontus_varglb::USERS_USR);

    # Se revisa que el archivo de "orden" exista
    my $DIRFORM     = "/$prontus_varglb::PRONTUS_ID/cpan/procs/form/$TS";
    if (! -d "$prontus_varglb::DIR_SERVER$DIRFORM") {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message("form_global_missing_data_dir", $DIRFORM));
    }
    my $ORDERFILE  = "order.json";
    my $BACKUPFILE  = "backup.csv";
    if (!(-f "$prontus_varglb::DIR_SERVER$DIRFORM/$ORDERFILE")) {
        # Si el order no existe, se  revisa que el archivo de respaldo exista
        if (!(-f "$prontus_varglb::DIR_SERVER$DIRFORM/$BACKUPFILE")) {
            glib_html_03::print_json_result(0, lib_lang::get_message("form_global_empty_data_file"));
        }
    }

    # lanzamos el proceso en segundo plano
    system("/usr/bin/perl $prontus_varglb::DIR_SERVER/$prontus_varglb::DIR_CGI_CPAN/prontus_form_download_real.pl $prontus_varglb::PRONTUS_ID $TS $ENCODING $filter_date $start_date $end_date >/dev/null 2>&1 &");
    glib_html_03::print_json_result(1, lib_lang::get_message("form_global_processing"));
}
