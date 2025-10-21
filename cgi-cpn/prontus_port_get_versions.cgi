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
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    # Rescatar parametros recibidos
    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id') || '';
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID) ;
    if ($msg_load ne '') {
       glib_html_03::print_json_result(0, "Ha ocurrido un error: $msg_load");
    }

    # user check
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    # Permiso de acceso
    if (($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ADMIN_PORT'} ne 'SI') or !lib_profile::check_profile_access('pltport')) {
        glib_html_03::print_json_result(0, "La funcionalidad requerida no está disponible para su usuario");
    }

    my $port = glib_cgi_05::param('_port');
    if ($port !~ /^[\w\-]+\.\w+$/) {
        glib_html_03::print_json_result(0, 'Portada no válida.');
    }

    my $edic = glib_cgi_05::param('_edic');
    if ($edic ne 'base' && $edic !~ /^\d{4}_\d{2}_\d{2}_\d+$/) {
        glib_html_03::print_json_result(0, 'Edición no válida');
    }

    my $path_xml = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_EDIC . "/$edic/xml/bak/$port";
    $path_xml =~ s/\.\w+$/\.xml\*/;

    my @result;
    my @files = glob($path_xml);
    foreach my $file (sort @files) {
        next if (substr($file, 0, 1)  eq '.');
        $file =~ m|/([^/]+)$|;
        my $ver = $1;

        my $buffer = glib_fildir_03::read_file($file);
        my $counter = 0;
        while ($buffer =~ /<file>/g) {
            $counter++;
        }

        push @result, {'modtime' => (stat($file))[9], 'file' => $ver, 'artic_count' => $counter};
    }

    # Presentar informacion.
    my $response;
    $response->{'status'} = 1;
    $response->{'msg'} = 'OK';
    $response->{'data'} = \@result;

    glib_html_03::print_json_result_hash($response, 0);
}
