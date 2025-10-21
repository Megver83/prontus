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
use URI::Escape;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_parser;
use lib_profile;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # valida el identificador de prontus
    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message('global_invalid_prontus_id'));
    }

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(1);
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    if (!lib_profile::check_profile_access('fid_editor')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
    }

    my $pagina = lib_utils::load_cpan_core_plt('core/prontus_fid_admin.html');
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    $pagina = &parse_fids($pagina);
    $pagina = &parse_artic_templates($pagina);
    $pagina = &parse_artic_macros($pagina);

    lib_utils::print_html($pagina);
}

sub parse_fids {
    my $pagina = $_[0];
    my @fids = &obtener_fids_json();

    if (scalar @fids == 0) {
        $pagina =~ s/<!--LOOP_FIDS-->.*?<!--\/LOOP_FIDS-->//sg;
        $pagina =~ s/<!--PLTS_MSG-->.*?<!--\/PLTS_MSG-->//sg;

        return $pagina;
    }

    if ($pagina =~ /<!--LOOP_FIDS-->(.*?)<!--\/LOOP_FIDS-->/s) {
        my $loop = $1;
        my $output;

        foreach my $fid (@fids) {
            my $tmp = $loop;
            $tmp =~ s/%%nombre%%/$fid->{'name'}/g;
            $tmp =~ s/%%archivo%%/$fid->{'filename'}/g;
            $output .= $tmp;
        }

        $pagina =~ s/<!--LOOP_FIDS-->.*?<!--\/LOOP_FIDS-->/$output/sg;
        $pagina =~ s/<!--PLTS_MSG-->.*?<!--\/PLTS_MSG-->//sg;
    }

    return $pagina;
}

sub parse_artic_macros {
    my $pagina = $_[0];
    my $dir_plt = $prontus_varglb::DIR_SERVER . '/' . $prontus_varglb::PRONTUS_ID . '/cpan/fid/macros';
    my @plts_listado = glob("$dir_plt/*");
    my ($loop, $temp, $buffer);

    $pagina =~ /<!--LOOP_MACROS-->(.*?)<!--\/LOOP_MACROS-->/s;
    $loop = $1;

    foreach my $plt_file (sort @plts_listado) {
        $plt_file =~ s/$dir_plt\///sg;
        $temp = $loop;

        if ($plt_file =~ /(.*?)\.(.*?)/ && $plt_file ne '.' && $plt_file ne '..') {
            $temp =~ s/%%macro_file%%/$plt_file/g;
            $buffer = $buffer . $temp;
        }
    }

    $pagina =~ s/<!--LOOP_MACROS-->.*?<!--\/LOOP_MACROS-->/$buffer/sg;
    return $pagina;
}

sub obtener_fids_json {
    my @fids;
    my $dir = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/fid/editor";

    if (-d $dir) {
        # siempre seran con extension .json... todo lo demas se ignora.
        my @fidlist = glob("$dir/*.json");

        foreach my $fidjson (@fidlist) {
            my $jsonBuffer = glib_fildir_03::read_file_bin($fidjson);
            my $jsonHashRef = JSON::decode_json($jsonBuffer);

            delete $jsonHashRef->{'panels'};
            delete $jsonHashRef->{'fields'};

            push @fids, $jsonHashRef if (! defined($jsonHashRef->{'fid_no_editable'}) || $jsonHashRef->{'fid_no_editable'} == 0);
        }
    }

    return @fids;
}

sub parse_artic_templates {
    my $pagina = $_[0];
    my $dir_plt = $prontus_varglb::DIR_SERVER . '/' . $prontus_varglb::PRONTUS_ID . '/plantillas/artic/fecha/pags/';
    my @plts_listado = glib_fildir_03::lee_dir($dir_plt);
    my ($loop, $temp, $buffer);

    $pagina =~ /<!--LOOP_PLTS-->(.*?)<!--\/LOOP_PLTS-->/s;
    $loop = $1;

    foreach my $plt_file (sort @plts_listado) {
        $temp = $loop;

        if ($plt_file =~ /(.*?)\.(.*?)/ && $plt_file ne '.' && $plt_file ne '..') {
            $temp =~ s/%%plantilla_file%%/$plt_file/g;
            $temp =~ s/%%plantilla_nombre%%/$plt_file/g;
            $buffer = $buffer . $temp;
        }
    }

    $pagina =~ s/<!--LOOP_PLTS-->.*?<!--\/LOOP_PLTS-->/$buffer/sg;
    return $pagina;
}
