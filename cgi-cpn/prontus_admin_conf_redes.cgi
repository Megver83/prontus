#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ---------------------------------------------------------------

# -------------------------------COMENTARIO GLOBAL---------------
# ---------------------------------------------------------------
# PROPOSITO.
# -----------
# Modificar los datos de configuración para las redes sociales (Twitter y Facebook)
# ---------------------------------------------------------------
use utf8;
use strict;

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
use URI::Escape;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_parser;
use lib_profile;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(1);
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('config')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
    }

    # Generar pagina final
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_conf_redes.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    # Se parsean las vars de configuracion.
    #FACEBOOK
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FACEBOOK_POST'} eq 'SI') {
        $pagina =~ s/%%facebook_post_si%%/ checked="checked"/g;
        $pagina =~ s/%%facebook_post_no%%//g;
    } else {
        $pagina =~ s/%%facebook_post_si%%//g;
        $pagina =~ s/%%facebook_post_no%%/ checked="checked"/g;
    }

    $pagina =~ s/%%fb_page_id%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FB_PAGE_ID'}/g;
    $pagina =~ s/%%fb_app_id%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FB_APP_ID'}/g;
    $pagina =~ s/%%fb_app_secret%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FB_APP_SECRET'}/g;
    $pagina =~ s/%%fb_access_token%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FB_ACCESS_TOKEN'}/g;
    $pagina =~ s/%%fb_picture_wall%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FB_PICTURE_WALL'}/g;

    #TWITTER
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TWITTER_POST'} eq 'SI') {
        $pagina =~ s/%%twitter_post_si%%/ checked="checked"/g;
        $pagina =~ s/%%twitter_post_no%%//g;
    } else {
        $pagina =~ s/%%twitter_post_si%%//g;
        $pagina =~ s/%%twitter_post_no%%/ checked="checked"/g;
    }

    $pagina =~ s/%%tt_id%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TT_ID'}/g;
    $pagina =~ s/%%tt_consumer_key%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TT_CONSUMER_KEY'}/g;
    $pagina =~ s/%%tt_consumer_secret%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TT_CONSUMER_SECRET'}/g;
    $pagina =~ s/%%tt_auth_token%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TT_AUTH_TOKEN'}/g;
    $pagina =~ s/%%tt_auth_token_secret%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TT_AUTH_TOKEN_SECRET'}/g;
    $pagina =~ s/%%tt_googl_user%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TT_GOOGL_USER'}/g;
    $pagina =~ s/%%tt_googl_key%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TT_GOOGL_KEY'}/g;
    $pagina =~ s/%%tt_bitly_key%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TT_BITLY_KEY'}/g;
    $pagina =~ s/%%tt_bitly_user%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TT_BITLY_USER'}/g;
    $pagina =~ s/%%tt_picture_wall%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TT_PICTURE_WALL'}/g;

    #YOUTUBE
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_POST'} eq 'SI') {
        $pagina =~ s/%%youtube_post_si%%/ checked="checked"/g;
        $pagina =~ s/%%youtube_post_no%%//g;
    } else {
        $pagina =~ s/%%youtube_post_si%%//g;
        $pagina =~ s/%%youtube_post_no%%/ checked="checked"/g;
    }

    $pagina =~ s/%%youtube_appname%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_APPNAME'}/g;
    $pagina =~ s/%%youtube_client_id%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_CLIENT_ID'}/g;
    $pagina =~ s/%%youtube_client_secret%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_CLIENT_SECRET'}/g;
    $pagina =~ s/%%youtube_authorization_code%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_AUTHORIZATION_CODE'}/g;
    $pagina =~ s/%%youtube_refresh_token%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_REFRESH_TOKEN'}/g;
    $pagina =~ s/%%youtube_oauth_token%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_OAUTH_TOKEN'}/g;

    # limpiamos otras marcas
    $pagina =~ s/%%.*?\/%%//sg;

    lib_utils::print_html($pagina);
}
