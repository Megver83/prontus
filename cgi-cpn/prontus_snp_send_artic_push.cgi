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

use Artic;
use DBI;
use File::Copy;
use JSON;
use LWP::ConnCache;
use LWP::UserAgent;
use POSIX;
use Session;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_html_03;
use glib_str_03;
use lib_api_snp;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_profile;
use lib_prontus;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();

    # Rescatar parametros recibidos
    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');
    my $ts = glib_cgi_05::param('_ts');
    my $fotofija = glib_cgi_05::param('_fotofija');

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

    if ($ts !~ /^\d{14}$/) {
        glib_html_03::print_json_result(0, lib_lang::get_message("snp_send_artic_push_ts_invalid"));
    }

    my ($result, $error, $msg) = lib_api_snp::valida_snp();
    if (!$result) {
        glib_html_03::print_json_result(0, "$error $msg");
    }

    my $artic_data_ref = &get_artic_data_for_push($ts, $fotofija);
    my %artic_data = %{$artic_data_ref};

    # Por ahora solo trae los últimos 10.
    my $api_endpoint = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_API_SERVER'};
    $api_endpoint = "$api_endpoint/" if (substr($api_endpoint, -1) ne '/');
    $api_endpoint .= 'api_v2/notification/send_push_notification';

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

    my %action = (
        'url'       => $artic_data{'url'},
        'image'     => $artic_data{'image'}
    );
    my %post_body_hash = (
        'app_id'        => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_API_APP_ID'},
        'client_id'     => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_API_CLIENT_ID'},
        'user_id'       => 'prontus_' . $prontus_varglb::PRONTUS_ID,
        'title'         => $artic_data{'title'},
        'message'       => $artic_data{'message'},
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

    lib_stdlog::print_err("title: $artic_data{'title'}\n");

    lib_api_snp::initUA();
    my %headers_post;
    $headers_post{'Content-Type'} = 'application/json';
    $headers_post{'API-KEY'} = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_API_KEY'};

    my $post_body = JSON::to_json(\%post_body_hash);
    lib_stdlog::print_err("api_endpoint[$api_endpoint] post_body[$post_body]\n");

    my ($resp, $err) = lib_api_snp::api_post($api_endpoint, \%headers_post, $post_body);
    lib_stdlog::print_err("resp[$resp] err[$err]\n");

    my $json_resp = lib_api_snp::process_response($resp, $err);
    glib_html_03::print_json_result_hash($json_resp);
}

sub get_artic_data_for_push {
    my $ts = $_[0];
    my $fotofija = $_[1];

    my $artic_obj = Artic->new(
        'prontus_id'         => $prontus_varglb::PRONTUS_ID,
        'public_server_name' => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
        'cpan_server_name'   => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
        'document_root'      => $prontus_varglb::DIR_SERVER,
        'no_check_dirs'      => 1,
        'ts'                 => $ts
    ) || glib_html_03::print_json_result_hash(lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR));

    # Lee xml del artic.
    my %campos_xml = $artic_obj->get_xml_content();

    # Arma friendly url para hacer el purge
    my %artic_data = (
        'fid' => $campos_xml{'_fid'},
        'url' => $campos_xml{'_url'},
        'ts' => $artic_obj->{ts},
        'prontus_id'  => $artic_obj->{prontus_id},
        'mv' => '',
        'ext' => lib_utils::get_file_extension($campos_xml{'_plt'})
    );

    # Obtener URL
    my $fileurl  = lib_prontus::parse_filef('%%_fileurl%%', \%artic_data);

    my $base_url = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_PROTOCOLO_FRONTEND'} . '://' . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'};
    # url completa
    $fileurl =  $base_url . $fileurl;

    my $analytics_utm = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_APP_ANALYTICS_UTM'};
    if ($fileurl =~ /\?/) { # tiene query string.
        $fileurl .= "&$analytics_utm";
    } else {
        $fileurl .= "?$analytics_utm";
    }

    lib_stdlog::print_err("fileurl[$fileurl] $campos_xml{$fotofija}\n");

    my $foto = '';
    if ($campos_xml{$fotofija} ne '') {
        $foto = $base_url . $campos_xml{$fotofija};
    }

    my %push_data = (
        'title'     => $campos_xml{'_txt_titular'},
        'message'   => $campos_xml{'_txt_bajada'},
        'url'       => $fileurl,
        'image'     => $foto
    );

    return \%push_data;
}
