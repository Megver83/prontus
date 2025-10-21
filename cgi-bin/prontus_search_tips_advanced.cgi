#!/usr/bin/perl

# --------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# --------------------------------------------------------------
# Esta librería busca usando las queries suggest de elasticsearch para devolver sugerencias mientras el usuario tipea
# Por razones de simplicidad se busca solamente en los campos _txt_titular y _txt_bajada.
# Uso: script.prontus_search_tips_advanced.cgi?search_prontus=[prontus]&search_texto=[texto]
# Cachea resultados y los reusa.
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

use File::Copy;
use JSON;
use glib_cgi_05;
use glib_fildir_03;
use lib_ipcheck;
use lib_lang;
use lib_maxrunning;
use lib_prontus;
use lib_search;
use lib_utils;
##/libs##
# use Data::Dumper;

our %FORM = ();
our %TIPS = ();
our ($HOST, $PROTOCOL, $PORT, $INDEX);

main: {
    lib_utils::setUp();
    glib_cgi_05::new();
    print "Content-Type: application/json;charset=utf-8\n\n";

    # Soporta un maximo de n copias corriendo.
    if (lib_maxrunning::maxExcedido(5)) {
        print "[]";
        exit;
    }

    $FORM{"search_prontus"} = glib_cgi_05::param("search_prontus");
    $FORM{"search_texto"} = glib_cgi_05::param("search_texto");
    $FORM{"search_texto"} = lib_search::notildesUtf8($FORM{"search_texto"});
    $FORM{"search_texto"} =~ s/ +/ /g; # quitar doble espacios.

    # Validar prontus.
    if(! lib_utils::valida_prontus($FORM{"search_prontus"})) {
      print "[]";
      exit;
    }

    # Carga variables de configuracion de prontus.
    my $msg_load = lib_utils::load_config_by_id($FORM{'search_prontus'});
    if ($msg_load ne '' ) {
        lib_stdlog::print_err(lib_lang::get_message("global_error_config_not_found"), $msg_load."\n");
        print "[]";
        exit;
    }

    # Validacion y gestion de ip bloqueada
    my $user_ip = $ENV{'REMOTE_ADDR'};
    if (lib_prontus::cache_active() && defined($ENV{'HTTP_X_FORWARDED_FOR'})) {
        $user_ip = $ENV{'HTTP_X_FORWARDED_FOR'};
    }
    my $maxrequest_por_ip = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCHTIPS_MAXREQUESTXIP'}; # numero maximo de peticiones por IP.
    my $bloqueoip_interval = 60;
    my $bloquear_ip = lib_ipcheck::check_bloqueo_ip($prontus_varglb::DIR_IP_CONTROL, $user_ip, $maxrequest_por_ip, $bloqueoip_interval);
    if ($bloquear_ip) {
        print "[]";
        exit;
    }

    my $dir_search_tips_cache = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/data/cache/search_tips_advanced";
    my $dir_search = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/data/search_advanced/$FORM{'search_prontus'}";

    glib_fildir_03::check_dir($dir_search_tips_cache);

    my @search_texto_array = split(" ", $FORM{"search_texto"});
    my ($search_texto, $search_result_prefix);
    $search_texto = $search_texto_array[0];
    $search_texto = $search_texto_array[$#search_texto_array] if ($#search_texto_array > 0);
    pop @search_texto_array;
    $search_result_prefix = join(" ", @search_texto_array);

    # Elimina archivos antiguos.
    lib_search::garbage_collector($dir_search_tips_cache, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCHTIPS_DURACION_CACHE'});
    # lib_stdlog::print_err("search_texto_first[$search_texto_first] search_texto_last[$search_texto_last]\n");
    # lib_stdlog::print_err("search_texto[$search_texto]\n");

    if ((length $search_texto) < $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCHTIPS_MINLEN'}) {
        print "[\"$FORM{'search_texto'}\"]";
        exit;
    }

    my $cache = lib_search::search_cache($dir_search_tips_cache, $search_texto, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCHTIPS_DURACION_CACHE'});
    if ($cache) {
        $cache =~ s/([\[|,]")/$1$search_result_prefix /ig if ($search_result_prefix);
        print $cache;
        exit;
    }
    &busqueda_sugerencias($search_texto);

    my $num_tips = keys %TIPS;

    if ($num_tips) {
        my $to_cache = "[\"$search_texto\",";
        foreach my $tip (sort keys(%TIPS)) {
            next if ($tip eq $search_texto);
            $to_cache .= "\"$tip\",";
        }

        $to_cache = substr($to_cache, 0, (length $to_cache) - 1);
        $to_cache .= "]";
        # lib_stdlog::print_err("guardando cache [$to_cache] para [$search_texto] en [$dir_search_tips_cache], num_tips: $num_tips\n");
        lib_search::guardar_cache($search_texto, $to_cache, $dir_search_tips_cache) if($num_tips > 1);
        $to_cache =~ s/([\[|,]")/$1$search_result_prefix /ig if ($search_result_prefix);

        print $to_cache;
        exit;
    }

    print "[\"$FORM{'search_texto'}\"]";
    exit;
}


sub busqueda_sugerencias {
    my $search_texto = shift;
    my $search_texto_len = length $search_texto;

    $HOST = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_HOST'};
    $PROTOCOL = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_HOST_PROTOCOL'};
    $PORT = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_PORT'};
    $INDEX = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_INDEX'};
    # buscamos en los campos titular y bajada. El sistema devuelve palabras de, como máximo, 2 letras de diferencia
    # con el texto buscado. Por ejemplo, para "prue" encontrará "prueba" y "pruebo", pero no "pruebas".
    # Para "prueb" encontrará "prueba", "pruebas", "pruebo."
    # https://www.elastic.co/guide/en/elasticsearch/reference/current/search-suggesters.html#global-suggest
    my $query = {
        "suggest" => {
            "text" => $search_texto,
            "suggest_titular" => {
                "term" => {
                    "field" => "_txt_titular.std",
                    "prefix_length" => 2, # number of minimal prefix characters that must match in order be a candidate for suggestions. Defaults to 1.
                    "min_word_length" => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCHTIPS_MINLEN'},
                    "size" => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCHTIPS_MAXRESULT'},
                },
            },
            "suggest_bajada" => {
                "term" => {
                    "field" => "_txt_bajada.std",
                    "prefix_length" => 2, # number of minimal prefix characters that must match in order be a candidate for suggestions. Defaults to 1.
                    "min_word_length" => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCHTIPS_MINLEN'},
                    "size" => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCHTIPS_MAXRESULT'},
                },
            },
        },
    };
    my $json_query = JSON::encode_json($query);
    my $command = "curl -XPOST '$PROTOCOL://$HOST:$PORT/$INDEX/_search?pretty' -H 'Content-Type:application/json' -d'$json_query' 2>/dev/null";
    # lib_stdlog::print_err($command);
    my $result = `$command`;
    if ($?) {
        lib_stdlog::print_err(lib_lang::get_interpolated_message('search_advanced_error_query_tips', $?). "\n");
        return;
    }
    $result = eval { JSON::decode_json($result) };
    if ($@) {
        lib_stdlog::print_err(lib_lang::get_interpolated_message('global_json_decode_error', $@, $result), "\n");
        return;
    } elsif ($result->{'error'}) {
        lib_stdlog::print_err(lib_lang::get_interpolated_message('search_advanced_error_query_tips_reason', $result->{'error'}{'type'}, $result->{'error'}{'reason'})."\n");
        return;
    }

    my @raw_suggestions = ($result->{'suggest'}{'suggest_bajada'}, $result->{'suggest'}{'suggest_titular'});
    # esta estructura tiene una forma como:
    # $VAR1 = [
    #     [
    #     {
    #         'offset' => 0,
    #         'options' => [
    #             {
    #             'freq' => 21,
    #             'score' => '0.6666666',
    #             'text' => 'test'
    #             }
    #         ],
    #         'text' => 'tes',
    #         'length' => 3
    #     }
    #     ],
    #     [
    #     {
    #         'offset' => 0,
    #         'options' => [
    #                         {
    #                         'freq' => 17,
    #                         'score' => '0.6666666',
    #                         'text' => 'test'
    #                         }
    #                     ],
    #         'text' => 'tes',
    #         'length' => 3
    #     }
    #     ]
    # ];
    # lib_stdlog::print_err(Dumper(\@raw_suggestions));
    my @suggestions;
    foreach my $suggestion (@raw_suggestions) {
        foreach my $sub_suggestion (@{$suggestion}) {
            # lib_stdlog::print_err(Dumper($sub_suggestion));
            if ($sub_suggestion->{'options'}) {
                foreach my $hit (@{$sub_suggestion->{'options'}}) {
                    # lib_stdlog::print_err(Dumper($hit));
                    $TIPS{$hit->{'text'}} = $hit->{'score'};
                }
            }
            return if ((keys %TIPS) >= $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_SEARCHTIPS_MAXRESULT'});
        }
    }
    return;
}
