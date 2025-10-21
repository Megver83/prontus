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

use Digest::MD5;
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

    if (!$FORM{'suscription'}) {
        lib_stdlog::print_err(lib_lang::get_interpolated_message('snp_invalid_sub', 1)."\n");
        glib_html_03::print_json_result(0, lib_lang::get_message('global_simple_error'));
    }

    my $json_out = eval { JSON::decode_json($FORM{'suscription'}) };

    if ($@) {
        lib_stdlog::print_err(lib_lang::get_interpolated_message('snp_invalid_sub', 2)."2\n");
        glib_html_03::print_json_result(0, lib_lang::get_message('global_simple_error'));
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_APP'} eq 'NO') {
        lib_stdlog::print_err(lib_lang::get_message('snp_disabled')."\n");
        glib_html_03::print_json_result(0, lib_lang::get_message('global_simple_error'));
    }

    my $base_url = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_API_SERVER'};

    if (!$base_url) {
        lib_stdlog::print_err(lib_lang::get_message('snp_invalid_api_server')."\n");
        glib_html_03::print_json_result(0, lib_lang::get_message('global_simple_error'));
    }

    if (!$FORM{'suscription'}) {
        lib_stdlog::print_err(lib_lang::get_interpolated_message('snp_invalid_sub', 3)."\n");
        glib_html_03::print_json_result(0, lib_lang::get_message('global_simple_error'));
    }

    $json_out = eval { JSON::decode_json($FORM{'suscription'}) };

    if ($@) {
        lib_stdlog::print_err(lib_lang::get_interpolated_message('snp_invalid_sub', 4)."4\n");
        glib_html_03::print_json_result(0, lib_lang::get_message('global_simple_error'));
    }

    lib_api_snp::initUA();
    $base_url = "$base_url/" if (substr($base_url, -1) ne '/');
    my $url_delete_user = $base_url ."api_v2/user/del_user";
    my $url_delete_device = $base_url ."api_v2/device/delete_device_by_hash";

    my %headers_post;
    $headers_post{'Content-Type'} = 'application/json';
    $headers_post{'API-KEY'} = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_API_KEY'};
    # lib_stdlog::print_err("base_url[$base_url] suscription[$FORM{'suscription'}]\n");

    my ($resp, $err) = lib_api_snp::api_delete($url_delete_device . "/" . Digest::MD5::md5_hex($FORM{'suscription'}), \%headers_post);
    # lib_stdlog::print_err("resp[$resp] err[$err]\n");

    if ($err ne '') {
        lib_stdlog::print_err(lib_lang::get_message('snp_cannot_unsubscribe')."\n");
        glib_html_03::print_json_result(0, lib_lang::get_message('global_simple_error'));
    }

    lib_stdlog::print_err(lib_lang::get_message('snp_unsubscribed')."\n");
    glib_html_03::print_json_result(1, lib_lang::get_message('snp_unsubscribed'));
}
