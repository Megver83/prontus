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
# SCRIPT.
# -----------
# Administrador de MaM
#
# ---------------------------------------------------------------
# UBICACION.
# -----------
# /cgi-cpn/mam/mam_list.cgi
#
# PROPOSITO.
# -----------
# Lista los relatos del mam
#
# ---------------------------------------------------------------
# LLAMADAS A SCRIPTS.
# ------------------------------
# no registra.
#
# ---------------------------------------------------------------
# ARCHIVOS DE ENTRADA.
# ------------------------
# ---------------------------------------------------------------
# -------------------------------BEGIN SCRIPT--------------------

use strict;
use utf8;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibsProntus = $Bin;
    unshift(@INC,$pathLibsProntus);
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
use lib_mam;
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

    # Rescatar parametros recibidos.
    glib_cgi_05::new();

    # cargar configuracion de prontus
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }
    # validar usuario
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(0);
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }



    # validar permisos
    if (!lib_profile::check_profile_access('art_publish')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    my $ts = glib_cgi_05::param('_ts');
    if ($ts !~ /^\d{14}$/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('mam_save_first'));
    }

    my $order = glib_cgi_05::param('order') || 'last';

    my $mam_dir = lib_mam::getPathMaM($ts);
    my @lisdir = glib_fildir_03::lee_dir($mam_dir);

    my $counter = 0;
    my @list;
    # lee los relatos independientes
    foreach my $entry (sort {sort_json_list($a,$b)} @lisdir) {
        next if ($entry !~ /^(\d+)\.json$/);
        my $buffer_index = glib_fildir_03::read_file_bin($mam_dir . '/' . $entry);

        if ($buffer_index ne '') {
            my $hash = eval { JSON::decode_json($buffer_index) };
            if ($@) {
                lib_stdlog::print_err(lib_lang::get_interpolated_message('global_json_file_decode_error', $@, $entry, $buffer_index), "\n");
                next;
            } else {
                push(@list, $hash);
            }
        }
        $counter++;
        last if ($order eq 'last' && $counter == 10);
    }

    my %result = ('status' => 1, 'msg' => 'OK', 'list' => \@list);
    glib_html_03::print_json_result_hash(\%result);
}


sub sort_json_list {
    my ($a, $b) = @_;
    $a =~ /^(\d+)\.json$/;
    my $index_a = $1;
    $b =~ /^(\d+)\.json$/;
    my $index_b = $1;
    if ($index_a < 0) {
        return 1;
    }
    if ($index_b < 0) {
        return -1;
    }
    return $index_b <=> $index_a;
}
