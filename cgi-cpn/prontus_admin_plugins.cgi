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
# Mostrar en el admin Prontus una página con contenido custom embebido, agregado por los usuarios.
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Desde el web pasando el prontus_id, el archivo de plugin y opciones en el parámetro extras. e.g.
# /cgi-cpn/prontus_admin_plugins.cgi?_prontus_id=prontus_next&plugin=plugin_ejemplo_embed&extras=standalone+otro_extra
# la opción extra "standalone" indica que debe usarse la página del plugin completa, sin embeberla
# dentro de la plantilla /prontus/cpan/plantillas/core/prontus_admin_plugins.html
#
# ---------------------------------------------------------------
# PLANTILLAS HTML UTILIZADAS.
# ----------------------------
# /prontus/cpan/plantillas/core/prontus_admin_plugins.html (cuerpo de página)
# /prontus/cpan/plantillas/plugins_menu.html (menú para el sidebar)
# /[dir_prontus]/cpan/prontus_plugins/* (páginas para cada plugin.)
# ---------------------------------------------------------------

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
use lib_prontus;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

our %FORM = ();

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
    if (!lib_profile::check_profile_access('plugins')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'HABILITAR_PLUGINS'} ne 'SI') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message('admin_plugin_disabled'));
    }

    # la querystring debe incluir una URL. De otro modo, presentamos una página de error.
    $FORM{'plugin_path'} = glib_cgi_05::param('plugin');

    if ($FORM{'plugin_path'} =~ /^\s*$/) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), "Debes ingresar un plugin.");
    }

    my $plugin_data = lib_prontus::get_plugin_info($FORM{'plugin_path'});
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'} ne '1') {
        # Acceso permitido solo para perfiles definidos ademas de admin
        my $access_granted = 0;
        if (defined($plugin_data->{profiles})) {
            if ($plugin_data->{profiles}[0] == 0) {
                $access_granted = 1;
            } else {
                foreach my $profile (@{$plugin_data->{profiles}}) {
                    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'} eq $profile) {
                        $access_granted = 1;
                        last;
                    }
                }
            }
        }
        if (!$access_granted) {
            lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
        }
    }

    my $path_relativo_plugin = "/prontus_plugins/$FORM{'plugin_path'}/$plugin_data->{'plugin'}";
    my $path_plugin = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'} . $path_relativo_plugin;
    if (! -f $path_plugin) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_interpolated_message('admin_plugin_missing_template', $plugin_data->{'plugin'}, "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/prontus_plugins/$FORM{'plugin_path'}/"));
    }

    my $pagina;
    if (!$plugin_data->{'habilitado'}) {
        $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_plugins.html");
        $pagina =~ s/%%plugin_error_message%%/Este plugin se encuentra deshabilitado./g;
        $pagina =~ s/%%plugin_error%%//g;
        $pagina =~ s/%%\/plugin_error%%//g;
        $pagina =~ s/%%plugin_code%%.*?%%\/plugin_code%%//sg;
        $pagina = lib_utils::set_coreplt_ppal($pagina);
    } elsif ($plugin_data->{'embebido'}) {
        # piden una página a embeber dentro de la estructura de Prontus.
        $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_plugins.html");

        $pagina = lib_utils::set_coreplt_ppal($pagina);

        my $embeds_css = &generar_css_links($plugin_data->{'css'});
        if ($embeds_css) {
            $pagina =~ s/%%plugin_css%%/$embeds_css/g;
        }

        my $embeds_js = &generar_js_links($plugin_data->{'js'});
        if ($embeds_js) {
            $pagina =~ s/%%plugin_js%%/$embeds_js/g;
        }

        # Se parsea el plugin y se embebe en su posición en la página.
        my $plugin_code = &parse_plugin($path_plugin, $plugin_data);
        $plugin_code = lib_parser::parse_globals($plugin_code);
        $pagina =~ s#%%plugin_code%%.*?%%\/plugin_code%%#$plugin_code#sg;
    } else {
        # si no es un plugin a embeber, lo cargo directamente como página.
        $pagina = glib_fildir_03::read_file($path_plugin);

        $pagina = lib_utils::set_coreplt_ppal($pagina);
        $pagina = &parse_plugin_standalone($pagina, $plugin_data);
    }
    # limpiamos otros tags Prontus no soportados.
    $pagina =~ s/%%plugin_error%%.*?%%\/plugin_error%%//g;
    $pagina =~ s/%%_public_server_name%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'}/g;
    $pagina =~ s/%%plugin_nombre%%/$plugin_data->{'nombre'}/g;
    $pagina =~ s/%%.*?%%//sg;

    lib_utils::print_html($pagina);
}

# ------------------------------------------------------------------------------
# Parsea y presenta el contenido de una plantilla de plugin en el panel de Administración.
# Se puede utilizar para integrar sistemas externos a Prontus.
# recibe un path absoluto al archivo principal del plugin.
# devuelve el código html a embeber.
sub parse_plugin {
    my $plantilla_plugin = shift;
    my $plugin_data = shift;

    my $pagina_plugin;

    $pagina_plugin = glib_fildir_03::read_file($plantilla_plugin);

    # Se parsean variables específicas del plugin.
    $pagina_plugin =~ s/%%plugin_nombre%%/$plugin_data->{'nombre'}/g;
    $pagina_plugin =~ s/%%plugin_version%%/$plugin_data->{'version'}/g;
    $pagina_plugin =~ s/%%plugin_descripcion%%/$plugin_data->{'descripcion'}/g;
    $pagina_plugin =~ s/%%plugin_embebido%%/$plugin_data->{'embebido'}/g;
    $pagina_plugin =~ s/%%plugin_habilitado%%/$plugin_data->{'habilitado'}/g;

    return $pagina_plugin;
}

# Parsea las variables de un plugin que contiene toda la plantilla HTML, en el panel de Administración.
# Se puede utilizar para integrar sistemas externos a Prontus.
# recibe el código HTML de la página completa.
# devuelve el código html ya parseado.
sub parse_plugin_standalone {
    my $buffer_plugin = shift;
    my $plugin_data = shift;

    my $crlf = qr/\x0a\x0d|\x0d\x0a|\x0a|\x0d/;
    $buffer_plugin =~ s/$crlf/\x0a/sg;

    # Se parsean variables específicas del plugin.
    $buffer_plugin =~ s/%%plugin_nombre%%/$plugin_data->{'nombre'}/g;
    $buffer_plugin =~ s/%%plugin_version%%/$plugin_data->{'version'}/g;
    $buffer_plugin =~ s/%%plugin_descripcion%%/$plugin_data->{'descripcion'}/g;
    $buffer_plugin =~ s/%%plugin_embebido%%/$plugin_data->{'embebido'}/g;
    $buffer_plugin =~ s/%%plugin_habilitado%%/$plugin_data->{'habilitado'}/g;

    return $buffer_plugin;
}

# ------------------------------------------------------------------------------
# Parsea el listado de archivos css de un plugin
# recibe una referencia a array
# devuelve el código html a embeber.
sub generar_css_links {
    my $css_files = shift;
    my $output = '';
    foreach my $css_file (@$css_files) {
        if (-f "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/prontus_plugins/$FORM{'plugin_path'}/css/$css_file") {
            $output .= '<link type="text/css" rel="stylesheet" media="all" href="/'."$prontus_varglb::PRONTUS_ID/cpan/prontus_plugins/$FORM{'plugin_path'}/css/$css_file" . '">' . "\n";
        }
    }
    return $output;
}

# ------------------------------------------------------------------------------
# Parsea el listado de archivos js de un plugin
# recibe una referencia a array
# devuelve el código html a embeber.
sub generar_js_links {
    my $js_files = shift;
    my $output = '';
    foreach my $js_file (@$js_files) {
        if (-f "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/prontus_plugins/$FORM{'plugin_path'}/js-local/$js_file") {
            $output .= '<script src="/' . "$prontus_varglb::PRONTUS_ID/cpan/prontus_plugins/$FORM{'plugin_path'}/js-local/$js_file" . '"></script>' . "\n";
        }
    }
    return $output;
}
