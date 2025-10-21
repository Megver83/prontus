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
    $pathLibsProntus =~ s/\/[^\/]+\/?$//;
    unshift(@INC,$pathLibsProntus); # Para dejar disponibles las librerias de prontus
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
use lib_friendly;
use lib_lang;
use lib_profile;
use lib_prontus;
use lib_tags;
use lib_tax;
use lib_urlf5;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

our %FORM;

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

    # Control de usuarios obligatorio, aca se realiza la conexion a bd
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} ne '5') {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_function_unavailable'));
    }

    if (!lib_profile::check_profile_access('urlf5')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    my @vistas = (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}});
    lib_friendly::init($prontus_varglb::DIR_SERVER, $prontus_varglb::DIR_FRIENDLY5, \@vistas);

    $FORM{'type'} = glib_cgi_05::param('type');
    $FORM{'subtype'} = glib_cgi_05::param('subtype');
    $FORM{'subtype_id'} = glib_cgi_05::param('subtype_id');
    $FORM{'url'} = glib_cgi_05::param('url');
    $FORM{'file'} = glib_cgi_05::param('file');

    # Conectar a BD
    my ($bd, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (!ref($bd)) {
        glib_html_03::print_json_result(0, $msg_err_bd);
    }

    # validar datos de url
    if (!lib_urlf5::valida_type($FORM{'type'})) {
        glib_html_03::print_json_result(0, lib_lang::get_message("urlf5_invalid_type"));
    }

    if ($FORM{'type'} eq 'tax' && $FORM{'subtype'} !~ /seccion|tema|subtema/) {
        glib_html_03::print_json_result(0, lib_lang::get_message("urlf5_invalid_tax_subtype"));
    }

    if ($FORM{'type'} eq 'tag' && $FORM{'subtype'} ne 'tag') {
        glib_html_03::print_json_result(0, lib_lang::get_message("urlf5_invalid_tag_subtype"));
    }

    if ($FORM{'subtype'} ne '' && $FORM{'subtype_id'} eq '' && $FORM{'type'} ne 'port') {
        glib_html_03::print_json_result(0, lib_lang::get_message("urlf5_missing_subtype_id"));
    }

    if ($FORM{'file'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message("urlf5_file_required"));
    }

    $FORM{'subtype_id'} = 0 if (!$FORM{'subtype_id'});

    if ($FORM{'url'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message("urlf5_url_required"));
    }

    # Corrige url si viene sin / al principio.
    if ($FORM{'url'} !~ /^\//) {
        $FORM{'url'} = "/$FORM{'url'}";
    }

    print STDERR "[". glib_hrfec_03::get_dtime_pack4()."][Delete URL][$FORM{'url'}][$FORM{'file'}][$FORM{'type'}][$FORM{'subtype'}][$FORM{'subtype_id'}]\n";
    my ($res, $msg) = &borrar_url($bd, $FORM{'type'}, $FORM{'url'}, $FORM{'file'});

    if ($FORM{'type'} eq 'port' and $FORM{'url'} eq '/') {
        foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
            my $mv_file = $FORM{'file'};
            $mv_file =~ s|(.+?/port)(/.+)|$1-$mv$2|;
            ($res, $msg) = &borrar_url($bd, 'redirect', "/$mv", $mv_file);
            last if (!$res);
        }
    }

    lib_prontus::send_signal('reset_url_cache');

    glib_html_03::print_json_result($res, $msg);
}

sub borrar_url {
    my ($bd,$type, $url, $file) = @_;
    my ($res, $msg) = lib_friendly::deleteFriendly($url);

    if ($res != 0) {
        my %options = (
            'type'          => $type,
            'url'           => $url,
            'file'          => $file,
            'prontus'       => $prontus_varglb::PRONTUS_ID
        );

        lib_urlf5::borrar_url($bd, \%options);

        # Si es tax, regenerar json de tax para actualizar las friendly v5.
        if ($type eq 'tax') {
            lib_tax::generar_json($bd);
        } elsif ($type eq 'tag') {
            # Si es un tag, regenerar json de tags para actualizar las friendly v5.
            lib_tags::generar_json($bd);
        }

        return (1, '');
    } else {
        return (0, lib_lang::get_message("urlf5_borrar_error_deleting")." [".lib_friendly::get_message($msg)."]");
    }
}
