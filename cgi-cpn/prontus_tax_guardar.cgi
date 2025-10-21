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
# Mantencion Secciones. Crea, actualiza y/o elimina.
#
# ---------------------------------------------------------------
# LLAMADAS A SCRIPTS.
# ------------------------------
# Location: prontus_secc_admin.cgi (Administrador de Secciones).
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Desde pagina 'Administrador de Secciones' (/prontus4_nots/cpan/core/mant_seccs/prontus_secc_admin.html) boton 'Guardar'.
#
# ---------------------------------------------------------------
# ARCHIVOS DE ENTRADA.
# ------------------------
# Plantillas: /prontus4_nots/cpan/core/mant_seccs/mensajes.html (para mensajes de error).
#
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
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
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
    if ($FORM{'_id'} ne '') {
        if (($FORM{'_id'} !~ /^[0-9]+$/) || (!$FORM{'_id'})) {
            glib_html_03::print_json_result(0, lib_lang::get_message('tax_invalid_id'));
        }
    }

    $FORM{'_nom'} = glib_str_03::trim(glib_cgi_05::param('_nom'));
    $FORM{'_nom'} = lib_prontus::despulga_item_tax($FORM{'_nom'});
    if ($FORM{'_nom'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message('tax_guardar_input_name'));
    }
    $FORM{'_port'} = glib_cgi_05::param('_port');
    if (defined($FORM{'_port'})) {
        $FORM{'_port'} = glib_str_03::trim(glib_cgi_05::param('_port'));
        $FORM{'_port'} = lib_prontus::despulga_item_tax($FORM{'_port'});
    } else {
        $FORM{'_port'} = '';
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
        $msg = &do_update_tax();
    } else {
        ($msg, $new_id) = &do_insert_tax();
    }

    glib_html_03::print_json_result(0, $msg) if ($msg);

    lib_tax::make_mapa('', $BD);

    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        lib_tax::make_mapa($mv, $BD);
    }

    lib_tax::generar_json($BD);

    glib_html_03::print_json_result_hash({'status'=>1, 'msg'=>lib_lang::get_message('tax_guardar_ok'), 'id'=>$new_id});
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# ---------------------------------------------------------------
sub do_insert_tax {
    # Comprobar si el nombre ya existe.
    my $msg = &tax_name_exists(0, $FORM{'_nom'});

    return ($msg, 0) if ($msg ne '');
    my $nom4vistas = &get_vistas_tax();

    my $sql;
    my @params;
    if ($FORM{'_entidad'} eq 'seccion') {
        my $secc_table = lib_utils::get_table('secc');
        @params = ($FORM{'_nom'}, $FORM{'_port'}, $nom4vistas);
        $sql = "insert into $secc_table values(NULL, ?, '1', ?, 1, ?)";
    }
    if ($FORM{'_entidad'} eq 'tema') {
        my $temas_table = lib_utils::get_table('temas');
        @params = ($FORM{'_nom'}, $FORM{'_secc_id'}, $FORM{'_port'}, $nom4vistas);
        $sql = "insert into $temas_table values(NULL, ?, ?, '1', ?, 1, ?)";
    }
    if ($FORM{'_entidad'} eq 'subtema') {
        my $subtemas_table = lib_utils::get_table('subtemas');
        @params = ($FORM{'_nom'}, $FORM{'_tema_id'}, $FORM{'_port'}, $nom4vistas);
        $sql = "insert into $subtemas_table values(NULL, ?, ?, '1', ?, 1, ?)";
    }

    # lib_stdlog::print_err("sql[$sql]\n");
    my $id = glib_dbi_03::insert_dev_id_param($BD, $sql, \@params);

    if ($BD->errstr || !$id) {
        my $db_error = lib_lang::get_message("tax_guardar_error_inserting", $DBI::err);
        lib_stdlog::print_err("$db_error\n");
    }

    return ('', $id);
}

sub get_vistas_tax {
    my $nom4vistas;

    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        my $k = '_nom' . "-$mv"; # ej: _nom-pda
        my $nom = glib_cgi_05::param($k);
        $nom = lib_prontus::despulga_item_tax(glib_str_03::trim($nom));
        $nom = $FORM{'_nom'} if (!$nom);
        $nom4vistas .= "$mv\t$nom\n";
    }

    $nom4vistas =~ s/\n$//; # elimina \n sobrante

    return $nom4vistas;
}

sub tax_name_exists {
    # Verifica que el nombre no exista en la tabla.
    my ($id_entidad, $nombre) = ($_[0], $_[1]);

    my $sql;
    my @params;

    if ($FORM{'_entidad'} eq 'seccion') {
        @params = ($nombre, $id_entidad);
        my $secc_table = lib_utils::get_table('secc');
        $sql = "select secc_id from $secc_table where lower(secc_nom) = lower(?) and secc_id != ?";
    }

    if ($FORM{'_entidad'} eq 'tema') {
        my $temas_table = lib_utils::get_table('temas');
        @params = ($nombre, $id_entidad, $FORM{'_secc_id'});
        $sql = "select count(*) from $temas_table where lower(temas_nom) = lower(?) and temas_id != ? and temas_idsecc = ? ";
    }

    if ($FORM{'_entidad'} eq 'subtema') {
        @params = ($nombre, $id_entidad, $FORM{'_tema_id'});
        my $subtemas_table = lib_utils::get_table('subtemas');
        $sql = "select subtemas_id from $subtemas_table where lower(subtemas_nom) = lower(?) and subtemas_id != ? and subtemas_idtemas = ? ";
    }

    my $cant;
    my $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($cant));
    $salida->fetch;
    $salida->finish;

    if ($cant > 0){
        return lib_lang::get_message('global_item_name_exists');
    }

    return '';
}

sub do_update_tax {
    # Comprobar si el nombre ya existe.
    my $msg = &tax_name_exists($FORM{'_id'}, $FORM{'_nom'});
    return ($msg, 0) if ($msg ne '');

    my $nom4vistas = &get_vistas_tax();

    my $sql;
    my @params = ($FORM{'_nom'}, $FORM{'_port'}, $nom4vistas, $FORM{'_id'});

    if ($FORM{'_entidad'} eq 'seccion') {
        my $secc_table = lib_utils::get_table('secc');
        $sql = "update $secc_table set secc_nom = ?, secc_port = ?, secc_nom4vistas = ? where secc_id = ?";
    }

    if ($FORM{'_entidad'} eq 'tema') {
        my $temas_table = lib_utils::get_table('temas');
        $sql = "update $temas_table set temas_nom = ?, temas_port = ?, temas_nom4vistas = ? where temas_id = ?";
    }

    if ($FORM{'_entidad'} eq 'subtema') {
        my $subtemas_table = lib_utils::get_table('subtemas');
        $sql = "update $subtemas_table set subtemas_nom = ?, subtemas_port = ?, subtemas_nom4vistas = ? where subtemas_id = ?";
    }

    glib_dbi_03::ejecutar_sql_param($BD, $sql, \@params);

    if ($BD->errstr) {
        lib_stdlog::print_err(lib_lang::get_interpolated_message("tax_guardar_error_updating", $BD->errstr));
        return '';
    }

    return '';
}
