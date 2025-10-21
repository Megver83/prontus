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
# Escribir a disco un buffer dado correspondiente a un archivo dado con path completo absoluto.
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
use glib_hrfec_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_edit;
use lib_lang;
use lib_profile;
use lib_prontus;
use lib_users;
use lib_utils;
use lib_waitlock;
use prontus_auth;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# ------
main:{
    lib_utils::setUp();
    glib_cgi_05::new();

    # Carga variables de configuracion.
    my %FORM;
    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');

    my $msg_load = lib_utils::load_config_by_id($FORM{'_prontus_id'});
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    if (!lib_profile::check_profile_access('editor')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    $FORM{'path_file'} = glib_cgi_05::param('_path_file');
    $FORM{'curr_dir'} = glib_cgi_05::param('_curr_dir');
    $FORM{'curr_dir'} =~ s/\/$//; # borra ultimo slash si es que viene.
    $FORM{'type_item'} = glib_cgi_05::param('type_item');

    my $item_borrar;
    if($FORM{'type_item'} eq 'file') {
        $item_borrar = $FORM{'path_file'};
    } elsif($FORM{'type_item'} eq 'dir') {
        $item_borrar = $FORM{'curr_dir'};
    }

    # validamos que el directorio o archivo este en rutas permitidas
    if (  substr($item_borrar, 0, 1) eq '.'
       || substr($item_borrar, 0, 1) ne '/'
       || substr($item_borrar, 0, 5) eq '/cgi-'
       || substr($item_borrar, 0, 7) eq '/wizard'
       || $item_borrar =~ /prontus_edit|data|recordarpass/
       || $item_borrar =~ /^\/(cpan|prontus\/cpan|prontus\/front)/
       || $item_borrar =~ /\/cpan\/fid$/
       ) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message("edit_borrar_deleting_error", $item_borrar));
    }

    # Seccion para borrar un determinado archivo
    if($FORM{'type_item'} eq 'file') {

        # Validaciones generales
        my $curr_dir_dummy = "$prontus_varglb::DIR_SERVER$FORM{'path_file'}";
        $curr_dir_dummy =~ s/^(.*?)\/[^\/]+$/$1/;
        my $msgdir = lib_edit::valida_dirs($curr_dir_dummy, $FORM{'path_file'});
        if($msgdir) {
            glib_html_03::print_json_result(0, $msgdir);
        }

        my $file2remove = "$prontus_varglb::DIR_SERVER$FORM{'path_file'}";
        if ( (!(-f $file2remove)) || ($file2remove =~ /\.\./) ) {
            glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_file'));
        }
        lib_stdlog::print_err(lib_lang::get_interpolated_message('edit_borrar_file_deleting', $file2remove)."\n");
        unlink $file2remove;
        lib_utils::write_log(lib_lang::get_message('global_label_delete'), lib_lang::get_message('edit_global_editor'), lib_lang::get_interpolated_message('edit_borrar_file', $FORM{'path_file'}));
        glib_html_03::print_json_result(1, lib_lang::get_message("edit_borrar_file_deleted"));

    # Seccion para borrar directorio
    } elsif($FORM{'type_item'} eq 'dir') {

        # Validaciones generales
        my $msgdir = lib_edit::valida_dirs("$prontus_varglb::DIR_SERVER$FORM{'curr_dir'}", '');
        if($msgdir) {
            glib_html_03::print_json_result(0, $msgdir);
        }

        my $dir2remove = "$prontus_varglb::DIR_SERVER$FORM{'curr_dir'}";
        if ( (!(-d $dir2remove)) || ($dir2remove =~ /\.\./) ) {
            glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_dir'));
        }
        if(! lib_edit::is_empty_dir($dir2remove)) {
            glib_html_03::print_json_result(0, lib_lang::get_message("edit_borrar_dir_not_empty"));
        }
        lib_stdlog::print_err("Deleting dir... $dir2remove\n");
        if(rmdir $dir2remove) {
            lib_utils::write_log(lib_lang::get_message('global_label_delete'), lib_lang::get_message('edit_global_editor'), lib_lang::get_interpolated_message('edit_borrar_dir', $FORM{'curr_dir'}));
            glib_html_03::print_json_result(1, lib_lang::get_message("edit_borrar_dir_deleted"));
        } else {
            lib_stdlog::print_err(lib_lang::get_interpolated_message("edit_borrar_dir_delete_error", $dir2remove)."\n$!");
            glib_html_03::print_json_result(0, lib_lang::get_message("edit_borrar_dir_delete_error_public"));
        }

    # En el caso que no se haya especificado un tipo
    } else {
        glib_html_03::print_json_result(0, lib_lang::get_message("edit_global_file_not_specified"));
    }
}
