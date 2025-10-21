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
use URI::Escape;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_parser;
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

    # valida el identificador de prontus
    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message('global_invalid_prontus_id'));
    }
    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
   ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(0);
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('profile')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message('global_access_restricted_message'));
    }

    my $pagina = lib_utils::load_cpan_core_plt('core/prontus_profile_admin.html');
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    $pagina =~ /<!--item_loop-->(.*)<!--\/item_loop-->/is;
    my $loop = $1;

    my $lista = &make_list_profiles($loop);
    if ($lista ne '') {
        $pagina =~ s/<!--item_loop-->.*<!--\/item_loop-->/$lista/s;
    } else {
        $pagina =~ s/<!--ul-->.*<!--\/ul-->//s;
    }

    lib_utils::print_html($pagina);
} # main

sub make_list_profiles {
    my $loop = $_[0];
    my $filas = '';
    lib_profile::load_profiles();

    my $prontus_id = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO_MANAGER_ID'};
    foreach my $profile_id (sort keys %{$prontus_varglb::PROFILES{$prontus_id}}) {
        $filas .= &generar_fila_profile(
            $loop,
            $profile_id,
            $prontus_varglb::PROFILES{$prontus_id}{$profile_id}{'name'},
            $prontus_varglb::PROFILES{$prontus_id}{$profile_id}{'description'},
            $prontus_varglb::PROFILES{$prontus_id}{$profile_id}{'groups_permissions'});
    }

    return $filas;
}

sub generar_fila_profile {
    my ($loop_row, $id, $nombre, $descripcion, $permisos) = @_;
    $permisos =~ s/,/, /g;

    $loop_row =~ s/%%_id%%/$id/g;
    $loop_row =~ s/%%nombre%%/$nombre/g;
    $loop_row =~ s/%%descripcion%%/$descripcion/g;
    # el perfil admin no es editable
    if ($id eq '1') {
        $loop_row =~ s/%%permisos%%/Control Total/g;
        $loop_row =~ s/%%not_admin%%.*%%\/not_admin%%//sg;
    } else {
        $loop_row =~ s/%%permisos%%/$permisos/g;
        $loop_row =~ s/%%\/?not_admin%%//g;
    }

    return $loop_row;
}
