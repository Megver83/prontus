#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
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

our %FORM;

main: {
    lib_utils::setUp();

    # Rescatar parametros recibidos
    glib_cgi_05::new();
    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');

    $FORM{'profile_id'} = glib_cgi_05::param('profile_id');
    $FORM{'profile_nombre'} = glib_cgi_05::param('profile_nombre');
    $FORM{'profile_description'} = glib_cgi_05::param('profile_description');
    $FORM{'profile_grupos'} = glib_cgi_05::param('profile_grupos');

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

    my $msg = &valida_profile();

    glib_html_03::print_json_result(0, $msg) if ($msg); # la cgi termina acá si hubo un error de validación.

    &save_profile();
    my $action = "Create Profile";
    $action = "Update Profile" if ($FORM{'profile_id'} ne '');
    my @grupos = split(/,/, $FORM{'profile_grupos'} );
    my $grupos = join(', ', @grupos);
    $action .= " [$FORM{'profile_nombre'}]:  [$grupos]";
    lib_utils::write_log($action);

    glib_html_03::print_json_result(1, lib_lang::get_message('profile_sbmit_data_saved'));
}

sub valida_profile {
    if ($FORM{'profile_nombre'} eq '') {
        return lib_lang::get_message('profile_sbmit_name_required');
    }

    if ($FORM{'profile_description'} eq '') {
        return lib_lang::get_message('profile_sbmit_description_required');
    }

    if ($FORM{'profile_grupos'} eq '') {
        return lib_lang::get_message('profile_sbmit_select_permission');
    }

    if ($FORM{'profile_id'} ne '' && !lib_profile::check_exists($FORM{'profile_id'})) {
        return lib_lang::get_message('profile_global_profile_nonexistent');
    }

    return '';
}

sub save_profile {
    if ($FORM{'profile_id'} eq '') {
        $FORM{'profile_id'} = undef;
    }
    my $prontus_id = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO_MANAGER_ID'};
    $prontus_varglb::PROFILES{$prontus_id}{$FORM{'profile_id'}}{'name'} = $FORM{'profile_nombre'};
    $prontus_varglb::PROFILES{$prontus_id}{$FORM{'profile_id'}}{'description'} = $FORM{'profile_description'};
    $prontus_varglb::PROFILES{$prontus_id}{$FORM{'profile_id'}}{'groups_permissions'} = $FORM{'profile_grupos'};

    lib_profile::save_profile($FORM{'profile_nombre'}, $FORM{'profile_description'}, $FORM{'profile_grupos'}, $FORM{'profile_id'});

}
