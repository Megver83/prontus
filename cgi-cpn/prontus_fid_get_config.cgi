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
    unshift(@INC, $pathLibsProntus);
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
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_profile;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

our %FORM = ();

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();

    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');
    $FORM{'filename'} = glib_cgi_05::param('filename');

    my $msg_load = lib_utils::load_config_by_id($FORM{'_prontus_id'});

    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # user check
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    if (!lib_profile::check_profile_access('fid_editor')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    if ($FORM{'filename'} !~ /^[a-zA-Z0-9_]+$/) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('fid_global_error_wrong_fid_name', $FORM{'filename'}));
    }

    &obtener_config();
};

sub obtener_config {
    my $dir = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/fid/editor";
    my $filepath = "$dir/$FORM{'filename'}.json";

    if (-f $filepath) {
        my $bufferJson = glib_fildir_03::read_file_bin($filepath);
        my $jsonHashRef = JSON::decode_json($bufferJson);
        my $resp;

        $resp->{'status'}   = 1;
        $resp->{'msg'}      = "";
        $resp->{'config'}   = $jsonHashRef;

        glib_html_03::print_json_result_hash($resp);
    } else {
        glib_html_03::print_json_result(0, lib_lang::get_message('fid_get_config_error_config_missing'));
    }
}
