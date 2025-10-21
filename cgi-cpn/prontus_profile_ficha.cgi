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
    my ($value, $cmb_perfil, $lst_artasoc, $lst_artdisp, $dir_tpl_seccs, $lst_portasoc, $lst_portdisp);

    # Rescatar parametros recibidos
    glib_cgi_05::new();

    my %FORM;
    $FORM{'profile_id'} = glib_cgi_05::param('profile_id');
    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($FORM{'_prontus_id'});
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::USERS_ID, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::USERS_ID eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('profile')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message('global_access_restricted_message'));
    }

    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_profile_ficha.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    my ($profile_name, $profile_description, %permisos);

    if ($FORM{'profile_id'} ne '') {
        if ($FORM{'profile_id'} !~ /^\d+$/) {
            lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message('profile_ficha_invalid_id'));
        } else {
            if (lib_profile::check_exists($FORM{'profile_id'})) {
                my $prontus_id = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO_MANAGER_ID'};
                $profile_name = $prontus_varglb::PROFILES{$prontus_id}{$FORM{'profile_id'}}{'name'};
                $profile_description = $prontus_varglb::PROFILES{$prontus_id}{$FORM{'profile_id'}}{'description'};
                %permisos = lib_profile::get_profile_permissions($FORM{'profile_id'});
            } else {
                lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message('profile_global_profile_nonexistent'));
            }
        }
    }
    my $permisos = join(",", keys %permisos);
    $pagina =~ /<!--item_loop-->(.*)<!--\/item_loop-->/is;
    my $loop = $1;

    my $lista = make_list_permisos($loop);
    if ($lista ne '') {
        $pagina =~ s/<!--item_loop-->.*<!--\/item_loop-->/$lista/s;
    } else {
        $pagina =~ s/<!--ul-->.*<!--\/ul-->//s;
    }

    $pagina =~ s/%%profile_id%%/$FORM{'profile_id'}/g;
    $pagina =~ s/%%profile_nombre%%/$profile_name/g;
    $pagina =~ s/%%profile_description%%/$profile_description/g;
    $pagina =~ s/%%profile_grupos%%/$permisos/g;
    $pagina =~ s/<!--\w+-->//sg;
    $pagina =~ s/<!--\/\w+-->//sg;

    lib_utils::print_html($pagina);
}

# Crea una lista de grupos de permisos.
sub make_list_permisos {
    my $loop = $_[0];
    my $filas = '';

    my @grupos = lib_profile::get_groups();
    foreach my $grupo (@grupos) {
        $filas .= &generar_fila_permiso($loop, $grupo->{'meta'}, lib_lang::get_message($grupo->{'meta'}), $grupo->{'access'});
    }

    return $filas;
}

sub generar_fila_permiso {
    my ($loop_row, $metagrupo, $descripcion, $lista_permisos) = @_;

    $loop_row =~ s/%%metagrupo%%/$metagrupo/g;
    $loop_row =~ s/%%descripcion%%/$descripcion/g;
    $loop_row =~ s/%%lista_permisos%%/$lista_permisos/g;

    return $loop_row;
}
