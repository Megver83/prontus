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
# Ejecuta el script que reparsea los articulos de este prontus.
# -------------------------------BEGIN SCRIPT--------------------
# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
#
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

# ---------------------------------------------------------------
# MAIN.
# ---------------------------------------------------------------
main: {
    lib_utils::setUp();
    glib_cgi_05::new(); # Rescata parametros del formulario.
    my %FORM;
    $FORM{'prontus_id'} = glib_cgi_05::param('prontus_id');
    $FORM{'marca'} = glib_cgi_05::param('marca');
    $FORM{'ts'} = glib_cgi_05::param('ts') || '';

    my $msg_load = lib_utils::load_config_by_id($FORM{'prontus_id'});
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    if ($FORM{'ts'} ne '' && $FORM{'ts'} !~ /^\d{14}$/ || $FORM{'ts'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message("s3_download_check_error_ts"));
    }

    if ($FORM{'marca'} ne '' && $FORM{'marca'} !~ /^\w+$/ || $FORM{'marca'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message("s3_download_check_error_mark"));
    }

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    if (!lib_profile::check_profile_access('art_publish')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    my $params = "$FORM{'prontus_id'} $FORM{'ts'} $FORM{'marca'}";
    my $res = `ps auxww |grep prontus_s3_download_real.pl | grep $FORM{'prontus_id'} | grep $FORM{'ts'} | grep $FORM{'marca'} | grep -v grep | wc -l`;
    if ($res > 0) {
        glib_html_03::print_json_result(1 , 'BUSY');
    } else {
        my $dst = $prontus_varglb::DIR_SERVER.$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . "$prontus_varglb::DIR_EXMEDIA/";
        $dst .= substr($FORM{'ts'}, 0, 8) . "$prontus_varglb::DIR_MMEDIA/". $FORM{'marca'}.$FORM{'ts'}. '.mp4';

        glib_html_03::print_json_result(1 , 'OK') if (-s $dst);
        glib_html_03::print_json_result(1 , 'ERROR');
    }
}
