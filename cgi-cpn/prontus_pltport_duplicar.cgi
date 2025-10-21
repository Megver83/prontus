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
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_profile;
use lib_prontus;
use lib_users;
use lib_utils;
use lib_waitlock;
use prontus_auth;
##/libs##

our %FORM = ();

main: {
    lib_utils::setUp();
    glib_cgi_05::new(); # Rescatar parametros recibidos

    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');
    $FORM{'port_duplicar_nombre'} = glib_cgi_05::param('port_duplicar_nombre');
    $FORM{'port_duplicar_nombre_descriptivo'} = glib_cgi_05::param('port_duplicar_nombre_descriptivo');
    $FORM{'port_duplicar'} = glib_cgi_05::param('port_duplicar');
    $FORM{'portada_base'} = glib_cgi_05::param('portada_base');
    $FORM{'copiar_contenido'} = glib_cgi_05::param('copiar_contenido');
    $FORM{'edicion_selecionada'} = glib_cgi_05::param('edicion_selecionada');
    $FORM{'validate'} = glib_cgi_05::param('validate');

    my $msg_load = lib_utils::load_config_by_id($FORM{'_prontus_id'});
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    # Permiso de acceso
    if (($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ADMIN_PORT'} ne 'SI') or !lib_profile::check_profile_access('pltport')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_function_unavailable'));
    }

    my $dir_port = $prontus_varglb::DIR_SERVER .$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'} .$prontus_varglb::DIR_EDIC .$prontus_varglb::DIR_NROEDIC .$prontus_varglb::DIR_PORT;
    my $origen = "$dir_port/$FORM{'port_duplicar'}";

    if (!(-f $origen)) {
        glib_html_03::print_json_result(0, lib_lang::get_message("pltport_global_invalid_template"));
    }

    if ($FORM{'port_duplicar_nombre'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message('pltport_duplicar_name_required'));
    }

    # Si el nombre nuevo no trae extension, poner la de la plt de origen.
    if ($FORM{'port_duplicar_nombre'} !~ /\.\w+$/) {
        my $extension_aux;
        $FORM{'port_duplicar'} =~ /(\.\w+)$/;
        $extension_aux = $1;
        $FORM{'port_duplicar_nombre'} = "$FORM{'port_duplicar_nombre'}$extension_aux";
    }

    # Se usa la misma validación que la lib_prontus.pm, para no inutilizar el Prontus
    if ($FORM{'port_duplicar_nombre'} !~ /^[a-z0-9_]+\.[a-z0-9_]+$/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('pltport_duplicar_new_name_invalid'));
    }

    # Copia template origen a destino
    my $destino = "$dir_port/$FORM{'port_duplicar_nombre'}";

    # Valida q no exista una portada con el mismo nombre.
    if (-f $destino) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message("pltport_duplicar_name_exists", $FORM{'port_duplicar_nombre'}));
    } else { # duplicar
        # Solo valida y sale.
        if ($FORM{'validate'} == 1) {
            glib_html_03::print_json_result(1, "");
        }

        if ($FORM{'copiar_contenido'} == 1) {
            # se definen paths en caso de que ambas sean base
            my $xml_path_origen = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . "$prontus_varglb::DIR_EDIC$prontus_varglb::DIR_BASEEDIC/xml/$FORM{'port_duplicar'}";
            my $xml_path_destino = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . "$prontus_varglb::DIR_EDIC$prontus_varglb::DIR_BASEEDIC/xml/$FORM{'port_duplicar_nombre'}";

            # si hay multiedicion debemos determinar si el origen es edicion o base
            if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTI_EDICION'} eq 'SI') {
                # determinar el xml de origen si es base o multiedicion
                my %base_ports = map {$_ => 1} @{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'BASE_PORTS'}};
                if (!defined($base_ports{$FORM{'port_duplicar'}})) {
                    # es multiedicion, usamos la edicion activa seleccionada
                    $xml_path_origen = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . "$prontus_varglb::DIR_EDIC/$FORM{'edicion_selecionada'}/xml/$FORM{'port_duplicar'}";
                }
                if ($FORM{'portada_base'} != 1) {
                    $xml_path_destino = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . "$prontus_varglb::DIR_EDIC/$FORM{'edicion_selecionada'}/xml/$FORM{'port_duplicar_nombre'}";
                }
            }

            $xml_path_origen =~ s/html$/xml/;
            $xml_path_destino =~ s/html$/xml/;

            # si existe el archivo de origen se copia, sino se omite
            if (-s $xml_path_origen) {
                File::Copy::copy($xml_path_origen, $xml_path_destino) or lib_stdlog::print_err(lib_lang::get_interpolated_message("pltport_duplicar_error_copying", $!));
            }
        }

        glib_fildir_03::check_dir($dir_port);
        File::Copy::copy($origen, $destino);

        if (-f $destino) { # verifica q se haya grabado la nueva plantilla
            &update_cfg_duplicate();

            # Duplica vistas
            foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
                my $origen_mv = "$dir_port-$mv/$FORM{'port_duplicar'}";
                my $destino_mv = "$dir_port-$mv/$FORM{'port_duplicar_nombre'}";

                glib_fildir_03::check_dir("$dir_port-$mv");
                File::Copy::copy($origen_mv, $destino_mv);
            }

            lib_utils::write_log('Duplicar', lib_lang::get_message('global_port_label'), $FORM{'port_duplicar'} . ' -> '. $destino);
            glib_html_03::print_json_result(1, lib_lang::get_interpolated_message("pltport_duplicar_template_copied", $FORM{'port_duplicar_nombre'}));
        } else {
            glib_html_03::print_json_result(0, lib_lang::get_interpolated_message("pltport_duplicar_template_not_copied", $FORM{'port_duplicar_nombre'}));
            unlink $destino; # borra por si quedo con largo cero.
        }
    }
}

sub update_cfg_duplicate {
    my $nomcfg = "$prontus_varglb::PRONTUS_ID.cfg";
    my $buffer = glib_fildir_03::read_file("$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/$nomcfg");

    # Guardamos también el nombre descriptivo.
    # Si no lo han especificado en el form, usamos el nombre del archivo de la plantilla.
    if ($FORM{'port_duplicar_nombre_descriptivo'} eq '') {
        $FORM{'port_duplicar_nombre_descriptivo'} = $FORM{'port_duplicar_nombre'};
    }

    # Respalda antes de aplicar cambios.
    my $dir_backup = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/_unused";
    glib_fildir_03::check_dir($dir_backup);
    File::Copy::copy("$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/$nomcfg", "$dir_backup/$nomcfg.bak");

    # Duplica linea del cfg
    $buffer =~ /( *PORT_PLTS *= *['"]$FORM{'port_duplicar'}(\(.*\)){0,3}['"].*\n?)/;
    my $newline = $1;

    $newline =~ s/(PORT_PLTS *= *['"])$FORM{'port_duplicar'}(\(.*?\))((\(.*?\)){0,2}['"].*\n?)/$1$FORM{'port_duplicar_nombre'}\($FORM{'port_duplicar_nombre_descriptivo'}\)$3/;

    if ($newline =~ /PORT_PLTS *= *['"](.*?)\((.*?)\)\((.*?)\)\((.*?)\)['"]/) {
        $newline = "PORT_PLTS = \"$1($2)($3)($4)\"\n";
    }
    # lib_stdlog::print_err("[newline]$newline\n");

    $buffer =~ s/( *PORT_PLTS *= *['"]$FORM{'port_duplicar'}(\(.*\)){0,3}['"].*\n?)/$1$newline/i;

    # Configurar portada como base si es q se requiere.
    if (($FORM{'portada_base'} == '1') && ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTI_EDICION'} eq 'SI')) {
        if ($buffer =~ /( *BASE_PORTS *= *['"].*?['"])/) {
            # lib_stdlog::print_err("ENTRA\n");
            my $newline = $1;

            $newline =~ s/(['"]).*?(['"])/$1$FORM{'port_duplicar_nombre'}$2/;
            #if ($buffer =~ s/( *BASE_PORTS *= *['"].*?['"])/$1\n$newline/) {
            # lib_stdlog::print_err("ok\n");
            #}
        } else {
            my $newline = "BASE_PORTS = '$FORM{'port_duplicar_nombre'}'";
            $buffer .= "\n\n$newline";
        }
    }

    # Guarda el archivo cfg.
    glib_fildir_03::write_file("$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/$nomcfg", $buffer);

    # touch a prontus_varglb para que apache recargue la configuración y libs
    lib_utils::update_reload_time();
}
