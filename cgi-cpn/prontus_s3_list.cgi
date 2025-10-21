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
# PROPOSITO .
# -----------
# Listar archivos pertenecientes a un Prontus en un almacenamiento S3
#
use strict;
use warnings;
use utf8;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibsProntus = $Bin;
    unshift(@INC, $pathLibsProntus);
    $pathLibsProntus =~ s/\/[^\/]+\/?$//;
    unshift(@INC,$pathLibsProntus);
}

##lib##
require HTTP::Headers;
use Net::Amazon::S3;
use JSON;
# Captura STDERR
use lib_stdlog;
&lib_stdlog::set_stdlog();
use prontus_varglb; &prontus_varglb::init();
use mime_types;
use glib_fildir_03;
use glib_html_03;
use lib_prontus;
use lib_s3;
use lib_profile;
use glib_cgi_05;
##/lib##

main: {
    lib_utils::setUp();

    # Rescatar parametros recibidos.
    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    if (!lib_s3::check_config_s3()) {
        glib_html_03::print_json_result(0, lib_lang::get_message("s3_disabled"));
    }

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    if (!lib_profile::check_profile_access('s3_explorer')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_function_unavailable'));
    }

    my ($result, $msg_err) = lib_prontus::get_url("https://".$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'S3_ENDPOINT'}, 10);
    if ($msg_err) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('s3_error_connecting', $msg_err));
    }

    my $path = glib_cgi_05::param('path') || '';
    # elimina caracteres no válidos
    $path =~ s/[^\w\-\.\/]+//g;
    # elimina dobles /
    $path =~ s|/+|/|g;

    my $reload = glib_cgi_05::param('reload') || '';

    my $dir_cache  = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID$prontus_varglb::DIR_CPAN_DATA/s3";
    glib_fildir_03::check_dir($dir_cache);

    my $json_cache = "$dir_cache/bucket.json";

    my $S3_FileSystem = {};
    # archivo tiene mas de 10 minutos, descargamos datos actualizados
    if (!-s $json_cache || $reload || (stat($json_cache))[9] < (time - 600)) {
        lib_s3::connect_s3();
        my $bucket = lib_s3::connect_bucket();

        my $total_size = 0;
        my @s3_files = lib_s3::list_files_pattern($bucket, $prontus_varglb::PRONTUS_ID);
        foreach my $remote (@s3_files) {
            my @splitted = split('/', $remote->key);
            my $temp = $S3_FileSystem;

            for (my $i = 0; $i <= $#splitted; $i++) {
                # el ultimo item siempre es un archivo
                if ($i == $#splitted) {
                    $temp->{$splitted[$i]} = {'size' => $remote->size, 'path' => '/' .$remote->key};
                } else {
                    $temp->{$splitted[$i]}->{'folders'} = {} if (!defined $temp->{$splitted[$i]}->{'folders'});
                    $temp->{$splitted[$i]}->{'files'} = {} if (!defined $temp->{$splitted[$i]}->{'files'});
                    # si es el penultimo item del arreglo, el siguiente es un archivo que hay que agregar
                    if ($i == ($#splitted - 1)) {
                        $temp = $temp->{$splitted[$i]}->{'files'};
                    } else {
                        $temp = $temp->{$splitted[$i]}->{'folders'};
                    }
                }
            }
        }
        my $buffer = JSON::encode_json($S3_FileSystem);
        glib_fildir_03::write_file($json_cache, $buffer);
    } else {
        my $buffer = glib_fildir_03::read_file_bin($json_cache);
        eval { $S3_FileSystem = JSON::decode_json($buffer); };
    }

    my @splitted = split('/', $path);
    my $temp = $S3_FileSystem;

    for (my $i = 0; $i <= $#splitted; $i++) {
        # el ultimo item siempre es un archivo
        if ($i == $#splitted && defined($temp->{$splitted[$i]})) {
            my $response;
            $response->{'status'} = 1;
            $response->{'msg'} = lib_lang::get_message('s3_list_data_obtained');
            $response->{'data'} = ();

            foreach my $key (keys %{$temp->{$splitted[$i]}->{'folders'}}) {
                my %item = ("name" => $key,
                            "id"   => $key,
                            "type" => "folder");
                push( @{$response->{'data'}}, \%item);
            }
            foreach my $key (keys %{$temp->{$splitted[$i]}->{'files'}}) {
                $key =~ /\.(\w+)$/;
                my $ext = $1;
                my $id = $key;
                $id =~ s/\./_/g;
                # se agrega sufijo _file a los archivos ya que puede ocurrir que existan
                # directorios y archivos con el mismo nombre
                my %item = ("name" => $key,
                            "id"   => $id . "_file",
                            "size" => $temp->{$splitted[$i]}->{'files'}->{$key}->{'size'},
                            "path" => $temp->{$splitted[$i]}->{'files'}->{$key}->{'path'},
                            "mime" => mime_types::ext_2_type($ext),
                            "ext"  => $ext,
                            "type" => "file");
                push( @{$response->{'data'}}, \%item);
            }

            glib_html_03::print_json_result_hash($response);

        } elsif (defined($temp->{$splitted[$i]})) {
            $temp = $temp->{$splitted[$i]}->{'folders'};
        } else {
            glib_html_03::print_json_result(0, lib_lang::get_message("s3_list_route_not_found"));
        }
    }
}
