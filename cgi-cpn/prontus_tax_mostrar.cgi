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
# prontus_secc_guardar.cgi.
#
# ---------------------------------------------------------------
# UBICACION.
# -----------
# /prontus/.
#
# ---------------------------------------------------------------
# PROPOSITO.
# -----------
# Mantencion de taxonomías. Cambia el estado del campo "Mostrar"
# Regenera el mapa de sitio.
#
# ---------------------------------------------------------------
# LLAMADAS A SCRIPTS.
# ------------------------------
# Location: prontus_secc_admin.cgi (Administrador de Secciones).
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Desde pagina /cgi-cpn/prontus_tax_admin.cgi via Ajax o POST
#
# ---------------------------------------------------------------
# Tablas.
# -------------------
# SECC - TEMAS - SUBTEMAS.
# ---------------------------------------------------------------

# -------------------------------BEGIN SCRIPT---------------
# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ------------------------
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
use lib_encodes;
use lib_lang;
use lib_logproc;
use lib_parser;
use lib_profile;
use lib_prontus;
use lib_tax;
use lib_urlf5;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# -------------

our %FORM =();
our $BD = undef;

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos.
    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');
    # lib_stdlog::print_err($prontus_varglb::PRONTUS_ID."\n");

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    # Control de usuarios obligatorio
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();

    # user no valido
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    $FORM{'_entidad'} = glib_cgi_05::param('_entidad');
    $FORM{'_entidad'} = 'seccion' if ($FORM{'_entidad'} eq '');
    if ($FORM{'_entidad'} !~ /^(seccion|tema|subtema)$/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('tax_invalid_entity_type'));
    }

    if ($FORM{'_entidad'} eq 'tema') {
        $FORM{'_secc_id'} = glib_cgi_05::param('_secc_id');

        if ($FORM{'_secc_id'} !~ /^[0-9]+$/) {
            glib_html_03::print_json_result(0, lib_lang::get_message('tax_invalid_seccion'));
        }
    }

    if ($FORM{'_entidad'} eq 'subtema') {
        $FORM{'_tema_id'} = glib_cgi_05::param('_tema_id');

        if ($FORM{'_tema_id'} !~ /^[0-9]+$/) {
            glib_html_03::print_json_result(0, lib_lang::get_message('tax_invalid_tema'));
        }
    }

    $FORM{'_id'}= glib_cgi_05::param('_id');

    if (($FORM{'_id'} !~ /^[0-9]+$/) || (!$FORM{'_id'})) {
        glib_html_03::print_json_result(0, lib_lang::get_message('tax_invalid_id'));
    }

    $FORM{'_mostrar'}= glib_cgi_05::param('_mostrar');

    if ($FORM{'_mostrar'} !~ /^[01]$/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('tax_mostrar_invalid_field'));
    }

    # Conectar a BD
    my $msg;
    ($BD, $msg) = lib_bd::conectar_prontus_bd();

    if (!ref($BD)) {
        glib_html_03::print_json_result(0, $msg);
    }

    $msg = &do_update_tax_show();
    glib_html_03::print_json_result(0, $msg) if ($msg);

    lib_tax::make_mapa('', $BD);

    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        lib_tax::make_mapa($mv, $BD);
    }

    lib_tax::generar_json($BD);

    glib_html_03::print_json_result(1, '');
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# ---------------------------------------------------------------
sub do_update_tax_show {
    my $sql;
    my @params;

    @params = ($FORM{'_mostrar'}, $FORM{'_id'});
    if ($FORM{'_entidad'} eq 'seccion') {
        my $secc_table = lib_utils::get_table('secc');
        $sql = "update $secc_table set secc_mostrar = ? where secc_id = ? ";
    } elsif ($FORM{'_entidad'} eq 'tema') {
        my $temas_table = lib_utils::get_table('temas');
        $sql = "update $temas_table set temas_mostrar = ? where temas_id = ? ";
    } elsif ($FORM{'_entidad'} eq 'subtema') {
        my $subtemas_table = lib_utils::get_table('subtemas');
        $sql = "update $subtemas_table set subtemas_mostrar = ? where subtemas_id = ? ";
    }

    my $ret = glib_dbi_03::ejecutar_sql_param($BD, $sql, \@params);
    if ($BD->errstr) {
        lib_logproc::add_to_log(lib_lang::get_interpolated_message("tax_mostrar_error_updating", $BD->errstr));
        return '';
    }

    return '';
}
