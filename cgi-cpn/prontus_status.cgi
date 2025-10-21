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
# Chequear / conectar un usuario al sistema.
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

use DBI;
use File::Copy;
use JSON;
use glib_dbi_03;
use glib_fildir_03;
use lib_bd;
use lib_lang;
use lib_utils;
##/libs##

main: {
    lib_utils::setUp();

    print "Content-Type: text/plain\n\n";

    my $prontus_id = '';
    if (defined($Prontus::modperl)) {
        $prontus_id = $My::prontusId;
    } elsif ($prontus_varglb::FCGI_MODE) {
        my @entries = glib_fildir_03::lee_dir($prontus_varglb::DIR_SERVER);

        # Recorre revisando todas las carpetas de la raiz que sean un prontus valido
        foreach my $entry (@entries) {
            next if (substr($entry, 0, 1) eq '.');
            next if (!-d "$prontus_varglb::DIR_SERVER/$entry");
            if (lib_utils::valida_prontus($entry, 1)) {
                $prontus_id = $entry;
                last;
            }
        }
    }

    if (defined($Prontus::modperl) || $prontus_varglb::FCGI_MODE) {
        my $msg_load = lib_utils::load_config_by_id($prontus_id);
        if ($msg_load ne '') {
            print STDERR $msg_load, "\n";
            print "ERROR LOAD PRONTUS CONF";
            exit;
        }

        # Conectar a BD
        my ($base, $msg_err_bd) = lib_bd::conectar_prontus_bd();
        if (! ref($base)) {
            print STDERR $msg_err_bd, "\n";
            print "ERROR CONNECT BD";
            exit;
        }

        my $nom_bd = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'NOM_BD'};
        my $sql = "select count(*) from information_schema.tables where table_schema = '$nom_bd'";
        my $count;
        my $salida = glib_dbi_03::ejecutar_sql_bind($base, $sql, \($count));
        $salida->fetch;

        if ($base->errstr) {
            print STDERR $base->errstr, "\n";
            print "ERROR BD SELECT";
            exit;
        }
        if ($count < 1) {
            print "ERROR PRONTUS NO TABLES";
            exit;
        }
    }
    print "OK";
}
