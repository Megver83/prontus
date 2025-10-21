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
# Generar los archivos con selectores para acceder a los multitag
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
# <dir_publicador>/cpan/core/secciones|temas|subtemas.html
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
use lib_multitag;
use lib_profile;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();
    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        glib_html_03::print_json_result(0, "Error: Configuración no encontrada");
    }

    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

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

    my $DIR_SITE = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/site/multitag/port";
    # chequeamos existencia del directorio de output
    glib_fildir_03::check_dir($DIR_SITE);

    # procesamos los tres tipos de multitag
    my @tipos = ('secciones', 'temas', 'subtemas');
    my @vistas = keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}};
    unshift(@vistas, '');
    my $PLT_DIR = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}/multitag/port";
    foreach my $tipo (@tipos) {
        my %resp;
        if ($tipo eq 'secciones') {
            my @temp = lib_multitag::cargar_secciones($BD, 1);
            ($resp{'secciones'}) = sort { $$a{'multitag_id'} <=> $$b{'multitag_id'} } @temp;
        }

        if ($tipo eq 'temas') {
            my @temp = lib_multitag::cargar_temas($BD, 1);
            ($resp{'temas'}) = sort { $$a{'multitag_id'} <=> $$b{'multitag_id'} } @temp;
        }

        if ($tipo eq 'subtemas') {
            my @temp = lib_multitag::cargar_subtemas($BD, 1);
            ($resp{'subtemas'}) = sort { $$a{'multitag_id'} <=> $$b{'multitag_id'} } @temp;
        }

        foreach my $vista (@vistas) {
            my $vista_dir = ($vista ne '')?"-$vista":$vista;
            my @files = glib_fildir_03::lee_dir("$PLT_DIR$vista_dir");
            my $counter = 0;
            foreach my $file (@files) {
                next if ($file !~ /$tipo/);
                $counter++;
                my $pagina = glib_fildir_03::read_file("$PLT_DIR$vista_dir/$file");
                my $buffer = '';

                $pagina =~ /%%loop%%(.*?)%%\/loop%%/is;
                my $loop = $1;

                foreach my $item (@{$resp{$tipo}}) {
                    my $temp = $loop;
                    $temp =~ s/%%value%%/$$item{'multitag_friendly'}/g;
                    $temp =~ s/%%name%%/$$item{'multitag_nombre'}/g;
                    if (defined($item->{'multitag_nom4vistas'}->{$vista}) && $item->{'multitag_nom4vistas'}->{$vista} ne '') {
                        $temp =~ s/%%name_$vista%%/$item->{'multitag_nom4vistas'}->{$vista}/g;
                    } else {
                        $temp =~ s/%%name_$vista%%/$$item{'multitag_nombre'}/g;
                    }
                    $buffer .= $temp;
                }

                $pagina =~ s/%%loop%%.*?%%\/loop%%/$buffer/sg;
                glib_fildir_03::check_dir("$DIR_SITE$vista_dir");
                glib_fildir_03::write_file("$DIR_SITE$vista_dir/$file", $pagina);
            }
            if ($counter < 1) {
                glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('multitag_error_select_template', "$PLT_DIR$vista_dir/$tipo.html"));
            }
        }
    }

    glib_html_03::print_json_result(1, 'OK');
}
