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
# prontus_tags_guardar.cgi
#
# ---------------------------------------------------------------
# UBICACION.
# -----------
# /prontus/.
#
# ---------------------------------------------------------------
# PROPOSITO.
# -----------
# Mantencion Tags. Crea, actualiza y/o elimina.
#
# ---------------------------------------------------------------
# LLAMADAS A SCRIPTS.
# ------------------------------
# Location: prontus_tags_admin.cgi (Administrador de Tags).
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Desde pagina 'Administrar Tags'
#
# ---------------------------------------------------------------
# ARCHIVOS DE ENTRADA.
# ------------------------
#
# ---------------------------------------------------------------
# ARCHIVOS DE SALIDA.
# ------------------------
#
# ---------------------------------------------------------------
# Tablas.
# -------------------
# tags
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
use lib_tags;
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

    $FORM{'_id'}= glib_cgi_05::param('_id');
    if ($FORM{'_id'} ne '') { # editamos un tag
        if (($FORM{'_id'} !~ /^[0-9]+$/) || (!$FORM{'_id'})) {
            glib_html_03::print_json_result(0, lib_lang::get_message('tags_invalid_id'));
        }
    }

    $FORM{'_nom'} = glib_str_03::trim(glib_cgi_05::param('_nom'));
    if ($FORM{'_nom'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message('tags_guardar_input_item'));
    }

    $FORM{'_nom'} = lib_prontus::despulga_item_tag($FORM{'_nom'});
    if ($FORM{'_nom'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message('tags_guardar_item_min_char'));
    } else {
        my $strlen = length($FORM{'_nom'});
        if ($strlen < 2) {
            glib_html_03::print_json_result(0, lib_lang::get_message('tags_guardar_item_min_char'));
        }
    }

    $FORM{'_port'} = glib_cgi_05::param('_port');
    if (defined($FORM{'_port'}) && $FORM{'_port'} ne '') {
        # elimina caracteres no validos de una url
        $FORM{'_port'} =~ s/[^A-Za-z0-9-._~:\/?#\[\]@!\$&'\(\)\*+,;=]+//g;
    } else {
        $FORM{'_port'} = '';
    }

    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        my $k = '_nom' . "-$mv"; # ej: _nom-pda
        my $nom = glib_cgi_05::param($k);
        $nom = lib_prontus::despulga_item_tag(glib_str_03::trim($nom));
        $nom = $FORM{'_nom'} if (!$nom);
        my $strlen_mv = length($nom);
        if ($strlen_mv < 2) {
            glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('tags_guardar_item_min_char_view', $mv));
        }
    }

    # Conectar a BD
    my $msg_err_bd;
    ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (! ref($BD)) {
        glib_html_03::print_json_result(0, $msg_err_bd);
    }

    my $new_id;
    my $msg;

    if ($FORM{'_id'}) {
        $msg = &do_update_tag();
        $new_id = $FORM{'_id'};
    } else {
        ($msg, $new_id) = &do_insert_tag();
    };

    # Generar mapa de tags.
    lib_tags::make_mapa_tags('', $BD);

    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        lib_tags::make_mapa_tags($mv, $BD);
    }

    glib_html_03::print_json_result(0, $msg, 1, 1) if ($msg);

    my $resp;
    $resp->{'status'} = 1;
    $resp->{'theId'} = $new_id;
    $resp->{'theName'} = lib_encodes::escape_xml($FORM{'_nom'});

    # En el caso de existir multivista, devolver tambien.
    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        my $k = '_nom' . "-$mv"; # ej: _nom-pda
        my $nom = glib_cgi_05::param($k);
        $nom = lib_prontus::despulga_item_tag(glib_str_03::trim($nom));
        $nom = $FORM{'_nom'} if (!$nom);
        $resp->{'theName_' . $mv} = lib_encodes::escape_xml($nom);
    }

    lib_tags::generar_json($BD);

    glib_html_03::print_json_result_hash($resp);
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# ---------------------------------------------------------------

sub do_insert_tag {
    # Comprobar si el nombre ya existe.
    my $msg = lib_tags::check_nom($BD, 0, $FORM{'_nom'});
    return ($msg, 0) if ($msg ne '');

    # Inserta registro en la tabla.
    my $nom4vistas = &get_vistas_tag();
    my $id = lib_tags::insert_tag($BD, undef, $FORM{'_nom'}, '1', $nom4vistas, $FORM{'_port'});
    if (!$id) {
        my $error = lib_lang::get_message("tags_guardar_insert_error");
        lib_stdlog::print_err("$error [".$BD->errstr."]\n");
        return ($error ,0);
    }
    return ('', $id);
}

sub do_update_tag {
    # Comprobar si el nombre ya existe.
    my $msg = lib_tags::check_nom($BD, $FORM{'_id'}, $FORM{'_nom'});
    return ($msg, 0) if ($msg ne '');

    # Update registro en la tabla.
    my $nom4vistas = &get_vistas_tag();
    my $result = lib_tags::update_tag($BD, $FORM{'_id'}, $FORM{'_nom'}, $nom4vistas, $FORM{'_port'});
    if ($result) {
        my $error = lib_lang::get_message($result);
        lib_stdlog::print_err("$error [".$BD->errstr."]\n");
        return $error;
    }
    return '';
}

sub get_vistas_tag {
    my $nom4vistas = '';

    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        my $k = '_nom' . "-$mv"; # ej: _nom-pda
        my $nom = glib_cgi_05::param($k);
        $nom = lib_prontus::despulga_item_tag(glib_str_03::trim($nom));
        $nom = $FORM{'_nom'} if (!$nom);
        $nom4vistas .= "$mv\t$nom\n";
    }

    $nom4vistas =~ s/\n$//; # elimina \n sobrante
    return $nom4vistas;
}
