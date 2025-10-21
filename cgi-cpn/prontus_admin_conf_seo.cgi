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
use warnings;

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
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_conf_seo.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    # Se parsean las vars de configuracion.
    # -seo.cfg
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_API_HABILITADO'} eq 'SI') {
        $pagina =~ s/%%SEO_API_HABILITADO_SI%%/ checked="checked"/g;
        $pagina =~ s/%%SEO_API_HABILITADO_NO%%//g;
    } else {
        $pagina =~ s/%%SEO_API_HABILITADO_SI%%//g;
        $pagina =~ s/%%SEO_API_HABILITADO_NO%%/ checked="checked"/g;
    }

    $pagina =~ s/%%seo_twitter_handle%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_TWITTER_HANDLE'}/g;
    $pagina =~ s/%%seo_fb_id%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_FB_ID'}/g;
    $pagina =~ s/%%seo_global_id%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_GLOBAL_ID'}/g;

    $pagina =~ s/%%seo_api_key%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_API_KEY'}/g;
    $pagina =~ s/%%seo_api_server%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_API_SERVER'}/g;
    $pagina =~ s/%%seo_api_port%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_API_PORT'}/g;
    $pagina =~ s/%%seo_api_version%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_API_VERSION'}/g;

    $pagina =~ s/%%seo_name_titular%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_NAME_TITULAR'}/g;
    $pagina =~ s/%%seo_name_slug%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_NAME_SLUG'}/g;
    $pagina =~ s/%%seo_name_descripcion%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_NAME_DESCRIPCION'}/g;
    $pagina =~ s/%%seo_name_cuerpo%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_NAME_CUERPO'}/g;

    $pagina =~ s/%%seo_min_caracteres_titular%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MIN_CARACTERES_TITULAR'}/g;
    $pagina =~ s/%%seo_max_caracteres_titular%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MAX_CARACTERES_TITULAR'}/g;
    $pagina =~ s/%%seo_min_palabras_titular%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MIN_PALABRAS_TITULAR'}/g;
    $pagina =~ s/%%seo_max_palabras_titular%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MAX_PALABRAS_TITULAR'}/g;

    $pagina =~ s/%%seo_min_caracteres_descripcion%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MIN_CARACTERES_DESCRIPCION'}/g;
    $pagina =~ s/%%seo_max_caracteres_descripcion%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MAX_CARACTERES_DESCRIPCION'}/g;
    $pagina =~ s/%%seo_min_palabras_descripcion%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MIN_PALABRAS_DESCRIPCION'}/g;
    $pagina =~ s/%%seo_max_palabras_descripcion%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MAX_PALABRAS_DESCRIPCION'}/g;

    $pagina =~ s/%%seo_min_caracteres_cuerpo%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MIN_CARACTERES_CUERPO'}/g;
    $pagina =~ s/%%seo_max_caracteres_cuerpo%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MAX_CARACTERES_CUERPO'}/g;
    $pagina =~ s/%%seo_min_palabras_cuerpo%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MIN_PALABRAS_CUERPO'}/g;
    $pagina =~ s/%%seo_max_palabras_cuerpo%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MAX_PALABRAS_CUERPO'}/g;

    $pagina =~ s/%%seo_min_caracteres_slug%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MIN_CARACTERES_SLUG'}/g;
    $pagina =~ s/%%seo_max_caracteres_slug%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MAX_CARACTERES_SLUG'}/g;

    lib_utils::print_html($pagina);
}
