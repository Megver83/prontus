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
# Presentar las opciones de configuración
# ---------------------------------------------------------------

# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
use utf8;
use strict;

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

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(1);

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('config')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
    }
    # Generar pagina final
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_conf_art.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    $pagina =~ s/%%users_id%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}/g;

    # Se parsean las vars de configuracion.
    # -art.cfg
    my $temp;

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ACTIVAR_FIDS_SIN_VISTA'} eq 'SI') {
        $pagina =~ s/%%activar_fids_sin_vista_si%%/ checked="checked"/g;
        $pagina =~ s/%%activar_fids_sin_vista_no%%//g;
    } else {
        $pagina =~ s/%%activar_fids_sin_vista_si%%//g;
        $pagina =~ s/%%activar_fids_sin_vista_no%%/ checked="checked"/g;
    }

    # Lee directorio de plantillas de artículo.
    my $dir_plt = $prontus_varglb::DIR_SERVER . '/' . $prontus_varglb::PRONTUS_ID . '/plantillas/artic/fecha/pags/';
    glib_fildir_03::check_dir($dir_plt);
    my @plts_listado = glib_fildir_03::lee_dir($dir_plt);

    my $buffer = '';
    $pagina =~ /<!--LOOP_FID_ITEM-->(.*?)<!--\/LOOP_FID_ITEM-->/s;
    my $loop = $1;

    my $cont = 1;
    my %fids_utilizados;
    my %hash_plantillas_helper; # usado para convertir un array de plantillas en hash y buscar fácilmente entre ellas.

    foreach my $fid (sort keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}}) {
        my $temp = $loop;
        $temp =~ s/%%num%%/$cont/g;
        $temp =~ s/%%archivofid%%/$fid/g;
        $temp =~ s/%%nombrefid%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$fid}{'label'}/g;

        if ($fid eq $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FID_DEFAULT'}) {
            my $input = '<input type="radio" name="form_plts_ini" value="' . $fid . '" checked="checked">';
            $temp =~ s/%%fid_default%%/$input/g;
        } else {
            my $input = '<input type="radio" name="form_plts_ini" value="' . $fid . '">';
            $temp =~ s/%%fid_default%%/$input/g;
        }

        if (defined $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FIDS_CONTENIDO'}{$fid}) {
            $temp =~ s/%%contenido_checked%%/checked/g;
        } else {
            $temp =~ s/%%contenido_checked%%//g;
        }

        if (defined $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FIDS_CALENDAR'}{$fid}) {
            $temp =~ s/%%calendar_checked%%/checked/g;
        } else {
            $temp =~ s/%%calendar_checked%%//g;
        }

        $fids_utilizados{$fid.'.html'} = 1;

        my $options_select = "";
        my %options_selected;
        my $num_options_selected = 0;

        %hash_plantillas_helper = map {$_ => 1 } @{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$fid}{'plt'}};
        foreach my $plt_file (sort @plts_listado) {
            if (substr($plt_file, 0, 1) ne '.' && $plt_file =~ /[\w\.\-]+\.\w+/ ) {
                if (exists($hash_plantillas_helper{$plt_file})) {
                    $options_select .= '<option value="' . $plt_file . '" selected="selected">' . $plt_file . '</option>';
                    $options_selected{$plt_file} = 1;
                    $num_options_selected++;
                } else {
                    $options_select .= '<option value="' . $plt_file . '">' . $plt_file . '</option>';
                }
            }
        }

        $temp =~ s/%%plantillasfid%%/$options_select/g;

        # Paralelas.
        $options_select = "";
        $num_options_selected = 0;
        %hash_plantillas_helper = ();
        %hash_plantillas_helper = map {$_ => 1 } @{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$fid}{'plt_paralela'}};
        foreach my $plt_file (sort @plts_listado) {
            if (substr($plt_file, 0, 1) ne '.' && $plt_file =~ /[\w\.\-]+\.\w+/ ) {
                next if ($options_selected{$plt_file});
                if (exists($hash_plantillas_helper{$plt_file})) {
                    $options_select .= '<option value="' . $plt_file . '" selected="selected">' . $plt_file . '</option>';
                    $num_options_selected++;
                } else {
                    $options_select .= '<option value="' . $plt_file . '">' . $plt_file . '</option>';
                }
            }
        }

        if ($num_options_selected gt 1) {
            $temp =~ s/%%multiple_pla%%/ multiple="multiple"/g;
            $temp =~ s/%%multiple_pla__img%%/men_of/g;
        } else {
            $temp =~ s/%%multiple_pla%%//g;
            $temp =~ s/%%multiple_pla_img%%/mas_of/g;
        }

        $temp =~ s/%%plantillasfid_pla%%/$options_select/g;

        $buffer = $buffer . $temp;
        $cont++;
    }

    $pagina =~ s/%%num_ultimo_fid%%/$cont/g;
    $pagina =~ s/<!--LOOP_FID_ITEM-->.*?<!--\/LOOP_FID_ITEM-->/$buffer/sg;

    # Armar select de fids, sin los fids que están siendo utilizados.
    $buffer = '';
    $pagina =~ /<!--LOOP_FIDS-->(.*?)<!--\/LOOP_FIDS-->/sg;
    $loop = $1;

    my $dir_fid = $prontus_varglb::DIR_SERVER . '/' . $prontus_varglb::PRONTUS_ID . '/cpan/fid/';
    glib_fildir_03::check_dir($dir_fid);
    my @fids_listado = glib_fildir_03::lee_dir($dir_fid);

    foreach my $fid_file (sort @fids_listado) {
        $temp = $loop;
        if ($fid_file =~ /(fid_[^\.]{1,60})\.html/) {
            my $fid_name = $1;

            if (!exists $fids_utilizados{$fid_file}) {
                $temp =~ s/%%valor%%/$fid_name/g;
                $temp =~ s/%%nombre%%/$fid_name/g;
                $buffer = $buffer . $temp;
            }
        }
    }

    # parsea los fids disponibles.
    $pagina =~ s/<!--LOOP_FIDS-->.*?<!--\/LOOP_FIDS-->/$buffer/sg;

    $buffer = '';
    $pagina =~ /<!--LOOP_PLTS-->(.*?)<!--\/LOOP_PLTS-->/sg;
    $loop = $1;

    foreach my $plt_file (sort @plts_listado) {
        $temp = $loop;

        if ($plt_file =~ /(.*?)\.(.*?)/ && $plt_file ne '.' && $plt_file ne '..') {
            $temp =~ s/%%valor%%/$plt_file/g;
            $temp =~ s/%%nombre%%/$plt_file/g;
            $buffer = $buffer . $temp;
        }
    }
    $pagina =~ s/<!--LOOP_PLTS-->.*?<!--\/LOOP_PLTS-->/$buffer/sg;

    lib_utils::print_html($pagina);
}
