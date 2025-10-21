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
# Elimina un tag de la instancia Prontus
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Desde pagina 'Administrador de Tags'
#
# ---------------------------------------------------------------
# Tablas.
# -------------------
# tags - tagsart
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
use Digest::MD5;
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
use lib_friendly;
use lib_lang;
use lib_parser;
use lib_profile;
use lib_prontus;
use lib_tags;
use lib_urlf5;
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


    $FORM{'_id_tag'} = glib_cgi_05::param('_id_tag');
    if ($FORM{'_id_tag'} !~ /^(\d+)$/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('tags_invalid_id'));
    }

    # Conectar a BD
    my $msg;
    ($BD, $msg) = lib_bd::conectar_prontus_bd();
    if (!ref($BD)) {
        glib_html_03::print_json_result(0, $msg);
    }

    $msg = &do_delete_tag();
    lib_tags::generar_json($BD);

    # Generar mapa de tags.
    lib_tags::make_mapa_tags('', $BD);

    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        lib_tags::make_mapa_tags($mv, $BD);
    }

    glib_html_03::print_json_result(0, $msg) if ($msg);

    # Si todo sale bien, se elimina el text con los datos
    my $dir_txt = $prontus_varglb::DIR_SERVER . '/'.$prontus_varglb::PRONTUS_ID.'/site/cache/tagging/pags/';
    if (-f $dir_txt . $FORM{'_id_tag'} . '.txt') {
        unlink($dir_txt . $FORM{'_id_tag'} . '.txt');
    }

    glib_html_03::print_json_result(1, '');
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# ---------------------------------------------------------------
sub do_delete_tag {
    if (&check_tag_in_use($FORM{'_id_tag'})) {
        return lib_lang::get_message('tags_borrar_tag_in_use');
    }

    # Elimina Tag
    my $tags_table = lib_utils::get_table('tags');
    my $sql = "delete from $tags_table where tags_id = ? ";

    my @params = ($FORM{'_id_tag'});
    my $result = glib_dbi_03::ejecutar_sql_param($BD, $sql, \@params);
    if ($BD->errstr) {
        return lib_lang::get_interpolated_message('tags_borrar_error_deleting', $BD->errstr);
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
        &delete_urlf5_tag();
    }

    return '';
}

sub delete_urlf5_tag {
    my @vistas = (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}});
    lib_friendly::init($prontus_varglb::DIR_SERVER, $prontus_varglb::DIR_FRIENDLY5, \@vistas);

    lib_stdlog::print_err("id [$FORM{'_id_tag'}]\n");

    my %options = (
        'type'          => 'tag',
        'subtype'       => 'tag',
        'subtype_id'    => $FORM{'_id_tag'}
    );
    my $urlf5list_ref = lib_urlf5::get_url_list($BD, \%options);
    my %urlf5list = %{$urlf5list_ref};

    foreach my $file (keys %urlf5list) {
        my $url = $urlf5list{$file};
        my ($res, $msg) = lib_friendly::deleteFriendly($url);

        my %options = (
            'type'          => 'tag',
            'subtype'       => 'tag',
            'subtype_id'    => $FORM{'_id_tag'},
            'url'           => $url,
            'file'          => $file,
            'prontus'       => $prontus_varglb::PRONTUS_ID
        );

        lib_urlf5::borrar_url($BD, \%options);

        lib_stdlog::print_err("delete_urlf5_tag: url[$url] res[$res] msg[".lib_friendly::get_message($msg)."]\n");
    }
}

sub check_tag_in_use {
    # Verifica que el registro actual no este referenciado en alguna de las tablas principales correspondientes.
    my $id = $_[0];
    my ($sql, $salida, $id_ref);
    my @params = ($id);

    my $tagsart_table = lib_utils::get_table('tagsart');
    $sql = "select tagsart_idtags from $tagsart_table where tagsart_idtags = ?";

    $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($id_ref));
    $salida->fetch;

    if ($salida->rows <= 0) {
        # No referenciada.
        return 0;
    }

    # Referenciada.
    return 1;
}
