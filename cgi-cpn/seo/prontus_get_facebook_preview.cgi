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
# Obtener datos de preview de post a facebook para un artículo desde el servidor de SEO.
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# solo web
# ---------------------------------------------------------------
# PLANTILLAS HTML UTILIZADAS.
# ----------------------------
#
# ---------------------------------------------------------------
# ---------------------------------------------------------------
# TABLAS UTILIZADAS.
# -------------------
# NO
# ---------------------------------------------------------------
# -------------------------------BEGIN SCRIPT---------------
# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
use strict;
use utf8;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibsProntus = $Bin;
    unshift(@INC,$pathLibsProntus);
    # Para dejar disponibles las librerias de prontus
    $pathLibsProntus =~ s/\/[^\/]+$//;
    unshift(@INC,$pathLibsProntus);
}

##libs##
use lib_stdlog;
lib_stdlog::set_stdlog($0, 51200);
use prontus_varglb;
prontus_varglb::init();

use DBI;
use File::Copy;
use HTML::Entities;
use JSON;
use LWP::ConnCache;
use LWP::UserAgent;
use Session;
use URI::Escape;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_html_03;
use glib_str_03;
use lib_api_seo;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_profile;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# -------------

our $CLIENT;

main:{
    lib_utils::setUp();

    # Rescatar parametros recibidos
    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Control de usuarios obligatorio
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(1);
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_simple_error'), $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('seo')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    my %FORM;
    $FORM{'titular'} = HTML::Entities::encode(glib_cgi_05::param('titular'));
    $FORM{'descripcion'} = HTML::Entities::encode(glib_cgi_05::param('descripcion'));
    $FORM{'epigrafe'} = HTML::Entities::encode(glib_cgi_05::param('epigrafe'));
    $FORM{'link'} = HTML::Entities::encode(glib_cgi_05::param('link'));
    $FORM{'imagen'} = HTML::Entities::encode(glib_cgi_05::param('imagen'));

    lib_api_seo::initUA();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_API_HABILITADO'} ne 'SI') {
        glib_html_03::print_json_result(0, lib_lang::get_message('seo_global_disabled'));
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_API_KEY'} eq '' ||
        $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_API_SERVER'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message('seo_global_misconfigured'));
    }

    my $api_endpoint = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_API_SERVER'};
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_API_PORT'} ne '') {
        $api_endpoint .= ":$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_API_PORT'}";
    }
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_API_VERSION'}) {
        $api_endpoint .= '/api/' . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_API_VERSION'};
    }
    $api_endpoint .= "/previews/facebook_preview/";
    $api_endpoint .= "$prontus_varglb::PRONTUS_ID";
    my $params_uri = '';
    foreach my $key (keys(%FORM)) {
        # lib_stdlog::print_err("Key [$key]: [$FORM{$key}]\n");
        $params_uri .="&$key=".URI::Escape::uri_escape_utf8($FORM{$key});
    }
    $params_uri =~ s/^\&/?/; # cambiamos el primer & de la querystring por un ?
    $api_endpoint .= $params_uri;
    #lib_stdlog::print_err("Endpoint: $api_endpoint\n");
    my %headers;
    $headers{'Content-Type'} = 'application/json;charset=UTF-8';
    $headers{'API-KEY'} = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_API_KEY'};

    my ($resp, $err) = lib_api_seo::api_get($api_endpoint, \%headers, '');

    if ($err ne '') {
        glib_html_03::print_json_result(0, $err);
    }

    lib_utils::print_json_string($resp);
}
