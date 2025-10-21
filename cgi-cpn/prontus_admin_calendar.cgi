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
# Manejar la funcionalidad de regeneración de calendarios.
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
use POSIX;
use Session;
use URI::Escape;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_helper;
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

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(1);
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('maintenance')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
    }

    my ($base, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (! ref($base)) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_err_bd);
    }

    # Generar pagina final
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_calendar.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    my %art_tipos = lib_helper::get_valid_art_types();

    # Se muestran solo los que estan configurados
    my @fidlist;

    #generar los radiobuttons de los fids
    my $filas_tabla_radio_fids = '';
    foreach my $fid (sort keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}}) {
        my $label = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$fid}{'label'};
        push @fidlist, {label    => $label, value   => $fid, checked => 0};

        $filas_tabla_radio_fids .= '<div class="row rowfix pad-top-bot2">'
            . '<div class="pad-lef-rig0 col-xs-12 over-hidden-x"><label>' . $label . '</label></div>';

        $filas_tabla_radio_fids .= '<div class="col-xs-6"><input type="radio" class="INPUT_FIDS_REGEN_CALENDAR" value="inc_' . $fid . '" name="' . $fid . '"></div>' . "\n";
        $filas_tabla_radio_fids .= '<div class="col-xs-6"><input type="radio" class="INPUT_FIDS_REGEN_CALENDAR" value="exc_' . $fid . '" name="' . $fid . '"></div>' . "\n";


        $filas_tabla_radio_fids .= '</div>';
    }

    # <option>s de años
    my $anios = &get_options_anios();
    $pagina =~ s/%%anios%%/$anios/g;

    # listado json de años y meses
    my $anios_meses = &get_json_anios_meses();
    $pagina =~ s/%%anios_meses%%/$anios_meses/g;
    $pagina =~ s/%%filas_tabla_radio_fids%%/$filas_tabla_radio_fids/g;

    lib_utils::print_html($pagina);
}

sub get_json_anios_meses {
    my $art_table = lib_utils::get_table('art');
    my $query = "select distinct substring(art_fechap, 1, 4) as anio, substring(art_fechap, 5, 2) as mes from $art_table where art_alta = 1 order by anio, mes limit 1";
    my ($anio, $mes);
    my $salida = glib_dbi_03::ejecutar_sql_bind($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID}, $query, \($anio, $mes));
    my %aniosmeses;
    $salida->fetch;
    $salida->finish;
    my $anio_actual = POSIX::strftime("%Y", localtime);
    my $mes_actual = POSIX::strftime("%m", localtime);
    do {
        if ($anio < $anio_actual) {
            for (my $mes = 1; $mes <= 12; $mes++) {
                my $mes_str = $mes;
                $mes_str = '0' . $mes if $mes < 10;
                push @{$aniosmeses{$anio}}, $mes_str;
            }
        } else {
            for (my $mes = 1; $mes <= $mes_actual; $mes++) {
                my $mes_str = $mes;
                $mes_str = '0' . $mes if $mes < 10;
                push @{$aniosmeses{$anio}}, $mes_str;
            }
        }
        $anio += 1;
    } while ($anio <= $anio_actual);
    my $anios_meses = JSON::encode_json(\%aniosmeses);
    return $anios_meses;
}

# Obtiene el primer año con artículos publicados.
# Devuelve una lista de <option> desde ese año hasta el actual.
sub get_options_anios {
    my $art_table = lib_utils::get_table('art');
    my $query = "select distinct substring(art_fechap, 1, 4) as anio from $art_table where art_alta = 1 order by art_fechap limit 1";
    my ($anio);
    my $salida = glib_dbi_03::ejecutar_sql_bind($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID}, $query, \($anio));
    $salida->fetch;
    $salida->finish;
    my $anios = "";
    my $anio_actual = POSIX::strftime("%Y", localtime);
    do {
        $anios = "<option value=\"$anio\">$anio</option>" . $anios;
        $anio += 1;
    } while ($anio <= $anio_actual);
    return $anios;
}
