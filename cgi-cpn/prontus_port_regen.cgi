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
# Ejecuta el script que reparsea los portadas de este prontus.

# -------------------------------BEGIN SCRIPT--------------------
# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
#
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

    $FORM{'check_pp'} = glib_cgi_05::param('check_pp');
    $FORM{'operador'} = glib_cgi_05::param('operador');
    $FORM{'cmb_edic'} = glib_cgi_05::param('cmb_edic');

    my $msg_load = lib_utils::load_config_by_id($FORM{'prontus_id'});
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Control de usuarios obligatorio
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    # Permiso de acceso
    if (!lib_profile::check_profile_access('ports')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_function_unavailable'));
    }

    lib_utils::write_log('Regen. Site', lib_lang::get_message('global_port_label'), '');

    $lib_logproc::LOG_FILE = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/prontus_port_regen_log.html";
    lib_logproc::log_init();
    $lib_logproc::JS_FILE  = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/result_port_regen.json";
    lib_logproc::updateStatus(1, lib_lang::get_message('global_starting_process'), 0, "");

    $FORM{'check_pp'} =~ s/[^a-zA-z0-9_]//g;
    $FORM{'operador'} =~ s/[^a-zA-z0-9_]//g;
    $FORM{'cmb_edic'} =~ s/[^a-zA-z0-9_]//g;

    my $params = "\"$FORM{'prontus_id'}\"";

    # Agregar parametros adicionales.
    if ($FORM{'cmb_edic'} eq '') {
        $FORM{'operador'} = '';

    } elsif($FORM{'operador'} eq '') {
        $FORM{'operador'} = 'igual';
    }

    if ($FORM{'check_pp'} ne 'si') {
        $FORM{'check_pp'} = '';
    }

    $params .= " \"$FORM{'check_pp'}\" \"$FORM{'operador'}\" \"$FORM{'cmb_edic'}\"";

    lib_utils::call_system_and_location('prontus_port_regen_real.pl', $params);
    glib_html_03::print_json_result(1 , lib_lang::get_message('global_starting_regen'));
}
