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
# Borrar una categoria y su url asociada, si esta en uso no se borra
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
# NO
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# solo web
# ---------------------------------------------------------------
# PLANTILLAS HTML UTILIZADAS.
# ----------------------------
# Ninguna
# ---------------------------------------------------------------
# ---------------------------------------------------------------
# TABLAS UTILIZADAS.
# -------------------
# multitag_art_s
# multitag_art_st
# multitag_art_t
# multitag_s
# multitag_st
# multitag_t
# ---------------------------------------------------------------
# -------------------------------BEGIN SCRIPT---------------
# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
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
use lib_profile;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();
    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }
    my %FORM;
    $FORM{'MULTITAG_ID'} = glib_cgi_05::param('id');
    $FORM{'TYPE'} = glib_cgi_05::param('type');

    my ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();

    if (!ref($BD)) {
        lib_stdlog::print_err($msg_err_bd, "\n");
        glib_html_03::print_json_result(0, $msg_err_bd);
    }

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    if (!lib_profile::check_profile_access('multitag')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    if (!$FORM{'MULTITAG_ID'} || !$FORM{'TYPE'}) {
        glib_html_03::print_json_result(0, lib_lang::get_message('multitag_not_type_or_id'));
    } else {
        &elimina_item($FORM{'MULTITAG_ID'}, $FORM{'TYPE'}, $BD);
    }

    glib_html_03::print_json_result(1, '');
}

sub elimina_item {
    my ($id, $type, $BD) = @_;

    my $res = '';

    if ($type eq 'seccion') {
        $type = 's';
    } elsif ($type eq 'tema') {
        $type = 't';
    } elsif ($type eq 'subtema') {
        $type = 'st';
    }

    if ($type ne 's' and $type ne 't' and $type ne 'st') {
        glib_html_03::print_json_result(0, lib_lang::get_message('multitag_unknown_type'));
    } else {
        if (!&en_uso($id, $type, $BD)) {
            my $multitag_table = lib_utils::get_table("multitag_$type");
            my $sql = "delete from $multitag_table where multitag_$type\_id = ?";
            my @params = ($id);
            my @cols = ();
            glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($res));
        } else {
            glib_html_03::print_json_result(0, lib_lang::get_message('multitag_error_in_use'));
        }
    }
}

sub en_uso {
    my ($id, $type, $BD) = @_;
    my ($sql, $salida, $count);

    if ($type eq 'seccion') {
        $type = 's';
    } elsif ($type eq 'tema') {
        $type = 't';
    } elsif ($type eq 'subtema') {
        $type = 'st';
    }

    if ($type ne 's' and $type ne 't' and $type ne 'st') {
        # Normalmente devuelve un número entero.
        # Este valor hará fallar las consultas como if (!&en_uso())
        return 'error';
    }

    my $multitag_art_table = lib_utils::get_table("multitag_art_$type");
    $sql = "select count(*) from $multitag_art_table where multitag_art_$type\_id = ?";
    my @params = ($id);
    $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($count));
    $salida->fetch;
    $salida->finish;

    return $count;
}
