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
    unshift(@INC, $pathLibsProntus);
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
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_profile;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

our %FORM = ();

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();
    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');
    $FORM{'accion'} = glib_cgi_05::param('accion');
    $FORM{'fid_nombre'} = glib_cgi_05::param('fid_nombre');
    $FORM{'fid_archivo'} = glib_cgi_05::param('fid_archivo');
    $FORM{'fid_plantilla'} = glib_cgi_05::param('fid_plantilla');
    $FORM{'fid_no_editable'} = 0; # Dejar no editable si se hacen ediciones manuales.
    if (glib_cgi_05::param('fid_no_editable')) {
        $FORM{'fid_no_editable'} = glib_cgi_05::param('fid_no_editable');
    }
    # Ajustar nombre del fid.
    if ($FORM{'fid_archivo'} ne '' && substr($FORM{'fid_archivo'}, 0, 4) ne 'fid_') {
        $FORM{'fid_archivo'} = "fid_$FORM{'fid_archivo'}";
    }

    #lib_stdlog::print_err($FORM{'fid_archivo'} . "\n");

    my $msg_load = lib_utils::load_config_by_id($FORM{'_prontus_id'});

    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # user check
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    if (!lib_profile::check_profile_access('fid_editor')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    &validate_form();

    # Si eligen crear plantilla nueva, debemos guardar un nombre válido de archivo.
    if ($FORM{'fid_plantilla'} eq '_nueva_') {
        $FORM{'fid_plantilla'} = &procesar_plantilla_nueva($FORM{'fid_archivo'});
    }

    if ($FORM{'accion'} eq 'guardar') {
        my $msg = &add_to_cfg($FORM{'fid_nombre'}, $FORM{'fid_archivo'}, $FORM{'fid_plantilla'});

        if ($msg ne '') {
            glib_html_03::print_json_result(0, $msg);
        } else {
            &create_json();
            glib_html_03::print_json_result_hash({'status'=>1, 'msg'=>$msg, 'plantilla'=>$FORM{'fid_plantilla'}});
        }
    } elsif ($FORM{'accion'} eq 'actualizar') {
        if ($FORM{'fid_no_editable'} == 1) { # si marcaron el FID como no editable, guardo el json y refresco la vista.
            &update_json();
            glib_html_03::print_json_result_hash({'status'=>1, 'msg'=>'ok', 'plantilla'=>$FORM{'fid_plantilla'}, 'refresh' => 1});
        }

        # si ya no esta en el cfg no importa porque se agregará
        &del_from_cfg($FORM{'fid_archivo'});

        my $msg = &add_to_cfg($FORM{'fid_nombre'}, $FORM{'fid_archivo'}, $FORM{'fid_plantilla'});
        if ($msg ne '') {
            glib_html_03::print_json_result(0, $msg);
        } else {
            &update_json();
            glib_html_03::print_json_result_hash({'status'=>1, 'msg'=>$msg, 'plantilla'=>$FORM{'fid_plantilla'}});
        }
    } elsif ($FORM{'accion'} eq 'borrar') {
        # si ya no esta en el cfg no importa porque se esta borrando
        &del_from_cfg($FORM{'fid_archivo'});

        &delete_files($FORM{'fid_archivo'});
        glib_html_03::print_json_result(1, '');
    }
}

sub validate_form {
    if ($FORM{'accion'} ne 'borrar' && $FORM{'fid_nombre'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message('fid_guardar_error_fid_required'));
    }

    if ($FORM{'fid_archivo'} !~ /^[a-zA-Z0-9_]+$/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('fid_guardar_error_fid_invalid'));
    }

    if ($FORM{'accion'} ne 'borrar' && $FORM{'fid_plantilla'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message('fid_guardar_error_template_required'));
    }

}

sub add_to_cfg {
    my $nombre = $_[0];
    my $fid = $_[1];
    my $plt = $_[2];
    my $nomcfg = $prontus_varglb::PRONTUS_ID . '-art.cfg';
    my $cfg_buffer = glib_fildir_03::read_file("$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/$nomcfg");

    # Si no existe se agrega.
    if (!&check_if_exist($fid, $cfg_buffer)) {
        $cfg_buffer .= "FORM_PLTS = '$fid:$nombre($plt)()'\n";

        # Guardar respaldo del archivo.
        my $dir_backup = $prontus_varglb::DIR_SERVER . '/' . $prontus_varglb::PRONTUS_ID . '/cpan/_unused';
        glib_fildir_03::check_dir($dir_backup);

        File::Copy::copy("$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/$nomcfg", "$dir_backup/$prontus_varglb::PRONTUS_ID-art.bak");

        glib_fildir_03::write_file("$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/$nomcfg", $cfg_buffer);

        return '';
    } else {
        # ya existe.
        return lib_lang::get_message('fid_guardar_error_fid_exists');
    }
}

sub create_json {
    my @empty;
    my %config = (
        "name"      => $FORM{'fid_nombre'},
        "filename"  => $FORM{'fid_archivo'},
        "plt"       => $FORM{'fid_plantilla'},
        "panels"    => \@empty,
        "fields"    => \@empty
    );

    my $json_buffer = JSON::encode_json(\%config);
    utf8::decode($json_buffer);

    my $dir = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/fid/editor";
    my $filepath = "$dir/$FORM{'fid_archivo'}.json";

    glib_fildir_03::check_dir($dir);
    glib_fildir_03::write_file($filepath, $json_buffer);
}

sub update_json {
    my $dir = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/fid/editor";
    my $filepath = "$dir/$FORM{'fid_archivo'}.json";
    my $json_buffer = glib_fildir_03::read_file_bin($filepath);
    my $hashref = JSON::decode_json($json_buffer);

    $hashref->{'name'} = $FORM{'fid_nombre'};
    $hashref->{"plt"}  = $FORM{'fid_plantilla'};
    $hashref->{'fid_no_editable'} = $FORM{'fid_no_editable'};

    $json_buffer = JSON::encode_json($hashref);
    utf8::decode($json_buffer);

    glib_fildir_03::write_file($filepath, $json_buffer);
}

sub del_from_cfg {
    my $fid = $_[0];
    my $nomcfg = $prontus_varglb::PRONTUS_ID . '-art.cfg';
    my $cfg_buffer = glib_fildir_03::read_file("$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/$nomcfg");

    return lib_lang::get_message('fid_guardar_error_fid_unspecified') if (!$fid);

    # Si existe se borra.
    if (&check_if_exist($fid, $cfg_buffer)) {
        my $new_cfg;

        while ($cfg_buffer =~ /(.*?)\n/g) {
            my $linea = $1;

            next if ($linea =~ /^FORM_PLTS = '$fid\:/s);

            $new_cfg .= "$linea\n";
        }

        # Guardar respaldo del archivo.
        my $dir_backup = $prontus_varglb::DIR_SERVER . '/' . $prontus_varglb::PRONTUS_ID . '/cpan/_unused';
        glib_fildir_03::check_dir($dir_backup);

        File::Copy::copy("$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/$nomcfg", "$dir_backup/$prontus_varglb::PRONTUS_ID-art.bak");
        glib_fildir_03::write_file("$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/$nomcfg", $new_cfg);

        return '';
    } else {
        return lib_lang::get_message('fid_guardar_error_fid_missing');
    }
}

sub delete_files {
    my $fid = $_[0];
    # Borrar json
    # Borrar archivos.

    my $dir = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/fid/editor";
    my $filepath = "$dir/$fid.json";

    unlink $filepath;

    my $dir_fids = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/fid";
    my $dir_macros = "$dir_fids/macros/$fid"; # directorio especial, con el nombre del fid, para guardar las macros generadas.
    my $file_fid = "$dir_fids/$fid.html";

    unlink $file_fid;

    if (-d $dir_macros) {
        unlink (glob("$dir_macros/*"));
        rmdir($dir_macros);
    }
}

# Devuelve un nombre de archivo válido para un fid al que le asignamos plantilla nueva.
# parámetros:
# 0: string, nombre del fid.
sub procesar_plantilla_nueva {
    my $fid = shift;
    my $ext = '.html';
    $fid =~ /fid_(.*)/; # asumimos un nombre como fid_algo
    my $nombre_plt = "plt_$1"; # creamos una plantilla plt_algo

    # Revisamos si el archivo de plantilla con ese nombre ya existe.
    # En ese caso, creamos una variante con cuatro números arbitrarios.
    while (-e "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/plantillas/artic/fecha/pags/$nombre_plt$ext") {
        my @ints = 0..9;
        my $random_int_str = &generate_random_int_str(4);
        $nombre_plt .= "_$random_int_str";
    }

    # creamos la plantilla nueva usando un template.
    my $path_origen = "$prontus_varglb::DIR_SERVER/prontus/cpan/plantillas/fid/macros_plantillas/plt_base.html";
    my $template_nueva_plt = glib_fildir_03::read_file($path_origen);
    my $path_destino = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/plantillas/artic/fecha/pags";
    glib_fildir_03::write_file("$path_destino/$nombre_plt$ext", $template_nueva_plt);

    # creamos, vacías, las plantillas de multivista.
    foreach my $multivista (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        glib_fildir_03::check_dir("$path_destino-$multivista");
        glib_fildir_03::write_file("$path_destino-$multivista/$nombre_plt$ext", '<!-- plantilla generada dinámicamente con el editor de FIDs de Prontus CMS -->');
    }

    return "$nombre_plt$ext";
}

# Genera una string de largo $length con números aleatorios.
# param0: $length un entero.
sub generate_random_int_str {
    my $length = int shift;
    my @ints = 0..9;
    my $random_int_str = '';
    $random_int_str .= "$ints[rand @ints]" for 1..$length;
    return $random_int_str;
}

sub check_if_exist {
    my $fid = $_[0];
    my $cfg_buffer = $_[1];

    if ($cfg_buffer =~ /FORM_PLTS = '$fid:/g) {
        return 1;
    }

    return 0;
}
