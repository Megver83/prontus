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

# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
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
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_conf_cache.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    # Se parsean las vars de configuracion.
    $pagina = &parseaVarsCache($pagina);

    lib_utils::print_html($pagina);
}

sub parseaVarsCache {
    my $pagina = $_[0];
    my ($loop, $buffer, $temp);

    # -------------------------------------------------------------------------------
    # -cache.cfg
    $pagina =~ s/%%cache_global_purge%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CACHE_GLOBAL_PURGE'}/g;

    $buffer = '';
    # captura loop
    $pagina =~ /<!--LOOP_CACHE-->(.*?)<!--\/LOOP_CACHE-->/s;
    $loop = $1;

    foreach my $port (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CACHE_SERVER_NAME'}}) {
        $temp = $loop;
        $temp =~ s/%%cache_valor%%/$port/g;
        $buffer = $buffer . $temp;
    }

    # reemplaza loop
    $pagina =~ s/<!--LOOP_CACHE-->.*?<!--\/LOOP_CACHE-->/$buffer/sg;

    $buffer = '';
    $pagina =~ /<!--LOOP_SUBDOMAINS-->(.*?)<!--\/LOOP_SUBDOMAINS-->/s;
    $loop = $1;

    foreach my $subdomain (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CACHE_PURGE_SUBDOMAINS'}}) {
        $temp = $loop;
        $temp =~ s/%%subdomain_valor%%/$subdomain/g;
        $buffer = $buffer . $temp;
    }

    $pagina =~ s/<!--LOOP_SUBDOMAINS-->.*?<!--\/LOOP_SUBDOMAINS-->/$buffer/sg;

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CACHE_PURGE_TAXPORT'} eq 'SI') {
        $pagina =~ s/%%cache_purge_taxport_si%%/ checked="checked"/g;
        $pagina =~ s/%%cache_purge_taxport_no%%//g;
    } else {
        $pagina =~ s/%%cache_purge_taxport_si%%//g;
        $pagina =~ s/%%cache_purge_taxport_no%%/ checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CACHE_PURGE_TAGPORT'} eq 'SI') {
        $pagina =~ s/%%cache_purge_tagport_si%%/ checked="checked"/g;
        $pagina =~ s/%%cache_purge_tagport_no%%//g;
    } else {
        $pagina =~ s/%%cache_purge_tagport_si%%//g;
        $pagina =~ s/%%cache_purge_tagport_no%%/ checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CACHE_PURGE_TAXPORT_MV'} eq 'SI') {
        $pagina =~ s/%%cache_purge_taxport_mv_si%%/ checked="checked"/g;
        $pagina =~ s/%%cache_purge_taxport_mv_no%%//g;
    } else {
        $pagina =~ s/%%cache_purge_taxport_mv_si%%//g;
        $pagina =~ s/%%cache_purge_taxport_mv_no%%/ checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CACHE_PURGE_TAGPORT_MV'} eq 'SI') {
        $pagina =~ s/%%cache_purge_tagport_mv_si%%/ checked="checked"/g;
        $pagina =~ s/%%cache_purge_tagport_mv_no%%//g;
    } else {
        $pagina =~ s/%%cache_purge_tagport_mv_si%%//g;
        $pagina =~ s/%%cache_purge_tagport_mv_no%%/ checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CACHE_PURGE_MAPA'} eq 'SI') {
        $pagina =~ s/%%cache_purge_mapa_si%%/ checked="checked"/g;
        $pagina =~ s/%%cache_purge_mapa_no%%//g;
    } else {
        $pagina =~ s/%%cache_purge_mapa_si%%//g;
        $pagina =~ s/%%cache_purge_mapa_no%%/ checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CACHE_PURGE_ART_RELAC'} eq 'SI') {
        $pagina =~ s/%%cache_purge_art_relac_si%%/ checked="checked"/g;
        $pagina =~ s/%%cache_purge_art_relac_no%%//g;
    } else {
        $pagina =~ s/%%cache_purge_art_relac_si%%//g;
        $pagina =~ s/%%cache_purge_art_relac_no%%/ checked="checked"/g;
    }

    $buffer = '';
    $pagina =~ /<!--LOOP_CACHE_PURGE_FID-->(.*?)<!--\/LOOP_CACHE_PURGE_FID-->/sg;
    $loop = $1;
    my $cont = 1;

    my $buffer_friendly = '';
    $pagina =~ /<!--LOOP_FRIENDLY_EXCLUDE_FID-->(.*?)<!--\/LOOP_FRIENDLY_EXCLUDE_FID-->/s;
    my $loop_friendly = $1;
    foreach my $fid (sort keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}}) {
        my $temp_friendly = $loop_friendly;
        $temp = $loop;

        $temp =~ s/%%archivofid%%/$fid/g;
        $temp =~ s/%%nombrefid%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$fid}{'label'}/g;
        $temp =~ s/%%num%%/$cont/g;

        $temp_friendly =~ s/%%archivofid%%/$fid/g;
        $temp_friendly =~ s/%%nombrefid%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$fid}{'label'}/g;
        $temp_friendly =~ s/%%num%%/$cont/g;

        if (defined $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CACHE_PURGE_EXCLUDE_FID'}{$fid}) {
            $temp =~ s/%%checked%%/ checked="checked"/g;
        } else {
            $temp =~ s/%%checked%%//g;
        }

        $buffer = $buffer . $temp;
        $buffer_friendly = $buffer_friendly . $temp_friendly;
        $cont++;
    }

    $pagina =~ s/<!--LOOP_CACHE_PURGE_FID-->.*?<!--\/LOOP_CACHE_PURGE_FID-->/$buffer/sg;

    return $pagina;
}
