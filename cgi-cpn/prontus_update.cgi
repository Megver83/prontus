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
# Descarga update de prontus y lo instala.
# ---------------------------------------------------------------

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
use Update;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_loading;
use lib_logproc;
use lib_profile;
use lib_prontus;
use lib_users;
use lib_utils;
use lib_waitlock;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();
    glib_cgi_05::new(); # Rescata parametros del formulario.
    # Carga variables de configuracion.
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');
    # valida el identificador de prontus
    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_id'));
    }

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ACTUALIZACIONES'} ne 'SI') {
        glib_html_03::print_json_result(0, lib_lang::get_message('update_disabled'));
    }

    # Control de usuarios obligatorio
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    if (!lib_profile::check_profile_access('maintenance')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    # Creacion del objeto Update (todas los params son obligatorios).
    my $upd_obj = Update->new(
                    'prontus_id'        => $prontus_varglb::PRONTUS_ID,
                    'version_prontus'   => $prontus_varglb::VERSION_PRONTUS,
                    'document_root'     => $prontus_varglb::DIR_SERVER,
                    'just_status'       => '1')
                    || glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('global_error_update_obj', $Update::ERR));

    if (!$upd_obj->{last_version_disponible}) {
        glib_html_03::print_json_result(0, lib_lang::get_message('update_unavailable'));
    }

    my $sess_obj = Session->new('prontus_id'    => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO_MANAGER_ID'},
                                'document_root' => $prontus_varglb::DIR_SERVER)
                    || glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('global_error_session_obj', $Session::ERR));

    # cierra todas las sesiones excepto la del usuario que actualiza
    $sess_obj->close_all_other_sessions();

    # bloquea el ingreso al publicador hasta completar la actualización
    # directorio versiones pre 12.0.36.0, 12.1.24.0
    glib_fildir_03::write_file("$prontus_varglb::DIR_SERVER/prontus/data/_login.block", 1) if (-d "$prontus_varglb::DIR_SERVER/prontus/data");
    # directorio versiones post 12.0.36.0, 12.1.24.0
    glib_fildir_03::write_file("$prontus_varglb::DIR_SERVER/prontus/cpan/data/_login.block", 1) if (-d "$prontus_varglb::DIR_SERVER/prontus/cpan/data");

    $lib_logproc::LOG_FILE = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/prontus_update_log.html";
    lib_logproc::log_init();

    my $ret = &lib_loading::init('result_prontus_update.json');
    unless($ret) {
        glib_html_03::print_json_result(0, lib_lang::get_message('update_error_writing_response'));
    }
    &lib_loading::update_loading('100', '0');

    lib_utils::write_log(lib_lang::get_message('global_prontus_update'), lib_lang::get_message('update_user_starts'), '');
    my $params = "$prontus_varglb::DIR_SERVER $prontus_varglb::PRONTUS_ID $ENV{'REMOTE_ADDR'}";
    lib_utils::call_system_and_location('prontus_update_real.pl', $params);
    glib_html_03::print_json_result(1 , lib_lang::get_message('update_starting'));
}
