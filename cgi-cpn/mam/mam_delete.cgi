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
# Borra relatos de MaM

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
    $data{'ts'} = glib_cgi_05::param('_ts');
    $data{'id'} = glib_cgi_05::param('id');
    $data{'id'} =~ s/[^\d]//g;

    # Se validan los datos
    my $msg = &validate_delete(\%data);
    if ($msg ne '') {
        glib_html_03::print_json_result(0, $msg);
    }

    # Elimina reg.
    my $mam_dir = lib_mam::getPathMaM($data{'ts'}, 1);
    my $json_dst = "$mam_dir/$data{'id'}.json";

    if (-f $json_dst) {
        my $ret = unlink $json_dst;
        if ($ret) {
            my $indiceRelatosPath = &delete_from_index($mam_dir, $data{'id'});
        } else {
            glib_html_03::print_json_result(0, lib_lang::get_message('mam_error_delete'));
        }
    } else {
        glib_html_03::print_json_result(0, lib_lang::get_message('mam_error_delete_not_found'));
    }

    # Se regeneran las paginas de salida
    my $artic = Artic->new('prontus_id'         => $prontus_varglb::PRONTUS_ID,
                           'public_server_name' => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
                           'cpan_server_name'   => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
                           'document_root'      => $prontus_varglb::DIR_SERVER,
                           'ts'                 => $data{'ts'},
                           'no_check_dirs'      => 1)
                           || glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('global_error_artic_init',$Artic::ERR));
    # Se regeneran las paginas de salida
    lib_mam::regeneraVistas($artic);

    glib_html_03::print_json_result(1, lib_lang::get_message('mam_delete_ok'));
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# ---------------------------------------------------------------

# Actualiza el indice de relatos index.json
sub delete_from_index {
    my ($mam_dir, $id) = @_;
    my $indiceRelatosPath = $mam_dir. "/$prontus_varglb::INDEX_MAM";
    my $buffer_index = glib_fildir_03::read_file_bin($indiceRelatosPath);

    if ($buffer_index ne '') {
        my $hash = eval { JSON::decode_json($buffer_index) };
        if ($@) {
            lib_stdlog::print_err(lib_lang::get_interpolated_message('global_json_file_decode_error', $@, $indiceRelatosPath, $buffer_index), "\n");
        } else {
            delete $hash->{'mam'}->{$id};
            $hash->{'update'} = time;
            $hash->{'total'} = scalar keys %{$hash->{'mam'}};
            my $json_data = JSON::encode_json($hash);
            utf8::decode($json_data);
            glib_fildir_03::write_file($indiceRelatosPath, $json_data);
        }
    }
}

# Valida los datos recibidos
sub validate_delete {
    my %data = %{$_[0]};

    if ($data{'ts'} !~ /^\d{14}$/) {
        return lib_lang::get_message('global_invalid_article');
    }

    if ($data{'id'} !~ /^\d+$/) {
        return lib_lang::get_message('mam_error_invalid_id');
    }

    return '';
}
