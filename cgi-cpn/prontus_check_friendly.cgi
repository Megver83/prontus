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
# PROPOSITO
# -----------
# Chequear la existencia de un friendly URL, verificando que el
# usuario se encuentre logueado.
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------

# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# A traves de metodo POST o GET, con parámetros "url" y "_prontus_id".
# ---------------------------------------------------------------
# PLANTILLAS HTML UTILIZADAS.
# ------------------------
# No registra.
# ---------------------------------------------------------------

# 1.0 2019-06-27 ALD - Primera version.
# 1.1 2019-06-28 ALD - Mejora procesamiento del json de salida.
# 1.2 2019-07-09 ALD - Incluye status = 1 en el json de salida en caso de exito.
# -------------------------------BEGIN SCRIPT--------------------
# ---------------------------------------------------------------
# DECLARACIONES GLOBALES.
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
use Digest::MD5;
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
use lib_friendly;
use lib_lang;
use lib_profile;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# -------------
main: {
    lib_utils::setUp();

    # Rescatar parametros recibidos
    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');
    my $url = glib_cgi_05::param('url') || '';
    $url = lc($url);

    my $ts = glib_cgi_05::param('_ts');
    my $type = glib_cgi_05::param('type') || '';

    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_prontus_id'));
    }
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Control de usuarios obligatorio, aca se realiza la conexion a bd
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }
    if (!lib_profile::check_profile_access('art_publish')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} ne '5') {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_function_unavailable'));
    }

    # elimina / del final
    $url =~ s|/$||g;

    if (substr($url, 0, 1) ne '/') {
        $url = "/$url";
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URL_PREFIX'} ne '' && ($type ne 'port' && $type ne 'redirect')) {
        if ($url !~ /^\/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URL_PREFIX'}/) {
            # Hay un prefijo, agregarlo antes de la url para verificar.
            $url = "/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URL_PREFIX'}$url";
        }
    }

    # elimina / dobles, //
    $url =~ s|//|/|g;

    if (length($url) > $prontus_varglb::URL_MAX_LENGTH) {
        $url = substr($url, 0, $prontus_varglb::URL_MAX_LENGTH);
    }

    # Conectar a BD
    my ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();

    if (!ref($BD)) {
        glib_html_03::print_json_result(0, $msg_err_bd);
    }

    my @params = ($url);
    my $urlf5_table = lib_utils::get_table('urlf5');
    my $sql = "select * from $urlf5_table where urlf5_url = ?";

    my $salida = glib_dbi_03::ejecutar_sql_param($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID}, $sql, \@params);
    my $row = $salida->fetchrow_hashref;
    $salida->finish;

    # no existe conflicto en BD revisamos en links friendly
    if (!defined($row)) {
        # Chequea URL.
        my @vistas = (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}});
        lib_friendly::init($prontus_varglb::DIR_SERVER,$prontus_varglb::DIR_FRIENDLY5,\@vistas);

        my ($res,$path,$msg) = lib_friendly::readFriendly($url);

        my %resp;
        if ($res == 5 && $type eq 'port' && -d "$prontus_varglb::DIR_SERVER$url" && !-e "$prontus_varglb::DIR_SERVER$url/index.html") {
            %resp = (
                'url' => $url,
                "prefix" => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URL_PREFIX'},
                'msg' => lib_friendly::get_message('friendly_not_exist'),
                'res' => 0,
                'status' => 1);
        } else {
            %resp = (
                'url' => $url,
                "prefix" => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URL_PREFIX'},
                'msg' => lib_friendly::get_message($msg),
                'res' => $res,
                'status' => 1);
        }
        glib_html_03::print_json_result_hash(\%resp);
    } else {
        # existe posible conflicto, buscamos los datos del conflicto
        if ($row->{'urlf5_subtype'} eq 'artic' && $row->{'urlf5_subtypeid'} ne '0') {

            # articulo no es nuevo y tiene ts, revisamos si es el mismo articulo
            if (defined($ts) && $ts ne '' && $row->{'urlf5_subtypeid'} eq $ts) {
                my %resp = (
                'type' => $row->{'urlf5_type'},
                'url' => $row->{'urlf5_url'},
                'file' => $row->{'urlf5_file'},
                'prefix' => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URL_PREFIX'},
                'msg' => lib_friendly::get_message('friendly_valid_url'),
                'res' => 0,
                'status'=> 1,
                'ts' => $row->{'urlf5_subtypeid'}
                );
                glib_html_03::print_json_result_hash(\%resp);
            }

            @params = ($row->{'urlf5_subtypeid'});
            my $art_table = lib_utils::get_table('art');
            $sql = "select art_titu, art_tipoficha, art_extension from $art_table where art_id = ? ";

            my ($artTitu, $artFid, $artExt);
            $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($artTitu, $artFid, $artExt));
            $salida->fetch;
            $salida->finish;

            glib_str_03::correct_encode_utf8_string($artTitu);

            my %resp = (
                'type' => $row->{'urlf5_type'},
                'url' => $url,
                'prefix' => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URL_PREFIX'},
                'msg' => lib_lang::get_message('friendly_url_unavailable'),
                'res' => 1,
                'status'=> 1,
                'ts' => $row->{'urlf5_subtypeid'},
                'id' => $row->{'urlf5_subtypeid'},
                'fid' => $artFid,
                'uri_titular' => $row->{'urlf5_url'},
                'ext' => $artExt,
                'titular' => $artTitu);
            glib_html_03::print_json_result_hash(\%resp);
        } else {
            my %resp = (
                'type' => $row->{'urlf5_type'},
                'url' => $row->{'urlf5_url'},
                'file' => $row->{'urlf5_file'},
                "prefix" => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URL_PREFIX'},
                'msg' => lib_lang::get_message('friendly_url_unavailable'),
                'res' => 1,
                'status'=> 1,
                'ts' => $row->{'urlf5_subtypeid'});
            glib_html_03::print_json_result_hash(\%resp);
        }
    }
}
