#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ---------------------------------------------------------------
#
# Taxport dinámicas. Leer AR:
# prontus12-gte-0725-are-portadas_dinamicas
#
# ---------------------------------------------------------------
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
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_str_03;
use lib_bd;
use lib_encodes;
use lib_helper;
use lib_lang;
use lib_maxrunning;
use lib_parser;
use lib_prontus;
use lib_tags;
use lib_tax;
use lib_urlf5;
use lib_utils;
##/libs##

my ($TAXPORT_URL, %MSGS);
my (%PARAMS, $BD);
my $RELDIR_PORT_DST;
my $PORT_TMP_DIR; # Directorio de plantillas
my $PORT_TMP_FILE; # Ruta completa de la plantilla.

main: {
    lib_utils::setUp();

    if (lib_maxrunning::maxExcedido(10)) {
        &handle_error(lib_lang('global_error_server_busy_retry'));
    }

    if (scalar @ARGV < 1) {
        print "Use: perl $0 <url_taxport>\n";
        exit;
    }

    # Valida que la URL venga como parámetro.
    $TAXPORT_URL = $ARGV[0];
    if (!$TAXPORT_URL) {
        &handle_error("Use: perl $0 <url_taxport>\n");
    }

    # Carga los parámetros, los saca de la URL.
    &carga_params();

    # Valida que la instancia de prontus exista.
    if (!lib_utils::valida_prontus($PARAMS{'prontus_id'}, 1)) {
        &handle_error(lib_lang::get_interpolated_message("global_error_user_config_not_found", $PARAMS{'prontus_id'}));
    }

    # Carga configuración de prontus.
    my $msg_load = lib_utils::load_config_by_id($PARAMS{'prontus_id'});
    if ($msg_load ne '') {
        &handle_error(lib_lang::get_interpolated_message("global_error_loading_config", $msg_load));
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXPORT_DINAMICAS'} eq 'NO') {
        exit;
    }

    $RELDIR_PORT_DST = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_TAXPORT";
    $PORT_TMP_DIR = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}$prontus_varglb::DIR_TAXPORT";


    my $mv = '';
    $mv = '-' . $PARAMS{'mv'} if ($PARAMS{'mv'});

    $PORT_TMP_FILE = lib_tax::get_path_port_template($PARAMS{'seccion_id'}, $PARAMS{'tema_id'}, $PARAMS{'subtema_id'}, $PORT_TMP_DIR, $PARAMS{'fid'}, $mv, "." . $PARAMS{'ext'}, $PARAMS{'plt_nom'});

    # Valida los parámetros rescatados de la URL.
    &valida_parametros();

    my $msg_err_bd;
    # Conectar la base de datos.
    ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();

    if (!ref($BD)) {
        &handle_error($msg_err_bd);
    }

    # Valida que la taxonomía exista.
    &valida_taxonomia();

    # Genera finalmente la taxport.
    &generar_portada();
}

# valida y carga datos de tax.
sub valida_taxonomia {
    if ($PARAMS{'seccion_id'}) {
        %lib_tax::TABLA_SECC = lib_tax::carga_hash_seccion($BD, 0, $PARAMS{'seccion_id'});
        if (!$lib_tax::TABLA_SECC{$PARAMS{'seccion_id'}}{'nombre'}) {
            &handle_error(lib_lang::get_interpolated_message("global_tax_s_not_found", $PARAMS{'seccion_id'}));
        }
    }

    if ($PARAMS{'tema_id'}) {
        %lib_tax::TABLA_TEM = lib_tax::carga_hash_temas($BD, 0, 0, $PARAMS{'tema_id'});
        if (!$lib_tax::TABLA_TEM{$PARAMS{'tema_id'}}{'nombre'}) {
            &handle_error(lib_lang::get_interpolated_message("global_tax_t_not_found", $PARAMS{'tema_id'}));
        }
    }

    if ($PARAMS{'subtema_id'}) {
        %lib_tax::TABLA_STEM = lib_tax::carga_hash_subtemas($BD, 0, 0, $PARAMS{'subtema_id'});
        if (!$lib_tax::TABLA_STEM{$PARAMS{'subtema_id'}}{'nombre'}) {
            &handle_error(lib_lang::get_interpolated_message("global_tax_st_not_found", $PARAMS{'subtema_id'}));
        }
    }
}

sub generar_portada {
    my $fid = ($PARAMS{'fid'} eq 'all')?'':$PARAMS{'fid'};

    my $secc_id = $PARAMS{'seccion_id'};
    my $temas_id = $PARAMS{'tema_id'};
    my $subtemas_id = $PARAMS{'subtema_id'};
    my $nro_pag = $PARAMS{'nro_pag'};

    my $dst_file = "$prontus_varglb::DIR_SERVER$TAXPORT_URL";
    my $reldir_port_dst = &obtieneRelDirDestino();
    glib_fildir_03::check_dir("$prontus_varglb::DIR_SERVER$reldir_port_dst");

    my ($params_ref, $sql, $tot_artics) = lib_tax::get_sql_and_total($secc_id, $temas_id, $subtemas_id, $fid, glib_hrfec_03::get_dtime_pack4(), $BD);

    my @params = @{$params_ref};

    my $total_pags = POSIX::ceil($tot_artics / $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXPORT_ARTXPAG'});
    # Si el número de página solicitado es mayor al total de páginas, se muestra la última.
    $nro_pag = $total_pags if ($total_pags && $nro_pag > $total_pags);
    my $limit = ($nro_pag - 1) * $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXPORT_ARTXPAG'};

    push @params, $limit;
    push @params, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXPORT_ARTXPAG'};

    my ($art_id, $art_tipoficha);
    my $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($art_id, $art_tipoficha));

    my $pagina = &get_template();
    my @loops_plt = &get_loops($pagina);

    my $mv = $PARAMS{'mv'};
    if (scalar @loops_plt > 0) {
        my $loopcounter = 0;
        my @filas;
        while ($salida->fetch) {
            $loopcounter++;

            my $loop_id = 0;
            foreach my $loop_plt (@loops_plt) {
                my $fila_content = lib_parser::generar_fila($art_id, $loop_plt, $loopcounter, $tot_artics, $mv, $nro_pag);

                $filas[$loop_id] .= $fila_content;
                $loop_id++;
            }

        }
        $salida->finish;

        # Se reemplazan los loops.
        foreach my $fila (@filas) {
            $pagina =~ s/%%loop%%.*?%%\/loop%%/$fila/si;
        }
    }

    my ($entidad, $id) = lib_tax::load_seo_data($secc_id,$temas_id, $subtemas_id);

    my ($secc_nom, $secc_port, $temas_nom, $temas_port, $subtemas_nom, $subtemas_port, $tax_fixedurl) = lib_tax::get_name_ports($secc_id, $temas_id, $subtemas_id);

    $pagina = lib_tax::parse_port($BD, $pagina, $mv, $tot_artics, $nro_pag, $PARAMS{'plt_nom'}, $PARAMS{'ext'}, $fid, $secc_nom, $temas_nom, $subtemas_nom, $secc_port, $temas_port, $subtemas_port, $secc_id, $temas_id, $subtemas_id, $tax_fixedurl, $MSGS{'no_results'}, $entidad, $id);

    glib_fildir_03::write_file($dst_file, $pagina);
    print '';
}

sub obtieneRelDirDestino {
    # Obtiene directorio de destino (relativo al doc root) donde sera almacenada
    # la portada taxonomica generada
    my $reldir_port_dst = $RELDIR_PORT_DST;

    $reldir_port_dst .= "/$PARAMS{'fid'}";

    if ($PARAMS{'mv'}) { # nombre de la vista.
        $reldir_port_dst .= '-' . $PARAMS{'mv'};
    }

    return $reldir_port_dst;
}

sub get_template {
    my $pagina = glib_fildir_03::read_file($PORT_TMP_FILE);
    my $dirmacros = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}$prontus_varglb::DIR_TAXPORT_MACROS";

    $pagina = lib_parser::add_macros($pagina, $dirmacros) if(-d $dirmacros);
    $MSGS{'no_results'} = lib_lang::get_message('make_taxport_results_not_found');

    while ($pagina =~ /<!--\s*MSG\s*(\w+)\s*=\s*(.+?)\s*-->/sg) {
        $MSGS{$1} = $2;
    }

    # Elimina mensajes de la plantilla.
    $pagina =~ s/<!--\s*MSG\s*(\w+)\s*=\s*(.+?)\s*-->//sg;

    return $pagina;
}

sub get_loops {
    my $pagina = $_[0];

    my @loop;
    while ($pagina =~ /%%loop%%(.*?)%%\/loop%%/sg) {
        push(@loop, $1);
    }

    return @loop;
}

sub carga_params {
    # Url bruta: /prontus_develop/site/tax/port/all/taxport_1___1.html
    if ($TAXPORT_URL =~ m|/([\w\-]+)/site/tax/port/(\w+)-?([\w\-]*)/([a-zA-Z0-9]+)_(\d*)_(\d*)_(\d*)_(\d*)\.(\w+)$|) {
        $PARAMS{'prontus_id'} = $1;
        $PARAMS{'fid'} = $2; # puede ser all, fid_noticia, fil_algo...
        $PARAMS{'mv'} = $3; # puede quedar vacio o ser: es, movil, en, en-movil, etc.
        $PARAMS{'plt'} = "$4.$9"; # queda con extensión: <plt>.<ext>
        $PARAMS{'plt_nom'} = $4; # queda sin extensión: <plt>
        $PARAMS{'seccion_id'} = $5; # puede no venir.
        $PARAMS{'tema_id'} = $6; # puede no venir.
        $PARAMS{'subtema_id'} = $7; # puede no venir.
        $PARAMS{'nro_pag'} = $8; # siempre viene.
        $PARAMS{'ext'} = $9;
    } else {
        &handle_error(lib_lang::get_interpolated_message('make_taxport_invalid_url', $TAXPORT_URL));
    }
}

sub valida_parametros {
    # Validar que exista la plantilla
    if (!-f $PORT_TMP_FILE) {
        &handle_error(lib_lang::get_interpolated_message('make_taxport_missing_template', $PORT_TMP_FILE));
    }

    # No puede haber un tema sin seccion.
    if ($PARAMS{'tema_id'} ne '' && $PARAMS{'seccion_id'} eq '') {
        &handle_error(lib_lang::get_interpolated_message('make_taxport_error_params_tema', $PARAMS{'tema_id'}));
    }

    # No puede haber un subtema sin tema.
    if ($PARAMS{'subtema_id'} ne '' && $PARAMS{'tema_id'} eq '') {
        &handle_error(lib_lang::get_interpolated_message('make_taxport_error_params_tema', $PARAMS{'subtema_id'}));
    }

    if (substr($PARAMS{'fid'}, 0, 4) eq 'fil_') {
        my $mv = '';
        $mv = '-' . $PARAMS{'mv'} if ($PARAMS{'mv'});

        lib_tax::cargar_fil_cfg("$PORT_TMP_DIR/$PARAMS{'fid'}$mv/filtros.cfg", $PARAMS{'fid'});

        # Solo para filtros. Si estan configuradas las plantillas, solo se consideran esas.
        if (!exists $lib_tax::CFG_FIL_TAXPORT{'PLANTILLAS'}{$PARAMS{'plt'}}) {
            &handle_error(lib_lang::get_interpolated_message('make_taxport_template_config', $PARAMS{'plt'}, $PARAMS{'fid'}));
        }
    }
}

# Funcion para manejar el error. Ahora solo lo escribe en el stderr y hace exit.
sub handle_error {
    my $msg = $_[0];
    print STDERR "ERROR: $msg\n";
    exit;
}
