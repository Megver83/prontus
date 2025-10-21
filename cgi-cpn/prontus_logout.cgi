#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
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
use lib_multiediting;
use lib_oidc;
use lib_profile;
use lib_prontus;
use lib_users;
use lib_utils;
use lib_waitlock;
use prontus_auth;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# -------------
main: {
    lib_utils::setUp();

    # Rescatar parametros recibidos
    glib_cgi_05::new();
    my %FORM;
    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');
    $FORM{'_modo'} = glib_cgi_05::param('_modo');

    my $msg_load = lib_utils::load_config_by_id($FORM{'_prontus_id'});
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    my $ajax = 0;
    $ajax = 1 if ($FORM{'_modo'} eq 'ajax');

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(!$ajax);
    lib_stdlog::print_err("($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'})\n");
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }
    # si está habilitado el single sign-on con openid connect, eliminamos también la sesión oidc.
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_HABILITADO'} eq 'SI') {
        my $sess_obj = Session->new('prontus_id'    => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO_MANAGER_ID'},
                                'document_root' => $prontus_varglb::DIR_SERVER)
                        || glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('global_error_session_obj', $Session::ERR));

        my $username = $sess_obj->{'username'};
        my ($user_id, $temp, $temp2) = &lib_oidc::check_user_simple($username);
        # lib_stdlog::print_err("obtuvimos [$user_id] de [$username]\n");

        # hacemos expirar la cookie de sesión OIDC.
        my $cookie_params = {
            'name'  => "prontus_oidc_session_$prontus_varglb::PRONTUS_ID",
            'value' => '',
            'httponly' => 1,
            'samesite' => 'Strict',
            'max_age' => time - 3600, # seteamos la cookie en el pasado para hacerla expirar.
        };
        lib_cookies::set_cookie($cookie_params);
        # lib_stdlog::print_err("Expiramos la cookie de sesion oidc [prontus_oidc_session_$prontus_varglb::PRONTUS_ID].\n");

        # hacemos expirar la cookie STATE.
        $cookie_params = {
            'name'  => "prontus_oidc_state_$prontus_varglb::PRONTUS_ID",
            'value' => '',
            'httponly' => 1,
            'samesite' => 'Strict',
            'max_age' => time - 3600, # seteamos la cookie en el pasado para hacerla expirar.
        };
        lib_cookies::set_cookie($cookie_params);
        # lib_stdlog::print_err("Expiramos la cookie de state [prontus_oidc_state_$prontus_varglb::PRONTUS_ID].\n");

        # Borramos la sesión de OIDC.
        &lib_oidc::borrar_sesion_oidc($user_id);
        # lib_stdlog::print_err("Borramos la sesion oidc en db.\n");
    }


    # eliminamos la sesión Prontus.
    my ($username, $id_session) = lib_users::cerrar_sesion();
    # logueamos la acción
    lib_utils::write_log('Logout', 'user', '');

    # libera recursos para info de concurrencia
    lib_multiediting::free_concurrency($prontus_varglb::DIR_SERVER, $prontus_varglb::PRONTUS_ID, 'port', $username, $id_session);
    lib_multiediting::free_concurrency($prontus_varglb::DIR_SERVER, $prontus_varglb::PRONTUS_ID, 'art', $username, $id_session);

    lib_multiediting::free_lock($prontus_varglb::DIR_SERVER, $prontus_varglb::PRONTUS_ID, 'art', $username, $id_session);
    lib_multiediting::free_lock($prontus_varglb::DIR_SERVER, $prontus_varglb::PRONTUS_ID, 'port', $username, $id_session);

    # Garbage de archivos mas antiguos
    lib_multiediting::garbage_collector($prontus_varglb::DIR_SERVER, $prontus_varglb::PRONTUS_ID, 'art');
    lib_multiediting::garbage_collector($prontus_varglb::DIR_SERVER, $prontus_varglb::PRONTUS_ID, 'port');

    my $lnk = "/$prontus_varglb::DIR_CGI_CPAN/prontus_index.cgi?_prontus_id=$prontus_varglb::PRONTUS_ID";
    if($ajax) {
        # Se responde Json
        print "Content-Type: application/json\n\n";
        print '{"resp":"1", "url":"' . $lnk . '", "msg":""}';
    } else {
        print "Status: 303 See Other\r\n";
        print "Location: $lnk\r\n\r\n";
    }
}
