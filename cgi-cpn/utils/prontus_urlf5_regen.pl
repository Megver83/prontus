#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ---------------------------------------------------------------

# ---------------------------------------------------------------
# PROPOSITO
# ---------------------------------------------------------------
# Regenerar los link simbolicos de friendly url de artículos, portadas, listas, taxonomias y tags.
#
# INVOCACION
#
# perl prontus_urlf5_regen.pl <prontus_id> <all|artic|tax|tag|port|list|redirect>
#
# solo para all y artic se puede especificar un rango
# perl prontus_urlf5_regen.pl <prontus_id> all <hasta> <desde>
# perl prontus_urlf5_regen.pl <prontus_id> artic <hasta> <desde>
#
use strict;
use utf8;

BEGIN {
    use FindBin qw($Bin);
    unshift(@INC,$Bin); # Para dejar disponibles las librerias
    my $pathLibsProntus = $Bin;
    $pathLibsProntus =~ s/\/[^\/]+\/?$//;
    unshift(@INC,$pathLibsProntus); # Para dejar disponibles las librerias de prontus
}

##libs##
use lib_stdlog;
lib_stdlog::set_stdlog($0, 51200);
use prontus_varglb;
prontus_varglb::init();

use Artic;
use DBI;
use Digest::MD5;
use File::Copy;
use JSON;
use POSIX;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_str_03;
use lib_bd;
use lib_friendly;
use lib_lang;
use lib_prontus;
use lib_utils;
##/libs##

my $BD;
my %REGISTRO;
my %CONFLICTOS;

main: {
    lib_utils::setUp();
    $prontus_varglb::PRONTUS_ID = $ARGV[0];
    my $tipo = $ARGV[1];
    my $until = $ARGV[2] || '';
    my $from = $ARGV[3] || '';

    $tipo = 'all' if (!$tipo);

    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        print "Error: $msg_load\n";
        exit;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} ne '5') {
        print lib_lang::get_interpolated_message('utils_urlf5_disabled', $prontus_varglb::PRONTUS_ID);
        exit;
    }

    my $msg_err_bd;
    ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (!ref($BD)) {
        print "$msg_err_bd\n";
        exit;
    }

    my @vistas = (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}});
    lib_friendly::init($prontus_varglb::DIR_SERVER, $prontus_varglb::DIR_FRIENDLY5, \@vistas);

    if ($tipo eq 'all') {
        &regen_urlf5_artic($until, $from);
        &regen_urlf5_tax('seccion');
        &regen_urlf5_tax('tema');
        &regen_urlf5_tax('subtema');
        &regen_urlf5_tag();
        &regen_urlf5_port();
        &regen_urlf5_list();
        &regen_urlf5_redir($until, $from);
    } elsif ($tipo eq 'artic') {
        &regen_urlf5_artic($until, $from);
    } elsif ($tipo eq 'tax') {
        &regen_urlf5_tax('seccion');
        &regen_urlf5_tax('tema');
        &regen_urlf5_tax('subtema');
    } elsif ($tipo eq 'tag') {
        &regen_urlf5_tag();
    } elsif ($tipo eq 'port') {
        &regen_urlf5_port();
    } elsif ($tipo eq 'list') {
        &regen_urlf5_list();
    } elsif ($tipo eq 'redirect') {
        &regen_urlf5_redir($until, $from);
    } else {
        print lib_lang::get_message('utils_urlf5_regen_invalid_type');
        exit;
    }

    my $tot_conflictos = scalar keys %CONFLICTOS;
    my $tot_registro = scalar keys %REGISTRO;

    print lib_lang::get_interpolated_message('utils_urlf5_total_processed', $tot_registro);
    print lib_lang::get_interpolated_message('utils_urlf5_total_conflict', $tot_conflictos);

    if ($tot_conflictos) {
        foreach my $url (keys %CONFLICTOS) {
            $CONFLICTOS{$url} =~ s/,$//;

            print "$url -> $CONFLICTOS{$url}\n";
        }
    }
}

# regenera links de redirecciones
sub regen_urlf5_redir {
    my ($until, $from) = @_;
    my $urlf5_table = lib_utils::get_table('urlf5');
    my $sql = "select urlf5_url, urlf5_file, urlf5_subtype from $urlf5_table where urlf5_type = ?";
    my @params = ('redirect');
    if ($from && length($from) < 14) {
        $from .= '0'x(14 - length($from));
        $sql .= " and urlf5_subtypeid < ?";
        push(@params, $from);
    }
    if ($until && length($until) < 14) {
        $until .= '0'x(14 - length($until));
        $sql .= " and urlf5_subtypeid > ?";
        push(@params, $until);
    }
    $sql .= " order by urlf5_subtypeid desc";

    my $salida = glib_dbi_03::ejecutar_sql_param($BD, $sql, \@params);
    if ($BD->errstr) {
        print lib_lang::get_interpolated_message('utils_urlf5_error_get_list_1', $BD->errstr);
        return;
    }

    while (my $row = $salida->fetchrow_hashref) {
        my ($res, $data, $msg);
        ($res,$msg) = lib_friendly::deleteFriendly($row->{'urlf5_url'});
        ($res,$data,$msg) = lib_friendly::insertFriendly($row->{'urlf5_url'}, $row->{'urlf5_file'}, $row->{'urlf5_subtype'});
        print lib_lang::get_interpolated_message('utils_urlf5_processing', $row->{'urlf5_url'}, $row->{'urlf5_file'});

        if ($res == 0) {
            print lib_lang::get_interpolated_message('utils_urlf5_error_create_friendly', $res, lib_friendly::get_message($msg), $row->{'urlf5_file'});
            $CONFLICTOS{$row->{'urlf5_url'}} .= $row->{'urlf5_file'};
        } else {
            if (!exists $REGISTRO{$row->{'urlf5_url'}}) {
                print lib_lang::get_message('utils_urlf5_url_created'), "\n";
                $REGISTRO{$row->{'urlf5_url'}} = $row->{'urlf5_file'};
            }
        }
    }
    $salida->finish;
}
# crea los links simbolicos para los articulos usando la información guardada en bd
# no modifica los xmls ni los datos de bd
sub regen_urlf5_artic {
    my ($until, $from) = @_;
    # se buscan los registros artic en la tabla de URLF5
    my $urlf5_table = lib_utils::get_table('urlf5');
    my $sql = "select urlf5_url, urlf5_file, urlf5_subtypeid from $urlf5_table where urlf5_type = ?";
    my @params = ('artic');
    if ($from && length($from) < 14) {
        $from .= '0'x(14 - length($from));
        $sql .= " and urlf5_subtypeid < ?";
        push(@params, $from);
    }
    if ($until && length($until) < 14) {
        $until .= '0'x(14 - length($until));
        $sql .= " and urlf5_subtypeid > ?";
        push(@params, $until);
    }
    $sql .= " order by urlf5_subtypeid desc";

    my $salida = glib_dbi_03::ejecutar_sql_param($BD, $sql, \@params);
    if ($BD->errstr) {
        print lib_lang::get_interpolated_message('utils_urlf5_error_get_list_2', $BD->errstr);
        return;
    }

    while (my $row = $salida->fetchrow_hashref) {
        my $artic_obj;
        unless($artic_obj = Artic->new(
                    'prontus_id'         => $prontus_varglb::PRONTUS_ID,
                    'public_server_name' => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
                    'cpan_server_name'   => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
                    'document_root'      => $prontus_varglb::DIR_SERVER,
                    'ts'                 => $row->{'urlf5_subtypeid'},
                    'no_check_dirs'      => 1)) {
            print "[$row->{'urlf5_subtypeid'}] ", lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR), "\n";
            next;
        };

        # el articulo no está publicado por lo tanto no hay que crear el link
        if (!$artic_obj->check_publish_art()) {
            next;
        }

        my ($res, $data, $msg) = lib_friendly::insertFriendly($row->{'urlf5_url'}, $row->{'urlf5_file'}, $row->{'urlf5_subtype'});
        if ($res == 0) {
            print lib_lang::get_interpolated_message('artic_urlf5_create_error', $res, lib_friendly::get_message($msg), $row->{'urlf5_subtypeid'}) . "\n";
            $CONFLICTOS{$row->{'urlf5_url'}} .= $row->{'urlf5_subtypeid'};
        } else {
            print lib_lang::get_interpolated_message('utils_urlf5_url_created_2', $row->{'urlf5_subtypeid'});
            if (!exists $REGISTRO{$row->{'urlf5_url'}}) {
                $REGISTRO{$row->{'urlf5_url'}} = $row->{'urlf5_file'};
            }
        }
    }
    $salida->finish;
}
# crea links correspondientes a urls de taxonomia
sub regen_urlf5_tax {
    my $subtype = $_[0];
    my $urlf5_table = lib_utils::get_table('urlf5');
    my $sql = "select urlf5_file, urlf5_url from $urlf5_table where ";
    $sql .= "urlf5_type = ? and urlf5_subtype = ?";
    my $urlf5_file;
    my $urlf5_url;
    my @params = ('tax', $subtype);

    my $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($urlf5_file, $urlf5_url));

    while ($salida->fetch) {
        print lib_lang::get_interpolated_message('utils_urlf5_processing', $urlf5_url, $urlf5_file);

        my ($res, $path, $msg) = lib_friendly::readFriendly($urlf5_url);
        if ($res == 0) {
            my ($res, $data, $msg) = lib_friendly::insertFriendly($urlf5_url, $urlf5_file, 200);
            # print "res[$res] data[$data] msg[$msg]\n";

            if ($res == 1) {
                print lib_lang::get_message('utils_urlf5_url_created');
            } else {
                print lib_lang::get_interpolated_message('utils_urlf5_creation_failed', lib_friendly::get_message($msg));
            }
        } else {
            print lib_lang::get_interpolated_message('utils_urlf5_symlink_exists', $urlf5_url);
        }

        # Lleva registro de las urls procesadas.
        if (!exists $REGISTRO{$urlf5_url}) {
            $REGISTRO{$urlf5_url} = $urlf5_file;
        }
    }

    $salida->finish;
}
# regenera links de portadas tagonomicas
sub regen_urlf5_tag {
    my $urlf5_table = lib_utils::get_table('urlf5');
    my $sql = "select urlf5_file, urlf5_url from $urlf5_table where ";
    $sql .= "urlf5_type = ? and urlf5_subtype = ?";
    my $urlf5_file;
    my $urlf5_url;
    my @params = ('tag', 'tag');

    my $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($urlf5_file, $urlf5_url));

    while ($salida->fetch) {
        print lib_lang::get_interpolated_message('utils_urlf5_processing', $urlf5_url, $urlf5_file);

        my ($res, $path, $msg) = lib_friendly::readFriendly($urlf5_url);

        if ($res == 0) {
            my ($res, $data, $msg) = lib_friendly::insertFriendly($urlf5_url, $urlf5_file, 200);

            if ($res == 1) {
                print lib_lang::get_message('utils_urlf5_url_created');
            } else {
                print lib_lang::get_interpolated_message('utils_urlf5_creation_failed', lib_friendly::get_message($msg));
            }
        } else {
            print lib_lang::get_interpolated_message('utils_urlf5_symlink_exists', $urlf5_url);
        }

        if (!exists $REGISTRO{$urlf5_url}) {
            $REGISTRO{$urlf5_url} = $urlf5_file;
        } else {
            $CONFLICTOS{$urlf5_url} .= "$urlf5_file,";
        }
    }

    $salida->finish;
}
# regenera links de portadas
sub regen_urlf5_port {
    my $urlf5_table = lib_utils::get_table('urlf5');
    my $sql = "select urlf5_file, urlf5_url from $urlf5_table where ";
    $sql .= "urlf5_type = ? and urlf5_subtype = ?";
    my $urlf5_file;
    my $urlf5_url;
    my @params = ('port', 'port');

    my $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($urlf5_file, $urlf5_url));

    while ($salida->fetch) {
        print lib_lang::get_interpolated_message('utils_urlf5_processing', $urlf5_url, $urlf5_file);

        my ($res, $path, $msg);
        # Chequea URL.
        if ($urlf5_url ne '/') {
            ($res, $path, $msg) = lib_friendly::readFriendly($urlf5_url);
        } else {
            # si la url se esta asignando a la raiz del sitio
            ($res, $path, $msg) = (5, '/', '');
        }
        # print "res[$res] data[$path] msg[$msg]\n";

        if ($res == 5) {
            print lib_lang::get_message('utils_urlf5_create_label');
            my $symlink = "$prontus_varglb::DIR_SERVER$urlf5_url/index.html";
            $symlink =~ s|//+|/|g;
            my $fullPath = "$prontus_varglb::DIR_SERVER$urlf5_file";
            $fullPath =~ s|//+|/|g;

            if (-l $symlink) {
                my $linkPath = readlink $symlink;
                # Elimina referencias a directorios hacia atras.
                $linkPath =~ s/^(\.\.\/)+//;
                $linkPath = "$prontus_varglb::DIR_SERVER$urlf5_url/$linkPath";
                $linkPath =~ s|//+|/|g;

                if ($fullPath ne $linkPath ) {
                    print lib_lang::get_interpolated_message('utils_urlf5_link_conflict', $urlf5_url, $symlink, $linkPath, $fullPath, $linkPath);
                }
            } elsif (-f $symlink) {
                print lib_lang::get_interpolated_message('utils_urlf5_file_conflict', $urlf5_url, $symlink);
            } else {
                my $cmd = "ln -sr $fullPath $symlink 2>&1";
                my $result = `$cmd`;
                # corresponde a creacion ok
                print lib_lang::get_message('utils_urlf5_url_created');
            }

        } elsif ($res == 0) {
            my ($res, $data, $msg) = lib_friendly::insertFriendly($urlf5_url, $urlf5_file, 200);

            # print "res[$res] data[$data] msg[$msg]\n";

            if ($res == 1) {
                print lib_lang::get_message('utils_urlf5_url_created');
            } else {
                print lib_lang::get_interpolated_message('utils_urlf5_creation_failed', lib_friendly::get_message($msg));
            }
        } else {
            print lib_lang::get_interpolated_message('utils_urlf5_symlink_exists_2', $urlf5_url, $res);
        }

        if (!exists $REGISTRO{$urlf5_url}) {
            $REGISTRO{$urlf5_url} = $urlf5_file;
        } else {
            $CONFLICTOS{$urlf5_url} .= "$urlf5_file,";
        }
    }

    $salida->finish;
}

sub regen_urlf5_list {
    my $urlf5_table = lib_utils::get_table('urlf5');
    my $sql = "select urlf5_file, urlf5_url from $urlf5_table where ";
    $sql .= "urlf5_type = ? and urlf5_subtype = ?";
    my $urlf5_file;
    my $urlf5_url;
    my @params = ('list', 'list');

    my $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($urlf5_file, $urlf5_url));

    while ($salida->fetch) {
        print lib_lang::get_interpolated_message('utils_urlf5_processing', $urlf5_url, $urlf5_file);

        my ($res, $path, $msg) = lib_friendly::readFriendly($urlf5_url);

        if ($res == 0) {
            my ($res, $data, $msg) = lib_friendly::insertFriendly($urlf5_url, $urlf5_file, 200);
            # print "res[$res] data[$data] msg[$msg]\n";

            if ($res == 1) {
                print lib_lang::get_message('utils_urlf5_url_created');
            } else {
                print lib_lang::get_interpolated_message('utils_urlf5_creation_failed', lib_friendly::get_message($msg));
            }
        } else {
            print lib_lang::get_interpolated_message('utils_urlf5_symlink_exists', $urlf5_url);
        }

        if (!exists $REGISTRO{$urlf5_url}) {
            $REGISTRO{$urlf5_url} = $urlf5_file;
        } else {
            $CONFLICTOS{$urlf5_url} .= "$urlf5_file,";
        }
    }

    $salida->finish;
}
