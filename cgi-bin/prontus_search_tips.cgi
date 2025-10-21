#!/usr/bin/perl

# --------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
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
use glib_str_03;
use lib_ipcheck;
use lib_lang;
use lib_maxrunning;
use lib_prontus;
use lib_search;
use lib_utils;
##/libs##

our %FORM = ();
our %TIPS = ();
our %CFG = ();

main: {
    lib_utils::setUp();
    glib_cgi_05::new();
    print "Content-Type: application/json\n\n";

    # Soporta un maximo de n copias corriendo.
    if (lib_maxrunning::maxExcedido(5)) {
        print "[]";
        exit;
    }

    $FORM{"search_prontus"} = glib_cgi_05::param("search_prontus");
    $FORM{"search_texto"} = lc glib_cgi_05::param("search_texto");

    $FORM{"search_texto"} = lib_search::notildesUtf8($FORM{"search_texto"});
    $FORM{"search_texto"} = lc $FORM{"search_texto"};
    $FORM{"search_texto"} =~ s/[^0-9a-z ]/ /g; # elimina todos los caracteres no palabra
    $FORM{"search_texto"} =~ s/ +/ /g; # quitar doble espacios.

    # Validar prontus.
    if(! lib_utils::valida_prontus($FORM{"search_prontus"})) {
      lib_stdlog::print_err(lib_lang::get_interpolated_message('search_advanced_error_config_not_found', $FORM{'search_prontus'})."\n");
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

    my $path_to_prontus = "$prontus_varglb::DIR_SERVER/$FORM{'search_prontus'}";
    %CFG = lib_search::get_config("$path_to_prontus/cpan/buscador_prontus.cfg");

    # Validacion y gestion de ip bloqueada
    my $user_ip = $ENV{'REMOTE_ADDR'};
    if (lib_prontus::cache_active() &&  defined($ENV{'HTTP_X_FORWARDED_FOR'})) {
        $user_ip = $ENV{'HTTP_X_FORWARDED_FOR'};
    }
    my $maxrequest_por_ip = $CFG{'SEARCHTIPS_MAXREQUESTXIP'}; # numero maximo de peticiones por IP.
    my $bloqueoip_interval = 60;
    my $bloquear_ip = lib_ipcheck::check_bloqueo_ip($prontus_varglb::DIR_IP_CONTROL, $user_ip, $maxrequest_por_ip, $bloqueoip_interval);
    if ($bloquear_ip) {
        print "[]";
        exit;
    }

    my $dir_search_tips_cache = "$path_to_prontus/cpan/data/cache/search_tips";
    my $dir_search = "$path_to_prontus/cpan/data/search/$FORM{'search_prontus'}";
    my @words_idx_files = glob("$dir_search/*/words.idx");

    glib_fildir_03::check_dir($dir_search_tips_cache);

    my @search_texto_array = split(" ", $FORM{"search_texto"});
    my ($search_texto, $search_result_prefix);
    $search_texto = $search_texto_array[0];
    $search_texto = $search_texto_array[$#search_texto_array] if ($#search_texto_array > 0);
    pop @search_texto_array;
    $search_result_prefix = join(" ", @search_texto_array);

    # Elimina archivos antiguos.
    lib_search::garbage_collector($dir_search_tips_cache, $CFG{'SEARCHTIPS_DURACION_CACHE'});
    # print "search_texto_first[$search_texto_first] search_texto_last[$search_texto_last]\n";
    # print "search_texto[$search_texto]\n";

    if ((length $search_texto) < $CFG{'SEARCHTIPS_MINLEN'}) {
        print "[\"$FORM{'search_texto'}\"]";
        exit;
    }

    my $cache = lib_search::search_cache($dir_search_tips_cache, $search_texto, $CFG{'SEARCHTIPS_DURACION_CACHE'});
    if ($cache) {
        $cache =~ s/([\[|,]")/$1$search_result_prefix /ig if ($search_result_prefix);
        print $cache;
        exit;
    }

    foreach my $words_idx_file (@words_idx_files) {
        &search($words_idx_file, $search_texto);
    }

    my $num_tips = keys %TIPS;

    if ($num_tips) {
        my $to_cache = "[\"$search_texto\",";
        foreach my $tip (sort keys(%TIPS)) {
            next if ($tip eq $search_texto);
            $to_cache .= "\"$tip\",";
        }

        $to_cache = substr($to_cache, 0, (length $to_cache) - 1);
        $to_cache .= "]";

        lib_search::guardar_cache($search_texto, $to_cache, $dir_search_tips_cache) if($num_tips > 1);
        $to_cache =~ s/([\[|,]")/$1$search_result_prefix /ig if ($search_result_prefix);

        print $to_cache;
        exit;
    }

    print "[\"$FORM{'search_texto'}\"]";
    exit;
}


sub search {
    my($archivo, $key) = @_;
    my $key_len = length $key;
    open my $ARCHIVO, '<', $archivo;

    while (<$ARCHIVO>) {
        my $linea = $_;
        chomp($linea);
        my ($word, $idx) = split(/=/, $linea);

        next if (length $word < $key_len);

        if ($word =~ /^$key/) {
            $TIPS{$word} = $idx if (!$TIPS{$word});
        }

        return if ((keys %TIPS) >= $CFG{'SEARCHTIPS_MAXRESULT'});
    }
    close $ARCHIVO;
}
