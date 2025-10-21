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
use POSIX;
use Session;
use URI::Escape;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_helper;
use lib_lang;
use lib_parser;
use lib_ports;
use lib_profile;
use lib_prontus;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();

    # Recibe parametros.
    glib_cgi_05::new();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');
    # valida el identificador de prontus
    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message("global_invalid_prontus_id"));
    }
    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(1);

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    my $msgCheck = lib_prontus::check_dirs();
    if ($msgCheck ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msgCheck);
    }

    # Permiso de acceso
    if (!lib_profile::check_profile_access('ports')) {
        lib_prontus::redirect_home();
    }

    # chequeamos que el usuario actual tenga portadas asignadas.
    # De otro modo, enviamos un mensaje de error para que el js
    # resuelva (ej. redirigiendo a artículos creados).
    if (!lib_utils::tiene_portadas_asignadas() ) {
        # este usuario no tiene portadas asignadas
        lib_prontus::redirect_home();
    }

    # Conectar a BD
    my ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();

    # listado de portadas para administrador de portadas/plantillas
    my $html_port = &get_html_port();

    my $buffer = lib_utils::load_cpan_core_plt("core/prontus_port_admin.html");
    $buffer = lib_utils::set_coreplt_ppal($buffer);

    if (!ref($BD)) {
        # para permitir ingresar y corregir la conf de db
        $buffer =~ s/%%_error_db%%/$msg_err_bd/;
        lib_stdlog::print_err($msg_err_bd);
        lib_utils::print_html($buffer);
    } else {
        $buffer =~ s/<!--DB-->.*?<!--\/DB-->//s;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ADMIN_PORT'} ne 'SI') {
        $buffer =~ s/<!--ADMIN_PORT-->.*?<!--\/ADMIN_PORT-->//sg;
    } else {
        $buffer =~ s/<!--\/?ADMIN_PORT-->//g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_PORT'} eq 'SI') {
        $buffer =~ s/<!--\/?PORT_VOBO-->//g;
    } else {
        $buffer =~ s/<!--PORT_VOBO-->.*<!--\/PORT_VOBO-->//sg;
    }

    my $multiedic = "hidden";
    $multiedic = "" if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTI_EDICION'} eq 'SI');

    my %vars2replace;
    $vars2replace{'_listado_portadas'} = $html_port;
    $vars2replace{'_prontus_id'}       = $prontus_varglb::PRONTUS_ID;
    $vars2replace{'_multi_edicion'}    = $multiedic;

    my $open_fid_new_tab = 'open_normally';
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ABRIR_FIDS_NEW_TAB'} eq 'SI') {
        $open_fid_new_tab = 'open_new_tab';
    }

    $buffer = lib_prontus::replace_hash_fields($buffer, \%vars2replace, 1);

    $buffer = &set_ctrl_fecha($buffer);
    $buffer = &set_multi_vista($buffer);
    $buffer = lib_helper::parse_fids($buffer);
    $buffer = lib_helper::parse_secciones($buffer, $BD);
    $buffer = lib_helper::parse_multitag($buffer, 'S', $BD);
    $buffer = lib_helper::parse_multitag($buffer, 'T', $BD);
    $buffer = lib_helper::parse_multitag($buffer, 'ST', $BD);
    $buffer = &parse_ult_edic($buffer);
    $buffer = &parse_anteriores_edic($buffer);
    $buffer = &parse_all_edics($buffer);
    $buffer = &parse_port_list($buffer);

    lib_utils::print_html($buffer);
}    # main

# ---------------------------------------------------------------
sub get_html_port {
    my $lista        = "";

    # Ordenar alfabeticamente. y si la portada no tiene nombre (o port == nombre), queda al ultimo.

    my %PORTS_TO_ORDER;
    foreach my $key (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}}) {
        my $name = $key;
        $name = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$key}{'label'} if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$key}{'label'} ne '');
        $name =~ s/^\s+//;
        $name =~ s/\s+$//;

        $PORTS_TO_ORDER{$key} = $name;
    }

    my %base_ports = map {$_ => 1} @{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'BASE_PORTS'}};

    foreach my $key (sort { lc($PORTS_TO_ORDER{$a}) cmp lc($PORTS_TO_ORDER{$b}) } keys %PORTS_TO_ORDER) {
        my $val_display = $PORTS_TO_ORDER{$key};
        my $seleccionado = '';
        my $incluir_item = 1;

        # Periodista o Editor
        if (($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'} eq '3') or ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'} eq '2')) {
            $incluir_item = lib_utils::port_asoc($key);
        }

        if ($incluir_item) {
            $val_display = $key if ($val_display eq '');
            my $port_base = '';
            if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTI_EDICION'} eq 'SI' && defined($base_ports{$key})) {
                $val_display = "* $val_display";
                $port_base = 'class="port-base"';
            }

            if ($key eq $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_INI_SELECTED'}) {
                $seleccionado = 'selected="selected"';
            }

            $lista = $lista . '<option '.$port_base.' value="' . $key . '" ' . $seleccionado . '>';
            $lista = $lista . $val_display . "</option>\n";
        }
    }

    return $lista;
}

# ---------------------------------------------------------------
sub set_ctrl_fecha {
    my $buffer = shift;
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CONTROL_FECHA'} eq 'SI') {
        $buffer =~ s/%%_control_fecha%%//g;
    } else {
        $buffer =~ s/%%_control_fecha%%/hidden/g;
    }

    return $buffer;
}

# ---------------------------------------------------------------
sub set_multi_vista {
    my $buffer = shift;
    my $multi_vista;

    if (keys(%{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}})) {
        $multi_vista = 1;
    }

    if ($multi_vista) {
        $buffer =~ s/%%_multi_vista%%//g;
    } else {
        $buffer =~ s/%%_multi_vista%%/hidden/g;
    }

    $buffer = lib_helper::parse_vistas($buffer);

    return $buffer;
}

# ---------------------------------------------------------------
# Parsea las ultimas ediciones.
sub parse_ult_edic {
    my $buffer = $_[0];
    my $filas;

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTI_EDICION'} eq 'SI') {
        my @entries = glib_fildir_03::lee_dir("$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_EDIC");
        my %aux_sort;

        $buffer =~ /<!--PORT_EDIC_ULTIMAS-->(.*)<!--\/PORT_EDIC_ULTIMAS-->/s;
        my $loop = $1;

        return $buffer if (!$loop);

        foreach my $entry (@entries) {
            $entry =~ /^(\d\d\d\d)\_(\d\d)\_(\d\d)\_(\d+)$/;
            my $aaaammddnro = $1 . $2 . $3 . $4;
            $aux_sort{$entry} = $aaaammddnro;
        }

        # Ordena numericamente de mayor a menor.
        @entries = sort { $aux_sort{$b} <=> $aux_sort{$a} } @entries;
        my $nro_filas = 0;

        foreach my $entry (@entries) {
            if ($entry =~ /^\d\d\d\d\_\d\d\_\d\d\_/) {
                my $homepage = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_EDIC/$entry$prontus_varglb::DIR_HPAGES/$prontus_varglb::INDEX_EDIC";

                if ((-f $homepage) and ($nro_filas < $prontus_varglb::NRO_EDICS_WORK)) {
                    # Imprimir la fila de datos contenida en el hash.
                    $filas .= &generar_fila_edic($entry, $loop);
                    $nro_filas++;
                }
            }
        }
    }

    $buffer =~ s/<!--PORT_EDIC_ULTIMAS-->.*<!--\/PORT_EDIC_ULTIMAS-->/$filas/s;
    return $buffer;
}

sub parse_anteriores_edic {
    my $buffer = $_[0];
    my $filas;

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTI_EDICION'} eq 'SI') {
        my @entries = glib_fildir_03::lee_dir("$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_EDIC");
        my %aux_sort;

        $buffer =~ /<!--PORT_EDIC_ANTERIORES-->(.*)<!--\/PORT_EDIC_ANTERIORES-->/s;
        my $loop = $1;

        return $buffer if (!$loop);

        foreach my $entry (@entries) {
            $entry =~ /^(\d\d\d\d)\_(\d\d)\_(\d\d)\_(\d+)$/;
            my $aaaammddnro = $1 . $2 . $3 . $4;
            $aux_sort{$entry} = $aaaammddnro;
        }

        # Ordena numericamente de mayor a menor.
        @entries = sort { $aux_sort{$b} <=> $aux_sort{$a} } @entries;
        my $nro_filas = scalar @entries;

        my $i = $prontus_varglb::NRO_EDICS_WORK +1;

        for (; $i < $nro_filas; $i++) {
            my $entry = $entries[$i];
            if ($entry =~ /^\d\d\d\d\_\d\d\_\d\d\_/) {
                my $homepage = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_EDIC/$entry$prontus_varglb::DIR_HPAGES/$prontus_varglb::INDEX_EDIC";
                if (-f $homepage) {
                    # Imprimir la fila de datos contenida en el hash.
                    $filas .= &generar_fila_edic($entry, $loop);
                }
            }
        }
    }

    $buffer =~ s/<!--PORT_EDIC_ANTERIORES-->.*<!--\/PORT_EDIC_ANTERIORES-->/$filas/s;

    return $buffer;
}

sub parse_port_list {
    my $buffer = $_[0];
    my %PORTS_TO_ORDER;

    $buffer =~ /<!--NOT_BASE_PORT_LIST-->(.*)<!--\/NOT_BASE_PORT_LIST-->/s;
    my $loop = $1;
    my $filas;

    return $buffer if (!$loop);

    foreach my $key (sort { $a cmp $b } keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}}) {
        my $name = $key;
        $name = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$key}{'label'} if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$key}{'label'} ne '');
        $name =~ s/^\s+//;
        $name =~ s/\s+$//;

        if ($name =~ /(.*?)\.(.*?)$/) {
            $name =~ s/\.$2//g;
        }

        $PORTS_TO_ORDER{$key} = $name;
    }

    my %base_ports = map {$_ => 1} @{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'BASE_PORTS'}};
    foreach my $key (sort { lc($PORTS_TO_ORDER{$a}) cmp lc($PORTS_TO_ORDER{$b}) } keys %PORTS_TO_ORDER) {
        my $val_display = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$key}{'label'};

        if (!exists $base_ports{$key}) {
            my $tmp = $loop;
            $tmp =~ s/%%_portname%%/$key/g;
            $filas .= $tmp;
        }
    }

    $buffer =~ s/<!--NOT_BASE_PORT_LIST-->.*<!--\/NOT_BASE_PORT_LIST-->/$filas/s;
    return $buffer;
}

sub parse_all_edics {
    my $buffer = $_[0];
    my $filas;

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTI_EDICION'} eq 'SI') {
        my @entries = glib_fildir_03::lee_dir("$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_EDIC");
        my %aux_sort;

        $buffer =~ /<!--PORT_ALL_EDICS-->(.*)<!--\/PORT_ALL_EDICS-->/s;
        my $loop = $1;

        return $buffer if (!$loop);

        foreach my $entry (@entries) {
            $entry =~ /^(\d\d\d\d)\_(\d\d)\_(\d\d)\_(\d+)$/;
            my $aaaammddnro = $1 . $2 . $3 . $4;
            $aux_sort{$entry} = $aaaammddnro;
        }

        # Ordena numericamente de mayor a menor.
        @entries = sort { $aux_sort{$b} <=> $aux_sort{$a} } @entries;
        my $nro_filas = scalar @entries;

        foreach my $entry (@entries) {
            if ($entry =~ /^\d\d\d\d\_\d\d\_\d\d\_/) {
                my $homepage = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_EDIC/$entry$prontus_varglb::DIR_HPAGES/$prontus_varglb::INDEX_EDIC";
                if (-f $homepage) {
                    # Imprimir la fila de datos contenida en el hash.
                    $filas .= &generar_fila_edic($entry, $loop);
                }
            }
        }
    }

    $buffer =~ s/<!--PORT_ALL_EDICS-->.*<!--\/PORT_ALL_EDICS-->/$filas/s;

    return $buffer;
}

sub generar_fila_edic {
    my ($ed_nom, $loop_row) = @_;
    $loop_row =~ s/%%_nombre_edic%%/$ed_nom/g;
    # Celda con fecha de la edicion.
    $ed_nom =~ /^(\d\d\d\d)\_(\d\d)\_(\d\d)/;
    my $aaammdd = $1 . $2 . $3;
    my $fechaplong = glib_hrfec_03::expande_fecha($aaammdd);

    $loop_row =~ s/%%_fecha_edic%%/$fechaplong/g;

    my $vigente_class = 'default';
    my $vigente_status = 0;
    my $vigente_status_name = lib_lang::get_message("port_admin_not_current");

    if (lib_ports::verifica_ed_vigente($ed_nom) eq 'SI') {
        $vigente_class = 'success';
        $vigente_status = 1;
        $vigente_status_name = lib_lang::get_message("port_admin_current");
    }

    $loop_row =~ s/%%ed_vigente%%/$vigente_class/g;
    $loop_row =~ s/%%ed_vigente_status%%/$vigente_status/g;
    $loop_row =~ s/%%ed_vigente_status_name%%/$vigente_status_name/g;

    my $ver_edic = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_EDIC/$ed_nom$prontus_varglb::DIR_HPAGES/$prontus_varglb::INDEX_EDIC";

    $loop_row =~ s/%%_ver_edic%%/$ver_edic/g;
    return $loop_row;
}
