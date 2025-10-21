#!/usr/bin/perl

# --------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# --------------------------------------------------------------

# ##########################################
# Proposito.
#
# Genera una pagina susceptible de ser impresa, en base a un template
# predefinido. Para esto, toma los contenidos Prontus:
# Titular  - <!--TITULAR-->...<!--/TITULAR--> --> %%titular%%
# Fecha    - <!--FECHAP=...-->                --> <!--FECHAP=%%fechap%%-->
# Pagina   - pagina
# ESTE IMPRIMIR ES SOLO PARA LOS DIARIOS REGIONALES, YA QUE ELIMINA TODAS LAS IMAGENES DEL ARTICULO.
#
# ##########################################
# Funcionamiento.
#
# Se invoca desde un link ubicado en la pagina que se
# desea imprimir (metodo GET, parametro URL=<el url>).
#
#
# ##########################################
# Llamadas a Archivos Externos.
#
# Plantillas:
#   <nom_plantilla_art>.html - Plantilla para mostrar la pagina.
#   imprimir.html - Plantilla para mostrar la pagina.
#
# ##########################################
# Invocaciones Aceptadas.
#
# Para mostrar la pagina:
#   URL  = <el url>
#
#
# ##########################################
# Plantillas HTML utilizadas.
#
# La plantillas debe ubicarse dentro del directorio TDIR.

# Los links y las imagenes del contenido.
#     %%HTTP_HOST%% Para localizar la pagina en el servidor.
#
# ##############################################
# Paquetes utilizados.
use strict;
use utf8;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibs = $Bin;
    unshift(@INC, $pathLibs);
    $pathLibs =~ s/\/[^\/]+$/\/cgi\-cpn/;
    unshift(@INC,$pathLibs);
}

##libs##
use lib_stdlog;
lib_stdlog::set_stdlog($0, 51200);
use prontus_varglb;
prontus_varglb::init();

use Artic;
use DBI;
use File::Copy;
use HTML::Entities;
use JSON;
use POSIX;
use Time::Local;
use URI::Escape;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_str_03;
use lib_artic;
use lib_bd;
use lib_encodes;
use lib_lang;
use lib_maxrunning;
use lib_parser;
use lib_prontus;
use lib_tags;
use lib_tax;
use lib_urlf5;
use lib_utils;
##/libs##

# Variables globales.
our %FORM = ();
our $TDIR = '';

main: {
    lib_utils::setUp();
    # Soporta un maximo de n copias corriendo.
    if (lib_maxrunning::maxExcedido(5)) {
        &show_error_print(lib_lang::get_message('global_error_server_busy_retry'));
    }

    glib_cgi_05::new();
    # Parametros minimos: _url
    $FORM{'_url'} = glib_cgi_05::param('_url') || '';
    $FORM{'_file'} = glib_cgi_05::param('_file') || '';
    $FORM{'_mv'} = glib_cgi_05::param('_mv') || '';

    $FORM{'_url'} = lc($FORM{'_url'});
    $FORM{'_url'} =~ s/%3f/\?/g; # corrige escapeo http
    $FORM{'_url'} =~ s/%3a/:/g; # corrige escapeo http
    $FORM{'_url'} =~ s/%23/#/g; # corrige escapeo http
    $FORM{'_url'} =~ s/\#.*$//; # Elimina posible gato final.
    $FORM{'_url'} =~ s/\?.+$//g; # Elimina posible signo de pregunta final.

    my $ts = '';
    # Obtiene prontus y ts. tipo /prontus_dir/site/artic/20050823/pags/20050823163215.html
    if ($FORM{'_file'} =~ /^\/([\w\_\-]+)\/site\/artic\/\d{8}\/pags\/(\d{14})\./) {
        $prontus_varglb::PRONTUS_ID = $1;
        $ts = $2;
    } else {
        &show_error_print(lib_lang::get_message("global_invalid_url"));
    }

    # Se valida el nombre del prontus, por si las moscas
    my $config_error = lib_lang::get_message('global_invalid_prontus_id');
    if (!lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        &show_error_print($config_error);
    }

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        &show_error_print($config_error, $msg_load);
    }

    # Agrega multivista para los condicionales
    my %claves_adicionales = ('_mv' => '');

    &show_error_print(lib_lang::get_message('global_invalid_request')) if ($FORM{'_url'} =~ /[<>]/s);

    $FORM{'_file'} = $FORM{'_url'};
    # Quita protocolo y server name
    $FORM{'_file'} =~ s/https?:\/\/[^\/]+//;

    &show_error_print(lib_lang::get_message('global_invalid_article')) if ((!-f "$prontus_varglb::DIR_SERVER$FORM{'_file'}") || (!-s "$prontus_varglb::DIR_SERVER$FORM{'_file'}"));

    # Dir de Plantillas usadas por la aplicacion.
    $TDIR = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/plantillas/extra/imprimir/pags";
    if ($FORM{'_mv'}) { # nombre de la vista.
        $TDIR = $TDIR . '-' . $FORM{'_mv'};
        $claves_adicionales{'_mv'} = $FORM{'_mv'};
    }
    &show_error_print(lib_lang::get_message('imprimir_error_invalid_template_dir')) if (!-d $TDIR);

    # chequea existencia del directorio de caché.
    my $cache_rel_dir = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}/cache/imprimir/pags"; # Directorio de cache para el direccionamiento web.
    my $cache_dir = "$prontus_varglb::DIR_SERVER$cache_rel_dir"; # Directorio de cache.
    &show_error_print(lib_lang::get_message('imprimir_error_invalid_output_dir')) if (! glib_fildir_03::check_dir($cache_dir));

    # instancia objeto artic
    my $ARTIC_OBJ;
    unless($ARTIC_OBJ = lib_artic::genera_obj_artic($ts)) {
        &show_error_print(lib_lang::get_message('global_invalid_article'))
    }

    # Lee xml del artic.
    my %xml_data = $ARTIC_OBJ->get_xml_content();

    # Carga plantilla para generar pagina imprimible
    my $buffer_print = &get_plt_print(\%xml_data);

    # 2.10 Graba pagina y le hace location, al final hace garbage.
    my $ext;
    if ($FORM{'_file'} =~ /\.([\w]+)$/) {
        $ext = $1;
    }
    my $answerid = lib_lang::get_message('imprimir_title') . time . $$;

    # Parsea datos
    $buffer_print = $ARTIC_OBJ->parse_artic_data($buffer_print, \%claves_adicionales);
    $buffer_print = lib_prontus::parser_custom_function($buffer_print);

    # Borra marcas no sustituidas
    $buffer_print =~ s/%%.+?%%//g;
    # restituyo los %% escritos por el usuario al interior de los campos
    $buffer_print =~ s/&#37;&#37;/%%/sg;

    glib_fildir_03::write_file("$cache_dir/$answerid\.$ext", $buffer_print);

    print "Status: 303 See Other\n";
    print "Location: $cache_rel_dir/$answerid\.$ext\n\n";

    glib_fildir_03::garbage_collection($cache_dir); # Limpia directorio de cache.
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# ---------------------------------------------------------------
sub get_plt_print {
    # Obtiene contenido de la plantilla a usar para generar la pagina imprimible.
    my $xml_data = $_[0];

    # Obtiene el nombre de la plantilla del articulo.
    $xml_data =~ /<_plt>(.*?)<\/_plt>/s;
    my $plantilla_art = $1;

    # Lee el template de la pagina
    my $buffer_plt = '';
    $buffer_plt = glib_fildir_03::read_file("$TDIR/$plantilla_art") if (-s "$TDIR/$plantilla_art");
    $buffer_plt = glib_fildir_03::read_file("$TDIR/imprimir.html") if ($buffer_plt eq '');

    if ($buffer_plt eq '') {
        &show_error_print(lib_lang::get_message('imprimir_error_missing_template'));
    }

    return $buffer_plt;
}

sub show_error_print {
    my $msg = $_[0];
    lib_stdlog::print_err("ERROR: $msg\n\n");
    lib_utils::print_html("<html><body><p>".lib_lang::get_message('imprimir_error_generic')."</p></body></html>");
}
