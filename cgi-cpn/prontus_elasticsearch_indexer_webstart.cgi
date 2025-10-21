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
# Esta CGI permite ejecutar desde la web el proceso de indexación
# del buscador.
#
# -------------------------------BEGIN SCRIPT--------------------
# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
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
use lib_logproc;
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

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # valida el identificador de prontus
    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_id'));
    }

    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();

    if (!lib_profile::check_profile_access('elasticsearch')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }


    $lib_logproc::LOG_FILE = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/prontus_elasticsearch_reindex_log.html";
    lib_logproc::log_init();
    my $result_file = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/elasticsearch_reindex.json";
    if (! -f $result_file) {

    }

    my $msg = '{"status":0, "msg": "'. lib_lang::get_message('global_in_progress') .'"}';

    glib_fildir_03::write_file("$prontus_varglb::DIR_SERVER$result_file", $msg);
    glib_html_03::print_json_result(1, lib_lang::get_message('elasticsearch_indexer_webstart_regen_started'), 0, 1);

    # estos parámetros por ahora van en duro, pero podrían pasarse variantes como un año o añomes en $ts.
    my $invocacion = 'web';
    my $ts = 'full';
    my $action = '';
    my $params = "$prontus_varglb::PRONTUS_ID $invocacion $ts $action";
    lib_utils::call_system_and_location('es/prontus_indexar_elasticsearch.pl', $params);
}
