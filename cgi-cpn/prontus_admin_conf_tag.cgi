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

    # Generar pagina final
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_conf_tag.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    # Se parsean las vars de configuracion.
    $pagina = &parseaVarsTag($pagina);

    lib_utils::print_html($pagina);
}

sub parseaVarsTag {
    my $pagina = $_[0];
    my ($loop, $buffer, $temp);

    # -tag.cfg
    $pagina =~ s/%%tagport_artxpag%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAGPORT_ARTXPAG'}/g;
    $pagina =~ s/%%tagport_maxartics%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAGPORT_MAXARTICS'}/g;

    my $tagport_orden = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAGPORT_ORDEN'};
    my $direccion = '';

    if ($tagport_orden =~ /art_fechaphorap (desc|asc)/ || $tagport_orden =~ /art_fechap (desc|asc), art_horap (desc|asc)/) {
        $direccion = $1;
        $pagina =~ s/%%tagport_orden_tit%%//g;
        $pagina =~ s/%%tagport_orden_cre%%//g;
        $pagina =~ s/%%tagport_orden_pub%%/ selected="selected"/g;
    } elsif ($tagport_orden =~ /art_titu (desc|asc)/) {
        $direccion = $1;
        $pagina =~ s/%%tagport_orden_tit%%/ selected="selected"/g;
        $pagina =~ s/%%tagport_orden_cre%%//g;
        $pagina =~ s/%%tagport_orden_pub%%//g;
    } elsif ($tagport_orden =~ /art_id (desc|asc)/) {
        $direccion = $1;
        $pagina =~ s/%%tagport_orden_tit%%//g;
        $pagina =~ s/%%tagport_orden_cre%%/ selected="selected"/g;
        $pagina =~ s/%%tagport_orden_pub%%//g;
    } else {
        $pagina =~ s/%%tagport_orden_tit%%//g;
        $pagina =~ s/%%tagport_orden_cre%%//g;
        $pagina =~ s/%%tagport_orden_pub%%//g;
    }

    $direccion = lc($direccion);

    if ($direccion eq 'desc') {
        $pagina =~ s/%%tagport_orden_desc%%/ selected="selected"/g;
        $pagina =~ s/%%tagport_orden_asc%%//g;
    } elsif ($direccion eq 'asc') {
        $pagina =~ s/%%tagport_orden_desc%%//g;
        $pagina =~ s/%%tagport_orden_asc%%/ selected="selected"/g;
    } else {
        $pagina =~ s/%%tagport_orden_desc%%//g;
        $pagina =~ s/%%tagport_orden_asc%%//g;
    }

    return $pagina;
}
