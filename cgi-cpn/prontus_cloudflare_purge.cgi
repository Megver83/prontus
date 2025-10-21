#!/usr/bin/perl
# --------------------------------------------------------------
# Purge de caché de CloudFlare. Global o por archivos.
# --------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# --------------------------------------------------------------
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
use LWP::UserAgent;
use Session;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_profile;
use lib_prontus;
use lib_users;
use lib_utils;
use lib_waitlock;
use prontus_auth;
##/libs##

our %FORM = ();

main: {
    lib_utils::setUp();
    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Control de usuarios obligatorio
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();

    # user no valido
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    if (!lib_profile::check_profile_access('maintenance')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    $FORM{'purge_all'} = glib_cgi_05::param('purge_all');
    $FORM{'purge_files'} = glib_cgi_05::param('purge_files');

    my $zone = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CLOUDFLARE_ZONE'};

    if ($FORM{'purge_all'} eq '1') {
        # Validar datos.
        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CLOUDFLARE'} eq 'NO' || $prontus_varglb::CLOUDFLARE_API_URL eq '' || $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CLOUDFLARE_API_TOKEN'} eq '' || $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CLOUDFLARE_ZONE'} eq '') {
            lib_stdlog::print_err("cloudflare: [$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CLOUDFLARE'}] , api_url: [$prontus_varglb::CLOUDFLARE_API_URL] , api_token: [$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CLOUDFLARE_API_TOKEN'}] , zone: [$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CLOUDFLARE_ZONE'}]\n");
            glib_html_03::print_json_result(0, lib_lang::get_message('cloudflare_purge_disabled'));
        }

        lib_utils::write_log('Purge Cache', 'Cloudflare All', '');
        # purge a todo.
        my %uri_post;
        my %datos_post;
        my %headers_post;
        my $zoneStatus;

        $uri_post{'action'} = 'purge_cache'; #  "purge_cache" -- Remove ALL files https://api.cloudflare.com/#zone-purge-all-files
        $headers_post{'Authorization'} = " Bearer $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CLOUDFLARE_API_TOKEN'}";
        $headers_post{'Content-Type'} = 'application/json';

        $uri_post{'zone'} = $zone;

        my ($resp, $err) = &post_purge_cache($prontus_varglb::CLOUDFLARE_API_URL, \%uri_post, \%headers_post, \%datos_post);
        #lib_stdlog::print_err("cloudflare purge files: api_token[$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CLOUDFLARE_API_TOKEN'}], zone[$zone] status[$err] resp[$resp]\n");

        if ($err) {
            $zoneStatus .= "[$zone] ERROR: $err\n";
        } else {
            utf8::encode($resp);
            my $json_resp = JSON::decode_json($resp);
            if ($json_resp->{'success'}) {
                $zoneStatus .= "[$zone] OK\n";
                glib_html_03::print_json_result(1, $zoneStatus);
            } else {
                $zoneStatus .= lib_lang::get_interpolated_message('cloudflare_purge_invalid_response', $zone)."\n";
            }
        }
        glib_html_03::print_json_result(0, $zoneStatus);

    } elsif ($FORM{'purge_files'} ne '') {
        lib_utils::write_log('Purge Cache', 'Files', '');

        my @files = split(/\n/, $FORM{'purge_files'});

        my $max_files = 100;
        if ((scalar @files) > $max_files) {
            glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cloudflare_purge_max_files', $max_files));
        }

        foreach my $file (@files) {
            next if (!$file);
            # debe empezar con /
            next if (substr($file, 0, 1) ne '/');

            lib_stdlog::print_err("cache purge file [$file]\n");
            lib_prontus::purge_cache($file);
        }

        # Llamar a cgi prontus_purge_cache
        lib_prontus::call_purge_proc();

        glib_html_03::print_json_result(1, 'OK');
    }
}

sub post_purge_cache {
    my $url = $_[0];
    my $uri_ref = $_[1];
    my $headers_ref = $_[2];

    $url = "$url/zones/$uri_ref->{'zone'}/$uri_ref->{'action'}";
    my $ua       = LWP::UserAgent->new();
    my $response = $ua->post( $url, %$headers_ref, Content => '{"purge_everything":true}' );

    if ($response->is_success) {
        return ($response->content, '');
    } else {
        return ('', $response->status_line);
    }
}
