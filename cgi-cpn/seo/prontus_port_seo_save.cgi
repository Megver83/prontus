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
use lib_urlf5;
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

    $FORM{"port"}        = glib_cgi_05::param('_port');
    $FORM{"title"}       = glib_cgi_05::param('title');
    $FORM{"description"} = glib_cgi_05::param('description');
    $FORM{"robots"}      = glib_cgi_05::param('robots');
    $FORM{"fotofija"}    = glib_cgi_05::param('fotofija');
    $FORM{"multimedia_video"}    = glib_cgi_05::param('multimedia_video');
    $FORM{"multimedia_audio"}    = glib_cgi_05::param('multimedia_audio');
    $FORM{"url"}         = glib_cgi_05::param('url') || '';
    $FORM{"url"} =~ s/[^\w\/\-.]+//g;

    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        $FORM{"title_" . $mv}       = glib_cgi_05::param('title_' . $mv)  || '';
        $FORM{"description_" . $mv} = glib_cgi_05::param('description_' . $mv)  || '';
    }

    &validate_port_seo();
    &save_port_seo_data();
}

sub validate_port_seo {
    if ($FORM{"port"} eq "") {
        glib_html_03::print_json_result(0, lib_lang::get_message("port_seo_save_port_required"));
    }

    if ($FORM{"title"} eq "") {
        glib_html_03::print_json_result(0, lib_lang::get_message("seo_save_title_required"));
    }

    if ($FORM{"description"} eq "") {
        glib_html_03::print_json_result(0, lib_lang::get_message("seo_save_description_required"));
    }

    if ($FORM{"fotofija"} eq "") {
        glib_html_03::print_json_result(0, lib_lang::get_message("seo_save_image_path_required"));
    }

    if ($FORM{"fotofija"} !~ /(?:.jpg|.jpeg|.png|.webp)$/i) {
        glib_html_03::print_json_result(0, lib_lang::get_message("seo_save_image_path_invalid"));
    }

    if ($FORM{"multimedia_video"} && $FORM{"multimedia_video"} !~ /.mp4$/i) {
        glib_html_03::print_json_result(0, lib_lang::get_message("seo_save_video_path_invalid"));
    }

    if ($FORM{"multimedia_audio"} && $FORM{"multimedia_audio"} !~ /(?:.mp3)$/i) {
        glib_html_03::print_json_result(0, lib_lang::get_message("seo_save_audio_path_invalid"));
    }
}

sub save_port_seo_data {
    my $base_dir = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}
                . $prontus_varglb::DIR_EDIC . $prontus_varglb::DIR_BASEEDIC;
    my $port_seo_dir = "$base_dir/seo";

    glib_fildir_03::check_dir($port_seo_dir);

    my $port_file = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_EDIC
                . $prontus_varglb::DIR_BASEEDIC. '/port/'. $FORM{"port"};

    my ($nom, $ext) = lib_utils::split_nom_y_extension($FORM{"port"});
    my $file = "$port_seo_dir/$nom.json";

    # Conectar a BD
    my ($bd, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (!ref($bd)) {
        glib_html_03::print_json_result(0, $msg_err_bd);
    }

    my $url_seo = $port_file;

    # friendly v5 activa
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
        my $result = lib_urlf5::get_file_data($bd, $port_file);
        if ($result) {
            $url_seo = $result->{'urlf5_url'};
        }
    } elsif ($FORM{"url"} ne '') {
        $url_seo = $FORM{"url"};
    }

    my %jsonData = (
        "_seo_title" => $FORM{"title"},
        "_seo_description" => $FORM{"description"},
        "_seo_robots" => $FORM{"robots"},
        "_seo_fotofija" => $FORM{"fotofija"},
        "_seo_multimedia_video" => $FORM{"multimedia_video"},
        "_seo_multimedia_audio" => $FORM{"multimedia_audio"},
        "_seo_url" => $url_seo
    );

    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        $jsonData{"_seo_title_$mv"} = $FORM{"title_$mv"};
        $jsonData{"_seo_description_$mv"} = $FORM{"description_$mv"};
    }

    glib_fildir_03::write_file($file, JSON::to_json(\%jsonData));
    glib_html_03::print_json_result(1, lib_lang::get_message("seo_save_saved"));
}
