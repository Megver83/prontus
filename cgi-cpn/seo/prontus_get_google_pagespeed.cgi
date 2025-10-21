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
# Obtener datos de pagespeed desde el servidor de SEO.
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
    $pathLibsProntus =~ s/\/[^\/]+$//;
    unshift(@INC,$pathLibsProntus); # Para dejar disponibles las librerias de prontus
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
use POSIX;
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
    $FORM{'url'} = HTML::Entities::encode(glib_cgi_05::param('url'));
    if (!$FORM{'url'}) {
        glib_html_03::print_json_result(0, lib_lang::get_message('get_google_pagespeed_invalid_url'));
    }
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

    $api_endpoint .= "/pagespeed/view/";
    $api_endpoint .= "$prontus_varglb::PRONTUS_ID";
    my $params_uri = '';
    foreach my $key (keys(%FORM)) {
        $params_uri .="&$key=".URI::Escape::uri_escape_utf8($FORM{$key});
    }
    $params_uri =~ s/^\&/?/; # cambiamos el primer & de la querystring por un ?
    $api_endpoint .= $params_uri;

    my %headers;
    $headers{'Content-Type'} = 'application/json;charset=UTF-8';
    $headers{'API-KEY'} = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_API_KEY'};

    my ($resp, $err) = lib_api_seo::api_get($api_endpoint, \%headers, '');
    my $json = eval {JSON::decode_json($resp)};
    if ($@) {
        lib_stdlog::print_err(lib_lang::get_interpolated_message('global_json_decode_error', $@, $resp)."\n");
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('global_json_decode_error', $@, $resp));
    }

    # en caso de error terminamos antes y dejamos que el javascript gestione el problema.
    if ($json->{'status'} == 0) {
        glib_html_03::print_json_result_hash($json);
    }

    my $number = POSIX::time();
    my $dest = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/seo/";
    glib_fildir_03::check_dir($dest);

    for (my $i = 1; $i < 10; $i++) {
        if (-f "$dest$number.html") {
            $number .= $i;
        } else {
            last;
        }
    }

    glib_fildir_03::write_file("$dest/$number.html", $json->{'pagespeed'});

    my $output;
    $output->{'status'} = 1;
    $output->{'msg'} = "";
    $output->{'url'} = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/seo/$number.html";

    glib_html_03::print_json_result_hash($output)
}
