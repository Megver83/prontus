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
# Presentar las opciones de configuración para elasticsearch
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
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_conf_elasticsearch.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    # Se parsean las vars de configuracion.

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_HABILITADO'} eq 'SI') {
        $pagina =~ s/%%ELASTICSEARCH_HABILITADO_SI%%/ checked="checked"/g;
        $pagina =~ s/%%ELASTICSEARCH_HABILITADO_NO%%//g;
    } else {
        $pagina =~ s/%%ELASTICSEARCH_HABILITADO_SI%%//g;
        $pagina =~ s/%%ELASTICSEARCH_HABILITADO_NO%%/ checked="checked"/g;
    }

    $pagina =~ s/%%elasticsearch_host%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_HOST'}/;
    $pagina =~ s/%%elasticsearch_port%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_PORT'}/;

    # Para indicar si se debe usar protocolo HTTPS
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_HOST_PROTOCOL'} eq 'https') {
        $pagina =~ s/%%elasticsearch_host_protocol_https%%/ checked="checked"/g;
        $pagina =~ s/%%elasticsearch_host_protocol_http%%//g;
    } else {
        $pagina =~ s/%%elasticsearch_host_protocol_https%%//g;
        $pagina =~ s/%%elasticsearch_host_protocol_http%%/ checked="checked"/g;
    }
    $pagina =~ s/%%elasticsearch_index%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_INDEX'}/;

    my $dir_fid = $prontus_varglb::DIR_SERVER . '/' . $prontus_varglb::PRONTUS_ID . '/cpan/fid/';
    glib_fildir_03::check_dir($dir_fid);
    my @fids_listado = glib_fildir_03::lee_dir($dir_fid);

    # Generar arreglo de hash para checkboxs.
    my @fidlist;
    foreach my $fid_file (@fids_listado) {
        if ($fid_file =~ /fid_(.*?)\.html/) {
            my $fid_name = "fid_$1";
            if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_FIDS'} =~ /([, ]|^)$fid_name|$fid_file([, ]|$)/) {
                push @fidlist, {label    => $fid_name, value   => $fid_file, checked => 1};
            } else {
                push @fidlist, {label    => $fid_name, value   => $fid_file, checked => 0};
            }
        }
    }

    my $filas_tabla_checkbox = glib_html_03::generar_filas_tabla_checkbox(\@fidlist, 'ELASTICSEARCH_INPUT_FIDS[]', 'elasticsearch');

    $pagina =~ s/%%elasticsearch_pagcorta_maxpags%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_PAGCORTA_MAXPAGS'}/g;
    $pagina =~ s/%%elasticsearch_maxexec%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_MAXEXEC'}/g;

    $pagina =~ s/%%elasticsearch_fids%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_FIDS'}/g;
    $pagina =~ s/%%elasticsearch_maxcars%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_MAXCARS'}/g;
    $pagina =~ s/%%elasticsearch_batch_chunk%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_BATCH_CHUNK'}/g;
    $pagina =~ s/%%elasticsearch_ratio%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_RATIO'}/g;
    $pagina =~ s/%%elasticsearch_mintext%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_MINTEXT'}/g;

    # parsea los fids disponibles.
    $pagina =~ s/%%elasticsearch_buscador_fids%%/$filas_tabla_checkbox/g;

    my $buffer = '';
    $pagina =~ /<!--LOOP_TEXTVARS-->(.*?)<!--\/LOOP_TEXTVARS-->/s;
    my $loop = $1;
    my $cont = 1;

    my @rawfiletypes = split(/ +/, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_TEXTVARS'});
    foreach my $ftype (@rawfiletypes) {
        my ($var, $boost) = split(/:/, $ftype);
        if (! $boost) {
            $boost = 1;
        }
        my $temp = $loop;
        $temp =~ s/%%textvar_valor%%/$var/g;
        $temp =~ s/%%textvar_valor_boost%%/$boost/g;
        $temp =~ s/%%num%%/$cont/g;
        $buffer = $buffer . $temp;
        $cont++;
    }
    $pagina =~ s/<!--LOOP_TEXTVARS-->.*?<!--\/LOOP_TEXTVARS-->/$buffer/sg;

    # procesamos metadata usable en queries.
    $buffer = '';
    $pagina =~ /<!--LOOP_SEARCH_META-->(.*?)<!--\/LOOP_SEARCH_META-->/s;
    $loop = $1;
    $cont = 1;

    for (my $i = 1; $i <= 5; $i++) {
        my $metasearch = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCH_META'.$i};
        my $tipo = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCH_META'.$i.'_TIPO'};
        my $temp = $loop;
        $temp =~ s/%%elasticsearch_metasearch##num##%%/$metasearch/g;
        $temp =~ s/%%${tipo}_selected%%/selected=selected/g; # chequeamos el valor de tipo.
        $temp =~ s/%%(?:keyword|date|float)_selected%%//g; # limpiamos las demás marcas.
        $temp =~ s/##num##/$cont/g;
        $buffer = $buffer . $temp;
        $cont++;
    }
    $pagina =~ s/<!--LOOP_SEARCH_META-->.*?<!--\/LOOP_SEARCH_META-->/$buffer/sg;

    # procesamos variables a indexar no queryables.
    $buffer = '';
    $pagina =~ /<!--LOOP_METADATA-->(.*?)<!--\/LOOP_METADATA-->/s;
    $loop = $1;
    $cont = 1;

    for (my $i = 1; $i <= 10; $i++) {
        my $metadata = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_METADATA'.$i};
        my $tipo = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_METADATA'.$i.'_TIPO'};
        my $temp = $loop;
        $temp =~ s/%%elasticsearch_metadata##num##%%/$metadata/g;
        $temp =~ s/##num##/$cont/g;
        $buffer = $buffer . $temp;
        $cont++;
    }
    $pagina =~ s/<!--LOOP_METADATA-->.*?<!--\/LOOP_METADATA-->/$buffer/sg;

    # procesamos datos a priorizar.
    $buffer = '';
    $pagina =~ /<!--LOOP_PROMOTED-->(.*?)<!--\/LOOP_PROMOTED-->/s;
    $loop = $1;
    $cont = 1;

    for (my $i = 1; $i <= 5; $i++) {
        my $promoted_text = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_PROMOTED_TEXT'.$i};
        my $ts = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_PROMOTED_TS'.$i};
        my $temp = $loop;
        $temp =~ s/%%elasticsearch_promoted_text##num##%%/$promoted_text/g;
        $temp =~ s/%%elasticsearch_promoted_ts##num##%%/$ts/g;
        $temp =~ s/##num##/$cont/g;
        $buffer = $buffer . $temp;
        $cont++;
    }
    $pagina =~ s/<!--LOOP_PROMOTED-->.*?<!--\/LOOP_PROMOTED-->/$buffer/sg;

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_TIPO_PAGINACION'} == 1) {
        $pagina =~ s/%%elasticsearch_tipo_paginacion_v1%%/ checked="checked"/g;
        $pagina =~ s/%%elasticsearch_tipo_paginacion_v0%%//g;
    } else {
        $pagina =~ s/%%elasticsearch_tipo_paginacion_v1%%//g;
        $pagina =~ s/%%elasticsearch_tipo_paginacion_v0%%/ checked="checked"/g;
    }

    $pagina =~ s/%%elasticsearch_metadata_img%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_METADATA_IMG'}/g;

    $pagina =~ s/%%elasticsearch_textvars%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_TEXTVARS'}/g;
    $pagina =~ s/%%elasticsearch_resperpag%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_RESPERPAG'}/g;

    $pagina =~ s/%%elasticsearch_searchtips_maxresult%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCHTIPS_MAXRESULT'}/g;
    $pagina =~ s/%%elasticsearch_searchtips_minlen%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCHTIPS_MINLEN'}/g;
    $pagina =~ s/%%elasticsearch_searchtips_duracion_cache%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCHTIPS_DURACION_CACHE'}/g;
    $pagina =~ s/%%elasticsearch_searchtips_maxrequestxip%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCHTIPS_MAXREQUESTXIP'}/g;

    $pagina =~ s/%%elasticsearch_search_meta1%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCH_META1'}/g;
    $pagina =~ s/%%elasticsearch_search_meta2%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCH_META2'}/g;
    $pagina =~ s/%%elasticsearch_search_meta3%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCH_META3'}/g;
    $pagina =~ s/%%elasticsearch_search_meta4%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCH_META4'}/g;
    $pagina =~ s/%%elasticsearch_search_meta5%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCH_META5'}/g;

    $pagina =~ s/%%elasticsearch_search_meta1_tipo%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCH_META1_TIPO'}/g;
    $pagina =~ s/%%elasticsearch_search_meta2_tipo%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCH_META2_TIPO'}/g;
    $pagina =~ s/%%elasticsearch_search_meta3_tipo%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCH_META3_TIPO'}/g;
    $pagina =~ s/%%elasticsearch_search_meta4_tipo%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCH_META4_TIPO'}/g;
    $pagina =~ s/%%elasticsearch_search_meta5_tipo%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCH_META5_TIPO'}/g;

    $pagina =~ s/%%elasticsearch_metadata1%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_METADATA1'}/g;
    $pagina =~ s/%%elasticsearch_metadata2%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_METADATA2'}/g;
    $pagina =~ s/%%elasticsearch_metadata3%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_METADATA3'}/g;
    $pagina =~ s/%%elasticsearch_metadata4%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_METADATA4'}/g;
    $pagina =~ s/%%elasticsearch_metadata5%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_METADATA5'}/g;
    $pagina =~ s/%%elasticsearch_metadata6%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_METADATA6'}/g;
    $pagina =~ s/%%elasticsearch_metadata7%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_METADATA7'}/g;
    $pagina =~ s/%%elasticsearch_metadata8%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_METADATA8'}/g;
    $pagina =~ s/%%elasticsearch_metadata9%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_METADATA9'}/g;
    $pagina =~ s/%%elasticsearch_metadata10%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_METADATA10'}/g;

    lib_utils::print_html($pagina);
}
