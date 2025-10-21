#!/usr/bin/perl

# --------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# --------------------------------------------------------------

# -------------------------------COMENTARIO GLOBAL---------------
# ---------------------------------------------------------------
# PROPOSITO.
# -----------
# Listar los Prontus con sso activado pertenecientes a un mismo master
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

use File::Copy;
use JSON;
use glib_cgi_05;
use glib_fildir_03;
use glib_html_03;
use lib_lang;
use lib_prontus;
use lib_utils;
##/libs##

main: {
    lib_utils::setUp();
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

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO'} eq 'SI') {
        my @prontus_list = lib_prontus::get_prontus_sso_dirs();
        if (scalar(@prontus_list) >= 1) {
            my %hash = ('status' => 1, 'msg' => lib_lang::get_message('sso_get_list_ready'), 'prontus_list'=> \@prontus_list);
            glib_html_03::print_json_result_hash(\%hash);
        } else {
            glib_html_03::print_json_result(0, lib_lang::get_message('sso_get_list_error'));
        }
    } else {
        glib_html_03::print_json_result(0, lib_lang::get_message('sso_get_list_disabled'));
    }
}
