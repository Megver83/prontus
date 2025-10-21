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
# Manejar la funcionalidad de regeneración de artículos y portadas.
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
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_helper;
use lib_lang;
use lib_parser;
use lib_profile;
use lib_prontus;
use lib_tax;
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

    if (!lib_profile::check_profile_access('maintenance')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
    }

    my ($bd, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (! ref($bd)) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_err_bd);
    }

    # Generar pagina final
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_regen.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    # Se parsean las marcas para la configuracion avanzada de la regeneracion de articulos
    $pagina = &parseRegen($pagina, $bd);

    my %art_tipos = lib_helper::get_valid_art_types();

    # Generar combo con tipos de articulos
    if ($pagina =~ /<!--FID-SELECT-->(.*?)<!--\/FID-SELECT-->/s) {
        my $combo_tipos = lib_prontus::generar_select_fids(\%art_tipos,$1);

        $pagina =~ s/<!--FID-SELECT-->.*?<!--\/FID-SELECT-->/$combo_tipos/sg;
        $pagina =~ s/<!--FID-INPUT-->.*?<!--\/FID-INPUT-->//sg;
    }

    lib_utils::print_html($pagina);
}

sub parseRegen {
    my ($pagina, $bd) = @_;

    # Se muestran solo los que estan configurados
    my @fidlist;
    #forma nueva de generar los checkboxs de los fids
    foreach my $fid (sort keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}}) {
        my $label = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$fid}{'label'};
        push @fidlist, {label    => $label, value   => $fid, checked => 1};
    }

    # Para el regenerador de portadas
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTI_EDICION'} eq 'NO') {
        $pagina =~ s/<!--ADMIN_EDICIONES-->.*<!--\/ADMIN_EDICIONES-->//sg;
    } else {
        my $dir_edics = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_EDIC";
        my $html_ediciones = lib_prontus::get_html_ediciones($dir_edics);
        $pagina =~ s/<!--ADMIN_EDICIONES-->(.*?)<!--\/ADMIN_EDICIONES-->/$1/sg;
        $pagina =~ s/%%_edic%%/$html_ediciones/;
    }

    my $filas_tabla_checkbox_fids = glib_html_03::generar_filas_tabla_checkbox(\@fidlist, 'INPUT_FIDS_REGEN[]', 'regen');
    $pagina =~ s/%%filas_tabla_checkbox_fids%%/$filas_tabla_checkbox_fids/g;

    # MVS.
    my @mvlist;
    push @mvlist, {label => 'Vista Principal', value => '@normal', checked => 1};

    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        push @mvlist, {label    => $mv, value   => $mv, checked => 1};
    }

    my $filas_tabla_checkbox_mvs = glib_html_03::generar_filas_tabla_checkbox(\@mvlist, 'INPUT_MVS_REGEN[]', 'regen');
    $pagina =~ s/%%filas_tabla_checkbox_mvs%%/$filas_tabla_checkbox_mvs/g;

    # Listado de secciones.
    my %secciones = lib_tax::carga_hash_seccion($bd);
    my $secciones_list = '';
    foreach my $secc_id (sort keys %secciones) {
        $secciones_list .= "<option value=\"$secc_id\">$secciones{$secc_id}{'nombre'}</option>";
    }

    $pagina =~ s/%%secciones%%/$secciones_list/g;

    return $pagina;
}
