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
# Permite subir un archivo usando POST en el editor de archivos de Prontus.
# El archivo se guarda en _curr_dir, con el nombre pasado en name_upload, y la extensión del archivo original.
# Parámetros:
# _prontus_id
# file_upload el archivo
# name_upload el nombre a asignarle al archivo, sin extensión. Opcional.
# _curr_dir el path (relativo) al directorio actual, el archivo se guardará ahí.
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
    my ($plantilla, $pagina, $lista, $aux, $text_file);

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

    $FORM{'curr_dir'} = glib_cgi_05::param('_curr_dir');
    $FORM{'curr_dir'} =~ s/\/$//; # borra ultimo slash si es que viene.

    $FORM{'file_upload'} = glib_cgi_05::param('file_upload');
    lib_stdlog::print_err("form file_upload: $FORM{'file_upload'}\n");
    $FORM{'real_file_upload'} = glib_cgi_05::real_paths('file_upload');
    lib_stdlog::print_err("form real_file_upload: $FORM{'real_file_upload'}\n");
    $FORM{'name_upload'} = glib_cgi_05::param('name_upload');
    if($FORM{'file_upload'} eq '' || $FORM{'real_file_upload'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message('edit_upload_error_file_not_received'));
    }

    # Se valida contra las extensiones de Prontus
    if(!lib_prontus::check_extension($FORM{'real_file_upload'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'UPLOADS_PERMITIDOS'})) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message("edit_global_error_invalid_extension", $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'UPLOADS_PERMITIDOS'}));
    }

    # Validaciones generales
    my $full_curr_dir = "$prontus_varglb::DIR_SERVER$FORM{'curr_dir'}";
    lib_stdlog::print_err("form full curr dir: $full_curr_dir\n");
    my $msgdir = lib_edit::valida_dirs($full_curr_dir, '');
    if($msgdir) {
        glib_html_03::print_json_result(0, $msgdir);
    }

    #  lib_stdlog::print_err("file_upload: $FORM{'file_upload'}\n");
    #  lib_stdlog::print_err("real_file_upload: $FORM{'real_file_upload'}\n");
    #  lib_stdlog::print_err("name_upload: $FORM{'name_upload'}\n");

    # Se revisa si viene o no un nombre para el archivo
    my $name_final = lib_edit::clearname($FORM{'real_file_upload'});
    if($FORM{'name_upload'} ne '') {

        # Se obtienen las extensiones de ambos archivos
        my $newext = lib_utils::get_file_extension($FORM{'real_file_upload'});
        my $ext2 = lib_utils::get_file_extension($FORM{'name_upload'});

        # El nombre no debe traer extension
        if($ext2 eq '') {
            $name_final = $FORM{'name_upload'} .'.'. $newext;

        # En el caso que el nombre si traiga la extension, debe ser igual a la extension original
        } elsif($newext eq $ext2) {
            $name_final = $FORM{'name_upload'};

        } else {
                glib_html_03::print_json_result(0, lib_lang::get_message("edit_upload_error_extension_changed"));
        }
    }

    # Se chequea el nombre del archivo
    if(! lib_edit::check_name($name_final)) {
        glib_html_03::print_json_result(0, lib_lang::get_message('edit_upload_error_filename_invalid_characters'));
    }

    # Si comienza con punto, no se puede crear
    if($name_final =~ /^\./) {
        glib_html_03::print_json_result(0, lib_lang::get_message("edit_global_error_dotfile"));
    }

    # Se chequea existencia de alguna carpeta
    if (-d $full_curr_dir.$name_final) {
        glib_html_03::print_json_result(0, lib_lang::get_message("edit_global_error_dirname_exists"));
    };

    # Se mueve el archivo al destino final
    lib_stdlog::print_err("Moviendo $FORM{'file_upload'} a $full_curr_dir/$name_final");
    if(File::Copy::move($FORM{'file_upload'}, "$full_curr_dir/$name_final")) {
        lib_utils::write_log(lib_lang::get_message("edit_upload_label"), lib_lang::get_message("edit_global_editor"), "$full_curr_dir/$name_final");
        glib_html_03::print_json_result(1, lib_lang::get_interpolated_message("edit_upload_file_uploaded", $name_final));
    } else {
        lib_stdlog::print_err(lib_lang::get_interpolated_message('edit_upload_error_uploading',  $FORM{'file_upload'}, "$full_curr_dir/$name_final", $!) ."\n");
        glib_html_03::print_json_result(0, lib_lang::get_message("edit_upload_error_uploading_public"));
    }
}
