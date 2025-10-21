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
# PROPOSITO.
# -----------
# Presentar las opciones de configuración
# ---------------------------------------------------------------
use utf8;
use strict;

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
use lib_urlf5;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(1);
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('config')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
    }

    # Conectar a BD
    my ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (!ref($BD)) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_err_bd);
    }

    # Generar pagina final
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_conf_list.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    # Se parsean las vars de configuracion.
    $pagina = &parseVars($pagina);
    $pagina = &parsePltList($pagina);
    $pagina = &parseUrlF5($pagina, $BD);

    lib_utils::print_html($pagina);
}

sub parsePltList {
    my $pagina = $_[0];
    my $dir_plt = $prontus_varglb::DIR_SERVER . '/' . $prontus_varglb::PRONTUS_ID . '/plantillas/list/port/';
    my $reldir_list_dst = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_LIST";
    my $loop;
    my $filas;

    glib_fildir_03::check_dir($dir_plt);

    my @plts_listado = glib_fildir_03::lee_dir($dir_plt);

    $pagina =~ /<!--LOOP_PLT_LIST-->(.*?)<!--\/LOOP_PLT_LIST-->/s;
    $loop = $1;

    foreach my $plt_file (sort @plts_listado) {
        my $temp = $loop;

        if ($plt_file ne '.' && $plt_file ne '..' && $plt_file =~ /(.*?)\.(.*?)/ && $plt_file !~ /^\./) {
            # my $rel_plt_file = "$reldir_list_dst/$plt_file";
            next if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'LIST_PLTS'}{$plt_file}); # No mostrar si ya esta en la configuración.
            $temp =~ s/%%plt_file%%/$plt_file/sg;

            $filas .= $temp;
        }
    }

    $pagina =~ s/<!--LOOP_PLT_LIST-->.*?<!--\/LOOP_PLT_LIST-->/$filas/sg;

    return $pagina;
}

sub parseUrlF5 {
    my ($pagina, $BD) = @_;

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
        my $dir_plt = $prontus_varglb::DIR_SERVER . '/' . $prontus_varglb::PRONTUS_ID . '/plantillas/list/port/';

        glib_fildir_03::check_dir($dir_plt);

        my @plts_listado = glib_fildir_03::lee_dir($dir_plt);
        my $filas;
        my $count = 1;

        $pagina =~ /<!--LOOP_PLT-->(.*?)<!--\/LOOP_PLT-->/s;
        my $loop = $1;

        my $reldir_list_dst = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_LIST";
        my %options = (
            'type'      => 'list'
        );
        my %urlf5list = %{lib_urlf5::get_url_list($BD, \%options)};

        foreach my $plt_file (sort @plts_listado) {
            my $temp = $loop;

            if ($plt_file ne '.' && $plt_file ne '..' && $plt_file =~ /(.*?)\.(.*?)/ && $plt_file !~ /^\./) {
                my $rel_plt_file = "$reldir_list_dst/$plt_file";
                my $urlf5_list_url;

                # No mostrar si no esta en la configuración.
                next if (!$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'LIST_PLTS'}{$plt_file});

                if (exists $urlf5list{$rel_plt_file}) {
                    $urlf5_list_url = $urlf5list{$rel_plt_file};
                }

                $temp =~ s/%%plt_file%%/$plt_file/g;
                $temp =~ s/%%rel_plt_file%%/$rel_plt_file/g;
                $temp =~ s/%%count%%/$count/g;
                $temp =~ s/%%urlf5_list_url%%/$urlf5_list_url/g;

                $filas .= $temp;
                $count++;
            }
        }

        $pagina =~ s/%%last_count%%/$count/g;

        $pagina =~ s/<!--LOOP_PLT-->.*?<!--\/LOOP_PLT-->/$filas/sg;
    }

    return $pagina;
}

sub parseVars {
    my $pagina = $_[0];
    my ($loop, $buffer, $temp);

    # -list.cfg
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'LIST_PROCESO_INTERNO'} eq 'SI') {
        $pagina =~ s/%%list_proceso_interno_si%%/ checked="checked"/g;
        $pagina =~ s/%%list_proceso_interno_no%%//g;
    } else {
        $pagina =~ s/%%list_proceso_interno_si%%//g;
        $pagina =~ s/%%list_proceso_interno_no%%/ checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'LIST_PORT_PPROC'} eq 'SI') {
        $pagina =~ s/%%list_port_pproc_si%%/ checked="checked"/g;
        $pagina =~ s/%%list_port_pproc_no%%//g;
    } else {
        $pagina =~ s/%%list_port_pproc_si%%//g;
        $pagina =~ s/%%list_port_pproc_no%%/ checked="checked"/g;
    }

    $pagina =~ s/%%list_maxartics%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'LIST_MAXARTICS'}/g;

    my $list_orden = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'LIST_ORDEN'};
    my $direccion2 = '';

    if ($list_orden =~ /art_fechap (desc|asc), art_horap (desc|asc)/) {
        $direccion2 = $1;
        $pagina =~ s/%%list_orden_tit%%//g;
        $pagina =~ s/%%list_orden_cre%%//g;
        $pagina =~ s/%%list_orden_pub%%/ selected="selected"/g;
    } elsif ($list_orden =~ /art_titu (desc|asc)/) {
        $direccion2 = $1;
        $pagina =~ s/%%list_orden_tit%%/ selected="selected"/g;
        $pagina =~ s/%%list_orden_cre%%//g;
        $pagina =~ s/%%list_orden_pub%%//g;
    } elsif ($list_orden =~ /art_id (desc|asc)/) {
        $direccion2 = $1;
        $pagina =~ s/%%list_orden_tit%%//g;
        $pagina =~ s/%%list_orden_cre%%/ selected="selected"/g;
        $pagina =~ s/%%list_orden_pub%%//g;
    } else {
        $pagina =~ s/%%list_orden_tit%%//g;
        $pagina =~ s/%%list_orden_cre%%//g;
        $pagina =~ s/%%list_orden_pub%%//g;
    }

    $direccion2 = lc($direccion2);

    if ($direccion2 eq 'desc') {
        $pagina =~ s/%%list_orden_desc%%/ selected="selected"/g;
        $pagina =~ s/%%list_orden_asc%%//g;
    } elsif ($direccion2 eq 'asc') {
        $pagina =~ s/%%list_orden_desc%%//g;
        $pagina =~ s/%%list_orden_asc%%/ selected="selected"/g;
    } else {
        $pagina =~ s/%%list_orden_desc%%//g;
        $pagina =~ s/%%list_orden_asc%%//g;
    }

    return $pagina;
}
