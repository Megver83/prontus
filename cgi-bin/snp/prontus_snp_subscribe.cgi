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
    my $pathLibs = $Bin;
    unshift(@INC, $pathLibs);

    $pathLibs =~ s/\/[^\/]+$//;
    unshift(@INC,$pathLibs);

    $pathLibs =~ s/\/[^\/]+$/\/cgi\-cpn/;
    unshift(@INC,$pathLibs);
}

##libs##
use lib_stdlog;
lib_stdlog::set_stdlog($0, 51200);
use prontus_varglb;
prontus_varglb::init();

use File::Copy;
use JSON;
use LWP::ConnCache;
use LWP::UserAgent;
use glib_cgi_05;
use glib_fildir_03;
use glib_html_03;
use lib_api_snp;
use lib_lang;
use lib_utils;
##/libs##

main: {
    lib_utils::setUp();
    glib_cgi_05::new();

    my %FORM = ();
    $FORM{'prontus_id'} = glib_cgi_05::param('prontus_id');
    $FORM{'suscription'} = glib_cgi_05::param('suscription');

    my $msg_load = lib_utils::load_config_by_id($FORM{'prontus_id'});
    if ($msg_load ne '') {
        lib_stdlog::print_err($msg_load , "\n");
        glib_html_03::print_json_result(0, lib_lang::get_message("global_simple_error"));
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_APP'} eq 'NO') {
        lib_stdlog::print_err(lib_lang::get_message('snp_disabled')."\n");
        glib_html_03::print_json_result(0, lib_lang::get_message('global_simple_error'));
    }

    my $base_url = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_API_SERVER'};
    if (!$base_url) {
        lib_stdlog::print_err("Invalid snp api server\n");
        glib_html_03::print_json_result(0, lib_lang::get_message('global_simple_error'));
    }

    if (!$FORM{'suscription'}) {
        lib_stdlog::print_err("Invalid suscription 1\n");
        glib_html_03::print_json_result(0, lib_lang::get_message('global_simple_error'));
    }

    my $json_out = eval { JSON::decode_json($FORM{'suscription'}) };
    if ($@) {
        lib_stdlog::print_err("Invalid suscription 2\n");
        glib_html_03::print_json_result(0, lib_lang::get_message('global_simple_error'));
    }

    $base_url = "$base_url/" if (substr($base_url, -1) ne '/');
    # lib_stdlog::print_err("base_url[$base_url] suscription[$FORM{'suscription'}]\n");

    my $url_set_user = $base_url . "api_v2/user/set_user";
    my $url_set_device = $base_url . "api_v2/device/set_device";
    my $url_delete_user = $base_url ."api_v2/user/del_user";

    my %headers_post;
    $headers_post{'Content-Type'} = 'application/json';
    $headers_post{'API-KEY'} = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_API_KEY'};
    # lib_stdlog::print_err("url_set_user[$url_set_user]\n");

    lib_api_snp::initUA();

    my $username = &genUUID();
    my $set_user_data = '{"username":"' . $username . '","app_id":"' . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_API_APP_ID'} . '"}';
    my ($resp1, $err1) = lib_api_snp::api_post($url_set_user, \%headers_post, $set_user_data);
    # lib_stdlog::print_err("resp1[$resp1] err1[$err1] set_user_data[$set_user_data]\n");

    if ($err1 ne '') {
        lib_stdlog::print_err("Error: Can't create user\n");
        glib_html_03::print_json_result(0, lib_lang::get_message('global_simple_error'));
    }

    my $resp1_json = JSON::from_json($resp1);
    my $user_id = $resp1_json->{'message'}->{'uuid'};
    # lib_stdlog::print_err("user_id[$user_id]\n");

    my $device_token = $FORM{'suscription'};
    $device_token =~ s/"/\\"/sg;

    if ($user_id ne '') {
        my $set_device_data = '{"app_id":"' . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_API_APP_ID'} . '","device_token":"' . $device_token . '","platform":"web","user_id":"' . $user_id . '","username":"' . $username . '"}';
        # lib_stdlog::print_err("set_device_data[$set_device_data] url_set_device[$url_set_device]\n");

        my ($resp2, $err2) = lib_api_snp::api_post($url_set_device, \%headers_post, $set_device_data);
        # lib_stdlog::print_err("resp2[$resp2] err1[$err2]\n");

        if ($err2 ne '') {
            # Borra el usuario recien creado.
            lib_api_snp::api_delete($url_delete_user . "/$user_id", \%headers_post);

            lib_stdlog::print_err(lib_lang::get_interpolated_message('snp_device_error', '1')."\n");
            glib_html_03::print_json_result(0, lib_lang::get_message('global_simple_error'));
        }

        my $resp2_json = JSON::from_json($resp2);
        if ($resp2_json->{'message'}->{'code'} ne '200') {
            lib_api_snp::api_delete($url_delete_user . "/$user_id", \%headers_post);

            lib_stdlog::print_err(lib_lang::get_interpolated_message('snp_device_error', '2')."\n");
            glib_html_03::print_json_result(0, lib_lang::get_message('global_simple_error'));
        }

    } else {
        lib_stdlog::print_err(lib_lang::get_interpolated_message('snp_user_error', '2')."\n");
        glib_html_03::print_json_result(0, lib_lang::get_message('global_simple_error'));
    }

    lib_stdlog::print_err(lib_lang::get_message('snp_subscribed')."\n");
    glib_html_03::print_json_result(1, lib_lang::get_message('snp_subscribed'));
}

sub genUUID {
    my $uuid;
    my @set = ('a'..'z',0..9);
    my $num = $#set;

    $uuid .= $set[rand($num)] for 1..8;
    $uuid .= '-';
    for (1..3) {
        $uuid .= $set[rand($num)] for 1..4;
        $uuid .= '-';
    }

    $uuid .= $set[rand($num)] for 1..12;

    return $uuid;
}
