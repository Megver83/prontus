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
    unshift(@INC,$Bin);
}

##libs##
use lib_stdlog;
lib_stdlog::set_stdlog($0, 51200);
use prontus_varglb;
prontus_varglb::init();

use File::Copy;
use JSON;
use glib_fildir_03;
use lib_lang;
use lib_maxrunning;
use lib_utils;
##/libs##

my $PRONTUS_ID;
my $MAXTIME = 1800;

main: {
    lib_utils::setUp();

    if (lib_maxrunning::myselfRunning() > 1) {
        my $msg = lib_lang::get_interpolated_message("preview_garbage_collector_another_process_runs", $0);
        print STDERR $msg;
        print $msg;
        exit;
    };

    if ($ARGV[0] ne '') {
        $PRONTUS_ID = $ARGV[0];
    } else {
        my $msg = lib_lang::get_message('preview_garbage_collector_prontus_not_specified');
        print STDERR $msg;
        print $msg;
        exit;
    }

    my $msg_load = lib_utils::load_config_by_id($PRONTUS_ID);

    if ($msg_load ne '') {
        my $msg = lib_lang::get_interpolated_message('global_error_loading_config', $msg_load);
        print STDERR $msg;
        print $msg;
        exit;
    }

    my $level = 0;
    &do_garbage_collector("$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}/preview", $level);
}

sub do_garbage_collector {
    my $path = $_[0];
    my $level = $_[1];
    if ($level > 3) {
        my $msg = lib_lang::get_message('preview_garbage_collector_max_recursion_reached');
        print STDERR $msg;
        print $msg;
    }
    $level++;

    my @files = glob "$path/*";
    my $mtime;
    my $time = time;
    my $file_age;

    foreach my $file (@files) {
        $file =~ s/\n//sg;
        # print "file[$file]\n";
        $mtime = (stat($file))[9];
        $file_age = $time - $mtime;

        # Eliminar archivo si es mas antiguo que MAXTIME.
        if (-f $file && $file_age > $MAXTIME) {
            unlink $file;
        }

        # Eliminar directorio si esta vacio.
        if (-d $file) {
            # intenta borrar el contenido del directorio
            &do_garbage_collector($file, $level);
            # si quedo vacío lo borra
            if (if_dir_is_empty($file)) {
                # print "esta vacio\n";
                rmdir $file;
            }
        }
    }
}

# Verifica si el diretorio dado esta vacio.
sub if_dir_is_empty {
    my $path = $_[0];
    my @files = glob("$path/*");
    my $empty = 1;

    # print "dir[$path]\n";
    foreach my $file (@files) {
        next if ($file eq '.' or $file eq '..');
        $empty = 0;
        last;
    }

    return $empty;
}
