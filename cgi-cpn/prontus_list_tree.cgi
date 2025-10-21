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
# Listar directorios relativos a la raiz del publicador para permitir la edicion de los archivos relacionados con este.
# El plugin del explorar carga todos los niveles de datos para poder mostrar subcarpetas en la navegacion
#
# ---------------------------------------------------------------
# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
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
use Session;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_edit;
use lib_lang;
use lib_profile;
use lib_users;
use lib_utils;
use mime_types;
use prontus_auth;
##/libs##

our %FORM = ();
our $LOOP = '';
our ($DIR_DESDE, $IMG_FOLDER, $IMG_FILETEXT) =  ('', '', '');

main:{
    lib_utils::setUp();
    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');
    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    # chequeo de acceso
    if (!lib_profile::check_profile_access('editor')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    my $path = glib_cgi_05::param('path') || '';
    # elimina caracteres no válidos
    $path =~ s/[^\w\-\.\/]+//g;
    # eliminamos directorios relativos
    $path =~ s/\.+[\/\\]+//g;
    # elimina dobles /
    $path =~ s|/+|/|g;

    # no se permite listado de directorios cgi-
    if ($path eq '/cgi-' || $path eq '/') {
        $path = "";
    }

    # Validaciones generales
    my $fullpath = "$prontus_varglb::DIR_SERVER$path";
    my $msgdir = lib_edit::valida_dirs($fullpath, '');
    if ($msgdir) {
        glib_html_03::print_json_result(0, $msgdir);
    }

    my %restricted = ('_prontus_update' => 1,
        'prontus_edit' => 1,
        'data' => 1,
        'recordarpass' => 1,
        'log' => 1,
        'procs' => 1,
        'prontus_links' => 1);

    my @data = ();
    my @entries = glib_fildir_03::lee_dir($fullpath);
    foreach my $entry (sort{$a cmp $b} @entries) {
        # Solo dirs. validos.
        # no lista directorios ni archivos que empiezan con .
        if (substr($entry, 0 ,1) ne '.') {
            my $current_path = "$fullpath/$entry";
            # omite directorios y rutas especificas
            if (  substr($entry, 0, 4) eq 'cgi-'
               || substr($entry, 0, 6) eq 'wizard'
               || defined($restricted{$entry})
               ) {
                # lib_stdlog::print_err("[$current_path] [$entry]\n");
                next;
            }

            if (-d $current_path) {
                my @content = glib_fildir_03::lee_dir($current_path);
                # deben ser mas de 2 items, ademas (. y ..)
                my $empty = (scalar @content > 2)? 0:1;
                my %item = ("name" => $entry,
                            "id"   => $entry,
                            "empty"=> $empty,
                            "type" => "folder");
                push(@data, \%item);
            }
            # testea archivos, podría ser un symlink
            elsif (-f $current_path) {
                $entry =~ /\.(\w+)$/;
                my $ext = $1;
                my $id = $entry;
                $id =~ s/\./_/g;
                # se agrega sufijo _file a los archivos ya que puede ocurrir que existan
                # directorios y archivos con el mismo nombre
                my %item = ("name" => $entry,
                            "id"   => $id . "_file",
                            "size" => -s $current_path,
                            "path" => "$path/$entry",
                            "mime" => mime_types::ext_2_type($ext),
                            "ext"  => $ext,
                            "type" => "file");
                push(@data, \%item);
            }
        }
    }

    my $response;
    if (scalar @data) {
        $response->{'status'} = 1;
        $response->{'msg'} = lib_lang::get_message('list_tree_got_data');
        $response->{'data'} = \@data;
    } else {
        $response->{'status'} = 0;
        $response->{'msg'} = lib_lang::get_message('list_tree_no_data');
    }
    glib_html_03::print_json_result_hash($response);
}
