#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ---------------------------------------------------------------
# PROPOSITO .
# -----------
# Busca artículos para completar campos del fid, relacionados manuales o campos de urls
# para los relacionados manuales retorna el TS del artículo
# para los campos de url retorna las urls friendly
# ---------------------------------------------------------------
use strict;
use warnings;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibsProntus = $Bin;
    unshift(@INC,$pathLibsProntus);
    $pathLibsProntus =~ s/\/[^\/]+$//;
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
use lib_prontus;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##
#use Data::Dumper;

our %FORM = ();
our $RESULTXPAG = 10;

main: {
    lib_utils::setUp();
    glib_cgi_05::new();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Control de usuarios obligatorio, aca se realiza la conexion a bd
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }
    if (!lib_profile::check_profile_access('art_publish')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    $FORM{'_titular'} = glib_cgi_05::param('titular-relacionados') || '';
    # elimina caracteres no letras
    $FORM{'_titular'} =~ s/[^\w '"]+//g;
    # hacemos trim del parámetro
    $FORM{'_titular'} =~ s/^\s+|\s+$//g;
    $FORM{'_ini'} = glib_cgi_05::param('_ini');
    $FORM{'_ini'} = 0 if (!$FORM{'_ini'});
    $FORM{'_ts_propio'} = glib_cgi_05::param('_ts_propio') || '';
    # hacemos trim del parámetro
    $FORM{'_ts_propio'} =~ s/^\s+|\s+$//g;
    $FORM{'_ts_propio'} = '' if ($FORM{'_ts_propio'} !~ /^\d{14}$/);
    # si debo incluir las URLs de los artículos dentro de la estructura de datos retornada.
    $FORM{'_retornar_urls'} = glib_cgi_05::param('_retornar_urls') || 0;
    # hacemos "cast a boolean"
    $FORM{'_retornar_urls'} = $FORM{'_retornar_urls'} && 1;

    $FORM{'_relac_secc'} = glib_cgi_05::param('_relac_secc') || 0;
    $FORM{'_relac_tem'} = glib_cgi_05::param('_relac_tem') || 0;
    $FORM{'_relac_subt'} = glib_cgi_05::param('_relac_subt') || 0;

    my ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (!ref($BD)) {
        lib_stdlog::print_err("DB Connection Error: $msg_err_bd\n");
        glib_html_03::print_json_result(0, $msg_err_bd);
    }

    my %data;
    $data{'query'} = $FORM{'_titular'};
    $data{'status'} = '0';
    $data{'msg'} = '';

    $data{'resultados'} = &parsear_resultados($BD);
    $data{'status'} = 1;
    glib_html_03::print_json_result_hash(\%data);
}

sub parsear_resultados {
    my $BD = $_[0];
    my %resultados = ('total' => 0, 'paginas' => 0);

    # calculamos la string de hora yyyymmddhhnn para controlar contra fecha de publicacion y expiracion.
    my $fechahoranow = POSIX::strftime('%Y%m%d%H%M', localtime);

    # f1 /prontus_id/site/artic/aaaammdd/pags/aaaammddhhnnss.ext; no necesita datos adicionales
    # select para contar
    my $art_table = lib_utils::get_table('art');
    my $urlf5_table = lib_utils::get_table('urlf5');
    my $sql = "select count(art_id) from $art_table ";
    # select para obtener resultados
    my $sql2 = "select art_titu, art_id, art_tipoficha, art_extension, urlf5_url from $art_table";
    $sql2 .= " left join $urlf5_table on (art_id = urlf5_subtypeid) ";

    my (@params, $filter);
    # busca por timestamp
    if ($FORM{'_titular'}=~ /\d{14}/) {
        $filter= "where art_id = ? and art_alta = 1 and art_fechaphorap <= ? and art_fechaehorae >= ? and art_id != ? ";
        @params = ($FORM{'_titular'}, $fechahoranow, $fechahoranow, $FORM{'_ts_propio'});
    }
    # busca por titular
    elsif ($FORM{'_titular'} ne '') {
        $filter = "where art_titu like ? and art_alta = 1 and art_fechaphorap <= ? and art_fechaehorae >= ? and art_id != ? ";
        @params = ("%$FORM{'_titular'}%", $fechahoranow, $fechahoranow, $FORM{'_ts_propio'});
    }
    # lista todos los artículos publicables
    else {
        $filter = "where art_alta = 1 and art_fechaphorap <= ? and art_fechaehorae >= ? and art_id != ? ";
        @params = ($fechahoranow, $fechahoranow, $FORM{'_ts_propio'});
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ACTIVAR_FIDS_SIN_VISTA'} ne 'NO') {
        my %fids_visibles = %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}->{'FIDS_CONTENIDO'}};
        if (scalar keys %fids_visibles > 0) {
            push @params, keys(%fids_visibles);
            my $param_str_visibles = ', ?' x scalar keys(%fids_visibles);
            $param_str_visibles = substr $param_str_visibles, 2;
            $filter .= " and art_tipoficha in ($param_str_visibles) ";
        }
    }

    if ($FORM{'_relac_secc'}) {
        push(@params, ($FORM{'_relac_secc'}, $FORM{'_relac_secc'}, $FORM{'_relac_secc'}));
        $filter .= "and (art_idsecc1 = ? or art_idsecc2 = ? or art_idsecc3 = ?)";

        if ($FORM{'_relac_tem'}) {
            push(@params, ($FORM{'_relac_tem'}, $FORM{'_relac_tem'}, $FORM{'_relac_tem'}));
            $filter .= "and (art_idtemas1 = ? or art_idtemas2 = ? or art_idtemas3 = ?)";

            if ($FORM{'_relac_subt'}) {
                push(@params, ($FORM{'_relac_subt'}, $FORM{'_relac_subt'}, $FORM{'_relac_subt'}));
                $filter .= "and (art_idsubtemas1 = ? or art_idsubtemas2 = ? or art_idsubtemas3 = ?)";
            }
        }
    }

    $sql .= $filter;
    $sql2 .= $filter . "order by art_id desc limit ?, ?";

    # ponemos el conteo de artículos encontrados en $resultados{'total'}
    my $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($resultados{'total'}));
    $salida->fetch;
    $salida->finish;

    # si hay algún resultado, hacemos la búsqueda completa.
    if ($resultados{'total'} > 0) {
        # punto de inicio: página actual x resultados por página
        my $limit_inicial = $FORM{'_ini'} * $RESULTXPAG;
        if ($limit_inicial > $resultados{'total'}) {
            $limit_inicial = 0;
        }

        $resultados{'paginas'} = POSIX::ceil($resultados{'total'} / $RESULTXPAG);
        $resultados{'next_page'} = $FORM{'_ini'} + 1;
        $resultados{'next_page'} = '' if ($resultados{'next_page'} >= $resultados{'paginas'});
        $resultados{'prev_page'} = $FORM{'_ini'} - 1;
        $resultados{'prev_page'} = '' if ($resultados{'prev_page'} < 0);

        $resultados{'last_page'} = $resultados{'paginas'} - 1;
        $resultados{'last_page'} = 1 if ($resultados{'last_page'} == 0);

        $resultados{'curr_page'} = $FORM{'_ini'} + 1;
        $resultados{'curr_page'} = $resultados{'paginas'} if ($resultados{'curr_page'} > $resultados{'paginas'});

        push(@params, $limit_inicial);
        push(@params, $RESULTXPAG);

        $salida = glib_dbi_03::ejecutar_sql_param($BD, $sql2, \@params);

        my $relbase_path = '';
        my $relpath_artic = '';
        my @filas;
        while (my $row = $salida->fetchrow_hashref) {
            glib_str_03::correct_encode_utf8($row);
            my %result;
            $result{'art_titu'} = $row->{'art_titu'};
            $result{'art_titu_minitext'} = lib_prontus::get_minitext_value($row->{'art_titu'});
            $result{'art_ts'} = $row->{'art_id'};
            $result{'art_tipo'} = $row->{'art_tipoficha'};

            if ($FORM{'_retornar_urls'}) {
                # Arma friendly url
                my %artic_data = (
                    'fid' => $row->{'art_tipoficha'},
                    'url' => $row->{'urlf5_url'},
                    'ts' => $row->{'art_id'},
                    'prontus_id'  => $prontus_varglb::PRONTUS_ID,
                    'mv' => '',
                    'ext' => $row->{'art_extension'}
                );
                $result{'art_url'} = lib_prontus::parse_filef('%%_fileurl%%', \%artic_data);
            }
            push @filas, \%result;
        }
        $resultados{'filas'} = \@filas;
        $salida->finish;
    } else {
        $resultados{'curr_page'} = 0;
        $resultados{'last_page'} = 0;
        $resultados{'prev_page'} = 0;
        $resultados{'next_page'} = 0;
        $resultados{'paginas'} = 0;
        $resultados{'total'} = 0;
    }
    return \%resultados;
}
