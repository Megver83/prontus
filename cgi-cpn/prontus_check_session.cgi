#!/usr/bin/perl

# --------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# --------------------------------------------------------------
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
use HTTP::Request;
use JSON;
use LWP::UserAgent;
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
use lib_profile;
use lib_prontus;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # valida el identificador de prontus
    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_prontus_id'));
    }

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    my $msgCheck = lib_prontus::check_dirs();
    if ($msgCheck ne '') {
        glib_html_03::print_json_result(0, $msgCheck);
    }

    my $path = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}$prontus_varglb::DIR_DATA4FIDS/prontus.js";
    if (! -s $path) {
        lib_prontus::generaJsonProntus();
    }

    my $sess_obj;
    # Control de usuarios obligatorio chequeando la cookie
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}, $sess_obj) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result_hash({'status'=> 1, 'msg' => lib_lang::get_message('global_error_no_session'), 'session' => 0});
    } else {
        # Descarga archivo descriptor de update
        my $upd_obj = Update->new(
                        'prontus_id'        => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO_MANAGER_ID'},
                        'version_prontus'   => $prontus_varglb::VERSION_PRONTUS,
                        'document_root'     => $prontus_varglb::DIR_SERVER,
                        'just_status'       => '1')
                        || glib_html_03::print_json_result(0,lib_lang::get_interpolated_message('global_error_update_obj', $Update::ERR));

        $upd_obj->descarga_upd_descriptor();

        # Realiza garbage de articulos preview.
        lib_utils::garbage_preview();

        glib_fildir_03::garbage_collection("$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/seo/");

        # Garbage de sesiones antiguas
        $sess_obj->garbage_sessionid();

        glib_html_03::print_json_result_hash({'status'=> 1, 'msg' => lib_lang::get_message('check_session_started'), 'session' => 1});
    }
}
