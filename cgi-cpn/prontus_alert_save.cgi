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
# Chequear / conectar un usuario al sistema.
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
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_profile;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();

    # Rescatar parametros recibidos
    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_prontus_id'));
    }
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    my $sess_obj;
    # Control de usuarios obligatorio chequeando la sesion.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}, $sess_obj) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result_hash({'status'=> 0, 'msg' => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}, 'logout' => 1});
    }

    if (!lib_profile::check_profile_access('system')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    my $alert_prioridad = glib_cgi_05::param('alert_prioridad');
    my $alert_titulo = glib_cgi_05::param('alert_titulo');
    my $alert_msg = glib_cgi_05::param('alert_msg');
    my $dir_alertas = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/procs/alertas";
    my $json_alerta = "$dir_alertas/alerta.json";
    my $alert_id = time;

    glib_fildir_03::check_dir($dir_alertas);

    if ($alert_titulo eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message('admin_alert_required_title'));
    }

    if ($alert_msg eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message('admin_alert_required_message'));
    }

    if ($alert_prioridad eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message('admin_alert_required_priority'));
    }

    my %alerta = (
        'id'        => $alert_id,
        'titulo'    => &despulga($alert_titulo),
        'msg'       => &despulga($alert_msg),
        'prioridad' => $alert_prioridad,
        'creador'   => $sess_obj->{id_session}
    );
    my $buffer = JSON::to_json(\%alerta);

    glib_fildir_03::write_file($json_alerta, $buffer);

    glib_html_03::print_json_result(1, lib_lang::get_message('admin_alert_success'));
}

sub despulga {
    my $str = $_[0];

    $str =~ s/["']//g;
    $str =~ s/[\t\r\n\,\|\>\<]/ /sg;
    $str =~ s/\\/ /sg;
    $str =~ s/ +/ /g;
    $str =~ s/^ +//g;
    $str =~ s/ +$//g;

    return $str;
}
