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

    my %FORM;
    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');
    # Carga variables de configuracion.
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

    $FORM{'action'} = glib_cgi_05::param('action');
    $FORM{'NOM_NEW_FILE'} = glib_cgi_05::param('nom_new_file');

    # Validaciones generales
    my $path_file = $FORM{'NOM_NEW_FILE'};
    $path_file = $FORM{'path_file'} if ($FORM{'action'} eq 'save');
    my $msgdir = lib_edit::valida_dirs("$prontus_varglb::DIR_SERVER$FORM{'curr_dir'}", "$FORM{'curr_dir'}/$path_file");
    if($msgdir) {
        glib_html_03::print_json_result(0, $msgdir);
    };

    my $name = $FORM{'NOM_NEW_FILE'};
    my $dir = "$prontus_varglb::DIR_SERVER$FORM{'curr_dir'}";
    my $path_new_file = "$prontus_varglb::DIR_SERVER$FORM{'curr_dir'}/$FORM{'NOM_NEW_FILE'}";
    my $path_orig_file = "$prontus_varglb::DIR_SERVER$FORM{'path_file'}";

    # Si comienza con punto, no se puede crear
    if($FORM{'NOM_NEW_FILE'} =~ /^\./) {
        glib_html_03::print_json_result(0, lib_lang::get_message("edit_global_error_dotfile"));
    }

    # Se chequea el nombre del nuevo archivo
    if (! lib_edit::check_name($FORM{'NOM_NEW_FILE'})) {
        glib_html_03::print_json_result(0, lib_lang::get_message("edit_global_error_invalid_name"));
    }

    # Se chequea existencia del archivo
    if (-f $path_new_file) {
        glib_html_03::print_json_result(0, lib_lang::get_message("edit_global_error_filename_exists"));

    } elsif (-d $path_new_file) {
        glib_html_03::print_json_result(0, lib_lang::get_message("edit_global_error_dirname_exists"));
    }

    # Se chequea existencia del archivo de origen
    if (! -f $path_orig_file) {
        glib_html_03::print_json_result(0, lib_lang::get_message("edit_global_error_origin_file_missing"));
    }

    # Se procede con la copia
    lib_stdlog::print_err("copying $path_orig_file to $path_new_file");
    unless( File::Copy::copy($path_orig_file, $path_new_file)) {
        glib_html_03::print_json_result(0, lib_lang::get_message('edit_copy_error_file_copying'));
    }

    lib_utils::write_log(lib_lang::get_message('edit_copy_label'), lib_lang::get_message('edit_global_editor'), lib_lang::get_interpolated_message("edit_copy_from_to", "$FORM{'curr_dir'}/$FORM{'NOM_NEW_FILE'}", $FORM{'path_file'}));

    # Si todo sale bien, se imprime respuesta
    glib_html_03::print_json_result(1, lib_lang::get_message("edit_copy_file_copied"));
}
