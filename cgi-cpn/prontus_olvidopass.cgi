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
# PROPOSITO .
# -----------
# Desplegar página "Olvide mi contrasena"
# ---------------------------------------------------------------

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

use Digest::SHA;
use File::Copy;
use JSON;
use glib_cgi_05;
use glib_fildir_03;
use glib_str_03;
use lib_lang;
use lib_parser;
use lib_utils;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# -------------
our %FORM = ();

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
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message('global_invalid_prontus_id'));
    }

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message($msg_load));
    }

    $FORM{'token'} = glib_cgi_05::param('_token');
    $FORM{'usr'} = glib_cgi_05::param('_usr');

    $FORM{'usr'} =~ s/[^a-z\_\-\.0-9@]//;

    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_olvidopass.html");
    $pagina = lib_utils::set_coreplt_ppal_simple($pagina);

    $pagina =~ s/%%_user_language%%/$language/g;

    if ($FORM{'token'} ne '' && $FORM{'usr'} ne '') {
        &validate_token_forget_pass();
        $pagina =~ s/%%_token%%/$FORM{'token'}/g;
        $pagina =~ s/%%_usr%%/$FORM{'usr'}/g;
        $pagina =~ s/<!--OLVIDOPASS-->.*?<!--\/OLVIDOPASS-->//sg;
    } else {
        $pagina =~ s/<!--OLVIDOPASS_RESET-->.*?<!--\/OLVIDOPASS_RESET-->//sg;
    }

    lib_utils::print_html($pagina);
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# ---------------------------------------------------------------
sub validate_token_forget_pass {
    my $procuser = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID$prontus_varglb::DIR_CPAN_DATA/recordarpass/$FORM{'usr'}.cfg";
    if (!-f $procuser) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message('olvidopass_invalid_link'), 1);
    } else {
        my $token = glib_fildir_03::read_file($procuser);
        $token =~ s/[\n\r]+//s;
        if (Digest::SHA::sha1_base64($FORM{'token'}) ne $token) {
            lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message('olvidopass_invalid_link'), 1);
        }
        my $mtime = (stat($procuser))[9];
        my $diffsecs = time - $mtime;
        if ($diffsecs > 3600) { # expiro.
            lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message('olvidopass_invalid_link'), 1);
            unlink $procuser;
        }
        # antiguedad.
    }
}
