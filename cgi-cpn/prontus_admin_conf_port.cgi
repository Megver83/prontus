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
# Presentar las opciones de configuración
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
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_parser;
use lib_profile;
use lib_urlf5;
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

    if (!lib_profile::check_profile_access('config')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
    }

    # Conectar a BD
    my ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (!ref($BD)) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_err_bd);
    }

    # Generar pagina final
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_conf_port.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    # Se parsean las vars de configuracion.
    my ($loop, $buffer, $temp);
    my %PORTS_TO_ORDER;

    foreach my $key (sort {$a cmp $b} keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}}) {
        next if (substr($key, 0, 1) eq '.');
        my $name = $key;
        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$key}{'label'} ne '') {
            $name =  $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$key}{'label'};
        }

        $name =~ s/^\s+//;
        $name =~ s/\s+$//;
        if ($name =~ /(.*?)\.(.*?)$/) {
            $name =~ s/\.$2//g;
        }
        $PORTS_TO_ORDER{$key} = $name;
    }

    # -port.cfg
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'EDICBASE_INI_SELECTED'} eq 'SI') {
        $pagina =~ s/%%edicbase_ini_selected_si%%/ checked="checked"/g;
        $pagina =~ s/%%edicbase_ini_selected_no%%//g;
    } else {
        $pagina =~ s/%%edicbase_ini_selected_si%%//g;
        $pagina =~ s/%%edicbase_ini_selected_no%%/ checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ADMIN_PORT'} eq 'SI') {
        $pagina =~ s/%%admin_port_si%%/ checked="checked"/g;
        $pagina =~ s/%%admin_port_no%%//g;
    } else {
        $pagina =~ s/%%admin_port_si%%//g;
        $pagina =~ s/%%admin_port_no%%/ checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_PORT'} eq 'SI') {
        $pagina =~ s/%%public_port_si%%/ checked="checked"/g;
        $pagina =~ s/%%public_port_no%%//g;
    } else {
        $pagina =~ s/%%public_port_si%%//g;
        $pagina =~ s/%%public_port_no%%/ checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTI_EDICION'} eq 'SI') {
        $pagina =~ s/%%multiedicion_si%%/ checked="checked"/g;
        $pagina =~ s/%%multiedicion_no%%//g;
    } else {
        $pagina =~ s/%%multiedicion_si%%//g;
        $pagina =~ s/%%multiedicion_no%%/ checked="checked"/g;
        $pagina =~ s/<!--MULTIEDICION-->(.*?)<!--\/MULTIEDICION-->//sg;
    }

    $pagina =~ s/%%port_area_max_artics%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_AREA_MAX_ARTICS'}/sg;

    $buffer = '';
    $pagina =~ /<!--LOOP_PORTADAS-->(.*?)<!--\/LOOP_PORTADAS-->/s;
    $loop = $1;

    foreach my $port (sort {lc($PORTS_TO_ORDER{$a}) cmp lc($PORTS_TO_ORDER{$b})} keys %PORTS_TO_ORDER) {
        next if ($port =~ /^\./);

        my $name = $port;
        $name = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$port}{'label'} if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$port}{'label'} ne '');
        $temp = $loop;
        $temp =~ s/%%value%%/$port/g;
        $temp =~ s/%%name%%/$name/g;

        if ($port eq $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_INI_SELECTED'}) {
            $temp =~ s/%%selected%%/ selected="selected"/g;
        } else {
            $temp =~ s/%%selected%%//g;
        }

        $buffer = $buffer . $temp;
    }

    $pagina =~ s/<!--LOOP_PORTADAS-->.*?<!--\/LOOP_PORTADAS-->/$buffer/sg;

    # Loop para combo de portada de inicio.
    $buffer = '';
    $pagina =~ /<!--LOOP_PORTADAS_PORT_HOME-->(.*?)<!--\/LOOP_PORTADAS_PORT_HOME-->/s;
    $loop = $1;

    foreach my $port (sort {lc($PORTS_TO_ORDER{$a}) cmp lc($PORTS_TO_ORDER{$b})} keys %PORTS_TO_ORDER) {
        next if ($port =~ /^\./);

        my $name = $port;
        $name = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$port}{'label'} if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$port}{'label'} ne '');
        $temp = $loop;
        $temp =~ s/%%value%%/$port/g;
        $temp =~ s/%%name%%/$name/g;

        if ($port eq $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_HOME'}) {
            $temp =~ s/%%selected%%/ selected="selected"/g;
        }  else {
            $temp =~ s/%%selected%%//g;
        }

        $buffer = $buffer . $temp;
    }

    $pagina =~ s/<!--LOOP_PORTADAS_PORT_HOME-->.*?<!--\/LOOP_PORTADAS_PORT_HOME-->/$buffer/sg;

    $buffer = '';
    $pagina =~ /<!--LOOP_PORT_PLTS-->(.*?)<!--\/LOOP_PORT_PLTS-->/s;
    $loop = $1;

    # Se revisan las portadas que estan siendo utilizadas
    my %ports_utilizadas;
    foreach my $port (sort keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}}) {
        next if ($port =~ /^\./);

        $ports_utilizadas{$port} = 1;

        foreach my $extra_port (@{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$port}{'plt_paralela'}}) {
            $ports_utilizadas{$extra_port} = 1;
        }
    }

    # Leer directorio de portadas.
    my $dir_portadas = $prontus_varglb::DIR_SERVER . '/' . $prontus_varglb::PRONTUS_ID . '/plantillas/edic/nroedic/port/';
    glib_fildir_03::check_dir($dir_portadas);
    my @ports_listado = glib_fildir_03::lee_dir($dir_portadas);
    # Se arma la combo de portadas NO utilizadas
    my $strcombo = '';
    foreach my $port_file (sort @ports_listado) {
        next if ($port_file =~ /^\./);
        next if (length($port_file) > 64);

        if ($ports_utilizadas{$port_file} != 1) {
            if ($port_file =~ /^[a-zA-Z0-9_]+\.[a-zA-Z0-9_]+$/) {
                $strcombo = $strcombo . '<option value="' . $port_file . '">' . $port_file . '</option>';
            }
        }
    }

    # URLF5.
    my %urlf5list;
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
        my %options = (
            'type'      => 'port'
        );
        my $urlf5list_ref = lib_urlf5::get_url_list($BD, \%options);
        %urlf5list = %{$urlf5list_ref};
    }

    my $cont = 1;
    foreach my $port (sort keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}}) {
        next if ($port =~ /^\./);

        $temp = $loop;
        my $option_select = '';
        my $num_options_selected = 0;

        # Portadas paralelas
        foreach my $extra_port (@{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$port}{'plt_paralela'}}) {
            $num_options_selected++;
            $option_select = $option_select . '<option value="' . $extra_port . '" selected="selected">' . $extra_port . '</option>';
        }
        $option_select = $option_select . $strcombo;

        # Marca para seleccionar el option "Ninguna" en caso que no haya ninguna seleccionada.
        if ($num_options_selected == 0) {
            $temp =~ s/%%ninguna_paralela%%/ selected="selected"/g;
        } else {
            $temp =~ s/%%ninguna_paralela%%//g;
        }

        $temp =~ s/%%paralelas%%/$option_select/g;

        $option_select = '';
        $num_options_selected = 0;

        $temp =~ s/%%ninguna_preview%%/ selected="selected"/g;

        $temp =~ s/%%plt_preview%%/$option_select/g;
        $temp =~ s/%%portada%%/$port/g;
        $temp =~ s/%%num%%/$cont/g;

        my $name = $port;
        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$port}{'label'} ne '') {
            $name = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$port}{'label'};
        }
        # $name = ($name);
        $temp =~ s/%%portada_nom%%/$name/g;

        my $urlf5_port_url = '';
        my $rel_port_path = '';

        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
            $rel_port_path = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_EDIC/base/port/$port";

            if (exists $urlf5list{$rel_port_path}) {
                $urlf5_port_url = $urlf5list{$rel_port_path};
            }
        }

        $temp =~ s/%%urlf5_port_url%%/$urlf5_port_url/g;
        $temp =~ s/%%rel_port_path%%/$rel_port_path/g;

        $buffer = $buffer . $temp;
        $cont++;
    }

    $pagina =~ s/%%num_last_port%%/$cont/g;
    $pagina =~ s/<!--LOOP_PORT_PLTS-->.*?<!--\/LOOP_PORT_PLTS-->/$buffer/sg;

    $buffer = '';
    $pagina =~ /<!--LOOP_BASE_PORTS-->(.*?)<!--\/LOOP_BASE_PORTS-->/s;
    $loop = $1;
    $cont = 1;

    my %baseports_utilizadas;
    my %base_ports_helper = map { $_ => 1 } @{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'BASE_PORTS'}}; # modo fácil de testear si una variable está en el array: pasarlo a hash.

    foreach my $port (sort keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}}) {
        if (%base_ports_helper && exists($base_ports_helper{$port})) {
            $temp = $loop;

            my $name = $port;
            if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$port}{'label'} ne '') {
                $name = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$port}{'label'};
            }

            $name = ($name);
            $temp =~ s/%%name%%/$name/g;
            $temp =~ s/%%base_ports_name%%/$name/g;
            $temp =~ s/%%base_ports_valor%%/$port/g;
            $temp =~ s/%%num%%/$cont/g;
            $baseports_utilizadas{$port} = 1;
            $buffer = $buffer . $temp;
            $cont++;
        }
    }

    $pagina =~ s/<!--LOOP_BASE_PORTS-->.*?<!--\/LOOP_BASE_PORTS-->/$buffer/sg;

    my $option_select_paralelas = $strcombo;
    my $option_select = $strcombo;
    my $option_select_base = '';

    foreach my $port (sort {lc($PORTS_TO_ORDER{$a}) cmp lc($PORTS_TO_ORDER{$b})} keys %PORTS_TO_ORDER) {
        my $name;
        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$port}{'label'} ne '') {
            $name = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$port}{'label'}
        }

        $name = $port if ($name eq '');

        if (!exists $baseports_utilizadas{$port}) {
            $temp =~ s/%%name%%/$name/g;
            $option_select_base = $option_select_base . '<option value="' . $port . '">' . $name . '</option>';
        }
    }

    # datos para nuevas portadas
    $pagina =~ s/%%listado_portadas%%/$option_select/g;
    $pagina =~ s/%%listado_baseports%%/$option_select_base/g;
    $pagina =~ s/%%listado_paralelas%%/$option_select_paralelas/g;

    lib_utils::print_html($pagina);
}
