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
use lib_artic;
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
    # Rescatar parametros recibidos.
    glib_cgi_05::new();

    my %FORM;
    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');
    $FORM{'_ts'} = glib_cgi_05::param('_ts');
    $FORM{'_campo'} = glib_cgi_05::param('_campo');

    if (!$FORM{"_ts"}) {
        glib_html_03::print_json_result(0 ,"Campo _ts inválido.");
    }

	if (!$FORM{"_campo"}) {
		glib_html_03::print_json_result(0 ,"Campo _campo inválido.");
	}

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($FORM{'_prontus_id'});

    if ($msg_load ne '') {
        glib_html_03::print_json_result(0 ,$msg_load);
    }

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(1);
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }
    if (!lib_profile::check_profile_access('art_publish')) {
        glib_html_03::print_json_result(0, "La funcionalidad requerida no está disponible para su usuario.");
    }

	my ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();

    if (!ref($BD)) {
		lib_stdlog::print_err("Error conectar BD: $msg_err_bd\n");

        glib_html_03::print_json_result(0, "Error conectar BD: $msg_err_bd");
	}

    my @arts = split(",", $FORM{"_ts"});
    my %data;

    foreach my $ts (@arts) {
	    my $fechac = substr($ts, 0, 8);
	    my $fullpath = $prontus_varglb::DIR_SERVER .$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} .$prontus_varglb::DIR_ARTIC .'/' . $fechac .'/xml/' . $ts .'.xml';

        if (-f $fullpath) {
			my %campos_xml = %{lib_artic::carga_art_xml($fullpath)};

            if (defined $campos_xml{$FORM{"_campo"}}) {
                $data{$ts}{$FORM{"_campo"}} = $campos_xml{$FORM{"_campo"}};
            } else {
				$data{$ts}{$FORM{"_campo"}} = "";
            }
        }
    }

    my $resp;
    $resp->{'status'} = 1;
    $resp->{'msg'} = "";
    $resp->{'artics'} = \%data;

    glib_html_03::print_json_result_hash($resp);
}
