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
# Presentar el listado de cron files
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Desde el web sin parametros o pasando por parametro el dir., relativo a la raiz del publicador, que se quiere examinar.
# ---------------------------------------------------------------
# PLANTILLAS HTML UTILIZADAS.
# ----------------------------
#
# ---------------------------------------------------------------
# ---------------------------------------------------------------
# TABLAS UTILIZADAS.
# -------------------
#
# ---------------------------------------------------------------
# -------------------------------BEGIN SCRIPT---------------
# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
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
use URI::Escape;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_parser;
use lib_profile;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(1);
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('system')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
    }

    # Generar pagina final
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_crons.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    # Se parsean los crons del crontab
    $pagina = &parsea_crontab($pagina);

    lib_utils::print_html($pagina);
}

# ------------------------------------------------------------------------------
sub parsea_crontab {
    my $pagina = $_[0];
    $pagina =~ /<!--LOOP_CRONS-->(.*?)<!--\/LOOP_CRONS-->/s;

    my $loop = $1;
    my $loop_total;
    my $loop_temp;

    my $cron_buffer = `crontab -l`;

    my @cron_lines = split(/\n+/, $cron_buffer);
    my $lines = 0;

    foreach my $line (@cron_lines) {
        $loop_temp = $loop;
        next if (($line !~ /\w/) || ($line =~ /^#/));

        $line =~ s/\/[\w\.\-_\/]+\/perl/&lt;perl&gt;/ig;
        $line =~ s/\/[\w\.\-_\/]+\/php/&lt;php&gt;/ig;
        $line =~ s/\/[\w\.\-_\/]+\/nice/&lt;nice&gt;/ig;
        $line =~ s/$prontus_varglb::DIR_SERVER/&lt;document_root&gt;/isg;
        $line =~ s/ +/ /g;
        # para cuando se quiere imprimir una linea nomas
        $loop_temp =~ s/%%line%%/$line/g;
        # para cuando se quiere imprimir por parte (6 columnas)
        $line =~ /^([\S]+)\s([\S]+)\s([\S]+)\s([\S]+)\s([\S]+)\s(.*?)$/isg;

        my ($col1, $col2, $col3, $col4, $col5, $col6) = ($1, $2, $3, $4, $5, $6);
        $loop_temp =~ s/%%col1%%/$col1/g;
        $loop_temp =~ s/%%col2%%/$col2/g;
        $loop_temp =~ s/%%col3%%/$col3/g;
        $loop_temp =~ s/%%col4%%/$col4/g;
        $loop_temp =~ s/%%col5%%/$col5/g;
        $loop_temp =~ s/%%col6%%/$col6/g;
        $loop_total = $loop_total . $loop_temp;
        $lines++;
    }

    if (!$lines) {
        $pagina =~ s/<!--LOOP_CRONS-->.*?<!--\/LOOP_CRONS-->//sg;
        $pagina =~ s/<!--NO_CRONS-->(.*?)<!--\/NO_CRONS-->/$1/sg;
    } else {
        $pagina =~ s/<!--LOOP_CRONS-->.*?<!--\/LOOP_CRONS-->/$loop_total/sg;
        $pagina =~ s/<!--NO_CRONS-->(.*?)<!--\/NO_CRONS-->//sg;
    }

    return $pagina;
}
