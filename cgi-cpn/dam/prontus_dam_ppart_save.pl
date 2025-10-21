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
# Guarda datos en tabla asset
# -------------------------------BEGIN LIBRERIA------------------
# ---------------------------------------------------------------
# DECLARACIONES GLOBALES.
# ------------------------
use strict;
use utf8;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibsProntus = $Bin;
    unshift(@INC,$pathLibsProntus);

    $pathLibsProntus =~ s/\/[^\/]+\/?$//;
    unshift(@INC,$pathLibsProntus);
}

##libs##
use lib_stdlog;
lib_stdlog::set_stdlog($0, 51200);
use prontus_varglb;
prontus_varglb::init();

use Artic;
use DBI;
use File::Copy;
use JSON;
use POSIX;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_str_03;
use lib_bd;
use lib_dam;
use lib_lang;
use lib_maxrunning;
use lib_prontus;
use lib_utils;
##/libs##

main:{
    lib_utils::setUp();
    if (scalar @ARGV < 1) {
        print lib_lang::get_message('global_use_instructions');
        print "perl $0 <origin>\n";
        exit;
    }

    my $ts_artic;
    my $origen = $ARGV[0];
    if ($origen =~ m|.*/([\w\_\-]+)/site/artic/\d{8}/\w+/(\d{14})\.\w+$|) {
        $prontus_varglb::PRONTUS_ID = $1;
        print STDERR lib_lang::get_message('global_invalid_path', $ARGV[0]) , "\n";
        exit;
    }

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        print "$msg_load\n";
        exit;
    }

    if (lib_maxrunning::myselfRunningArgs() > 1) {
        print lib_lang::get_message('global_already_running'). "\n";
        exit;
    }

    # Inicia conexion a BD
    my ($base, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (! ref($base)) {
        print STDERR $msg_err_bd , "\n";
        exit;
    }

    lib_dam::procesa_artic($ts_artic,
                            $prontus_varglb::PRONTUS_ID,
                            $prontus_varglb::DIR_SERVER,
                            $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
                            $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
                            $base);
}
