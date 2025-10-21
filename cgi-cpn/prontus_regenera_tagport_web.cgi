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
# Esta cgi recibe parámetros por POST o GET y ejecuta la regeneración de tagports via cli en segundo plano
# Parámetros:
# "prontus_id"
# "fid2process": opcional, el fid a procesar.
# Escribe status en "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/result_tag_regen.json";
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
use lib_prontus;
use lib_users;
use lib_utils;
use lib_waitlock;
use prontus_auth;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# ---------------------------------------------------------------
main: {
    lib_utils::setUp();
    glib_cgi_05::new(); # Rescata parametros del formulario.

    my %FORM;
    $FORM{'prontus_id'} = glib_cgi_05::param('_prontus_id');
    $FORM{'fid2process'} = glib_cgi_05::param('fid');

    # valida el identificador de prontus
    if ($FORM{'prontus_id'} eq '' || !lib_utils::valida_prontus($FORM{'prontus_id'})) {
        lib_stdlog::print_err(lib_lang::get_interpolated_message('global_missing_parameter', 'prontus_id'));
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_id'));
    }

    my $msg_load = lib_utils::load_config_by_id($FORM{'prontus_id'});
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    $FORM{'fid2process'} =~ s/[^a-zA-z0-9_]//g;

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if (!lib_profile::check_profile_access('maintenance')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }


    lib_utils::write_log('Regen. Site', 'TAG', '');

    $lib_logproc::LOG_FILE = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/prontus_tag_regen_log.html";
    lib_logproc::log_init();
    $lib_logproc::JS_FILE  = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/result_tag_regen.json";

    # revisamos que esté habilitada la regeneración.
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'REGENERACION_TAX_TAG'} eq 'NO') {
        my $msg_disabled = lib_lang::get_message("regenera_tagport_disabled");
        lib_logproc::updateStatus(0, "$msg_disabled", 1, "");
        glib_html_03::print_json_result(0 , $msg_disabled);
    } else {
        lib_logproc::updateStatus(1, lib_lang::get_message('global_starting_process'), 0, "");

        my $params = "$FORM{'prontus_id'} $FORM{'fid2process'}";

        lib_utils::call_system_and_location('prontus_regenera_tagport.pl', $params);
        glib_html_03::print_json_result(1 , lib_lang::get_message('global_starting_regen'));
    }
}
