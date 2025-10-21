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
use lib_prontus;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();
    my $ts = glib_cgi_05::param('_ts') || '';
    if ($ts !~ /^\d{14}$/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_ts'));
    }

    my $tag = glib_cgi_05::param('_tag') || '';
    $tag = lc $tag;
    if ($tag !~ /^[a-z0-9_]+$/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('artic_version_invalid_tag'));
    }

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id') || '';
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # user check
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }
    if (!lib_profile::check_profile_access('art_publish')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    my $fechac = substr($ts, 0, 8);

    my $path_bkp = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_BKP . "/$fechac";
    my $path_xml = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_ARTIC . "/$fechac/xml/$ts.xml";

    # Se lee el archivo xml y se asigna contenido al objeto artic.
    my $xml_data = glib_fildir_03::read_file($path_xml);

    # buscamos el tag y el tiempo de modificación
    my %campos = lib_prontus::getCamposXml($xml_data, "$tag,_modtime");
    my @arts = {'modtime' => $campos{'_modtime'} + 0, 'tag' => $campos{$tag}};

    my @files = glob("$path_bkp/$ts*");
    foreach my $file (@files) {
        $xml_data = glib_fildir_03::read_file($file);
        %campos = lib_prontus::getCamposXml($xml_data, "$tag,_modtime");
        my $new = 1;
        next if (!$campos{$tag});
        # quita doble encodeo html de &, &amp; vienen como &amp;amp;
        $campos{$tag} =~ s/&amp;/&/g;
        foreach my $art (@arts){
            if ($art->{'tag'} eq $campos{$tag}) {
                $new = 0;
                last;
            }
        }
        if ($new){
            push @arts, {'modtime' => $campos{'_modtime'} + 0, 'tag' => $campos{$tag}};
        }
    }

    # Presentar informacion.
    my $response;
    $response->{'status'} = 1;
    $response->{'msg'} = 'OK';
    $response->{'data'} = \@arts;

    glib_html_03::print_json_result_hash($response);
}
