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
    # Rescatar parametros recibidos
    glib_cgi_05::new();
    $FORM{'validate'} = glib_cgi_05::param('validate');
    $FORM{'port_eliminar'} = glib_cgi_05::param('port_eliminar');
    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');

    my $msg_load = lib_utils::load_config_by_id($FORM{'_prontus_id'});
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Control de usuarios obligatorio chequeando la cookie
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    # Permiso de acceso
    if (($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ADMIN_PORT'} ne 'SI') or !lib_profile::check_profile_access('pltport')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_function_unavailable'));
    }

    my $msg;
    my $dir_port = $prontus_varglb::DIR_SERVER .
                 $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'} .
                 $prontus_varglb::DIR_EDIC .
                 $prontus_varglb::DIR_NROEDIC .
                 $prontus_varglb::DIR_PORT;

    my $origen = "$dir_port/$FORM{'port_eliminar'}";

    # lib_stdlog::print_err("origen[$origen]\n");
    if (!-f $origen) {
        glib_html_03::print_json_result(0, lib_lang::get_message("pltport_global_invalid_template"));
    }

    if ($FORM{'validate'} == 1) { # solo validacion. se termina acá.
        glib_html_03::print_json_result(1, '');
    }

    my $num_ports = keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}};
    if ($num_ports == 1) {
        glib_html_03::print_json_result(1, lib_lang::get_message("pltport_borrar_cannot_delete_last_homepage"));
    }

    unlink $origen;
    if (-s $origen) {
        $msg = lib_lang::get_message('pltport_borrar_template_not_deleted');
        glib_html_03::print_json_result(0, $msg);
    } else {
        &update_cfg_delete();
        # Duplica vistas
        foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
            my $origen_mv = "$dir_port-$mv/$FORM{'port_eliminar'}";
            unlink $origen_mv;
        }

        lib_utils::write_log(lib_lang::get_message('global_label_delete'), 'Portada', $origen);

        $msg = lib_lang::get_message('pltport_borrar_template_deleted');
        glib_html_03::print_json_result(1, $msg);
    }
}

sub update_cfg_delete {
    my $nomcfg = "$prontus_varglb::PRONTUS_ID.cfg";

    # Respalda antes de aplicar cambios.
    my $dir_backup = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/_unused";
    glib_fildir_03::check_dir($dir_backup);
    File::Copy::copy("$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/$nomcfg", "$dir_backup/$nomcfg.bak");

    my $buffer = glib_fildir_03::read_file("$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/$nomcfg");
    $buffer =~ s/ *PORT_PLTS *= *['"]$FORM{'port_eliminar'}(\(.*?\)){0,3}['"]//sg;

    # Elimina linea del cfg.
    $buffer =~ s/ *BASE_PORTS *= *['"]$FORM{'port_eliminar'}('|")//sg;

    # Guarda el archivo cfg.
    glib_fildir_03::write_file("$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/$nomcfg", $buffer);

    # touch a prontus_varglb para que apache recargue la configuración y libs
    lib_utils::update_reload_time();
}
