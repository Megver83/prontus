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
# UBICACION.
# -----------
# /cgi-cpn/.
#
# ---------------------------------------------------------------
# PROPOSITO.
# -----------
# Mantencion Secciones. Asigna orden a cada sección, tema o subtema.
# Regenera el mapa del sitio.
# Usada cuando se cambia la posición de una sección, tema o subtema
# por drag&drop en el administrador de categorías.
#
# ---------------------------------------------------------------
# LLAMADAS A SCRIPTS.
# ------------------------------
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Por Ajax desde el administrador de categorías.
# E.g.: POST a /cgi-cpn/prontus_tax_guardarpos.cgi
# params: {
# _prontus_id: [nombre del prontus],
# _pos2:1, # 2 es el id de la sección en BD, 1 es la nueva posición.
# _pos1:2,
# _pos3:3,
# _pos4:4,
# ...
# _entidad:'seccion'
# }
# ---------------------------------------------------------------
# ARCHIVOS DE ENTRADA.
# ------------------------
# N/A
# ---------------------------------------------------------------
# ARCHIVOS DE SALIDA.
# ------------------------
# Paginas web: No registra.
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

our %FORM = ();
our $BD = undef;

main: {
    # Rescatar parametros recibidos.
    lib_utils::setUp();
    glib_cgi_05::new();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    $FORM{'_entidad'} = glib_cgi_05::param('_entidad') || 'seccion';
    if ($FORM{'_entidad'} ne 'seccion' or $FORM{'_entidad'} ne 'tema' or $FORM{'_entidad'} ne 'subtema') {
        glib_html_03::print_json_result(0, lib_lang::get_message('tax_invalid_entity_type'));
    }

    # Control de usuarios obligatorio
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();

    # user no valido
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    if (!lib_profile::check_profile_access('taxs')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    # Conectar a BD
    my $msg;
    ($BD, $msg) = lib_bd::conectar_prontus_bd();
    if (! ref($BD)) {
        glib_html_03::print_json_result(0, $msg);
    }

    $msg = &guarda_pos();
    lib_tax::generar_json($BD);

    glib_html_03::print_json_result(0, $msg) if ($msg);

    lib_tax::make_mapa('', $BD);

    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        lib_tax::make_mapa($mv, $BD);
    }

    glib_html_03::print_json_result(1, '');
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# ---------------------------------------------------------------
# Asigna posición a una taxonomía relativa a las demás de su clase.
# @param hash %campos con posición e id.
# @return string $msg éxito o error.
sub guarda_pos {
    my (%campos) = glib_cgi_05::param();
    my $msg;
    my $sql;
    my $counter = 0; # para verificar si se hizo algo y no responder "invocacion correcta" cuando no pasaron entidades.

    foreach my $nom_campo (%campos) {
        # Rescatar datos y validar
        next if ($nom_campo !~ /^_pos([0-9]+)$/);
        $counter += 1;
        my $id = $1; # _pos[num] contiene el id de la entidad en BD.
        next if (!$id);
        my $pos = glib_cgi_05::param($nom_campo);

        if ($pos !~ /^[0-9]+$/) {
            $msg .= lib_lang::get_interpolated_message("tax_guardarpos_invalid_id_position", $id);
            next;
        }

        # Saving de posiciones
        my @params = ($pos, $id);
        if ($FORM{'_entidad'} eq 'seccion') {
            my $secc_table = lib_utils::get_table('secc');
            $sql = "update $secc_table set secc_orden = ? where secc_id = ? ";
        } elsif ($FORM{'_entidad'} eq 'tema') {
            my $temas_table = lib_utils::get_table('temas');
            $sql = "update $temas_table set temas_orden = ? where temas_id = ? ";
        } elsif ($FORM{'_entidad'} eq 'subtema') {
            my $subtemas_table = lib_utils::get_table('subtemas');
            $sql = "update $subtemas_table set subtemas_orden = ? where subtemas_id = ? ";
        }
        # lib_stdlog::print_err("[$sql]\n");
        glib_dbi_03::ejecutar_sql_param($BD, $sql, \@params);

        if ($BD->errstr) {
            lib_stdlog::print_err(lib_lang::get_interpolated_message("tax_guardarpos_error_updating_int", $BD->errstr));
            return lib_lang::get_message('tax_guardarpos_error_updating');
        }
    }

    if ($counter == 0) {
        $msg .= lib_lang::get_message('tax_guardarpos_no_entities');
    }

    return $msg;
}
