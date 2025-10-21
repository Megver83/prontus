#!/usr/bin/perl

# ----------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ----------------------------------------------------------------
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
use glib_hrfec_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_ports;
use lib_profile;
use lib_prontus;
use lib_users;
use lib_utils;
use lib_waitlock;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();
    glib_cgi_05::new(); # Rescatar parametros recibidos

    my %FORM;
    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');
    my $msg_load = lib_utils::load_config_by_id($FORM{'_prontus_id'});
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Rescatar valores de campos fijos
    $FORM{'_edic'} = glib_cgi_05::param('_edic');# Campo hidden con el nombre de la edicion

    if ($FORM{'_edic'} !~ /^\d{4}_\d{2}_\d{2}_\d+$/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('edi_global_edi_invalid'));
    }

    # Valida conf. multi-ed
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTI_EDICION'} ne 'SI') {
        glib_html_03::print_json_result(0, lib_lang::get_message('edi_global_prontus_not_configured'));
    }

    # user check
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    if (!lib_profile::check_profile_access('edics')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    if ($FORM{'_edic'} ne '') {
        # Si esta es la actualmente vigente borrar tag refresh de index.html Y re-escribirlo
        if (lib_ports::verifica_ed_vigente($FORM{'_edic'}) eq 'SI') {
            my $homesitio = '<html><head><title>'.lib_lang::get_message('edi_global_no_edition').'</title></head><body>'.lib_lang::get_message('edi_global_no_edition').'</body></html>';
            my $path_homesitio = $prontus_varglb::DIR_SERVER . "/$prontus_varglb::PRONTUS_ID/$prontus_varglb::INDEX_SITIO";

            glib_fildir_03::write_file($path_homesitio, $homesitio);
            lib_prontus::purge_cache($path_homesitio);

            # Ademas escribe arch de texto con el nro de la ed. vigente
            glib_fildir_03::write_file("$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN_DATA'}/ed_vigente.txt", '');
        }

        # Borrar el directorio de la edicion
        my $dir_borrar = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_EDIC . "/$FORM{'_edic'}";

        glib_fildir_03::borra_dir($dir_borrar) if (-d $dir_borrar);
        lib_utils::write_log(lib_lang::get_message('global_label_delete'), lib_lang::get_message('edi_global_edit_homepages'), $dir_borrar);

        # Borra cache listas de articulo
        lib_ports::borrar_json_artic_pubs();

        lib_prontus::end_tasks();

        glib_html_03::print_json_result(1, lib_lang::get_message('edi_borrar_edi_deleted'));
    }

    glib_html_03::print_json_result(0, lib_lang::get_message('edi_global_unexpected_error'));

}
