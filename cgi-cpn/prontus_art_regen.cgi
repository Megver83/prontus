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
# Gatilla el script que reparsea los articulos de este prontus.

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
use lib_parser;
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

    $FORM{'fids'} = glib_cgi_05::param('fids');
    $FORM{'mvs'} = glib_cgi_05::param('mvs');
    $FORM{'fecha'} = glib_cgi_05::param('fecha');
    $FORM{'op'} = glib_cgi_05::param('op');

    my $msg_load = lib_utils::load_config_by_id($FORM{'prontus_id'});
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if (!lib_profile::check_profile_access('maintenance')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
    }

    lib_utils::write_log('Regen. Site', lib_lang::get_message('artic_label'), '');

    $lib_logproc::LOG_FILE = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/prontus_art_regen_log.html";
    lib_logproc::log_init();

    $lib_logproc::JS_FILE  = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/result_art_regen.json";

    lib_logproc::updateStatus(1, lib_lang::get_message('global_starting_process'), 0, "");

    my $params = "\"$FORM{'prontus_id'}\"";

    # Agregar parametros adicionales.
    if ($FORM{'fecha'} ne '@all') {
        my $op = '';

        if ($FORM{'op'} eq "menor" ){
            $op = '<';
        } elsif ($FORM{'op'} eq "mayor") {
            $op = '>';
        } elsif ($FORM{'op'} eq "fecha") {
            $op = '=';
        } elsif ($FORM{'op'} eq "rango") {
            $op = '~';
        } elsif ($FORM{'op'} eq "ts") {
            $op = '#';
        }

        $FORM{'fecha'} = $op . $FORM{'fecha'};
    }

    $FORM{'_seccion1'} = glib_cgi_05::param('_seccion1');
    $FORM{'_tema1'} = glib_cgi_05::param('_tema1');
    $FORM{'_subtema1'} = glib_cgi_05::param('_subtema1');

    $FORM{'_seccion1'} = 0 if ($FORM{'_seccion1'} !~ /^\d+$/);
    $FORM{'_tema1'} = 0 if ($FORM{'_tema1'} !~ /^\d+$/);
    $FORM{'_subtema1'} = 0 if ($FORM{'_subtema1'} !~ /^\d+$/);

    ($FORM{'_tema1'}, $FORM{'_subtema1'}) = (0, 0) if (!$FORM{'_seccion1'});

    # el escapeo de comillas permite que vayan argumentos vacios, en caso contrario fallaria la separación de parametros
    $params .= " \"$FORM{'fecha'}\" \"$FORM{'fids'}\" \"$FORM{'mvs'}\" \"$FORM{'_seccion1'}_$FORM{'_tema1'}_$FORM{'_subtema1'}\"";

    # no limpiar parametros al ejecutar
    lib_utils::call_system_and_location('prontus_art_regen_real.pl', $params, 0);
    glib_html_03::print_json_result(1 , lib_lang::get_message('global_starting_regen'));
}
