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
# Presentar los resultados de monitoreo de funcionalidades SEO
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
    $pathLibsProntus .= '/sitemaps';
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
use URI;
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
use lib_robots;
use lib_sitemap;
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


    if (!lib_profile::check_profile_access('seo')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
    }

    # Generar pagina final
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_seo_monitoreo.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    # analizamos sitemaps
    my ($estado_sitemaps_pags, $estado_sitemaps_news) = &list_sitemaps_status();
    $pagina =~ s/%%estado_sitemaps_pags%%/$estado_sitemaps_pags/g;
    $pagina =~ s/%%estado_sitemaps_news%%/$estado_sitemaps_news/g;

    # evaluamos robots.txt
    my $estado_robots = lib_lang::get_message("seo_robots_txt_missing");
    if (&lib_robots::existe_robots_txt()) {
        $estado_robots = lib_lang::get_message("seo_robots_txt_found");
        my $robots = '';
        my $filename = "$prontus_varglb::DIR_SERVER/robots.txt";
        # extraemos el texto del archivo para validación y presentación.
        $robots = do {
            local $/ = undef;
            open(my $fh, '<:encoding(UTF-8)', $filename) or return lib_lang::get_message("seo_robots_txt_cannot_open");
            <$fh>;
        };
        $estado_robots = &lib_robots::es_valido_robots_txt($robots, 0);
    }
    $pagina =~ s/%%estado_archivo_robots%%/$estado_robots/g;

    lib_utils::print_html($pagina);
}

sub list_sitemaps_status {
    my $sitemap_pags_file_rel = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}.'/'. lib_sitemap::get_xml_pags_index();
    my $sitemap_news_file_rel = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}.'/'. lib_sitemap::get_xml_news_index();
    my $sitemap_pags_file = $prontus_varglb::DIR_SERVER.$sitemap_pags_file_rel;
    my $sitemap_news_file = $prontus_varglb::DIR_SERVER.$sitemap_news_file_rel;

    my @result = ("seo_monitoreo_sitemaps_missing", "seo_monitoreo_sitemaps_news_missing");
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_PAGS'} eq 'SI') {
        if (-f $sitemap_pags_file) {
            $result[0] = lib_lang::get_interpolated_message("seo_monitoreo_sitemaps_found_at", $sitemap_pags_file_rel, $sitemap_pags_file_rel);
        } else {
            $result[0] .= lib_lang::get_interpolated_message("seo_monitoreo_sitemaps_should_exist", $sitemap_pags_file_rel);
        }
    } else {
        $result[0] = lib_lang::get_message('seo_disabled');
    }
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS'} eq 'SI') {
        if (-f $sitemap_news_file) {
            $result[1] = lib_lang::get_interpolated_message("seo_monitoreo_sitemaps_news_found_at", $sitemap_news_file_rel, $sitemap_news_file_rel);
        } else {
            $result[1] .= lib_lang::get_interpolated_message("seo_monitoreo_sitemaps_news_should_exist", $sitemap_news_file_rel);
        }
    } else {
        $result[1] = lib_lang::get_message('seo_news_disabled');
    }
    return @result;
}
