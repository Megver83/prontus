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
# prontus_tags_cambia_st.cgi
#
# ---------------------------------------------------------------
# UBICACION.
# -----------
# /prontus/.
#
# ---------------------------------------------------------------
# PROPOSITO.
# -----------
# Cambiar el valor de mostrar un tag (0 o 1).
#
# ---------------------------------------------------------------
# LLAMADAS A SCRIPTS.
# ------------------------------
# prontus_tags_admin.cgi
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Desde el administrador de tags.
#
# ---------------------------------------------------------------
# ARCHIVOS DE ENTRADA.
# ------------------------
# Plantillas:
#
# ---------------------------------------------------------------
# ARCHIVOS DE SALIDA.
# ------------------------
# Paginas web: No registra. El resultado se imprime directamente hacia el browser.
#
# ---------------------------------------------------------------
# Tablas.
# -------------------
# tags
# ---------------------------------------------------------------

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
use lib_parser;
use lib_profile;
use lib_prontus;
use lib_tags;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos.
    glib_cgi_05::new();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Control de usuarios obligatorio
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();

    # user no valido
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('tags')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    my %FORM;
    $FORM{'_id_tag'} = glib_cgi_05::param('_id_tag');
    if ($FORM{'_id_tag'} !~ /^(\d+)$/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('tags_invalid_id'));
    }

    $FORM{'_new_st'} = glib_cgi_05::param('_new_st');
    if ($FORM{'_new_st'} !~ /^[10]$/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('tags_cambia_st_invalid_state'));
    }

    # Conectar a BD
    my ($BD, $msg) = lib_bd::conectar_prontus_bd();
    if (! ref($BD)) {
        glib_html_03::print_json_result(0, $msg);
    }

    $msg = lib_tags::change_state_tag($BD, $FORM{'_new_st'}, $FORM{'_id_tag'});
    if ($msg) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message($msg, $BD->errstr));
    }

    lib_tags::generar_json($BD);

    # Generar mapa de tags.
    lib_tags::make_mapa_tags('', $BD);
    # multivistas
    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        lib_tags::make_mapa_tags($mv, $BD);
    }
    glib_html_03::print_json_result(1, '');
}
