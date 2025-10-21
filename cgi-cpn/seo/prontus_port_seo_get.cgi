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
    # Para dejar disponibles las librerias de prontus
    $pathLibsProntus =~ s/\/[^\/]+$//;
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

our %FORM;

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

    # Control de usuarios obligatorio, aca se realiza la conexion a bd
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    if (!lib_profile::check_profile_access('seo')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    $FORM{"port"} = glib_cgi_05::param('_port');

    if ($FORM{"port"} eq "") {
        glib_html_03::print_json_result(0, lib_lang::get_message("port_seo_get_port_required"));
    }

    &obtener_data();
}

sub obtener_data {
    my $base_dir = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_EDIC . $prontus_varglb::DIR_BASEEDIC;
    my $port_seo_dir = "$base_dir/seo";

    my ($nom, $ext) = lib_utils::split_nom_y_extension($FORM{"port"});
    my $file = "$port_seo_dir/$nom.json";

    my $resp;
    $resp->{'port_name'} = $nom;
    $resp->{"title"} = "";
    $resp->{"description"} = "";

    my $jsonData;
    if (-f $file) {
        my $jsonBuffer = glib_fildir_03::read_file($file);
        $jsonData = JSON::from_json($jsonBuffer);
    }

    $resp->{"title"} = $jsonData->{"_seo_title"};
    $resp->{"description"} = $jsonData->{"_seo_description"};
    $resp->{"robots"} = $jsonData->{"_seo_robots"};
    $resp->{"fotofija"} = $jsonData->{"_seo_fotofija"} || '';
    $resp->{"multimedia_video"} = $jsonData->{"_seo_multimedia_video"} || '';
    $resp->{"multimedia_audio"} = $jsonData->{"_seo_multimedia_audio"} || '';
    $resp->{"url"} = $jsonData->{"_seo_url"} ||'';

    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        $resp->{"title_$mv"} = $jsonData->{"_seo_title_$mv"} || '';
        $resp->{"description_$mv"} = $jsonData->{"_seo_description_$mv"} || '';
    }

    $resp->{'status'} = 1;
    $resp->{'msg'} = "OK";

    glib_html_03::print_json_result_hash($resp);
}
