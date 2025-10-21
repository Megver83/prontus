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
# Presentar la interfaz para descargar reportes de usuarios y perfiles
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Desde el web.
# ---------------------------------------------------------------
# PLANTILLAS HTML UTILIZADAS.
# ----------------------------
#
# ---------------------------------------------------------------
# ---------------------------------------------------------------
# TABLAS UTILIZADAS.
# -------------------
#
# ---------------------------------------------------------------
# -------------------------------BEGIN SCRIPT---------------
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
use POSIX;
use Session;
use URI::Escape;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_html_03;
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
    my $accion = glib_cgi_05::param('accion');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(1);
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('users')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
    }
    my $fecha = glib_cgi_05::param('fecha'); # yyyy-mm-dd
    # la fecha de hoy por defecto para el log de eventos.
    $fecha = POSIX::strftime("%Y-%m-%d", localtime) if (! $fecha);
    my $fecha_aaaammdd = $fecha;
    $fecha_aaaammdd =~ s/-//g; # pasamos la fecha a formato usado en los nombres de archivo.

    my ($bd, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (!ref($bd)) {
        &msg_error($msg_err_bd);
    }

    # generamos los reportes o la página completa.
    if ($accion eq 'reporte-usuarios-perfiles') {
        my $reporte_usuarios_perfiles = &get_usuarios_perfiles('csv', $bd);
        lib_utils::print_attach_csv($reporte_usuarios_perfiles, 'reporte_perfiles_usuarios_'.$fecha.'.csv' );
    } elsif ($accion eq 'reporte-acciones-perfil') {
        my $reporte_acciones_perfil = &get_acciones_perfil('csv');
        lib_utils::print_attach_csv($reporte_acciones_perfil, 'reporte_acciones_perfil_'.$fecha.'.csv' );
    } elsif ($accion eq 'reporte-eventos') {
        my $reporte_eventos = &get_eventos_fecha('csv', $fecha_aaaammdd);
        lib_utils::print_attach_csv($reporte_eventos, 'reporte_eventos_'.$fecha.'.csv' );
    } elsif ($accion eq 'tabla-eventos') { # invocado por json,
        my $reporte_eventos = &get_eventos_fecha('html', $fecha_aaaammdd);
        if (!$reporte_eventos) {
            glib_html_03::print_json_result(0, "No existen datos para la fecha $fecha.");
        }
        glib_html_03::print_json_result(1, $reporte_eventos);
    } else {
        # Generar pagina final
        my $pagina = lib_utils::load_cpan_core_plt("core/prontus_usr_reportes.html");
        my $tabla_usuarios_perfiles = &get_usuarios_perfiles('html', $bd);
        $pagina =~ s/%%tabla_usuarios_perfiles%%/$tabla_usuarios_perfiles/g;
        my $tabla_acciones_perfil = &get_acciones_perfil('html');
        $pagina =~ s/%%tabla_acciones_perfil%%/$tabla_acciones_perfil/g;
        $pagina = lib_utils::set_coreplt_ppal($pagina);
        my $fechas_con_log = &get_fechas_con_logs();
        $pagina =~ s/%%fecha_aaaammdd%%/$fecha_aaaammdd/g;
        $pagina =~ s/%%fechas_con_log%%/$fechas_con_log/g;
        # rellenamos las fechas con logs disponibles y la tabla de logs.
        my $tabla_eventos = &get_eventos_fecha('html', $fecha_aaaammdd);
        $pagina =~ s/%%tabla_log%%/$tabla_eventos/g;
        lib_utils::print_html($pagina);
    }
};

# devuelve los usuarios del sistema y sus perfiles en el formato especificado (json, html, csv)
sub get_usuarios_perfiles {
    my ($format, $bd) = @_;

    my $html_template = "<tr><td>%%login%%</td><td>%%nombre%%</td><td>%%apellidos%%</td><td>%%activo%%</td><td>%%fecha_creacion%%</td><td>%%ultimo_login%%</td><td>%%perfil_nombre%% (%%perfil_descripcion%%)</td></tr>\n";
    my $csv_template = '"%%login%%"; "%%nombre%%"; "%%apellidos%%"; "%%activo%%"; "%%fecha_creacion%%"; "%%ultimo_login%%"; "%%perfil_nombre%% (%%perfil_descripcion%%)"'."\n";
    my $json_template = '{"user_id": "%%user_id%%", "login": "%%login%%", "nombre": "%%nombre%%", "apellidos": "%%apellidos%%", "activo": "%%activo%%", "fecha_creacion": "%%fecha_creacion%%", "ultimo_login": "%%ultimo_login%%", "perfil_nombre": "%%perfil_nombre%%", "perfil_descripcion":"%%perfil_descripcion%%"},';

    my $profiles_table = lib_utils::get_table('profiles', $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO_MANAGER_ID'});
    my $users_table = lib_utils::get_table('users', $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO_MANAGER_ID'});
    my $sql = "select users_usr, users_nom, users_deleted, users_fec_creacion, users_fec_last_login, profiles_nom, profiles_desc from $users_table inner join $profiles_table on users_profile_id = profiles_id order by users_id asc";
    my ($users_usr, $users_nom, $users_deleted, $users_fec_creacion, $users_fec_last_login, $profiles_nom, $profiles_desc);
    my $salida = glib_dbi_03::ejecutar_sql_bind($bd, $sql, \($users_usr, $users_nom, $users_deleted, $users_fec_creacion, $users_fec_last_login, $profiles_nom, $profiles_desc));

    my $output = '';
    my $buffer = '';

    while ($salida->fetch) {
        if ($format eq 'html') {
            $buffer = $html_template;
        } elsif ($format eq 'csv') {
            $buffer = $csv_template;
        } else {
            $buffer = $json_template;
        }
        $buffer =~ s/%%login%%/$users_usr/g;
        my ($nombre, $apellidos) = split(/ /, $users_nom, 2);
        $buffer =~ s/%%nombre%%/$nombre/g;
        $buffer =~ s/%%apellidos%%/$apellidos/g;
        my $status = $users_deleted == 0 ? 'activo' : 'inactivo';
        $buffer =~ s/%%activo%%/$status/g;
        $buffer =~ s/%%fecha_creacion%%/$users_fec_creacion/g;
        $buffer =~ s/%%ultimo_login%%/$users_fec_last_login/g;
        $buffer =~ s/%%perfil_nombre%%/$profiles_nom/g;
        $buffer =~ s/%%perfil_descripcion%%/$profiles_desc/g;
        $output .= $buffer;
    }
    if ($format eq 'json') {
        $buffer = substr($buffer, 0, -1); # quitamos la última coma
        $output = "[$output]";
    } elsif ($format eq 'csv') { # agregamos encabezado
        $output = '"Login"; "Nombre"; "Apellidos"; "Status"; "Fecha Creación"; "Fecha Último Acceso"; "Perfil (Descripción)"'."\n".$output;
    }
    $salida->finish;
    return $output;
}

# arma una tabla con las descripciones, permisos y acciones disponibles para un perfil.
# el objetivo es armar una estructura de datos que contenga
# cada perfil
#   -> cada permiso de cada perfil con su descripción
#       -> cada acción de cada permiso
# y con esa estructura de datos, crear una tabla en un formato dado.
# Por ej. el perfil Editor podría tener acceso a Categorías: Ver y Editar, y a Portadas: Ver todas las portadas
# a su vez, Categorías: Ver y Editar contiene "cms_publish, category, taxs"
sub get_acciones_perfil {
    my $format = $_[0];
    lib_profile::load_profiles();

    my $prontus_id = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO_MANAGER_ID'};

    my %profiles;
    # separamos el string de permisos granulares a un hash.
    foreach my $profile_id (sort keys %{$prontus_varglb::PROFILES{$prontus_id}}) {
        my @permission_array = split(/,/, $prontus_varglb::PROFILES{$prontus_id}{$profile_id}{'groups_permissions'});
        my %permission_hash = map {$_ => 1} @permission_array;
        $profiles{$profile_id}{'permisos'} = \%permission_hash;
        $profiles{$profile_id}{'nombre'} = $prontus_varglb::PROFILES{$prontus_id}{$profile_id}{'name'};
        # los grupos de permisos, rellenaremos posteriormente.
        $profiles{$profile_id}{'grupos'} = {};
    }

    # armamos un hash con los descriptores de grupos de permisos y las acciones disponibles para consultar luego.
    my %descriptors = ();
    my @grupos = lib_profile::get_groups();
    foreach my $descriptor (@grupos) {
        my $group_name = substr($descriptor->{'meta'}, 6);
        my @permisos = split(/,/, $descriptor->{'access'});
        $descriptors{$group_name} =  {'label' => lib_lang::get_message($descriptor->{'meta'}), 'permisos' => \@permisos};
    }

    # Por cada grupo de permisos, vemos si cada uno de sus permisos está asignado a cada perfil.
    # En ese caso, ese perfil tiene ese grupo de permisos.
    foreach my $descriptor (keys %descriptors) {
        my $permisos = $descriptors{$descriptor}->{'permisos'};
        my $label = $descriptors{$descriptor}->{'label'};

        foreach my $perfil (keys %profiles) {
            next if $perfil eq '1';
            my $permisos_perfil = $profiles{$perfil}{'permisos'};
            my $counter = 0;

            foreach my $permiso_grupo (@$permisos) {
                #lib_stdlog::print_err("Permiso grupo: $permiso_grupo\n");
                if ($permisos_perfil->{$permiso_grupo} == 1) {
                    $counter++;
                }
            }
            if ($counter == @$permisos) {
                $profiles{$perfil}{'grupos'}->{$label} = $descriptor;
            }
        }
    }

    my $html_template = "<tr><td>%%perfil%%</td><td>%%permiso%%</td><td>%%accion%%</td></tr>\n";
    my $csv_template = '"%%perfil%%"; "%%permiso%%"; "%%accion%%"'."\n";
    my $json_template = '{"perfil": "%%perfil%%", "permiso": "%%permiso%%", "accion": "%%accion%%"},';
    my $output = '';
    my $buffer = '';

    foreach my $profile (keys %profiles) {
        my @labels = sort keys (%{$profiles{$profile}{'grupos'}});
        foreach my $label (@labels) {
            my $group_name = $profiles{$profile}{'grupos'}->{$label};
            foreach my $permiso (@{$descriptors{$group_name}{'permisos'}}) {
                if ($format eq 'html') {
                    $buffer = $html_template;
                } elsif ($format eq 'csv') {
                    $buffer = $csv_template;
                } else {
                    #escapea comillas " para formato json
                    $profiles{$profile}{'nombre'} =~ s/"/\"/g;
                    $buffer = $json_template;
                }
                $buffer =~ s/%%perfil%%/$profiles{$profile}{'nombre'}/g;
                $buffer =~ s/%%permiso%%/$label/g;
                $buffer =~ s/%%accion%%/$permiso/g;
                $output .= $buffer;
            }
        }
    }
    if ($format eq 'json') {
        $buffer = substr($buffer, 0, -1); # quitamos la última coma
        $output = "[$output]";
    } elsif ($format eq 'csv') { # agregamos encabezado
        $output = '"Perfil"; "Acción"; "Actividad (Consulta / Modificación)"'."\n".$output;
    }
    return $output;
}

sub get_fechas_con_logs {
    my $dir_logs = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/log";
    my $ultimo_log; # log más reciente, a presentar si no recibimos el parámetro fecha.
    my $ultimo_log_existe; # flag para marcar que ya obtuvimos el nombre del log más reciente.

    glib_fildir_03::check_dir($prontus_varglb::DIR_SERVER . $dir_logs);

    my @dirs = glib_fildir_03::lee_dir($prontus_varglb::DIR_SERVER . $dir_logs);
    my @fechas_con_log;
    my $fechas_con_log;
    foreach my $item (reverse sort @dirs) {
        next unless (-f ($prontus_varglb::DIR_SERVER.$dir_logs . '/' . $item));
        next unless $item =~ /${prontus_varglb::PRONTUS_ID}_/;

        $ultimo_log = $item if ! $ultimo_log_existe;
        $ultimo_log_existe = 1 if ! $ultimo_log_existe;

        if ($item =~ /(\d{4})(\d{2})(\d{2}).txt$/) {
            push(@fechas_con_log, "$1-$2-$3");
        }
    }
    $fechas_con_log = JSON::encode_json(\@fechas_con_log); # transformo array a str json.
    return $fechas_con_log;
}

sub get_eventos_fecha {
    my $format = shift;
    my $fecha_aaaammdd = shift;
    my $dir_logs = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/log";
    my $nombre_archivo = "$prontus_varglb::PRONTUS_ID\_$fecha_aaaammdd.txt";

    my $texto_log;
    my $path_log = "$prontus_varglb::DIR_SERVER$dir_logs/$nombre_archivo";
    $texto_log .= glib_fildir_03::read_file($path_log);

    my $html_template = "<tr><td>%%permiso%%</td><td>%%usuario_afectado%%</td><td>%%fecha%%</td><td>%%hora%%</td><td>%%ip%%</td><td>%%admin%%</td></tr>\n";
    my $csv_template = '"%%permiso%%"; "%%usuario_afectado%%"; "%%fecha%%"; "%%hora%%"; "%%ip%%"; "%%admin%%"'."\n";
    my $json_template = '{"accion": "%%permiso%%", "usuario_afectado": "%%usuario_afectado%%", "fecha": "%%fecha%%", "hora": "%%hora%%", "ip": "%%ip%%", "admin": "%%admin%%"},';
    my $output = '';
    my $buffer = '';
    foreach my $line (split(/\n/, $texto_log)) {
        my @items = split(/\t/, $line);
        my $fecha = $items[0];
        my $hora = $items[1];
        my $ip = $items[2];
        my $user = $items[3];
        my $accion = $items[4];
        my $subject = $items[5] || $user;
        my $referer = $items[6] || '';
        if ($format eq 'html') {
            $buffer = $html_template;
        } elsif ($format eq 'csv') {
            $buffer = $csv_template;
        } else {
            $buffer = $json_template;
        }
        $buffer =~ s/%%fecha%%/$fecha/g;
        $buffer =~ s/%%hora%%/$hora/g;
        $buffer =~ s/%%ip%%/$ip/g;
        $buffer =~ s/%%permiso%%/$accion/g;
        $buffer =~ s/%%admin%%/$user/g;
        $buffer =~ s/%%usuario_afectado%%/$subject/g;
        $output .= $buffer;
    }

    if ($format eq 'json') {
        $buffer = substr($buffer, 0, -1); # quitamos la última coma
        $output = "[$output]";
    } elsif ($format eq 'csv') { # agregamos encabezado
        $output = '"Acción"; "Usuario Afectado"; "Fecha"; "Hora"; "IP"; "Usuario Administrador"'."\n".$output;
    }

    return $output;
}
