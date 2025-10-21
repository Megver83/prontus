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
use lib_parser;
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
main: {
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

    $FORM{'action'} = glib_cgi_05::param('action');
    $FORM{'action'} = lc $FORM{'action'};
    $FORM{'NOM_NEW_FILE'} = glib_cgi_05::param('nom_new_file');

    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');

    # Validaciones generales
    my $path_file = $FORM{'NOM_NEW_FILE'};
    $path_file = $FORM{'path_file'} if ($FORM{'action'} eq 'Guardar');
    my $msgdir = lib_edit::valida_dirs("$prontus_varglb::DIR_SERVER$FORM{'curr_dir'}", "$FORM{'curr_dir'}/$path_file");
    if($msgdir) {
        glib_html_03::print_json_result(0, $msgdir);
    }

    # Para el caso de guardar archivo existente
    if ($FORM{'action'} eq 'save') {
        if ( (!(-f "$prontus_varglb::DIR_SERVER$FORM{'path_file'}")) || ($FORM{'path_file'} =~ /\.\./) ) {
            glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_file') . "[$FORM{'path_file'}]");
        };

        $FORM{'TEXT_FILE'} = glib_cgi_05::param('text_file');
        $FORM{'TEXT_FILE'} = lib_parser::ajusta_crlf($FORM{'TEXT_FILE'});

        glib_fildir_03::write_file("$prontus_varglb::DIR_SERVER$FORM{'path_file'}", $FORM{'TEXT_FILE'});
        lib_utils::write_log(lib_lang::get_message('global_save'), lib_lang::get_message('edit_global_editor'), "$prontus_varglb::DIR_SERVER$FORM{'path_file'}");

        glib_html_03::print_json_result(1, lib_lang::get_message("edit_guardar_file_saved"));

    # Para el caso de crear un nuevo archivo
    } elsif ($FORM{'action'} eq 'new') {

        my $name = $FORM{'NOM_NEW_FILE'};
        my $dir = "$prontus_varglb::DIR_SERVER$FORM{'curr_dir'}";
        my $path_new_file = "$dir/$name";

        # Si comienza con punto, no se puede crear
        if($FORM{'NOM_NEW_FILE'} =~ /^\./) {
            glib_html_03::print_json_result(0, lib_lang::get_message("edit_global_error_dotfile"));
        }

        # Se revisa que el nombre sea valido
        if(!lib_prontus::check_extension($FORM{'NOM_NEW_FILE'}, $lib_edit::EDIT_PERMITIDOS)) {
            my $edit_permitidos = $lib_edit::EDIT_PERMITIDOS;
            $edit_permitidos =~ s/,/, /g;
            glib_html_03::print_json_result(0, lib_lang::get_interpolated_message("edit_global_error_invalid_extension", $edit_permitidos));
        }

        # Se chequea el nombre del nuevo archivo
        if (! lib_edit::check_name($FORM{'NOM_NEW_FILE'})) {
            glib_html_03::print_json_result(0, lib_lang::get_message("edit_global_error_invalid_name"));
        }

        # Se chequea existencia del archivo
        $path_new_file = "$prontus_varglb::DIR_SERVER$FORM{'curr_dir'}/$FORM{'NOM_NEW_FILE'}";
        if (-f $path_new_file) {
            glib_html_03::print_json_result(0, lib_lang::get_message("edit_global_error_filename_exists"));

        } elsif (-d $path_new_file) {
            glib_html_03::print_json_result(0, lib_lang::get_message("edit_global_error_dirname_exists"));
        }

        $path_new_file = "$prontus_varglb::DIR_SERVER$FORM{'curr_dir'}/$FORM{'NOM_NEW_FILE'}";
        glib_fildir_03::write_file($path_new_file, lib_lang::get_message('edit_guardar_file_default_text'));

        #$path_new_file =~ s/$prontus_varglb::DIR_SERVER//;
        lib_utils::write_log(lib_lang::get_message('global_save_new'), lib_lang::get_message('edit_global_editor'), $path_new_file);
        glib_html_03::print_json_result(1, lib_lang::get_message("edit_guardar_file_created"));

    # Para el caso de crear un nuevo directorio
    } elsif ($FORM{'action'} eq 'makedir') {

        # Se chequea el nombre del nuevo archivo
        if (! lib_edit::check_name($FORM{'NOM_NEW_FILE'})) {
            glib_html_03::print_json_result(0, "El nombre no es válido");
        }

        # Se chequea existencia del archivo
        my $path_new_dir = "$prontus_varglb::DIR_SERVER$FORM{'curr_dir'}/$FORM{'NOM_NEW_FILE'}";
        if (-f $path_new_dir) {
            glib_html_03::print_json_result(0, lib_lang::get_message("edit_global_error_filename_exists"));

        } elsif (-d $path_new_dir) {
            glib_html_03::print_json_result(0, lib_lang::get_message("edit_global_error_dirname_exists"));
        }

        glib_fildir_03::check_dir($path_new_dir);
        lib_utils::write_log(lib_lang::get_message("global_save_newdir"), lib_lang::get_message("edit_global_editor"), $path_new_dir);
        glib_html_03::print_json_result(1, lib_lang::get_message("edit_global_error_dir_created"));

    } else {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message("edit_guardar_error_invalid_action", $FORM{'action'}));
    }
}
