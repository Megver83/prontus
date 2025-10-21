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
use LWP::ConnCache;
use LWP::UserAgent;
use Session;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_html_03;
use glib_str_03;
use lib_api_snp;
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


    if (!lib_profile::check_profile_access('snp')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    my ($result, $error, $msg) = lib_api_snp::valida_snp();
    if (!$result) {
        glib_html_03::print_json_result(0, "$error $msg");
    }

    my $api_endoint = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_API_SERVER'};
    $api_endoint = "$api_endoint/" if (substr($api_endoint, -1) ne '/');
    $api_endoint .= 'api_v2/app/list_notifications_by_app/';
    # Por ahora solo trae los últimos 10.
    $api_endoint .= $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_API_APP_ID'} . '/0/10';

    my %headers_post;
    $headers_post{'Content-Type'} = 'application/json';
    $headers_post{'API-KEY'} = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_API_KEY'};

    lib_api_snp::initUA();
    my ($resp, $err) = lib_api_snp::api_get($api_endoint, \%headers_post, '');
    lib_stdlog::print_err("resp[$resp] err[$err]\n");

    my $json_resp = lib_api_snp::process_response($resp, $err);
    glib_html_03::print_json_result_hash($json_resp);
}
