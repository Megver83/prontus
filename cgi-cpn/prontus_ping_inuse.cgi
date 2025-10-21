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
use lib_multiediting;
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

    # port | art | cpan
    my $tipo_recurso = glib_cgi_05::param('_tipo_recurso');
    if ($tipo_recurso !~ /^(art|port|cpan)$/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('ping_inuse_invalid_resource_type'));
    }

    my $concurrency = '';
    my $lock_recurso = 0;
    # si no es cpan se verifica el recurso que se esta editando, art o port
    if ($tipo_recurso ne 'cpan') {
        my $nom_recurso = glib_cgi_05::param('_nom_recurso');
        # borra ext en caso de venir
        $nom_recurso =~ s/\.\w+$//;
        if ($nom_recurso !~ /^[\w\-]+$/) {
            glib_html_03::print_json_result(0, lib_lang::get_message('ping_inuse_invalid_resource_name'));
        }
        # envia ping
        &lib_multiediting::send_ping($prontus_varglb::DIR_SERVER,
                                     $prontus_varglb::PRONTUS_ID,
                                     $nom_recurso,
                                     $tipo_recurso,
                                     $prontus_varglb::USERS_USR,
                                     $sess_obj->{id_session});

        # ve si hay alguien mas editando el recurso
        $concurrency = &lib_multiediting::get_concurrency($prontus_varglb::DIR_SERVER,
                                                          $prontus_varglb::PRONTUS_ID,
                                                          $nom_recurso,
                                                          $tipo_recurso,
                                                          $prontus_varglb::USERS_USR,
                                                          $sess_obj->{id_session});


        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'BLOQUEO_EDICION'} ne '0') {
            $lock_recurso = &lib_multiediting::lock_recurso($prontus_varglb::DIR_SERVER,
                                                            $prontus_varglb::PRONTUS_ID,
                                                            $nom_recurso,
                                                            $tipo_recurso,
                                                            $prontus_varglb::USERS_USR,
                                                            $sess_obj->{id_session}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'BLOQUEO_EDICION'});
        }
    }

    my $dir_alertas = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/procs/alertas";
    my $json_alerta = "$dir_alertas/alerta.json";
    my %alerta;

    if (-e $json_alerta) {
        # La alerta es muy antigua se elimina.
        if (lib_utils::arch_antiguo($json_alerta, 600)) {
            unlink $json_alerta;
        } else {
            my $buffer = glib_fildir_03::read_file($json_alerta);
            my $jsonObj = JSON::from_json($buffer);

            if ($jsonObj->{'creador'} ne $sess_obj->{id_session}) {
                %alerta = %{$jsonObj};
            }
        }
    }

    glib_html_03::print_json_result_hash({'status'=> 1, 'msg' => $concurrency, 'lock' => $lock_recurso, 'alerta' => \%alerta});
}
