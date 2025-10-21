#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ---------------------------------------------------------------
use strict;
use utf8;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibsProntus = $Bin;
    unshift(@INC,$pathLibsProntus);
    # Para dejar disponibles las librerias de prontus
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
use lib_profile;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

our %FORM;

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # valida el identificador de prontus
    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_prontus_id'));
    }

    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');
    $FORM{'_entidad'} = glib_cgi_05::param('_entidad');
    $FORM{'_id'} = glib_cgi_05::param('_id');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Control de usuarios obligatorio, aca se realiza la conexion a bd
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('seo')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    # Conectar a BD
    my ($bd, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (!ref($bd)) {
        glib_html_03::print_json_result(0, $msg_err_bd);
    }

    if ($FORM{'_entidad'} !~ /seccion|tema|subtema/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('tax_seo_invalid_entity'));
    }

    if ($FORM{'_id'} !~ /\d+/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('tax_seo_id_required'));
    }

    my ($comb, $rotulo) = &get_tax_comb($bd);
    my $resp;
    $resp->{"title"} = "";
    $resp->{"description"} = "";
    $resp->{"robots"} = "";
    $resp->{"fotofija"} = "";
    $resp->{"multimedia_video"} = "";
    $resp->{"multimedia_audio"} = "";
    $resp->{"label"} = $rotulo;
    $resp->{"entidad"} = $FORM{'_entidad'};
    $resp->{"id"} = $FORM{'_id'};

    # Obtener información de SEO desde JSON.
    my $base_dir = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_TAXPORT";
    my $tax_seo_dir = "$base_dir/seo/$FORM{'_entidad'}";
    my $file = "$tax_seo_dir/". $FORM{'_id'} .".json";

    if (-f $file) {
        my $jsonBuffer = glib_fildir_03::read_file($file);
        my $jsonData = JSON::from_json($jsonBuffer);

        $resp->{"title"} = $jsonData->{"_seo_title"};
        $resp->{"description"} = $jsonData->{"_seo_description"};
        $resp->{"robots"} = $jsonData->{"_seo_robots"};
        $resp->{"fotofija"} = $jsonData->{"_seo_fotofija"} || '';
        $resp->{"multimedia_video"} = $jsonData->{"_seo_multimedia_video"} || '';
        $resp->{"multimedia_audio"} = $jsonData->{"_seo_multimedia_audio"} || '';
        $resp->{"url"} = $jsonData->{"_seo_url"} || '';

        foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
            $resp->{"title_$mv"} = $jsonData->{"_seo_title_$mv"} || '';
            $resp->{"description_$mv"} = $jsonData->{"_seo_description_$mv"} || '';
        }
    } else {
        foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
            $resp->{"title_$mv"} = '';
            $resp->{"description_$mv"} = '';
        }
    }

    $resp->{'status'} = 1;
    $resp->{'msg'} = "";

    glib_html_03::print_json_result_hash($resp);
}

sub get_tax_comb {
    my $bd = $_[0];
    my ($comb, $rotulo);
    my ($sql, $salida, $secc_id, $tema_id, $subtema_id, $secc_nom, $tema_nom, $subtema_nom);
    my @params;

    my $secc_table = lib_utils::get_table('secc');
    my $temas_table = lib_utils::get_table('temas');
    my $subtemas_table = lib_utils::get_table('subtemas');
    if ($FORM{'_entidad'} eq 'seccion') {
        $sql = "select secc_id, secc_nom from $secc_table where secc_id = ?";

        @params = ($FORM{'_id'});

        $salida = glib_dbi_03::ejecutar_sql_param($bd, $sql, \@params);
        $salida->bind_columns(undef, \($secc_id, $secc_nom));
        $salida->fetch;
        $salida->finish;

        $comb = "$FORM{'_id'}__";

        glib_str_03::correct_encode_utf8_string($secc_nom);

        $rotulo = lib_lang::get_interpolated_message("tax_seo_label_s", $secc_nom);
    } elsif ($FORM{'_entidad'} eq 'tema') {
        $sql = "select temas_idsecc, temas_nom from $temas_table where temas_id = ?";

        @params = ($FORM{'_id'});

        $salida = glib_dbi_03::ejecutar_sql_param($bd, $sql, \@params);
        $salida->bind_columns(undef, \($secc_id, $tema_nom));
        $salida->fetch;
        $salida->finish;

        $sql = "select secc_nom from $secc_table where secc_id = ?";

        @params = ($secc_id);

        $salida = glib_dbi_03::ejecutar_sql_param($bd, $sql, \@params);
        $salida->bind_columns(undef, \($secc_nom));
        $salida->fetch;
        $salida->finish;

        $comb = "$secc_id\_$FORM{'_id'}_";

        glib_str_03::correct_encode_utf8_string($secc_nom);
        glib_str_03::correct_encode_utf8_string($tema_nom);

        $rotulo = lib_lang::get_interpolated_message("tax_seo_label_s_t", $secc_nom, $tema_nom);
    } elsif ($FORM{'_entidad'} eq 'subtema') {
        $sql = "select subtemas_idtemas, subtemas_nom from $subtemas_table where subtemas_id = ?";

        @params = ($FORM{'_id'});

        $salida = glib_dbi_03::ejecutar_sql_param($bd, $sql, \@params);
        $salida->bind_columns(undef, \($tema_id, $subtema_nom));
        $salida->fetch;
        $salida->finish;

        $sql = "select temas_idsecc, temas_nom from $temas_table where temas_id = ?";

        @params = ($tema_id);

        $salida = glib_dbi_03::ejecutar_sql_param($bd, $sql, \@params);
        $salida->bind_columns(undef, \($secc_id, $tema_nom));
        $salida->fetch;
        $salida->finish;

        $sql = "select secc_nom from $secc_table where secc_id = ?";

        @params = ($secc_id);

        $salida = glib_dbi_03::ejecutar_sql_param($bd, $sql, \@params);
        $salida->bind_columns(undef, \($secc_nom));
        $salida->fetch;
        $salida->finish;

        $comb = "$secc_id\_$tema_id\_$FORM{'_id'}";

        glib_str_03::correct_encode_utf8_string($secc_nom);
        glib_str_03::correct_encode_utf8_string($tema_nom);
        glib_str_03::correct_encode_utf8_string($subtema_nom);

        $rotulo = lib_lang::get_interpolated_message("tax_seo_label_s_t_st", $secc_nom, $tema_nom, $subtema_nom);
    }

    return ($comb, $rotulo);
}
