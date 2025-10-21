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
use lib_ports;
use lib_profile;
use lib_prontus;
use lib_users;
use lib_utils;
use lib_waitlock;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();

    my %FORM;
    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');
    $FORM{'validate'} = glib_cgi_05::param('validate');
    $FORM{'port_intercambiar_origen'} = glib_cgi_05::param('port_intercambiar_origen');
    $FORM{'port_intercambiar_destino'} = glib_cgi_05::param('port_intercambiar_destino');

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

    my $dir_port = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}$prontus_varglb::DIR_EDIC$prontus_varglb::DIR_NROEDIC$prontus_varglb::DIR_PORT";
    my $port1 = "$dir_port/$FORM{'port_intercambiar_origen'}";
    my $port2 = "$dir_port/$FORM{'port_intercambiar_destino'}";

    if ((! -f $port1) || (! -f $port2)) {
        glib_html_03::print_json_result(0, lib_lang::get_message("pltport_intercambiar_invalid_templates"));
    }

    if ($FORM{'port_intercambiar_origen'} eq $FORM{'port_intercambiar_destino'}) {
        glib_html_03::print_json_result(0, lib_lang::get_message('pltport_intercambiar_same_templates'));
    }

    if ($FORM{'validate'} == 1) {
        glib_html_03::print_json_result(1, '');
    }

    # variables para facilitar lectura del codigo
    my $prontus_id = $prontus_varglb::PRONTUS_ID;
    my $origen = $FORM{'port_intercambiar_origen'};
    my $destino = $FORM{'port_intercambiar_destino'};
    my $origen_plt_extra = join(';', @{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$origen}{'plt_paralela'}});
    my $destino_plt_extra = join(';', @{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$destino}{'plt_paralela'}});

    my $conf_origen = "PORT_PLTS = '$origen($prontus_varglb::CONFIG{$prontus_id}{'PORT_PLTS'}{$origen}{'label'})($origen_plt_extra)'";
    my $conf_destino = "PORT_PLTS = '$destino($prontus_varglb::CONFIG{$prontus_id}{'PORT_PLTS'}{$destino}{'label'})($destino_plt_extra)'";
    my ($new_conf_origen, $new_conf_destino) = ('', '');

    my $conf_path = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/$prontus_varglb::PRONTUS_ID-port.cfg";
    my $port_conf = glib_fildir_03::read_file($conf_path);

    my $update_conf = 0;

    if ($origen_plt_extra ne '' && $destino_plt_extra eq '') {
        $new_conf_origen = "PORT_PLTS = '$origen($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$origen}{'label'})()'";
        $new_conf_destino = "PORT_PLTS = '$destino($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$destino}{'label'})($origen_plt_extra)'";
        $update_conf = 1;
    } elsif ($origen_plt_extra eq '' && $destino_plt_extra ne '') {
        $new_conf_origen = "PORT_PLTS = '$origen($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$origen}{'label'})($destino_plt_extra)'";
        $new_conf_destino = "PORT_PLTS = '$destino($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$destino}{'label'})()'";
        $update_conf = 1;
    }

    if ($update_conf) {
        $port_conf =~ s/\Q$conf_origen\E/$new_conf_origen/sg;
        $port_conf =~ s/\Q$conf_destino\E/$new_conf_destino/sg;
        glib_fildir_03::write_file($conf_path, $port_conf);
    }

    # intercambiar plantillas
    my $ret = &intercambiar_files($port1, $port2);

    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        $port1 = "$dir_port-$mv/$origen";
        $port2 = "$dir_port-$mv/$destino";
        $ret = &intercambiar_files($port1, $port2);
    }

    # intercambiar contenido en todas las vistas
    my $dst_port = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_EDIC/base$prontus_varglb::DIR_PORT";

    $port1 = "$dst_port/$origen";
    $port2 = "$dst_port/$destino";

    $ret = &intercambiar_files($port1, $port2);

    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        $port1 = "$dst_port-$mv/$origen";
        $port2 = "$dst_port-$mv/$destino";
        $ret = &intercambiar_files($port1, $port2);
    }

    # Intercambiar XML
    # Directorio de destino de los xml de port
    my $dst_xml = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_EDIC/base/xml";

    # compone nombre de xml
    my $nomport1_xml = $origen;
    $nomport1_xml =~ s/\.\w+$/\.xml/;

    my $nomport2_xml = $destino;
    $nomport2_xml =~ s/\.\w+$/\.xml/;

    $port1 = "$dst_xml/" . $nomport1_xml;
    $port2 = "$dst_xml/" . $nomport2_xml;

    $ret = &intercambiar_files($port1, $port2);

    # Intercambiar salida RSS
    # Directorio de destino de los xml de port
    my $dst_rss = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_EDIC/base/rss";

    $port1 = "$dst_rss/$nomport1_xml";
    $port2 = "$dst_rss/$nomport2_xml";

    $ret = &intercambiar_files($port1, $port2);

    # Intercambiar plantilla RSS
    my $dst_rss_plt = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}$prontus_varglb::DIR_EDIC$prontus_varglb::DIR_NROEDIC/rss";

    $port1 = "$dst_rss_plt/$nomport1_xml";
    $port2 = "$dst_rss_plt/$nomport2_xml";

    $ret = &intercambiar_files($port1, $port2);
    # Se Logea esta accion
    lib_utils::write_log(lib_lang::get_message('pltport_intercambiar_label'), lib_lang::get_message('pltport_intercambiar_homepage'), $FORM{'port_intercambiar_origen'} . ' <-> '. $FORM{'port_intercambiar_destino'});

    # Borra cache de no publicados
    lib_ports::borrar_json_artic_pubs();

    glib_html_03::print_json_result(1, lib_lang::get_message('pltport_intercambiar_templates_exchanged'));
}

sub intercambiar_files {
    my ($path1, $path2) = @_;

    # lib_stdlog::print_err("[$path1] [$path2]\n\n");

    if ((! -f $path1) || (! -f $path2)) {
        return 0;
    };

    my $buffer1 = glib_fildir_03::read_file($path1);
    my $buffer2 = glib_fildir_03::read_file($path2);

    # Sobre-escribe path1 con path2
    glib_fildir_03::write_file($path1, $buffer2);

    # Sobre-escribe path2 con buffer1
    glib_fildir_03::write_file($path2, $buffer1);
}
