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
    my $title = glib_cgi_05::param('_title');
    my $message = glib_cgi_05::param('_message');
    my $url = glib_cgi_05::param('_url');
    my $image = glib_cgi_05::param('_image');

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

    if (!$title) {
        glib_html_03::print_json_result(0, lib_lang::get_message("snp_send_push_title_required"));
    }

    if (!$message) {
        glib_html_03::print_json_result(0, lib_lang::get_message("snp_send_push_message_required"));
    }

    if (!$url) {
        glib_html_03::print_json_result(0, lib_lang::get_message("snp_send_push_url_required"));
    }

    my ($result, $error, $msg) = lib_api_snp::valida_snp();
    if (!$result) {
        glib_html_03::print_json_result(0, "$error: $msg");
    }

    # Por ahora solo trae los últimos 10.
    my $api_endoint = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_API_SERVER'};

    $api_endoint = "$api_endoint/" if (substr($api_endoint, -1) ne '/');
    $api_endoint .= 'api_v2/notification/send_push_notification';

    # {
    #     "app_id": "AAAAAAAA-BBBB-CCCC-DDDD-EEEEEEEEEEEE",
    #     "client_id": "AAAAAAAA-BBBB-CCCC-DDDD-EEEEEEEEEEEE",
    #   "platform":["ios","android"],
    #   "user_id":"admin@admin.cl",
    #   "title":"Titulo",
    #   "message":"Titulo notificación",
    #   "action":{
    #     "content_status":true,
    #     "epoch":1541545546
    #   }
    # }

    lib_api_snp::initUA();

    my %action = (
        'url'       => $url,
        'image'     => $image
    );
    my %post_body_hash = (
        'app_id'        => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_API_APP_ID'},
        'client_id'     => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_API_CLIENT_ID'},
        'user_id'       => 'prontus_' . $prontus_varglb::PRONTUS_ID,
        'title'         => $title,
        'message'       => $message,
        'categories'    => ['Todos'],
        'action'        => \%action
    );

    my $web = glib_cgi_05::param('web') || '';
    my $android = glib_cgi_05::param('android') || '';
    my $ios = glib_cgi_05::param('ios') || '';

    my @platforms;
    if ($web eq 'true') {
        push @platforms, 'web';
    }
    if ($android eq 'true') {
        push @platforms, 'android';
    }
    if ($ios eq 'true') {
        push @platforms, 'ios';
    }
    $post_body_hash{'platform'} = \@platforms;

    my %headers_post;
    $headers_post{'Content-Type'} = 'application/json';
    $headers_post{'API-KEY'} = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_API_KEY'};

    my $post_body = JSON::to_json(\%post_body_hash);
    lib_stdlog::print_err("[$api_endoint] post_body[$post_body]\n");

    my ($resp, $err) = lib_api_snp::api_post($api_endoint, \%headers_post, $post_body);
    lib_stdlog::print_err("resp[$resp] err[$err]\n");

    my $json_resp = lib_api_snp::process_response($resp, $err);
    glib_html_03::print_json_result_hash($json_resp);
}
