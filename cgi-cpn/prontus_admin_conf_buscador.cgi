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
# Presentar las opciones de configuración
# ---------------------------------------------------------------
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
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_parser;
use lib_profile;
use lib_search;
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

    if (!lib_profile::check_profile_access('config')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
    }


    # Generar pagina final
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_conf_buscador.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    my ($loop, $buffer, $temp);
    my $cont = 1;

    # -buscador_prontus.cfg
    my %cfg_buscador = lib_search::get_config("$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/buscador_prontus.cfg");
    my @variables_name = keys %cfg_buscador;

    $buffer = '';
    $pagina =~ /<!--LOOP_PRONTUS_DIR-->(.*?)<!--\/LOOP_PRONTUS_DIR-->/s;
    $loop = $1;
    foreach my $variable (@variables_name) {
        next unless($variable =~ /^PRONTUS_DIR_(\d+)$/);
        my $cont = $1;
        my $valor = $cfg_buscador{$variable};
        $temp = $loop;
        $temp =~ s/%%prontusdir_valor%%/$valor/g;
        $temp =~ s/%%num%%/$cont/g;
        $buffer = $buffer . $temp;
    }

    $pagina =~ s/<!--LOOP_PRONTUS_DIR-->.*?<!--\/LOOP_PRONTUS_DIR-->/$buffer/sg;

    $buffer = '';
    $pagina =~ /<!--LOOP_RAWDIR-->(.*?)<!--\/LOOP_RAWDIR-->/s;
    $loop = $1;
    foreach my $variable (@variables_name) {
        next unless($variable =~ /^RAW_DIR_(\d+)$/);
        my $cont = $1;
        my $valor = $cfg_buscador{$variable};
        $temp = $loop;
        $temp =~ s/%%rawdir_valor%%/$valor/g;
        $temp =~ s/%%num%%/$cont/g;
        $buffer = $buffer . $temp;
    }
    $pagina =~ s/<!--LOOP_RAWDIR-->.*?<!--\/LOOP_RAWDIR-->/$buffer/sg;

    $buffer = '';
    $pagina =~ /<!--LOOP_URL_DIR-->(.*?)<!--\/LOOP_URL_DIR-->/s;
    $loop = $1;
    foreach my $variable (@variables_name) {
        next unless($variable =~ /^URL_DIR_(\d+)$/);
        my $cont = $1;
        my $valor = $cfg_buscador{$variable};
        $temp = $loop;
        $temp =~ s/%%urldir_valor%%/$valor/g;
        $temp =~ s/%%num%%/$cont/g;
        $buffer = $buffer . $temp;
    }
    $pagina =~ s/<!--LOOP_URL_DIR-->.*?<!--\/LOOP_URL_DIR-->/$buffer/sg;

    $buffer = '';
    $pagina =~ /<!--LOOP_URL_SCOPE-->(.*?)<!--\/LOOP_URL_SCOPE-->/s;
    $loop = $1;
    foreach my $variable (@variables_name) {
        next unless($variable =~ /^URL_SCOPE_(\d+)$/);
        my $cont = $1;
        my $valor = $cfg_buscador{$variable};
        $temp = $loop;
        $temp =~ s/%%urlscope_valor%%/$valor/g;
        $temp =~ s/%%num%%/$cont/g;
        $buffer = $buffer . $temp;
    }
    $pagina =~ s/<!--LOOP_URL_SCOPE-->.*?<!--\/LOOP_URL_SCOPE-->/$buffer/sg;

    $buffer = '';
    $pagina =~ /<!--LOOP_RAWFILETYPES-->(.*?)<!--\/LOOP_RAWFILETYPES-->/s;
    $loop = $1;
    $cont = 1;

    my @rawfiletypes = split(/ +/, $cfg_buscador{'RAW_FILETYPES'});
    foreach my $ftype (@rawfiletypes) {
        $temp = $loop;
        $temp =~ s/%%filetype_valor%%/$ftype/g;
        $temp =~ s/%%num%%/$cont/g;
        $buffer = $buffer . $temp;
        $cont++;
    }

    $pagina =~ s/<!--LOOP_RAWFILETYPES-->.*?<!--\/LOOP_RAWFILETYPES-->/$buffer/sg;
    $pagina =~ s/%%raw_filetypes%%/$cfg_buscador{'RAW_FILETYPES'}/sg;

    $buffer = '';
    $pagina =~ /<!--LOOP_URLFILETYPES-->(.*?)<!--\/LOOP_URLFILETYPES-->/s;
    $loop = $1;
    $cont = 1;

    @rawfiletypes = split(/ +/, $cfg_buscador{'URL_FILETYPES'});
    foreach my $ftype (@rawfiletypes) {
        $temp = $loop;
        $temp =~ s/%%filetype_valor%%/$ftype/g;
        $temp =~ s/%%num%%/$cont/g;
        $buffer = $buffer . $temp;
        $cont++;
    }

    $pagina =~ s/<!--LOOP_URLFILETYPES-->.*?<!--\/LOOP_URLFILETYPES-->/$buffer/sg;

    $buffer = '';
    my $dir_fid = $prontus_varglb::DIR_SERVER . '/' . $prontus_varglb::PRONTUS_ID . '/cpan/fid/';
    glib_fildir_03::check_dir($dir_fid);
    my @fids_listado = glib_fildir_03::lee_dir($dir_fid);

    # Generar arreglo de hash para checkboxs.
    my @fidlist;
    foreach my $fid_file (@fids_listado) {
        if ($fid_file =~ /fid_(.*?)\.html/) {
            my $fid_name = "fid_$1";
            if ($cfg_buscador{'FIDS'} =~ /( |^)$fid_file( |$)/) {
                push @fidlist, {label    => $fid_name, value   => $fid_file, checked => 1};
            } else {
                push @fidlist, {label    => $fid_name, value   => $fid_file, checked => 0};
            }
        }
    }

    my $filas_tabla_checkbox = glib_html_03::generar_filas_tabla_checkbox(\@fidlist, 'INPUT_FIDS[]', 'buscador');

    # parsea los fids disponibles.
    $pagina =~ s/%%buscador_fids%%/$filas_tabla_checkbox/g;

    $pagina =~ s/%%url_filetypes%%/$cfg_buscador{'URL_FILETYPES'}/g;
    $pagina =~ s/%%url_maxpags%%/$cfg_buscador{'URL_MAXPAGS'}/g;
    $pagina =~ s/%%fids%%/$cfg_buscador{'FIDS'}/g;
    $pagina =~ s/%%resumen%%/$cfg_buscador{'RESUMEN'}/g;
    $pagina =~ s/%%maxcars%%/$cfg_buscador{'MAXCARS'}/g;
    $pagina =~ s/%%ratio%%/$cfg_buscador{'RATIO'}/g;
    $pagina =~ s/%%mintext%%/$cfg_buscador{'MINTEXT'}/g;
    $pagina =~ s/%%titlevar%%/$cfg_buscador{'TITLEVAR'}/g;

    $pagina =~ s/%%searchtips_maxresult%%/$cfg_buscador{'SEARCHTIPS_MAXRESULT'}/g;
    $pagina =~ s/%%searchtips_minlen%%/$cfg_buscador{'SEARCHTIPS_MINLEN'}/g;
    $pagina =~ s/%%searchtips_duracion_cache%%/$cfg_buscador{'SEARCHTIPS_DURACION_CACHE'}/g;
    $pagina =~ s/%%searchtips_maxrequestxip%%/$cfg_buscador{'SEARCHTIPS_MAXREQUESTXIP'}/g;

    $pagina =~ s/%%meta1%%/$cfg_buscador{'META1'}/g;
    $pagina =~ s/%%meta2%%/$cfg_buscador{'META2'}/g;
    $pagina =~ s/%%meta3%%/$cfg_buscador{'META3'}/g;

    $pagina =~ s/%%metadata1%%/$cfg_buscador{'METADATA1'}/g;
    $pagina =~ s/%%metadata2%%/$cfg_buscador{'METADATA2'}/g;
    $pagina =~ s/%%metadata3%%/$cfg_buscador{'METADATA3'}/g;
    $pagina =~ s/%%metadata4%%/$cfg_buscador{'METADATA4'}/g;
    $pagina =~ s/%%metadata5%%/$cfg_buscador{'METADATA5'}/g;
    $pagina =~ s/%%metadata6%%/$cfg_buscador{'METADATA6'}/g;
    $pagina =~ s/%%metadata7%%/$cfg_buscador{'METADATA7'}/g;
    $pagina =~ s/%%metadata8%%/$cfg_buscador{'METADATA8'}/g;
    $pagina =~ s/%%metadata9%%/$cfg_buscador{'METADATA9'}/g;
    $pagina =~ s/%%metadata10%%/$cfg_buscador{'METADATA10'}/g;
    $pagina =~ s/%%metadata11%%/$cfg_buscador{'METADATA11'}/g;
    $pagina =~ s/%%metadata12%%/$cfg_buscador{'METADATA12'}/g;
    $pagina =~ s/%%metadata13%%/$cfg_buscador{'METADATA13'}/g;
    $pagina =~ s/%%metadata14%%/$cfg_buscador{'METADATA14'}/g;
    $pagina =~ s/%%metadata15%%/$cfg_buscador{'METADATA15'}/g;
    $pagina =~ s/%%metadata16%%/$cfg_buscador{'METADATA16'}/g;
    $pagina =~ s/%%metadata17%%/$cfg_buscador{'METADATA17'}/g;
    $pagina =~ s/%%metadata18%%/$cfg_buscador{'METADATA18'}/g;
    $pagina =~ s/%%metadata19%%/$cfg_buscador{'METADATA19'}/g;
    $pagina =~ s/%%metadata20%%/$cfg_buscador{'METADATA20'}/g;

    if ($cfg_buscador{'USEFRIENDLYURLS'} eq '1') {
        $pagina =~ s/%%usefriendlyurls_si%%/ checked="checked"/g;
        $pagina =~ s/%%usefriendlyurls_no%%//g;
    } else {
        $pagina =~ s/%%usefriendlyurls_si%%//g;
        $pagina =~ s/%%usefriendlyurls_no%%/ checked="checked"/g;
    }

    $buffer = '';
    $pagina =~ /<!--LOOP_TEXTVARS-->(.*?)<!--\/LOOP_TEXTVARS-->/sg;
    $loop = $1;
    $cont = 1;

    @rawfiletypes = split(/ +/, $cfg_buscador{'TEXTVARS'});
    foreach my $ftype (@rawfiletypes) {
        $temp = $loop;
        $temp =~ s/%%textvar_valor%%/$ftype/g;
        $temp =~ s/%%num%%/$cont/g;
        $buffer = $buffer . $temp;
        $cont++;
    }

    $pagina =~ s/<!--LOOP_TEXTVARS-->.*?<!--\/LOOP_TEXTVARS-->/$buffer/sg;
    $pagina =~ s/%%textvars%%/$cfg_buscador{'TEXTVARS'}/g;
    $pagina =~ s/%%resperpag%%/$cfg_buscador{'RESPERPAG'}/g;
    $pagina =~ s/%%maxpags%%/$cfg_buscador{'MAXPAGS'}/g;

    if ($cfg_buscador{'SEARCH_TIPO_PAGINACION'} eq '0') {
        $pagina =~ s/%%search_tipo_paginacion_v0%%/ checked="checked"/g;
        $pagina =~ s/%%search_tipo_paginacion_v1%%//g;
    } else {
        $pagina =~ s/%%search_tipo_paginacion_v0%%//g;
        $pagina =~ s/%%search_tipo_paginacion_v1%%/ checked="checked"/g;
    }

    $pagina =~ s/%%search_pagcorta_maxpags%%/$cfg_buscador{'SEARCH_PAGCORTA_MAXPAGS'}/g;
    $pagina =~ s/%%search_maxexec%%/$cfg_buscador{'SEARCH_MAXEXEC'}/g;

    lib_utils::print_html($pagina);
}
