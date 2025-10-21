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
# Guardar una nueva categoria con su url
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
#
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
use lib_encodes;
use lib_lang;
use lib_multitag;
use lib_profile;
use lib_prontus;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

our %FORM = ();
our $BD = undef;

main: {
    lib_utils::setUp();
    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }
    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('multitag')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    # MULTITAG_S_ID, MULTITAG_S_NOMBRE, MULTITAG_S_FRIENDLY, MULTITAG_S_ESTADO
    $FORM{'MULTITAG_ID'}          = glib_cgi_05::param('id');
    $FORM{'TYPE'}                 = glib_cgi_05::param('type');
    $FORM{'MULTITAG_NOMBRE'}      = glib_cgi_05::param('nombre');
    $FORM{'MULTITAG_NOMBRE'}      = lib_prontus::despulga_item_tag($FORM{'MULTITAG_NOMBRE'}); # revisar
    $FORM{'MULTITAG_FRIENDLY'}    = glib_cgi_05::param('friendly');
    $FORM{'MULTITAG_FRIENDLY'}    = lib_prontus::despulgar_texto_friendly($FORM{'MULTITAG_FRIENDLY'});
    $FORM{'MULTITAG_ESTADO'}      = glib_cgi_05::param('estado');
    $FORM{'SOLO_ESTADO'}          = glib_cgi_05::param('solo_estado');

    my $msg_err_bd;
    ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();

    if (!ref($BD)) {
        lib_stdlog::print_err($msg_err_bd, "\n");
        glib_html_03::print_json_result(0, $msg_err_bd);
    }

    my %nombres_mv;
    foreach my $vista ( keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        $nombres_mv{$vista} = glib_cgi_05::param('nombre-'.$vista) || $FORM{'MULTITAG_NOMBRE'};
        $nombres_mv{$vista} = lib_prontus::despulga_item_tag($nombres_mv{$vista});
    }
    $FORM{'NOM4VISTAS'} = eval{JSON::encode_json(\%nombres_mv)};

    my %resp;
    if (!$FORM{'MULTITAG_ID'}) {
        # Es nuevo.
        $FORM{'MULTITAG_ID'} = &nuevo_item();

        if (!$FORM{'MULTITAG_ID'}) {
            glib_html_03::print_json_result(0, lib_lang::get_message('multitag_error_insert'));
        }

        %resp = (
            'status'    => 1,
            'msg'       => '',
            'id'        => $FORM{'MULTITAG_ID'},
            'nombre'    => $FORM{'MULTITAG_NOMBRE'},
            'nom4vistas'=> \%nombres_mv,
            'friendly'  => $FORM{'MULTITAG_FRIENDLY'},
            'type'      => $FORM{'TYPE'},
            'estado'    => 1
        );
    } else {
        # Modificando.
        &actualiza_item();

        %resp = (
            'status'    => 1,
            'msg'       => '',
            'id'        => $FORM{'MULTITAG_ID'},
            'nombre'    => $FORM{'MULTITAG_NOMBRE'},
            'nom4vistas'=> \%nombres_mv,
            'friendly'  => $FORM{'MULTITAG_FRIENDLY'},
            'type'      => $FORM{'TYPE'}
        );
    }

    lib_multitag::generar_json($BD);
    lib_multitag::generar_json_fid($BD);

    glib_html_03::print_json_result_hash(\%resp);
}

sub nuevo_item {
    # Validacion.
    if (!$FORM{'MULTITAG_NOMBRE'}) {
        glib_html_03::print_json_result(0, lib_lang::get_message('multitag_name_mandatory.'));
    } elsif (length $FORM{'MULTITAG_NOMBRE'} > 64) {
        glib_html_03::print_json_result(0, lib_lang::get_message('multitag_name_length.'));
    }

    if (!$FORM{'MULTITAG_FRIENDLY'}) {
        glib_html_03::print_json_result(0, lib_lang::get_message('multitag_friendly_mandatory'));
    } elsif (length $FORM{'MULTITAG_FRIENDLY'} > 32) {
        glib_html_03::print_json_result(0, lib_lang::get_message('multitag_friendly_length'));
    } elsif ($FORM{'MULTITAG_FRIENDLY'} =~ /[^a-z0-9\-]+/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('multitag_friendly_invalid_chars'));
    }

    if (&check_name_y_friendly($FORM{'MULTITAG_NOMBRE'}, $FORM{'MULTITAG_FRIENDLY'}, $FORM{'TYPE'})) {
        glib_html_03::print_json_result(0, 'multitag_name_friendly_in_use');
    }

    my $type = '';
    if ($FORM{'TYPE'} eq 'seccion') {
        $type = 's';
    } elsif ($FORM{'TYPE'} eq 'tema') {
        $type = 't';
    } elsif ($FORM{'TYPE'} eq 'subtema') {
        $type = 'st';
    }

    my $multitag_table = lib_utils::get_table("multitag_$type");
    my $sql = "insert into $multitag_table set multitag_$type\_nombre = ?, multitag_$type\_friendly = ?, multitag_$type\_nom4vistas = ?";
    my @params = ($FORM{'MULTITAG_NOMBRE'}, $FORM{'MULTITAG_FRIENDLY'}, $FORM{'NOM4VISTAS'});

    return glib_dbi_03::insert_dev_id_param($BD, $sql, \@params);
}

sub actualiza_item {
    my $set = '';
    my @params;

    my $type = '';
    if ($FORM{'TYPE'} eq 'seccion') {
        $type = 's';
    } elsif ($FORM{'TYPE'} eq 'tema') {
        $type = 't';
    } elsif ($FORM{'TYPE'} eq 'subtema') {
        $type = 'st';
    }

    # Validacion.
    if (!$FORM{'SOLO_ESTADO'}) {
        if (!$FORM{'MULTITAG_NOMBRE'}) {
            glib_html_03::print_json_result(0, lib_lang::get_message('multitag_name_mandatory.'));
        } elsif (length $FORM{'MULTITAG_NOMBRE'} > 64) {
            glib_html_03::print_json_result(0, lib_lang::get_message('multitag_name_length.'));
        }

        if ($FORM{'MULTITAG_NOMBRE'}) {
            $set .= "set multitag_$type\_nombre = ?";
            push(@params, $FORM{'MULTITAG_NOMBRE'});
        }

        if (!$FORM{'MULTITAG_FRIENDLY'}) {
            glib_html_03::print_json_result(0, lib_lang::get_message('multitag_friendly_mandatory'));
        } elsif (length $FORM{'MULTITAG_FRIENDLY'} > 32) {
            glib_html_03::print_json_result(0, lib_lang::get_message('multitag_friendly_length'));
        } elsif ($FORM{'MULTITAG_FRIENDLY'} =~ /[^a-z0-9\-]+/) {
            glib_html_03::print_json_result(0, lib_lang::get_message('multitag_friendly_invalid_chars'));
        } else {
            $set .= ", multitag_$type\_friendly = ?";
            push(@params, $FORM{'MULTITAG_FRIENDLY'});
        }
    }

    if ($FORM{'MULTITAG_ESTADO'}) {
        if ($set) {
            $set .= ',';
        } else {
            $set .= 'set ';
        }

        $FORM{'MULTITAG_ESTADO'} = 1 if ($FORM{'MULTITAG_ESTADO'} eq 'on');
        $FORM{'MULTITAG_ESTADO'} = 0 if ($FORM{'MULTITAG_ESTADO'} eq 'off');

        $set .= "multitag_$type\_estado = ?";
        push(@params, $FORM{'MULTITAG_ESTADO'});
    }

    if ($FORM{'NOM4VISTAS'}) {
        if ($set) {
            $set .= ',';
        } else {
            $set .= 'set ';
        }
        $set .= "multitag_$type\_nom4vistas = ?";
        push(@params, $FORM{'NOM4VISTAS'});
    }

    my $multitag_table = lib_utils::get_table("multitag_$type");
    my $sql = "update $multitag_table $set where multitag_$type\_id = ?";
    push(@params, $FORM{'MULTITAG_ID'});

    glib_dbi_03::ejecutar_sql_param($BD, $sql, \@params);
}

sub check_name_y_friendly {
    my ($name, $friendly, $type) = @_;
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

    my @params = ($name, $friendly);
    my $multitag_table = lib_utils::get_table("multitag_$type");
    $sql = "select count(*) from $multitag_table where multitag_$type\_nombre = ? or multitag_$type\_friendly = ?";

    $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($count));
    $salida->fetch;
    $salida->finish;

    return $count;
}
