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

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} ne '5') {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_function_unavailable'));
    }

    # Control de usuarios obligatorio, aca se realiza la conexion a bd
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('urlf5')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    my @vistas = (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}});
    lib_friendly::init($prontus_varglb::DIR_SERVER, $prontus_varglb::DIR_FRIENDLY5, \@vistas);

    $FORM{'type'} = glib_cgi_05::param('type');
    $FORM{'subtype'} = glib_cgi_05::param('subtype');
    $FORM{'subtype_id'} = glib_cgi_05::param('subtype_id');
    # path relativo al doc root
    $FORM{'file'} = glib_cgi_05::param('file');
    $FORM{'url'} = glib_cgi_05::param('url');
    $FORM{'url'} = lc($FORM{'url'});

    $FORM{'subtype_id'} = 0 if (!$FORM{'subtype_id'});
    # elimina posibles rutas relativas
    $FORM{'file'} =~ s/\.+[\/\\]+//g;
    # elimina todo caracter que no es parte de un path de archivo correcto
    $FORM{'file'} =~ s/[^a-zA-Z0-9_\-\/\.]+//g;
    # quita caracteres no validos de la url
    $FORM{'url'} =~ s/[^a-zA-Z0-9_\-\/\.]+//g;

    &validate_urlf5_save();

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URL_PREFIX'} ne '' && ($FORM{'type'} ne 'port' && $FORM{'type'} ne 'redirect')) {
        # Si existe prefijo y no está en la url, se lo agrega.
        if ($FORM{'url'} !~ /^\/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URL_PREFIX'}\//) {
            $FORM{'url'} = "/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URL_PREFIX'}$FORM{'url'}";
        }
    }

    # Conectar a BD
    my ($bd, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (!ref($bd)) {
        glib_html_03::print_json_result(0, $msg_err_bd);
    }

    print STDERR "[". glib_hrfec_03::get_dtime_pack4()."][Save URL][$FORM{'url'}][$FORM{'file'}][$FORM{'type'}][$FORM{'subtype'}][$FORM{'subtype_id'}]\n";

    if ($FORM{'type'} eq 'redirect') {
        $FORM{'subtype_id'} = glib_hrfec_03::get_dtime_pack4();
    }

    my ($result, $msg) = lib_urlf5::guardar_url($bd, $FORM{'url'}, $FORM{'file'}, $FORM{'type'}, $FORM{'subtype'}, $FORM{'subtype_id'}, $prontus_varglb::PRONTUS_ID);
    if ($FORM{'type'} eq 'port' and $FORM{'url'} eq '/') {
        foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
            my $mv_file = $FORM{'file'};
            $mv_file =~ s|(.+?/port)(/.+)|$1-$mv$2|;
            my ($result2, $msg) = lib_urlf5::guardar_url($bd, "/$mv", $mv_file, 'redirect', '200', $FORM{'subtype_id'}, $prontus_varglb::PRONTUS_ID);
            last if (!$result2);
        }
    }
    if ($FORM{'type'} eq 'port') {
        lib_prontus::updateSeoPort($FORM{'file'}, $FORM{'url'});
    }

    glib_html_03::print_json_result($result, $msg);
}

sub validate_urlf5_save {
    if (!lib_urlf5::valida_type($FORM{'type'})) {
        glib_html_03::print_json_result(0, lib_lang::get_message("urlf5_invalid_type"));
    }

    if ($FORM{'type'} eq 'tax' && $FORM{'subtype'} !~ /seccion|tema|subtema/) {
        glib_html_03::print_json_result(0, lib_lang::get_message("urlf5_invalid_tax_subtype"));
    }

    if ($FORM{'type'} eq 'redirect' && $FORM{'subtype'} !~ /200|301|302/) {
        glib_html_03::print_json_result(0, lib_lang::get_message("urlf5_guardar_invalid_redirect_subtype"));
    }

    if ($FORM{'type'} eq 'tag' && $FORM{'subtype'} ne 'tag') {
        glib_html_03::print_json_result(0, lib_lang::get_message("urlf5_invalid_tag_subtype"));
    }

    if ($FORM{'subtype'} ne '' && $FORM{'subtype_id'} eq '') {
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

    if (length $FORM{'url'} > $prontus_varglb::URL_MAX_LENGTH) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message("urlf5_guardar_url_too_long", $prontus_varglb::URL_MAX_LENGTH));
    }

    if ($FORM{'type'} eq 'redirect') {
        if ($FORM{'file'} =~ /([^\/]+)\/site\/artic\/\d{8}\/pags/ ||
            $FORM{'file'} =~ /([^\/]+)\/site\/ta[xg]\/port/ ||
            $FORM{'file'} =~ /([^\/]+)\/site\/list\/port/) {
            glib_html_03::print_json_result(0, lib_lang::get_message("urlf5_guardar_invalid_destination"));
        }
    }
}
