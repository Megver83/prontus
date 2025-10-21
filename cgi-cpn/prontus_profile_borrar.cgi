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

main: {
    lib_utils::setUp();
    glib_cgi_05::new();
    my %FORM;
    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');
    $FORM{'profile_id'} = glib_cgi_05::param('profile_id');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($FORM{'_prontus_id'});
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # user check
    ($prontus_varglb::USERS_ID, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::USERS_ID eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('profile')) {
        lib_prontus::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    if (lib_profile::check_exists($FORM{'profile_id'})) {
        lib_users::load_all_user_data();
        if (lib_profile::check_in_use($FORM{'profile_id'})) {
            glib_html_03::print_json_result(0, lib_lang::get_message('profile_borrar_profile_in_use'));
        } else {
            # Lo borra del hash.
            my $prontus_id = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO_MANAGER_ID'};
            my $action = "Delete Profile";
            $action .= " [$prontus_varglb::PROFILES{$prontus_id}{$FORM{'profile_id'}}{'name'}]";
            delete $prontus_varglb::PROFILES{$prontus_id}{$FORM{'profile_id'}};

            lib_profile::delete_profile($FORM{'profile_id'});
            lib_utils::write_log($action);
            glib_html_03::print_json_result(1, '');
        }
    } else {
        glib_html_03::print_json_result(0, lib_lang::get_message('profile_global_profile_nonexistent'));
    }
}
