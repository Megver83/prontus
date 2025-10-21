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

    # valida el identificador de prontus
    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_prontus_id'));
    }

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # user check
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('ports')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    my @all_ports;
    my %ports_base = %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}};
    foreach my $bport (@{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'BASE_PORTS'}}) {
        # chequea si usuario puede ver todas las portadas o no
        if (!lib_profile::check_profile_access('port_view_all')) {
            my $incluir_item = lib_utils::port_asoc($bport);
            if ($incluir_item) {
                push @all_ports, {"plt" => $bport, "name" => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$bport}{'label'}, "base" => 1};
            }
        } else {
            push @all_ports, {"plt" => $bport, "name" => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$bport}{'label'}, "base" => 1};
        }
        # quitamos la plantilla del listado porque ya se proceso como base
        delete $ports_base{$bport};
    }

    my $is_base_port = 0;
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTI_EDICION'} eq 'NO') {
        $is_base_port = 1;
    }

    foreach my $key (sort { $a cmp $b } keys %ports_base) {
        # chequea si usuario puede ver todas las portadas o no
        if (!lib_profile::check_profile_access('port_view_all')) {
            my $incluir_item = lib_utils::port_asoc($key);
            if ($incluir_item) {
                push @all_ports, {"plt" => $key, "name" => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$key}{'label'}, "base" => $is_base_port};
            }
        } else {
            push @all_ports, {"plt" => $key, "name" => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$key}{'label'}, "base" => $is_base_port};
        }
    }


    my $resp;
    $resp->{'status'} = 1;
    $resp->{'msg'} = "OK";
    $resp->{'serverName'} = "";

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USAR_PUBLIC_SERVER_NAME_VER_ARTIC'} eq 'SI') {
        my $protocolo = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_PROTOCOLO_FRONTEND'} . "://";
        $resp->{'serverName'} = $protocolo . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'};
    }

    $resp->{'mv'} = [sort keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}];
    $resp->{'all_ports'} = \@all_ports;

    my $dir_edics = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_EDIC;
    my @listado_edic = &list_edics($dir_edics);
    $resp->{'edics'} = \@listado_edic;

    glib_html_03::print_json_result_hash($resp);
}

sub list_edics {
    my $path_dir = $_[0];
    my (@entries, @listado);

    # Abre directorio.
    my $DIR;
    opendir($DIR, $path_dir) || glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_dir').  $path_dir . $!);
    @entries = readdir($DIR);
    closedir $DIR;

    @entries = sort { $b cmp $a } (@entries);

    push @listado, 'base';
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTI_EDICION'} eq 'SI') {
        foreach my $entry (@entries) {
            if ((-d ("$path_dir/$entry"))) {
                if ($entry =~ /^[\d_]+$/g) {
                    push @listado, $entry;
                }
            }
        }
    }

    return @listado;
}
