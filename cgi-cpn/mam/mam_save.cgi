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
# PROPOSITO.
# -----------
# Guardar relatos de MaM

use strict;
use utf8;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibsProntus = $Bin;
    unshift(@INC,$pathLibsProntus);
    $pathLibsProntus =~ s/\/[^\/]+$//;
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
use HTML::Entities;
use JSON;
use POSIX;
use Session;
use Time::Local;
use URI::Escape;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_encodes;
use lib_lang;
use lib_mam;
use lib_parser;
use lib_profile;
use lib_prontus;
use lib_tags;
use lib_tax;
use lib_urlf5;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();

    # Rescatar parametros recibidos.
    glib_cgi_05::new();

    # cargar configuracion de prontus
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }
    # validar usuario
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(0);
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    # validar permisos
    if (!lib_profile::check_profile_access('art_publish')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    my %data;
    $data{'mam_ts'} = glib_cgi_05::param('_ts');
    $data{'mam_id'} = glib_cgi_05::param('id') || '';
    $data{'mam_id'} =~ s/[^\d]//g;
    $data{'mam_date'} = glib_cgi_05::param('date') || '';
    $data{'mam_time'} = glib_cgi_05::param('time') || '';
    $data{'mam_txt'} = glib_cgi_05::param('txt') || '';
    $data{'mam_title'} = glib_cgi_05::param('title') || '';
    $data{'mam_type'} = glib_cgi_05::param('type') || '';
    $data{'mam_img'} = glib_cgi_05::param('img') || '';
    $data{'mam_width'} = glib_cgi_05::param('img_w') || '';
    $data{'mam_height'} = glib_cgi_05::param('img_h') || '';
    $data{'mam_epoch'} = time;

    # Para la fecha de publicación
    my @fecha = gmtime($data{'mam_epoch'});
    $data{'pubDate'} = POSIX::strftime("%a, %e %b %Y %H:%M:%S GMT", @fecha);

    # Para la fechahorap
    @fecha = localtime($data{'mam_epoch'});
    $data{'fechahorap'} = POSIX::strftime("%Y/%m/%e %H:%M:%S", @fecha);

    # Se validan los datos
    my $msg = &validate_save(\%data);
    if ($msg ne '') {
        glib_html_03::print_json_result(0, lib_lang::get_message($msg));
    }

    my $res = &guardar_registro(\%data);
    if ($res) {
        my $artic = Artic->new('prontus_id'         => $prontus_varglb::PRONTUS_ID,
                               'public_server_name' => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
                               'cpan_server_name'   => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
                               'document_root'      => $prontus_varglb::DIR_SERVER,
                               'ts'                 => $data{'mam_ts'},
                               'no_check_dirs'      => 1)
                                || glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR));
        # Se regeneran las paginas de salida
        lib_mam::regeneraVistas($artic);

        my %result = ('status' => 1, 'id' => $data{'mam_id'}, 'msg' => lib_lang::get_message('mam_save_ok') );
        glib_html_03::print_json_result_hash(\%result);
    } else {
        glib_html_03::print_json_result(0, lib_lang::get_message('mam_error_save'));
    }
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# ---------------------------------------------------------------
sub validate_save {
    my %data = %{$_[0]};
    # Valida los datos recibidos
    if ($data{'mam_ts'} !~ /^\d{14}$/) {
        return 'global_invalid_article';
    }

    if ($data{'mam_minuto'} =~ /[^\d]/) {
        return 'mam_minute_only_numbers';
    }

    # Se valida la Fecha
    if (lib_mam::validaFecha($data{'mam_date'}) eq '0') {
        return 'mam_invalid_date';
    }

    # Se valida la Hora
    if (lib_mam::validaHoralarge($data{'mam_time'}) eq '0') {
        return 'mam_invalidad_time';
    }

    return '';
}

# ---------------------------------------------------------------
sub guardar_registro {
    my %data = %{$_[0]};

    my $json_dst = &get_file_dst(\%data);
    my $json_data = JSON::encode_json(\%data);
    utf8::decode($json_data);

    # Se guarda el relato
    glib_fildir_03::write_file($json_dst, $json_data);

    # Se actualiza el indice
    if (-f $json_dst) {
        my $mam_dir = lib_mam::getPathMaM($data{'mam_ts'});
        &update_index($mam_dir, $data{'mam_id'}, $data{'mam_epoch'}, $data{'mam_type'});
        return 1;
    }else {
        return 0;
    }
}

# Actualiza el indice de relatos index.json
sub update_index {
    my ($mam_dir, $id, $epoch, $type) = @_;
    my $indiceRelatosPath = $mam_dir. "/$prontus_varglb::INDEX_MAM";
    my $buffer_index = glib_fildir_03::read_file_bin($indiceRelatosPath);

    if ($buffer_index ne '') {
        my $hash = eval { JSON::decode_json($buffer_index) };
        if ($@) {
            lib_stdlog::print_err(lib_lang::get_interpolated_message('global_json_file_decode_error', $@, $indiceRelatosPath, $buffer_index), "\n");
        } else {
            $hash->{'mam'}->{$id} = $epoch;
            $hash->{'update'} = $epoch;
            $hash->{'type'} = $type;
            $hash->{'total'} = scalar keys %{$hash->{'mam'}};
            my $json_data = JSON::encode_json($hash);
            utf8::decode($json_data);
            glib_fildir_03::write_file($indiceRelatosPath, $json_data);
        }
    } else {
        # json no existe
        my %data = ('mam' => { $id => time}, 'total' => 1, 'update' => time);
        my $json_data = JSON::encode_json(\%data);
        utf8::decode($json_data);
        glib_fildir_03::write_file($indiceRelatosPath, $json_data);
    }
}

# determina archivo de destino y crea directorios asociados
sub get_file_dst {
    my $data = $_[0];
    my $mam_dir = lib_mam::getPathMaM($data->{'mam_ts'});
    # si no se pudo crear el directorio termina el proceso
    glib_html_03::print_json_result(0, lib_lang::get_message('mam_error_save')) if ($mam_dir eq '');

    if (!$data->{'mam_id'}) {
        $data->{'mam_id'} = &get_new_mam_id($mam_dir);
    }

    my $json_dst = "$mam_dir/$data->{'mam_id'}.json";
    return $json_dst;
}

# Obtiene nuevo id, el cual sera el del ultimo + 1.
sub get_new_mam_id {
    my $mam_dir = $_[0];
    my @lisdir = glib_fildir_03::lee_dir($mam_dir);

    # obtiene la lista de <i>.json y extrae solo los ids
    my $id = 0;
    foreach my $entry (@lisdir) {
        next if ($entry !~ /^(\d+)\.json$/);
        $id = $1 if ($1 > $id);
    }

    # retorna el mayor + 1
    return $id + 1;
}
