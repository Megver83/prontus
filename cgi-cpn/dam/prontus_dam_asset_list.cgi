#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ---------------------------------------------------------------

# ---------------------------------------------------------------
# PROPOSITO .
# -----------
# Mostrar el listado de assets de un artículo.
# ---------------------------------------------------------------
# HISTORIAL DE VERSIONES.
# ---------------------------
# 1.0.0 - 2/01/2018 - JOR - Primera version
# ---------------------------------------------------------------
use strict;
use utf8;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibsProntus = $Bin;
    unshift(@INC,$pathLibsProntus);

    $pathLibsProntus =~ s/\/[^\/]+\/?$//;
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
our $BD = undef;
our $TOT_X_PAG = 20;

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();
    $FORM{'_prontus_id'}    = glib_cgi_05::param('_prontus_id');
    $FORM{'txt'}            = glib_cgi_05::param('txt');
    $FORM{'size'}           = glib_cgi_05::param('size');

    $FORM{'pag'}            = glib_cgi_05::param('pag');
    $FORM{'pag'}            = 0 if ($FORM{'pag'} !~ /\d+/);

    $FORM{'type'}           = glib_cgi_05::param('type') || 'foto';

    $FORM{'tot_x_pag'}      = glib_cgi_05::param('tot_x_pag');
    $FORM{'img_filter'}     = glib_cgi_05::param('img_filter') || 'all';

    $TOT_X_PAG = $FORM{'tot_x_pag'} if ($FORM{'tot_x_pag'} > 20 && $FORM{'tot_x_pag'} < 100);

    my $msg_load = lib_utils::load_config_by_id($FORM{'_prontus_id'});

    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, "Error: configuración no encontrada. $msg_load");
    }
    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(0);


    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    # Conectar a BD
    my $msg_err_bd;
    ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (! ref($BD)) {
        glib_html_03::print_json_result(0, $msg_err_bd);
    }
    if (!lib_profile::check_profile_access('multimedia')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    &generar_listado();
}

sub generar_listado {
    my ($sql, $salida, @array_salida, $lafoto);
    my ($asset_art_id, $art_titu, $asset_file, $asset_art_wfoto, $asset_art_hfoto, $asset_type);
    my $filtro;
    my %pagination;

    # Filtro.
    $filtro  = "asset_type = ?";
    my @params = ($FORM{'type'});

    if ($FORM{'txt'} =~ /^\d{14}$/) {
        $filtro .= " and asset_art_id = ?";
        push(@params, $FORM{'txt'});
    } elsif ($FORM{'txt'}) {
        $filtro .= " and match (asset_search_wordkey) against (? in boolean mode) ";
        push(@params, $FORM{'txt'});
    }

    # Solo si es foto.
    if ($FORM{'type'} eq 'foto') {
        if ($FORM{'size'} eq 'small') {
            $filtro .= " and (asset_pix <= 480000)";
        }

        if ($FORM{'size'} eq 'medium') {
            $filtro .= " and (asset_pix > 480000 and asset_pix <= 1049088)";
        }

        if ($FORM{'size'} eq 'big') {
            $filtro .= " and (asset_pix > 1049088 and asset_pix <= 2073600)";
        }

        if ($FORM{'size'} eq 'superbig') {
            $filtro .= " and (asset_pix > 2073600)";
        }

        if ($FORM{'img_filter'} eq 'original') {
            $filtro .= " and (asset_original = 1)";
        }
    }

    my $total = &get_tot_artics($filtro, \@params);
    my $total_pags = POSIX::ceil($total / $TOT_X_PAG);
    my $reg_desde = $FORM{'pag'} * $TOT_X_PAG +1;

    my $next_pag = $FORM{'pag'} + 1;
    my $prev_pag = $FORM{'pag'} - 1;

    $pagination{'next_pag'} = $next_pag + 0;
    $pagination{'prev_pag'} = $prev_pag + 0;

    my $art_table = lib_utils::get_table('art');
    my $asset_table = lib_utils::get_table('asset');
    $sql = "select asset_art_id, art_titu, asset_file, asset_art_wfoto, asset_art_hfoto, asset_type from $asset_table left join $art_table on (art_id=asset_art_id) where $filtro order by asset_art_id desc, asset_pix desc, asset_file desc limit ?, ?";
    push(@params, ($reg_desde - 1));
    push(@params, $TOT_X_PAG);

    $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params ,\($asset_art_id, $art_titu, $asset_file, $asset_art_wfoto, $asset_art_hfoto, $asset_type));

    my $x = 0;
    while ($salida->fetch) {
        glib_str_03::correct_encode_utf8_string($art_titu);

        $asset_art_id =~ /(\d{8})/;
        my $dir_fecha = $1;
        my $archivo = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_ARTIC/$dir_fecha/imag/$asset_file";
        my $size;

        if ($asset_type eq 'foto') {
            $size = $asset_art_wfoto . "x" . $asset_art_hfoto . " px";
        } elsif ($asset_type eq 'video' || $asset_type eq 'audio') {
            $size = '';
            $archivo = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}/mm/$dir_fecha/mmedia/$asset_file";
        }

        my $edit_art = "/$prontus_varglb::DIR_CGI_CPAN/prontus_art_ficha.cgi?_prontus_id=$prontus_varglb::PRONTUS_ID&_ts=$asset_art_id";
        my $public_server_name = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_PROTOCOLO_FRONTEND'} .
        "://$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'}";

        my $friendly_foto = $archivo;
        $friendly_foto =~ s/(.*\/foto_\d+)\_(.*)$/$1\/$2/;

        push @array_salida, {
            'ts'                    => $asset_art_id,
            'relpath'               => $archivo,
            'friendly'              => $friendly_foto,
            'file'                  => $asset_file,
            'w'                     => $asset_art_wfoto,
            'h'                     => $asset_art_hfoto,
            'type'                  => $asset_type,
            'titular'               => $art_titu,
            'bytes'                 => -s $prontus_varglb::DIR_SERVER . $archivo,
            'size'                  => $size,
            'edit_art'              => $edit_art,
            'public_server_name'    => $public_server_name
        };

        $x++;
    }

    $salida->finish;

    if ($x == 0) {
        $pagination{'reg_desde'} = 0;
        $pagination{'reg_hasta'} = 0;
        $pagination{'next_pag'} = 0;
        $pagination{'total_regs'} = 0;
    } elsif ($x == 1) {
        $pagination{'total_regs'} = $x + 0;
        $pagination{'total_pags'} = $total_pags + 0;
        $pagination{'reg_desde'} = 1;
        $pagination{'reg_hasta'} = 1;
        $pagination{'current_page'} = $FORM{'pag'} + 0;
    } else {
        $pagination{'total_regs'} = $total + 0;
        $pagination{'total_pags'} = $total_pags + 0;
        $pagination{'reg_desde'} = $reg_desde + 0;
        $pagination{'reg_hasta'} = $reg_desde + $TOT_X_PAG - 1;
        if ($pagination{'reg_hasta'} > $pagination{'total_regs'}) {
            $pagination{'reg_hasta'} = $pagination{'total_regs'};
        }
        $pagination{'current_page'} = $FORM{'pag'} + 0;
    }

    my %result = (
        'status'        => 1,
        'msg'           => '',
        'data'          => \@array_salida,
        'pagination'    => \%pagination
    );

    glib_html_03::print_json_result_hash(\%result);
}

sub get_tot_artics {
    my $filtro = $_[0];
    my $params = $_[1];
    my ($sql, $salida, $tot, $count_art);

    my $asset_table = lib_utils::get_table('asset');
    $sql = "select count(*) from $asset_table where $filtro";
    $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, $params, \($count_art));
    $salida->fetch;
    $salida->finish;
    $count_art = '0' if $count_art eq '';
    return $count_art;
}
