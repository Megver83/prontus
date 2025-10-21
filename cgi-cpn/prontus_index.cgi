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
}

##libs##
use lib_stdlog;
lib_stdlog::set_stdlog($0, 51200);
use prontus_varglb;
prontus_varglb::init();

use File::Copy;
use JSON;
use glib_cgi_05;
use glib_fildir_03;
use glib_str_03;
use lib_lang;
use lib_parser;
use lib_utils;
##/libs##

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # leemos el idioma, si existe, y cargamos en memoria la tabla de traducciones.
    my $language = glib_cgi_05::param('_lang');
    $language = '' if ($language !~ /^[a-z]{2}$/); # la string de idioma debe contener solamente dos letras.
    $language = lib_lang::get_language($language); # validamos que el lenguaje efectivamente exista.
    lib_lang::load_translation_table($language);

    # valida el identificador de prontus
    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message("global_invalid_prontus_id"));
    }

    # Path conf y load config de prontus
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message($msg_load));
    }

    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_index.html");
    $pagina = lib_utils::set_coreplt_ppal_simple($pagina);

    $pagina =~ s/%%_user_language%%/$language/g;

    # si está habilitado el login con OpenID Connect, muestro el enlace.
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_HABILITADO'} eq 'SI') {
        $pagina =~ s/%%\/?if_oidc_habilitado%%//g;
        my $titular = "OpenID Connect";
        $titular = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_TITULAR'} if $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_TITULAR'} ne '';
        $pagina =~ s/%%texto_oidc%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_TITULAR'}/g;
    } else {
        $pagina =~ s/%%if_oidc_habilitado%%.*?%%\/if_oidc_habilitado%%//s;
    }

    my $updated_file = "$prontus_varglb::DIR_SERVER/prontus/cpan/data/prontus_updated.txt";
    my $version = glib_fildir_03::read_file($updated_file);
    # si la version de prontus en el archivo no corresponde, se debe ejecutar el proceso
    if ($version ne $prontus_varglb::VERSION_PRONTUS) {
        my $status_file = "$prontus_varglb::DIR_SERVER/prontus/cpan/data/prontus_updated.json";
        if (! -s $status_file) {
            # actualiza el archivo de status si es que no existe
            glib_fildir_03::check_dir("$prontus_varglb::DIR_SERVER/prontus/cpan/data/");
            glib_fildir_03::write_file($status_file, '{"status": 1, "progress":0, "msg":"'.lib_lang::get_message("index_processing").'"}');
        }
        # lanzamos proceso de actualizacion en 2do plano, proceso solo corre 1 vez concurrentemente.
        my $res = `perl $prontus_varglb::DIR_SERVER/$prontus_varglb::DIR_CGI_CPAN/prontus_post_update_tasks.pl 1>/dev/null 2>/dev/null &`;
    } else {
        $pagina =~ s/<!--POST-UPDATE-->.*?<!--\/POST-UPDATE-->//;
    }

    lib_utils::print_html($pagina);
}
