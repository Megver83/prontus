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
# Mostrar el administrador de multitag
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# solo web
# ---------------------------------------------------------------
# PLANTILLAS HTML UTILIZADAS.
# ----------------------------
# <dir_publicador>/cpan/core/prontus_multitag_admin.html
# ---------------------------------------------------------------
# ---------------------------------------------------------------
# TABLAS UTILIZADAS.
# -------------------
# NO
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
    unshift(@INC,$pathLibsProntus); # Para dejar disponibles las librerias de prontus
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

# variable global al script
our $BD = undef;

main:{
    lib_utils::setUp();

    # Rescatar parametros recibidos
    glib_cgi_05::new();

    my $tags_max_display = lib_tags::get_max_tags_search_result();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }
    # Control de usuarios obligatorio
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(1);
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_simple_error'), $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('multitag')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
    }

    # chequeamos que exista el directorio de cache de multitag
    my $dir = $prontus_varglb::DIR_SERVER .
            $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} .
            $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_MULTITAG'};

    if (!(glib_fildir_03::check_dir($dir)) ) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_interpolated_message('multitag_unable_create_cache_dir', $dir));
    }

    my %FORM;
    $FORM{'search'} = glib_cgi_05::param('search');
    $FORM{'search'} = glib_str_03::trim(lib_prontus::despulga_item_tag($FORM{'search'}));

    $FORM{'vistas'} = int glib_cgi_05::param('vistas');

    $FORM{'page'} = int glib_cgi_05::param('page');
    $FORM{'page'}--;
    $FORM{'page'} = '0' if ($FORM{'page'}<=0);

    my $desde_nroreg = $FORM{'page'} * $tags_max_display;

    # Conectar a BD
    my $msg_err_bd;
    ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (!ref($BD)) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_err_bd);
    }

    # Carga la plantilla
    my $pagina = lib_utils::load_cpan_core_plt('core/prontus_multitag_admin.html');
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    $pagina = lib_prontus::parse_multivistas($pagina, '', 'VISTA_LOOP_ROW');
    $pagina = lib_prontus::parse_multivistas($pagina, '', 'VISTA_LOOP_EDIT');
    $pagina = lib_prontus::parse_multivistas($pagina, '', 'VISTA_LOOP_NAV');
    $pagina = lib_prontus::parse_multivistas($pagina, '', 'VISTA_LOOP_NEW');

    lib_utils::print_html($pagina);
} # main
