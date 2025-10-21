#!/usr/bin/perl

# -----------------------COMENTARIO GLOBAL-----------------------
# ---------------------------------------------------------------
# PROPOSITO
# ---------
# Guarda los formatos en un objeto json
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Como cgi, usando metodo POST, parametros:
# _prontus_id: identificador de prontus
# formatos: json de los formatos de transcodificación
#
# ---------------------------------------------------------------
# PLANTILLAS HTML UTILIZADAS.
# ------------------------
#  No usa plantillas.
# -------------------------------BEGIN SCRIPT--------------------
use strict;
use utf8;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibsProntus = $Bin;
    unshift(@INC,$pathLibsProntus);
    $pathLibsProntus =~ s/\/[^\/]+\/?$//;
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
use lib_xcoding;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();
    lib_xcoding::init();

    # Rescatar parametros recibidos
    my %FORM;        # Contenido del formulario de invocacion.
    glib_cgi_05::new();
    $FORM{'formatos'} = glib_cgi_05::param('formatos');
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_prontus_id'));
    }
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # User check
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }



    if (!lib_profile::check_profile_access('art_publish')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    if ($FORM{'formatos'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_call'));
    }

    # los datos se obtienen en json, se descodifican y dejan como hash
    utf8::encode($FORM{'formatos'});
    my $data = JSON::decode_json($FORM{'formatos'});

    # se arma el string de los formatos para guardarlos
    my $formatos = '';
    foreach my $marca (sort keys(%{$data})) {
        foreach my $param (sort keys(%{$data->{$marca}})) {
            # si no viene valor en el parametro, no se guarda
            if ($data->{$marca}->{$param} eq '') {
                next;
            }
            $formatos .= lc("$marca\.$param")." = '".$data->{$marca}->{$param}."'\n";
        }
        $formatos .= "\n";
    }

    my $dir_formatos = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID$prontus_varglb::XCODING_DATA_PATH";

    # guardamos los formatos para ser usados posteriormente
    if (glib_fildir_03::check_dir($dir_formatos)) {
        glib_fildir_03::write_file($dir_formatos . $prontus_varglb::XCODE_CFG, $formatos);
        glib_html_03::print_json_result(1, lib_lang::get_message("xcoding_guardarformatos_saved"));
    } else {
        glib_html_03::print_json_result(0, lib_lang::get_message("xcoding_guardarformatos_error_saving"));
    }
}
