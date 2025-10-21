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
# Permite revisar la concurrencia de la ejecución de cgi en un servidor web
# principalmente apache
# La cgi al ser invocada llama a otra cgi en el mismo servidor via "curl"
# Si hay concurrencia, la respuesta ser ok, en caso contrarió ocurrira un timeout
#
use utf8;
use strict;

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
use LWP::UserAgent;
use glib_cgi_05;
use glib_fildir_03;
use lib_lang;
use lib_utils;
##/libs##

main: {
    lib_utils::setUp();
    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # Path conf y load config de prontus
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_stdlog::print_err("$msg_load\n");
        exit;
    }

    my $ua = new LWP::UserAgent;
    # no verifica certificados para poder acceder a sitios por ip que pueden entregar un certificado invalido
    $ua->ssl_opts(verify_hostname => 0,
              SSL_verify_mode => 0x00);
    $ua->timeout(3);
    my $cgi = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_PROTOCOLO_CPAN'}://$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'}/cgi-cpn/env.cgi";
    my $response = $ua->get($cgi);

    print "Content-Type: text/html\n\n";
    if ($response->is_success) {
        print "OK";
    } else {
        lib_stdlog::print_err("$cgi\n", $response->as_string);
        print "Error, response code: " , $response->code;
    }
}
