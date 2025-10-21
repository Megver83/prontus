#!/usr/bin/perl

# --------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# --------------------------------------------------------------
# buscador avanzado de prontus, utiliza en elasticsearch
# --------------------------------------------------------------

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
use File::Copy;
use JSON;
use POSIX;
use glib_cgi_05;
use glib_fildir_03;
use glib_hrfec_03;
use glib_str_03;
use lib_lang;
use lib_maxrunning;
use lib_prontus;
use lib_search;
use lib_utils;
use lib_waitlock;
##/libs##

our %FORM = ();        # Contenido del formulario de invocacion.
our %RESULTADOS = ();  # Hash de resultados de la busqueda (archivos y cuenta dentro de ellos).
our @RESULTADOS = ();  # Arreglo de resultados (ano e indice de archivo).
our $SORT_ORDER = '_score' ; # especificacion de orden de resultados. Default "_score" (relevancia). Puede tb ser "_fechap", por ej.
our $SORT_ORDER_DESC = "relevancia";
our $FILTROACTIVO = ''; # Flag que indica si se deben aplicar filtros o no.
our $FORMdesde = ''; # Fecha de inicio en formato ISO, para filtrar resultados.
our $FORMhasta = ''; # Fecha de termino en formato ISO, para filtrar resultados.
our $PLANTILLA = '';   # Plantilla de la pagina de resultados.
our $EXT = 'html';
our $MSG = '';    # Fuerza mensaje en la pagina de resultados.
our %MSGS = ();        # Arreglo de mensajes.
our $VISTA = '';       # Vista a mostrar.
# usar asi: $buffer =~ s/$CRLF/<p>/sg;
our $CRLF         = qr/\x0a\x0d|\x0d\x0a|\x0a|\x0d/;

our ($CACHE_REL_DIR, $CACHE_DIR);

main: {
    lib_utils::setUp();
    &get_request_data(); # Lee formulario de invocacion y valida las variables.

    # Valida variables.
    if(!lib_utils::valida_prontus($FORM{'search_prontus'})) {
        lib_utils::print_html(lib_lang::get_message('utils_invalid_prontus_id'));
    }

    # Carga variables de configuracion de prontus.
    my $msg_load = lib_utils::load_config_by_id($FORM{'search_prontus'});
    if ($msg_load ne '' ) {
        lib_utils::print_html(lib_lang::get_message("global_error_config_not_found") . " [$msg_load]");
    }

    $CACHE_REL_DIR = "/$prontus_varglb::PRONTUS_ID/site/cache/search_advanced/pags";
    $CACHE_DIR = "$prontus_varglb::DIR_SERVER$CACHE_REL_DIR";

    # Soporta un maximo de n copias corriendo.
    if (lib_maxrunning::maxExcedido(5)) {
        lib_utils::print_html(lib_lang::get_message('search_advanced_error_search_generic'));
    }

    my $tpl_fname = $FORM{'search_template'};

    # Carga la plantilla
    my ($code, $buffer) = &carga_plantilla($tpl_fname);
    if ($code == 0) { # error al cargar la plantilla.
        lib_utils::print_html($buffer);
    }
    $buffer = &set_plt_ppal($buffer);

    if (length $FORM{'search_texto'} < $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_MINLEN'}) {
        my $error_msg = lib_lang::get_interpolated_message('search_advanced_msg_text_too_short', $FORM{'search_texto'});
        $buffer =~ s/%%err%%/$error_msg/;
        lib_utils::print_html($buffer);
    }

    # paginación: comenzar con los resultados desde:
    $FORM{"start"} = 0 if $FORM{'start'} !~ /\d+/;

    # cantidad de resultados por página.
    $FORM{"chunk"} = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_RESPERPAG'};
    $FORM{"chunk"} = 20 if $FORM{'chunk'} !~ /\d+/;

    if ($FORM{'search_pag'} > 0) {
        $FORM{'start'} = $FORM{'search_pag'} * $FORM{'chunk'} - $FORM{'chunk'}; # página 0 o 1 es de 0 a 25, página 2 de 25 a 50, etc.
    } else {
        $FORM{'start'} = 0;
        $FORM{'search_pag'} = 1;
    }

    my $host = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_HOST'};
    my $protocol = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_HOST_PROTOCOL'};
    my $port = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_PORT'};
    my $index = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_INDEX'};

    if ($FORM{'search_orden'} eq 'cro') {
        $SORT_ORDER = '_fechap';
        $SORT_ORDER_DESC = 'cronol&oacute;gico';
    } else {
        $SORT_ORDER = '_score';
        $SORT_ORDER_DESC = 'de relevancia';
    }

    # Deduce la extension de la plantilla.
    if ($FORM{'search_template'} =~ /\.([\w]+)$/) {
        $EXT = $1;
    }

    # campos sobre los que se buscará, con su importancia relativa. Un número más alto implica importancia mayor.
    my %campos_buscar = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_TEXTVARS'};

    my @lista_fids = &get_fids();

    # separamos los campos de búsqueda con acentos en español de los campos tal cual aparecen.
    my @campos_buscar = &get_list_campos_buscar();
    my @campos_buscar_std = &get_list_campos_buscar('std');

    # campos que se mostrarán en las páginas de resultados de búsqueda.
    my @campos_mostrar = &get_list_campos_mostrar();
    my @full_campos = (@campos_buscar, @campos_buscar_std);
    my $datos_query = {
        "query" => {
            # la query bool permite agrupar distintas subqueries.
            "bool" => {
                # este es el tipo de query principal. Los artículos a encontrar *deben* hacer match acá.
                "must" => {
                    "simple_query_string" => {
                        "query" => $FORM{'search_texto'},
                        "fields" => \@campos_buscar_std,
                        "default_operator" => $FORM{'search_modo'},
                        "analyze_wildcard" => 'true',
                    },
                },
                # mostramos antes los artículos con check "Priorizar en buscador", pero no es excluyente.
                "should" => [
                    {
                        "term" => {
                            "_priorizar" => {
                                "value" => "true",
                            },
                        },
                    },
                    # damos más relevancia a las palabras con acentos si las buscan así.
                    {
                        "simple_query_string" => {
                            "query" => $FORM{'search_texto'},
                            "fields" => \@campos_buscar,
                            "default_operator" => $FORM{'search_modo'},
                            "analyze_wildcard" => 'true',
                        },
                    },
                ],
                # Posteriormente se agregarán eventuales filtros.
                "filter" => [],
                # Posteriormente se agregarán eventuales filtros de exclusión
                "must_not" => [],
            },
        },
        # destacamos los resultados de búsqueda.
        "highlight" => {
            "fields" => {
                "_txt_titular" => {"number_of_fragments" => 0}, # mostramos todo el campo con los resaltes.
                "_txt_bajada" => {"number_of_fragments" => 0},
                "_txt_titular.std" => {"number_of_fragments" => 0},
                "_txt_bajada.std" => {"number_of_fragments" => 0},
            }
        },
        # especificamos los campos a mostrar en resultados de búsqueda
        "_source" => \@campos_mostrar,
        # paginamos
        "from" => $FORM{'start'},
        "size" => $FORM{'chunk'},
        # ordenamos: '_fechap' o '_score'
        # "sort" => $SORT_ORDER,
        "sort" => {
               "$SORT_ORDER" => {"order" => "desc"},
        }
    };

    my @secciones = &get_validate_taxonomicas('search_secciones');
    my @temas = &get_validate_taxonomicas('search_temas');
    my @subtemas = &get_validate_taxonomicas('search_subtemas');
    my @tags = &get_validate_taxonomicas('search_tags');
    my @secciones_excluir = &get_validate_taxonomicas('search_secciones_excluir');
    my @temas_excluir = &get_validate_taxonomicas('search_temas_excluir');
    my @subtemas_excluir = &get_validate_taxonomicas('search_subtemas_excluir');
    my @tags_excluir = &get_validate_taxonomicas('search_tags_excluir');

    # agregamos eventuales filtros.
    my @filters;
    my @filters_excluir;
    if ($FORM{'search_desde'} =~ /^\d{4,8}$/) {
        push @filters, &add_filter('range', '_fechap', $FORM{'search_desde'}, 'gte');
    }
    if ($FORM{'search_hasta'} =~ /^\d{4,8}$/) {
        push @filters, &add_filter('range','_fechap', $FORM{'search_hasta'}, 'lte');
    }

    # taxonómicas.
    if (@secciones) {
        push @filters, &add_filter('terms','_seccion1', \@secciones);
    }
    if (@temas) {
        push @filters, &add_filter('terms','_tema1', \@temas);
    }
    if (@subtemas) {
        push @filters, &add_filter('terms','_subtema1', \@subtemas);
    }
    if (@tags) {
        push @filters, &add_filter('terms','_tags', \@tags);
    }

    # datos a excluir con filtros.
    if (@secciones_excluir) {
        push @filters_excluir, &add_filter('terms','_seccion1', \@secciones_excluir);
    }
    if (@temas_excluir) {
        push @filters_excluir, &add_filter('terms','_tema1', \@temas_excluir);
    }
    if (@subtemas_excluir) {
        push @filters_excluir, &add_filter('terms','_subtema1', \@subtemas_excluir);
    }
    if (@tags_excluir) {
        push @filters_excluir, &add_filter('terms','_tags', \@tags_excluir);
    }


    # si hay filtros, modificamos la query para incluirlos.
    if (@filters) {
        $datos_query->{'query'}{"bool"}{'filter'} = \@filters;
    }
    if (@filters_excluir) {
        $datos_query->{'query'}{"bool"}{'must_not'} = \@filters_excluir;
    }

    my $json_datos_query = JSON->new->utf8(0)->encode($datos_query);
    #lib_stdlog::print_err("datos: $json_datos_query\n");
    my $query = "curl -X GET '$protocol://$host:$port/$index/_search' -H 'Content-Type: application/json' -d '$json_datos_query' 2>/dev/null";

    #lib_stdlog::print_err("query: $query\n");

    my $result_json = `$query`;
    #lib_stdlog::print_err($result_json);
    my $result_hash = eval { JSON::decode_json($result_json) };
    if ($@) {
        lib_stdlog::print_err(lib_lang::get_interpolated_message('search_advanced_error_query', $@)."\n");
        $result_hash->{'status'} = 0;
        $result_hash->{'msg'} = lib_lang::get_message('search_advanced_error_retry');
    } elsif ($result_hash->{'error'} || $result_hash->{'status'} == '400') {
        lib_stdlog::print_err(lib_lang::get_interpolated_message('search_advanced_error_query_reason', $result_hash->{'error'}{'type'}, $result_hash->{'error'}{'reason'})."\n");
        $result_hash->{'status'} = 0;
        $result_hash->{'msg'} = lib_lang::get_message('search_advanced_error_retry');
    } else {
        $result_hash->{'status'} = 1;
        $result_hash->{'msg'} = '';
    }
    $result_hash->{'search_texto'} = $FORM{'search_texto'};
    $result_hash->{'from'} = $FORM{'start'} + 0;
    $result_hash->{'chunk'} = $FORM{'chunk'} + 0;

    # presentación de la página

    # presentación de la primera parte de la página: buscador, etc.
    $buffer = &load_messages($buffer);
    $PLANTILLA = $buffer; # guardamos la copia de la plantilla para procesar luego la segunda parte.
    $buffer = &parsea_plantilla_inicial($buffer);

    # presentación de la segunda parte de la página: destacados y resultados de búsqueda.
    $buffer .= &parsea_resultados_busqueda($PLANTILLA, $result_hash);
    $buffer = &parsea_paginacion($buffer, $result_hash);

    # logueamos la query
    my $texto_log =  $FORM{'search_texto'};
    $texto_log =~ s/(["'])/\\$1/gs;
    lib_utils::write_log_es($texto_log);

    # imprimimos la salida a caché y redirigimos.
    &print_search_result_adv($buffer);
}

# Rescata y valida las variables del chorro.
sub get_request_data {
    glib_cgi_05::new();
    $FORM{'chunk'} = glib_cgi_05::param('chunk') || '';
    $FORM{'search_desde'} = glib_cgi_05::param('search_desde') || '';
    $FORM{'search_form'} = glib_cgi_05::param('search_form') || '';
    $FORM{'search_hasta'} = glib_cgi_05::param('search_hasta') || '';
    $FORM{'search_idx'} = glib_cgi_05::param('search_idx') || '';
    $FORM{'search_maxpags'} = glib_cgi_05::param('search_maxpags') || '';
    $FORM{'search_modo'} = glib_cgi_05::param('search_modo') || '';
    $FORM{'search_orden'} = glib_cgi_05::param('search_orden') || '';
    $FORM{'search_pag'} = glib_cgi_05::param('search_pag') || '';
    $FORM{'search_prontus'} = glib_cgi_05::param('search_prontus') || '';
    $FORM{'search_resxpag'} = glib_cgi_05::param('search_resxpag') || '';
    $FORM{'search_seccion'} = glib_cgi_05::param('search_seccion') || '';
    $FORM{'search_subtema'} = glib_cgi_05::param('search_subtema') || '';
    $FORM{'search_tema'} = glib_cgi_05::param('search_tema') || '';
    $FORM{'search_template'} = glib_cgi_05::param('search_template') || '';
    $FORM{'search_texto'} = glib_cgi_05::param('search_texto') || '';
    $FORM{"search_texto"} =~ s/ +/ /g; # quitar doble espacios.

    $FORM{'search_vista'} = glib_cgi_05::param('search_vista') || '';
    $FORM{'start'} = glib_cgi_05::param('start') || '';
    $FORM{'vista'} = glib_cgi_05::param('vista') || '';

    $FORM{'search_template'} =~ s/[^\w\-\.]//g; # Elimina caracteres no validos como nombres de archivo.
    if ($FORM{'search_template'} eq '') {
        $FORM{'search_template'} = 'search.html';
    }
    $FORM{'search_idx'} =~ s/[^\w\-\.]//g;
    if ($FORM{'search_idx'} eq '') {
        $FORM{'search_idx'} = $FORM{'search_prontus'};
    }
    $FORM{'search_resxpag'} =~ s/[^0-9]//g;
    $FORM{'search_maxpags'} =~ s/[^0-9]//g;

    if ($FORM{'search_resxpag'} eq '') {
        $FORM{'search_resxpag'} = 20;
    }
    if ($FORM{'search_maxpags'} eq '') {
        $FORM{'search_maxpags'} = 20;
    }

    $FORM{'search_pag'} =~ s/[^0-9]//g;
    if ($FORM{'search_pag'} eq '') {
        $FORM{'search_pag'} = 1;
    }
    $FORM{'search_orden'} =~ s/[^\w]//g;
    if ($FORM{'search_orden'} eq '')   {
        $FORM{'search_orden'} = 'rel';
    }
    $FORM{'search_form'} =~ s/[^\w]//g;
    if ($FORM{'search_form'} eq '')    {
        $FORM{'search_form'} = 'yes';
    }
    $FORM{'search_modo'} =~ s/[^\w]//g;
    $FORM{'search_modo'} = uc($FORM{'search_modo'});
    if ($FORM{'search_modo'} ne 'OR' && $FORM{'search_modo'} ne 'AND') {
        $FORM{'search_modo'} = 'AND';
    }
    $FORM{'search_vista'} =~ s/[^\w]//g;
    $VISTA = '';
    if ($FORM{'search_vista'} ne '')  {
        $VISTA = '-' . $FORM{'search_vista'};
    }

    if ($FORM{'search_seccion'} ne '' ||
        $FORM{'search_tema'} ne '' ||
        $FORM{'search_subtema'} ne '' ||
        $FORM{'search_desde'} ne '' ||
        $FORM{'search_hasta'} ne '') {
        $FILTROACTIVO = 1;
    } else {
        $FILTROACTIVO = 0;
    }

    if (length($FORM{'search_texto'}) > 64) {
        $FORM{'search_texto'} = lib_prontus::ajusta_nchars($FORM{'search_texto'}, 64);
    }

    if ($FORM{'search_desde'} ne '') {
        $FORMdesde = lib_search::fecha2iso($FORM{'search_desde'});

        # Para limpiar/formatear la fecha
        if($FORMdesde eq '') {
            $FORM{'search_desde'} = '';
        } else {
            $FORM{'search_desde'} = $FORMdesde;
        }
    }

    if ($FORM{'search_hasta'} ne '') {
        $FORMhasta = lib_search::fecha2iso($FORM{'search_hasta'});

        # Para limpiar/formatear la fecha
        if($FORMhasta eq '') {
            $FORM{'search_hasta'} = '';
        } else {
            $FORM{'search_hasta'} = $FORMhasta;
        }
    }
}

#
sub get_fids {
    my $fids = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_FIDS'};
    return split ' ', $fids;
}

# devuelve una lista con los campos a buscar y su factor de boost.
sub get_list_campos_buscar {
    my $analyzer = shift;
    my @campos;
    my @campos_factores = split(/ /, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_TEXTVARS'});

    my $properties;
    if ($analyzer) {
        # debemos revisar para cada campo a buscar si existe un mapping con otro analyzer para incluírlo en los campos buscados.
        my $host = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_HOST'};
        my $protocol = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_HOST_PROTOCOL'};
        my $port = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_PORT'};
        my $index = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_INDEX'};

        my $query = "curl '$protocol://$host:$port/$index/_mapping?pretty' -H 'Content-Type: application/json' 2>/dev/null";
        # lib_stdlog::print_err("Query Mappings: $query\n");
        my $mappings_json =  `$query`;
        if (!$? && $mappings_json ne '') {
            my $mappings = eval { JSON::decode_json($mappings_json) };
            if ($@) {
                lib_stdlog::print_err(lib_lang::get_interpolated_message('global_json_decode_error', $@, $mappings_json), "\n");
            } else {
                $properties = $mappings->{$index}{'mappings'}{'properties'};
            }
        }
    }

    foreach my $campo_factor (@campos_factores) {
        my ($campo, $factor) = split(/:/, $campo_factor);
        if ($analyzer) {
            if ($properties->{$campo}{'fields'}{'std'}) {
                push @campos, "$campo.$analyzer^$factor";
            }
        } else {
            push @campos, "$campo^$factor";
        }
    }
    if ($analyzer) {
        push @campos, "_txt_titular.std^6";
        push @campos, "_txt_bajada.std^5";
    } else {
        push @campos, "_txt_titular^6";
        push @campos, "_txt_bajada^5";
    }

    return @campos;
}

# devuelve una lista con los campos para mostrar
sub get_list_campos_mostrar {
    my @campos;
    # primero agregamos los campos de búsqueda.
    @campos = &get_list_campos_buscar();
    # eliminamos los factores de boost.
    foreach my $campo (@campos) {
        $campo =~ s/\^\d+//g;
    }
    for (my $i = 1; $i <= 10; $i++) {
        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_METADATA'.$i} ne '') {
            push @campos, "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_METADATA'.$i}";
        }
    }

    for (my $i = 1; $i <= 5; $i++) {
        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCH_META'.$i} ne '') {
            push @campos, "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCH_META'.$i}";
        }
    }
    # finalmente agregamos la imagen de metadata y otros eventuales campos fijos.
    push @campos, ("_fechap", "_fileurl", "_metadata_img");
    return @campos;
}

# carga un archivo de plantilla.
sub carga_plantilla {
    my $file = shift;
    my $vista = shift;

    if ($file =~ /\.+[\/\\]+/) {
        lib_stdlog::print_err(lib_lang::get_message('search_advanced_error_directory_traversal')."\n");
        return (0, lib_lang::get_message('search_advanced_error_template'));
    }

    my $buffer = glib_fildir_03::read_file("$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/plantillas/extra/search_advanced/pags/$file");

    if ($buffer eq '') {
        lib_stdlog::print_err("ERROR: no existe plantilla de búsqueda [$prontus_varglb::PRONTUS_ID/plantillas/extra/search_advanced/pags/$file\n");
        return (0, lib_lang::get_interpolated_message('search_advanced_template_not_found', "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/plantillas/extra/search_advanced/pags/$file"));
    }

    $buffer =~ s/$CRLF/\x0a/sg;
    return (1, $buffer);
}

# Parsea plantilla con reemplazos comunes.
# Asume que ya se paso por el load_config de prontus
sub set_plt_ppal {
    my $buffer = shift;
    $buffer =~ s/%25%25/%%/g;

    # para usar con archivos que deben recargarse siempre
    my $random = glib_str_03::random_string(10);
    $buffer =~ s/%%_random%%/$random/g;

    $buffer =~ s/%%_prontus_id%%/$prontus_varglb::PRONTUS_ID/g;

    return $buffer;
}

# Escribe y entrega el archivo temporal con resultados.
sub print_search_result_adv {
    my $resultado = shift;
    my $answerid = 'search_advanced' . time . $$;
    glib_fildir_03::check_dir($CACHE_DIR);
    glib_fildir_03::garbage_collection($CACHE_DIR); # Limpia directorio de cache.
    glib_fildir_03::write_file("$CACHE_DIR/$answerid\.$EXT", $resultado);
    print "Status: 303 See Other\r\n";
    print "Location: $CACHE_REL_DIR/$answerid\.$EXT\r\n\r\n";
    exit;
}

# Busca, inicializa y elimina mensajes dentro de la plantilla.
# Carga hash de mensajes (%MSGS).
#     <!-- MSG xxx = xxx -->
sub load_messages {
    my $plantilla = shift;

    # Mensajes por defecto.
    $MSGS{'server_busy'} = lib_lang::get_message('search_advanced_msg_server_busy');
    $MSGS{'no_results'} = lib_lang::get_message('search_advanced_msg_results_not_found');
    $MSGS{'order_cron'} = lib_lang::get_message('search_advanced_msg_chronological_order');
    $MSGS{'order_rel'} = lib_lang::get_message('search_advanced_msg_relevance_order');
    $MSGS{'results'} = lib_lang::get_message('search_advanced_msg_results');
    $MSGS{'to'} = lib_lang::get_message('search_advanced_msg_to');
    $MSGS{'of'} = lib_lang::get_message('search_advanced_msg_of');

    while ($plantilla =~ /<!--\s*MSG\s*(\w+)\s*=\s*(.+?)\s*-->/sg) {
        $MSGS{$1} = $2;
    }

    # Elimina mensajes de la plantilla.
    $plantilla =~ s/<!--\s*MSG\s*(\w+)\s*=\s*(.+?)\s*-->//sg;
    return $plantilla;
}

sub parsea_plantilla_inicial {
    my $plantilla = shift;
    my $scriptname = $ENV{'SCRIPT_NAME'};
    my $aux = '';
    if ($plantilla =~ /<!--SEPARADOR-->/) {
        $plantilla = $`; # usamos lo que está antes del resultado matcheado.
    } else {
        return ; # Si no hay separador no hace nada.
    }

    # Elimina el formulario mostrando solamente resultados de búsqueda.
    if ($FORM{'search_form'} eq 'no') {
        $plantilla =~ s/<!--FORMULARIO-->(.+?)<!--\/FORMULARIO-->//sg;
    }

    # En forma automatica, crea y parsea variables checked y las variables del formulario.
    foreach my $key (keys %FORM) {
        $aux = $FORM{$key};

        if ($aux =~ /\w+/) {
            $plantilla =~ s/%%chk_$key\_$aux%%/checked=\"checked\"/sg;
            $plantilla =~ s/%%sel_$key\_$aux%%/selected=\"selected\"/sg;
        }
        $aux =~ s/(['"\<\>])//g;
        $plantilla =~ s/%%$key%%/$aux/sg;
    }

    # Parsea nombre de la CGI.
    $plantilla =~ s/%%scriptname%%/$scriptname/sg;

    # Elimina tags sin parsear.
    $plantilla =~ s/%%[^%]+%%//sg;
    return $plantilla;
}

sub parsea_resultados_busqueda {
    my $plantilla = shift;
    my $result_hash = shift;

    if ($plantilla =~ /<!--SEPARADOR-->/) {
        $plantilla = $'; # $' contiene lo que viene luego del match.
    }

    my @promocionados;
    # obtenemos y parseamos resultados promocionados.
    if ($plantilla =~ /<!--PROMOTED_LOOP-->(.*)<!--\/PROMOTED_LOOP-->/s) {
        my $buffer = '';
        my $promoted_loop_tpl = $1;
        @promocionados  = &get_promocionados($FORM{'search_texto'});

        if (@promocionados) {
            foreach my $ts (@promocionados) {
                my $tmp = $promoted_loop_tpl;
                my $articulo = &get_articulo_promocionado($ts);
                # lib_stdlog::print_err(Dumper($articulo));
                $tmp =~ s/%%titular%%/$articulo->{'xml_content'}{'_txt_titular'}/g;
                $tmp =~ s/%%descripcion%%/$articulo->{'xml_content'}{'_txt_bajada'}/g;
                $tmp =~ s/%%link%%/$articulo->{'friendly_url'}/g;
                $buffer .= $tmp;
            }
            $plantilla =~ s/<!--PROMOTED_LOOP-->.*<!--\/PROMOTED_LOOP-->/$buffer/s;
        }
        $plantilla =~ s/<!--PROMOTED_LOOP-->.*<!--\/PROMOTED_LOOP-->//s;
    }

    $plantilla =~ s/%%search_texto%%/$FORM{'search_texto'}/g;
    my $buffer = '';
    if ($result_hash->{'status'} == 0) { # se produjo algún error.
        $plantilla =~ s/%%msg%%/$result_hash->{'msg'}/g;
        $plantilla =~ s/%%resultados_totales%%/0/g;
        $plantilla =~ s/%%start%%/0/g;
        $plantilla =~ s/%%end%%/0/g;
        $plantilla =~ s/%%orden%%/$SORT_ORDER_DESC/g;
        $plantilla =~ s/<!--PAGS-->.*<!--\/PAGS-->//gs;
    } else {
        my $totales = $result_hash->{'hits'}{'total'}{'value'} || 0;

        my $from = $result_hash->{'from'} || 1;
        if ($from < 1) {
            $from = 1;
        }
        my $end = $result_hash->{'from'} + $result_hash->{'chunk'};
        if ($end > $totales) {
            $end = $totales;
        }
        if ($end == 0) {
            $from = 0;
        }

        $plantilla =~ s/%%resultados_totales%%/$totales/g;
        $plantilla =~ s/%%start%%/$from/g;
        $plantilla =~ s/%%end%%/$end/g;
        $plantilla =~ s/%%orden%%/$SORT_ORDER_DESC/g;

        $plantilla =~ s/%%msg%%/$result_hash->{'msg'}/g;

        if ($plantilla =~ /<!--RESULT_LOOP-->(.*)<!--\/RESULT_LOOP-->/s) {
            my $result_loop_tpl = $1;
            # transformamos el array de promocionados en hash para buscar fácilmente dentro de él.
            my %promocionados = map { $_ => 1 } @promocionados;
            foreach my $hit (@{$result_hash->{'hits'}{'hits'}}) {
                next if ($promocionados{$hit->{'_id'}});
                my $tmp = $result_loop_tpl;
                my $titular = $hit->{'_source'}{'_txt_titular'};
                if ($hit->{'highlight'}{'_txt_titular.std'}[0] ne '') {
                    $titular = $hit->{'highlight'}{'_txt_titular.std'}[0];
                }
                # reemplazamos los signos % literales en el texto por una string específica para no perderlos al limpiar la plantilla.
                $titular =~ s/%/[reemplazo_caracter_porciento]/g;
                my $link = $hit->{'_source'}{'_fileurl'};
                my $descripcion = $hit->{'_source'}{'_txt_bajada'};
                if ($hit->{'highlight'}{'_txt_bajada.std'}[0] ne '') {
                    $descripcion = $hit->{'highlight'}{'_txt_bajada.std'}[0];
                }
                $descripcion =~ s/%/[reemplazo_caracter_porciento]/g;
                my $nom_seccion = $hit->{'_source'}{'_nom_seccion1'};
                my $nom_tema = $hit->{'_source'}{'_nom_tema1'};
                my $nom_subtema = $hit->{'_source'}{'_nom_subtema1'};
                my $seccion = $hit->{'_source'}{'_seccion1'};
                my $tema = $hit->{'_source'}{'_tema1'};
                my $subtema = $hit->{'_source'}{'_subtema1'};
                my $fechap = $hit->{'_source'}{'_fechap'};

                my @tags = ();
                @tags = @$hit->{'_source'}{'_tags'} if ($hit->{'_source'}{'_tags'});
                my @tagnames = ();
                @tagnames = @$hit->{'_source'}{'_tagnames'} if ($hit->{'_source'}{'_tagnames'});

                my $metadata_img = $hit->{'_source'}{'_metadata_img'};

                my @metadata = &get_list_metadata();
                my @search_meta = &get_list_search_meta();

                $tmp =~ s/%%link%%/$link/g;
                $tmp =~ s/%%titular%%/$titular/g;
                $tmp =~ s/%%descripcion%%/$descripcion/g;
                $tmp =~ s/%%seccion%%/$seccion/g;
                $tmp =~ s/%%nom_seccion%%/$nom_seccion/g;
                $tmp =~ s/%%fechap%%/$fechap/g;

                # Agrega procesamiento de ifs para los campos meta.
                if ($metadata_img eq '') {
                    $tmp =~ s/%%if\(metadata_img\)%%.+?%%\/if%%//sg;
                }
                for (my $i=1; $i<=10; $i++) {
                    if ($metadata[$i-1] eq '') {
                        $tmp =~ s/%%if\(metadata$i\)%%.+?%%\/if%%//isg;
                    }
                }
                for (my $i=1; $i<=5; $i++) {
                    if ($search_meta[$i-1] eq '') {
                        $tmp =~ s/%%if\(search_meta$i\)%%.+?%%\/if%%//isg;
                    }
                }

                # Agrega procesamiento de nifs para los campos meta.
                if ($metadata_img ne '') {
                    $tmp =~ s/%%nif\(metadata_img\)%%.+?%%\/nif%%//isg;
                }

                for (my $i = 1; $i <= 10; $i++) {
                    if ($metadata[$i-1] ne '') {
                        $tmp =~ s/%%nif\(metadata$i\)%%.+?%%\/nif%%//isg;
                    }
                }

                for (my $i = 1; $i <= 5; $i++) {
                    if ($search_meta[$i-1] ne '') {
                        $tmp =~ s/%%nif\(search_meta$i\)%%.+?%%\/nif%%//isg;
                    }
                }

                # mostramos eventuales campos search_meta
                for (my $i = 1; $i <= 5; $i++) {
                    $tmp =~ s/%%search_meta$i%%/$hit->{'_source'}{$search_meta[$i-1]}/g;
                }

                # mostramos eventuales campos metadata.
                for (my $i = 1; $i <= 10; $i++) {
                    $tmp =~ s/%%metadata$i%%/$hit->{'_source'}{$metadata[$i-1]}/g;
                }

                $tmp =~ s/%%metadata_img%%/$metadata_img/g;

                $buffer .= $tmp;
            }
        }
    }

    # Elimina tags sin parsear.
    $buffer =~ s/%%[^%]+%%//sg;
    # Recuperamos caracteres % literales.
    $buffer =~ s/\[reemplazo_caracter_porciento\]/%/g;
    #lib_stdlog::print_err("BUFFER: [$buffer]\n\n");
    $plantilla =~ s/<!--RESULT_LOOP-->.*<!--\/RESULT_LOOP-->/$buffer/gs;

    return $plantilla;
}

# Chequea el texto de búsqueda contra los textos de artículos destacados.
# Devuelve un array de TS con los matches, o vacío.
sub get_promocionados {
    my $search_texto = shift;
    my @promocionados;
    for (my $i = 1; $i <= 5; $i++) {
        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_PROMOTED_TEXT'.$i}) {
            if ($search_texto =~ /\b$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_PROMOTED_TEXT'.$i}\b/i) {
                push @promocionados, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_PROMOTED_TS'.$i};
            }
        }
    }
    return @promocionados;
}

# reemplaza la marca de paginación por los enlaces definitivos.
sub parsea_paginacion {
    my $plantilla = shift;
    my $result_hash = shift;
    my $paginacion = &get_links_paginacion($result_hash);
    $plantilla =~ s/%%pags%%/$paginacion/gs;
    return $plantilla;
}

# devuelve una string con los links de paginación según config (paginación corta o standard).
sub get_links_paginacion {
    my $result_hash = shift;
    my $links_paginacion = '';
    my $scriptname = $ENV{'SCRIPT_NAME'};
    my $moldelink = $scriptname
        . '?search_prontus=' . $FORM{'search_prontus'}
        . '&amp;search_idx=' . $FORM{'search_idx'}
        . '&amp;search_template=' . $FORM{'search_template'}
        . '&amp;search_form=' . $FORM{'search_form'}
        . '&amp;search_pag=%%pagina%%'
        . '&amp;search_modo=' . $FORM{'search_modo'}
        . '&amp;search_orden=' . $FORM{'search_orden'}
        . '&amp;search_seccion=' . lib_search::escapehtml($FORM{'search_seccion'})
        . '&amp;search_tema=' . lib_search::escapehtml($FORM{'search_tema'})
        . '&amp;search_subtema=' . lib_search::escapehtml($FORM{'search_subtema'})
        . '&amp;search_desde=' . lib_search::escapehtml($FORM{'search_desde'})
        . '&amp;search_hasta=' . lib_search::escapehtml($FORM{'search_hasta'})
        . '&amp;search_texto=' . lib_search::escapehtml($FORM{'search_texto'})
        . '&amp;vista=' . lib_search::escapehtml($FORM{'vista'});

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_TIPO_PAGINACION'} eq '1') {
        $links_paginacion = &get_links_paginacion_corta($result_hash, $moldelink);
    } else {
        $links_paginacion = &get_links_paginacion_std($result_hash, $moldelink);
    }
    return $links_paginacion;
}

# devuelve una string con los enlaces a la primera página, las páginas alrededor de la actual, y la última página.
sub get_links_paginacion_corta {
    my $result_hash = shift;
    my $moldelink = shift;

    my $pags;
    my $cant_resultados = $result_hash->{'hits'}{'total'}{'value'} + 0;
    my $search_resxpag = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_RESPERPAG'} + 0;
    my $from = $result_hash->{'from'} + 0;

    my $cantidad_paginas = POSIX::floor($cant_resultados / $search_resxpag);
    # si la cantidad de páginas multiplicada por el número de resultados por página es menor que el total de resultados, sumamos una página.
    if ($cantidad_paginas * $search_resxpag < $cant_resultados) {
        $cantidad_paginas += 1;
    }

    my $search_pag = $FORM{'search_pag'} || 1;
    my $min = ($search_pag - 1) * $search_resxpag + 1; # Numero del primer resultado mostrado.
    my $max = $search_pag * $search_resxpag;
    if ($max > $cant_resultados) {
        $max = $cant_resultados;
    }

    my ($tpl_prevlink, $tpl_nextlink, $tpl_pagelink, $tpl_pagactual) = &get_tpl_links();

    my ($ini, $fin, $nextlink, $prevlink);
    my $pagcorta_maxpags = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_PAGCORTA_MAXPAGS'};

    # procesamos las páginas anteriores
    $ini = ($search_pag - $pagcorta_maxpags);
    if ($ini le 1) {
        $ini = 1;
    } else {
        $ini += 1;
        my $link = $moldelink;
        $link =~ s/%%pagina%%/1/;

        $prevlink = $tpl_prevlink;
        $prevlink =~ s/%%link%%/$link/sg;
        $prevlink =~ s/%%pag%%/1/sg;
    }

    # procesamos las páginas posteriores
    $fin = ($search_pag + $pagcorta_maxpags);
    if ($fin >= $cantidad_paginas) {
        $fin = $cantidad_paginas;
    } else {
        $fin = $fin - 1;
        my $link = $moldelink;
        $link =~ s/%%pagina%%/$cantidad_paginas/;

        $nextlink = $tpl_nextlink;
        $nextlink =~ s/%%link%%/$link/sg;
        $nextlink =~ s/%%pag%%/$cantidad_paginas/sg;

    }

    for(my $i = $ini; $i <= $fin; $i++) {
        if ($i != $search_pag) {
            my $link = $moldelink;
            $link =~ s/%%pagina%%/$i/;
            my $tmp_link = $tpl_pagelink;

            $tmp_link =~ s/%%link%%/$link/sg;
            $tmp_link =~ s/%%pag%%/$i/sg;

            $pags .= $tmp_link;
        } else {
            my $tmp_link = $tpl_pagactual;
            $tmp_link =~ s/%%pag%%/$i/sg;
            $pags .= $tmp_link;
        }
    }
    $pags = $prevlink . $pags . $nextlink;
    return $pags;

}

# devuelve una string con los enlaces a cada página.
sub get_links_paginacion_std {
    my $result_hash = shift;
    my $moldelink = shift;
    my $pags;

    my $cant_resultados = $result_hash->{'hits'}{'total'}{'value'} + 0;
    my $search_resxpag = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_RESPERPAG'} + 0;
    my $from = $result_hash->{'from'} + 0;

    my $cantidad_paginas = POSIX::floor($cant_resultados / $search_resxpag);
    # si la cantidad de páginas multiplicada por el número de resultados por página es menor que el total de resultados, sumamos una página.
    if ($cantidad_paginas * $search_resxpag < $cant_resultados) {
        $cantidad_paginas += 1;
    }

    my $pagina_actual = $FORM{'search_pag'} || 1;
    my $search_pag = $FORM{'search_pag'};

    my ($tpl_prevlink, $tpl_nextlink, $tpl_pagelink, $tpl_pagactual) = &get_tpl_links();

    my ($ini, $fin, $nextlink, $prevlink);
    $ini = 1;
    $fin = $cantidad_paginas;
    for(my $i = $ini; $i <= $fin; $i++) {
        if ($i != $search_pag) {
            my $link = $moldelink;
            $link =~ s/%%pagina%%/$i/;
            my $tmp_link = $tpl_pagelink;

            $tmp_link =~ s/%%link%%/$link/sg;
            $tmp_link =~ s/%%pag%%/$i/sg;

            $pags .= $tmp_link;
        }else{
            my $tmp_link = $tpl_pagactual;
            $tmp_link =~ s/%%pag%%/$i/sg;
            $pags .= $tmp_link;
        }
    }
    $pags = $prevlink . $pags . $nextlink;
    return $pags;
}

# devuelve los templates de enlaces para paginar.
sub get_tpl_links {
    my $tpl_prevlink = '<a href="%%link%%">%%pag%%</a> &hellip; ';
    my $tpl_nextlink = ' &hellip; <a href="%%link%%">%%pag%%</a>';
    my $tpl_pagelink = '<a href="%%link%%">%%pag%%</a> ';
    my $tpl_pagactual = '<span class="pag_actual">%%pag%%</span> ';
    my $plantilla = $PLANTILLA;
    # Leemos una eventual configuración desde la plantilla.
    while ($plantilla =~ /<!--\s*CONFIG\s*(\w+)\s*=\s*(.+?)\s*-->/sg) {
        my $name = uc $1;
        my $value = $2;

        $tpl_prevlink = $value if ($name eq 'HTML_PREVLINK');
        $tpl_nextlink = $value if ($name eq 'HTML_NEXTLINK');
        $tpl_pagelink = $value if ($name eq 'HTML_PAGELINK');
        $tpl_pagactual = $value if ($name eq 'HTML_CURRENTPAGE');
    }

    $plantilla =~ s/<!--\s*CONFIG\s*(\w+)\s*=\s*.*?\s*-->//sg;

    return ($tpl_prevlink, $tpl_nextlink, $tpl_pagelink, $tpl_pagactual);
}

# devuelve un obj hash de filtro para agregar a un array
sub add_filter {
    my ($filter_type, $field, $value, $operator) = @_;
    my $filter_hash;

    if ($operator) {
        $filter_hash->{$filter_type}{$field}{$operator} = $value;
    } else {
        $filter_hash->{$filter_type}{$field} = $value;
    }
    return $filter_hash;
}

# devuelve un array con los campos metadata especificados en la cfg en orden.
sub get_list_metadata {
    my @campos;
    for (my $i = 1; $i <= 10; $i++) {
        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_METADATA'.$i}) {
            push @campos, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_METADATA'.$i};
        }
    }
    return @campos;
}

# devuelve arrays para secciones, temas, subtemas, tags
# llena esos arrays desde el form y los valida controlando que contengan solamente ids numéricos.
sub get_validate_taxonomicas {
    my $field_name = shift;
    my @temp;
    my @result;
    # si el campo es una lista separada por comas, entonces hacemos split
    if ($FORM{$field_name} =~ /^(\d+)(,\s*\d+)*$/) {
        @temp = split(/,\s*/, $FORM{$field_name});
    } else { # si no, dejamos a &param hacer el trabajo.
        @temp = glib_cgi_05::param($field_name);
    }

    foreach my $item (@temp) {
        if ($item =~ /^\d+$/) {
            push(@result, $item);
        }
    }
    return @result;
}

# devuelve un array con los campos SEARCH_META especificados en la cfg en orden.
sub get_list_search_meta {
    my @campos;
    for (my $i = 1; $i <= 5; $i++) {
        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCH_META'.$i}) {
            push @campos, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCH_META'.$i};
        }
    }
    return @campos;
}

# Devuelve una ref a hash con los datos de un artículo dado su ts.
sub get_articulo_promocionado {
    my $ts = shift;
    my $fechac = substr($ts, 0, 8);
    my $artic_path = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/site/artic/$fechac/xml/$ts.xml";
    return '' if (-! -f $artic_path);

    my $xmlbuffer = glib_fildir_03::read_file_bin($artic_path);
    my %hashprontus = lib_prontus::getCamposXml($xmlbuffer);

    # instanciamos un objeto ARTIC para generar la URL al artículo.
    my $artic_obj = Artic->new(
        'prontus_id'            => $prontus_varglb::PRONTUS_ID,
        'public_server_name'    => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
        'cpan_server_name'      => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
        'document_root'      => $prontus_varglb::DIR_SERVER,
        'ts'                    => $ts,
        'no_check_dirs'         => 1,
        'campos'                => \%hashprontus) || (lib_stdlog::print_err(lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR) . "\n" && return ''));
    # Artic->new por sí solo no rellena los campos {xml_content}
    $artic_obj->{'friendly_url'} = $artic_obj->get_friendly_url();
    return $artic_obj;
}
