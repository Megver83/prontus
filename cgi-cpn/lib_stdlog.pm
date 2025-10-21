#!/usr/bin/perl

# --------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# --------------------------------------------------------------

package lib_stdlog;
use strict;
use utf8;
use warnings;
use File::Copy;

our $STDERR;
our $PATH_LOG;

# Implementa log de errores para cgi
# Si hay mas de 10 historicos, borra el mas antiguo para que no se acumulen.
sub set_stdlog {
    my $path_script = shift;    # habitualmente $0
    my $max_size    = shift;    # habitualmente 51200 (50k)
    my $nom_dir4log = shift;    # optativo

    $path_script = $0 if (!defined($path_script));
    $max_size = 51200 if (!defined($max_size));
    $nom_dir4log = 'prontus_error_log' if (!defined($nom_dir4log));

    if ($STDERR && defined($Prontus::modperl)) {
        close $STDERR;
    }

    my $log_file;
    my $dir = '';
    if ($path_script =~ /((.+)\/)?(\w+\.\w+)$/) {
        $dir = defined($2)?$2:'';
        $log_file = "$3.error.log";
    } else {
        $log_file = 'error.log';
    }

    if ($dir eq '') {
        # usa document root si esta disponible, si no, intenta con findbin
        if (defined($ENV{'DOCUMENT_ROOT'})) {
            $dir = $ENV{'DOCUMENT_ROOT'};
            # document root existe, dejamos logs en cgi-cpn como base
            $dir = "$dir/cgi-cpn";
        } else {
            # para linea de comandos
            use FindBin qw($Bin);
            $dir = $Bin; # por ej /sites/misitio.cl/web/cgi-cpn
        }
    }
    $dir = "$dir/$nom_dir4log";

    &make_dir($dir) || return 0;

    $PATH_LOG = "$dir/$log_file";

    if (-f $PATH_LOG && (-s $PATH_LOG) > $max_size) {
        my $ts_file = &get_dtime_pack4();
        File::Copy::move($PATH_LOG, "$PATH_LOG.$ts_file");    # lo rota
    }

    if (!-f $PATH_LOG) {
        # abre el nuevo
        if ($prontus_varglb::FCGI_MODE) {
            open($STDERR, '>', $PATH_LOG);
            binmode $STDERR, ':encoding(UTF-8)';
        } else {
            open(STDERR, '>', $PATH_LOG);
            binmode STDERR, ':encoding(UTF-8)';
        }
        # borra el mas antiguo si es q hay mas de 10
        &do_garbage($dir, $log_file);
    } else {
        if ($prontus_varglb::FCGI_MODE) {
            open($STDERR, ">>:encoding(UTF-8)", $PATH_LOG);
        } else {
            open(STDERR, ">>:encoding(UTF-8)", $PATH_LOG);
        }
    }
}

sub print_err {
    if ($STDERR && $prontus_varglb::FCGI_MODE) {
        print $STDERR @_;
    } else {
        print STDERR @_;
    }
}

# garbage
sub do_garbage {
    my ($dir, $nom_log) = @_;

    # &print_err("dir[$dir] nom_pattern[$nom_pattern]\n");
    opendir(my $DIRHANDLE, $dir) || warn "ERROR: error reading directory\n";
    my @dir_list     = readdir($DIRHANDLE);
    my @dir_list_out = sort grep(/^$nom_log\.\d{14}$/, @dir_list);    # de menor a mayor
    my $num_files    = scalar @dir_list_out;
    # &print_err("num_files[$num_files]\n");
    if ($num_files > 10) {
        if ($num_files == 11) {
            # borra el mas antiguo que es el primero de la lista
            &print_err("delete [$dir_list_out[0]]\n");
            unlink "$dir/$dir_list_out[0]";
        } else {
            # Si hay mas de 11 los borra todos hasta dejar solo 10
            for (my $i = 0 ; $i < ($num_files - 10) ; $i++) {
                &print_err("delete [$dir_list_out[$i]]\n");
                unlink "$dir/$dir_list_out[$i]";
            }
        }
    }
}

sub get_dtime_pack4 {
    my ($sec, $min, $hour, $mday, $mon, $year, $wday, $yday, $isdst) = localtime;
    $mon++;
    $mon  = sprintf('%02d', $mon);
    $mday = sprintf('%02d', $mday);
    $hour = sprintf('%02d', $hour);
    $min  = sprintf('%02d', $min);
    $sec  = sprintf('%02d', $sec);
    $year = 1900 + $year;
    return "$year$mon$mday$hour$min$sec";
}

# Chequea directorio. Si no existe, lo crea.
# Param. de entrada :
# 0) Path real del directorio.
# Retorna : 0 si hubo error, y 1 si no lo hubo.
sub make_dir {
    my $dir = $_[0];
    return 0 if (($dir eq '') || ($dir eq '/'));
    return 1 if (-d $dir);

    # si no existe intentamos crear el path
    if (!-e $dir) {
        my $absolute = 0;
        $absolute = 1 if (substr($dir, 0, 1) eq '/');
        # quita / inicial o final
        $dir =~ s/^\/|\/$//sg;
        my @path_data = split(/\//, $dir);
        my $total = $#path_data + 1;
        my $path = '';
        for (my $i = 0; $i < $total; $i++) {
            if (!$absolute && $i == 0) {
                $path .= $path_data[$i];
            } else {
                $path .= '/' . $path_data[$i];
            }

            next if (-d $path);
            # si existe no es directorio
            if (-e $path) {
                # si no es directorio, es un error
                &print_err("[make_dir][0] Error: Existe archivo [$path]\n");
                return 0;
            }
            # no existe, intentamos crear el directorio
            elsif (! mkdir($path, 493)) {
                # si falla la creacion imprime error y retorna
                &print_err("[make_dir][1] Error al crear un directorio [$path] [$!]\n");
                return 0;
            }
        }
    } else {
        # existe un archivo
        &print_err("[make_dir][2] Error: Existe archivo [$dir]\n");
        return 0;
    }
    return 1;
}

1;
