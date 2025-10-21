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

    # user check
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('seo')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    $FORM{'site_name'}  = glib_cgi_05::param('site_name');
    $FORM{'site_url'}  = glib_cgi_05::param('site_url');
    $FORM{'logo_url'}  = glib_cgi_05::param('logo_url');
    $FORM{'publisher_name'}  = glib_cgi_05::param('publisher_name');
    $FORM{'twitter_url'}  = glib_cgi_05::param('twitter_url');
    $FORM{'facebook_url'}  = glib_cgi_05::param('facebook_url');
    $FORM{'url_buscador'}  = glib_cgi_05::param('url_buscador');
    $FORM{'data_type_art'}  = glib_cgi_05::param('data_type_art');
    $FORM{'url_articulo'}  = glib_cgi_05::param('url_articulo');
    $FORM{'titular_articulo'}  = glib_cgi_05::param('titular_articulo');
    $FORM{'imagen_articulo'}  = glib_cgi_05::param('imagen_articulo');
    $FORM{'tipo_autor'}  = glib_cgi_05::param('tipo_autor');
    $FORM{'autor_articulo'}  = glib_cgi_05::param('autor_articulo');
    $FORM{'nombre_video'}  = glib_cgi_05::param('nombre_video');
    $FORM{'desc_video'}  = glib_cgi_05::param('desc_video');
    $FORM{'thumbnail_video'}  = glib_cgi_05::param('thumbnail_video');
    $FORM{'query_input'}  = glib_cgi_05::param('query_input');

    if ($FORM{"data_type_art"} ne  "NewsArticle" || $FORM{"data_type_art"} ne  "Video") {
        glib_html_03::print_json_result(0, lib_lang::get_message("schema_save_error_data"));
    }

    my $buffer = lib_utils::load_cpan_core_plt('schema/Website.html');
    foreach my $seoKey (keys %FORM) {
        $buffer =~ s/##$seoKey##/$FORM{$seoKey}/sg;
    }
    glib_fildir_03::write_file($prontus_varglb::DIR_SERVER.$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}. "/artic/fecha/macros/prontus_schema.html", $buffer);

    $buffer = lib_utils::load_cpan_core_plt("schema/$FORM{'data_type_art'}.html");
    foreach my $seoKey (keys %FORM) {
        $buffer =~ s/##$seoKey##/$FORM{$seoKey}/sg;
    }
    glib_fildir_03::write_file($prontus_varglb::DIR_SERVER.$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}. "/edic/nroedic/macros/prontus_schema.html", $buffer);

    my $base_dir = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/$prontus_varglb::DIR_CPAN_DATA/seo";
    glib_fildir_03::check_dir($base_dir);

    my $file = "$base_dir/schema.json";

    glib_fildir_03::write_file($file, JSON::to_json(\%FORM));
    glib_html_03::print_json_result(1, lib_lang::get_message("schema_save_saved"));
}
