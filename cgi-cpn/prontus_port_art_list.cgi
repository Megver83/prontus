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
use Digest::MD5;
use File::Copy;
use JSON;
use Session;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_html_03;
use glib_str_03;
use lib_artic;
use lib_bd;
use lib_cookies;
use lib_encodes;
use lib_helper;
use lib_lang;
use lib_parser;
use lib_ports;
use lib_profile;
use lib_prontus;
use lib_search;
use lib_tax;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

our (%TABLA_SECC, %TABLA_TEMAS, %TABLA_SUBTEMAS);

our %HASH_ARTIC_PUBS = ();
our %FORM = ();

our %HASH_VB = ();
our %HASH_ORDEN = ();
our %HASH_AREA = ();
our $PORT_CHECKSUM = ''; # almacena un md5sum del xml para comparaciones al guardar una portada.
our %HASH_EXT = ();
our %HASH_PUB = ();
our %HASH_AREA_LOOPS = ();
our $PUBLIC_SERVER_NAME = '';
our $PORT_PUB = '';
our $BD = undef;

main: {
    lib_utils::setUp();

    # Rescatar parametros recibidos
    glib_cgi_05::new();

    #  'P' (fecha public, default)  / 'T' (titular) / 'C' creacion
    $FORM{'_orden_lista'} = glib_cgi_05::param('_orden_lista');
    $FORM{'_orden_lista'} = 'CD' if ($FORM{'_orden_lista'} !~ /^(P|T|C|S|)(A|D)$/);

    $FORM{'_solo_artic_areas'} = glib_cgi_05::param('_solo_artic_areas') || 0;
    $FORM{'_version'} = glib_cgi_05::param('_version') || '';

    # base
    $FORM{'_edic'} = glib_cgi_05::param('_edic');
    # portada.html
    $FORM{'_port'} = glib_cgi_05::param('_port') || '';

    $FORM{'_edic'} = 'base' if ($FORM{'_edic'} eq '');
    $FORM{'_visible'} = glib_cgi_05::param('visible');
    $FORM{'_visible'} = '' if $FORM{'_visible'} eq '0';

    # 0/1
    $FORM{'_search'} = glib_cgi_05::param('_search');
    $FORM{'_search'} =~ s/[^01]//g;

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');
    # valida el identificador de prontus
    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_prontus_id'));
    }

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Control de usuarios obligatorio, aca se realiza la conexion a bd
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    # Permiso de acceso
    if (!lib_profile::check_profile_access('ports', 'art_list')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_function_unavailable'));
    }

    lib_stdlog::print_err("[". glib_hrfec_03::get_dtime_pack4()."][$prontus_varglb::USERS_USR][Port ART List][$FORM{'_port'}]\n");
    my @campos    = glib_cgi_05::param();
    foreach my $campo (sort @campos) {
        lib_stdlog::print_err("[$campo => $glib_cgi_05::FORM{$campo}]\n");
    }

    # filas por pag
    $FORM{'_filas_x_pag'} = glib_cgi_05::param('_filas_x_pag');
    $FORM{'_filas_x_pag'} = 25 if (int($FORM{'_filas_x_pag'}) < 25);

    $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MAX_NRO_ARTIC'} = $FORM{'_filas_x_pag'};

    $FORM{'_first_value'} = glib_cgi_05::param('_first_value');
    $FORM{'_first_value'} = 0 if $FORM{'_first_value'} eq '';

    $FORM{'save_search'} = glib_cgi_05::param('save_search');
    $FORM{'name_search'} = glib_cgi_05::param('name_search');

    # Se carga el Hash de Articulos publicados en portadas
    %HASH_ARTIC_PUBS = lib_ports::load_artic_pubs();

    # obtengo un checksum del xml de la portada para comparaciones posteriores.
    $PORT_CHECKSUM = lib_prontus::get_md5sum_xml_port($FORM{'_port'}) if ($FORM{'_port'});
    # lib_stdlog::print_err("MD5 de $FORM{'_port'}: $port_xml_md5sum\n");

    # Conectar a BD siempre
    my $msg_err_bd;
    ($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID}, $msg_err_bd) = lib_bd::conectar_prontus_bd();

    if (!ref($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID})) {
        glib_html_03::print_json_result(0, $msg_err_bd);
    }

    # carga los datos de todos los usuarios para mostrarlos en el listado
    my ($res, $err_msg) = lib_users::load_all_user_data();
    if (!$res) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('global_error_user_data', $err_msg));
    }

    # Carga las taxonomias de una sola vez.
    %TABLA_SECC     = lib_tax::carga_hash_seccion($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID});
    %TABLA_TEMAS    = lib_tax::carga_hash_temas($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID});
    %TABLA_SUBTEMAS = lib_tax::carga_hash_subtemas($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID});

    my $xml_path = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_EDIC . "/$FORM{'_edic'}/xml/$FORM{'_port'}";
    if ($FORM{'_solo_artic_areas'} && $FORM{'_version'}) {
        $xml_path = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_EDIC . "/$FORM{'_edic'}/xml/bak/$FORM{'_version'}";
    } else {
        $xml_path =~ s/\.\w+$/\.xml/;
    }

    &generar_hash_articulos_pub($xml_path);
    %HASH_AREA_LOOPS = &get_loops_from_plt();

    # _solo_artic_areas es true si guardaron la portada, se recargan las áreas solamente.
    if ($FORM{'_solo_artic_areas'}) {
        &build_json_artic_areas();
    } else {
        # recarga áreas y listado de artículos.
        &build_json($xml_path);
    }
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# -------------
#
sub get_loops_from_plt {
    # plantillas de port
    my $dir_tpl_port = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'} . $prontus_varglb::DIR_EDIC . $prontus_varglb::DIR_NROEDIC . $prontus_varglb::DIR_PORT;

    my $dir_macros = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/plantillas/edic/nroedic/macros";
    my $path_tpl   = "$dir_tpl_port/$FORM{'_port'}";
    my %loops;
    return %loops if ($FORM{'_port'} eq '');

    my $mv         = '';
    my $buffer     = lib_prontus::carga_buffer_plt($path_tpl, $dir_macros, $mv);

    while ($buffer =~ /%%loop(\d+)(?:\(([^)]*)\))?%%.*?%%\/loop%%/sg) {
        my ($nro, $props) = ($1, $2);
        my ($nombre, $fids, $limite) = ('', '', '');

        # Despulgar
        $props =~ s/^ //g;
        $props =~ s/ $//g;
        $props =~ s/,$//g;

        # Obtiene el nombre y lo borra del string
        if ($props =~ s/^["']([^"']+)["']//s) {
            $nombre = $1;
            $nombre =~ s/^ //g;
            $nombre =~ s/ $//g;

            # elimina espacios y comas que pueden quedar despues de borrar el nombre
            $props =~ s/^[ ,]//g;
            $props =~ s/ $//g;

            if ($props =~ /^(fid_[^,]+),\s*(\d+)?$/s) { # fids y limite.
                $fids = $1;
                $limite = $2;
            } elsif ($props =~ /^(fid_[^,]+)$/s) { # solo fids
                $fids = $1;
            } elsif ($props =~ /^(\d+)$/s) { # solo limite.
                $limite = $1;
            }
        } else {
            if ($props =~ /^([^,]+),\s*(fid_[^,]+),?\s*(\d+)?$/s) { # nombre, fids, limite
                $nombre = $1;
                $fids = $2;
                $limite = $3;
            } elsif ($props =~ /^(fid_[^,]+),\s*(\d+)$/s) { # sin nombre, fids y limite
                $fids = $1;
                $limite = $2;
            } elsif ($props =~ /^(fid_[^,]+)$/s) { # sin nombre, fids
                $fids = $1;
            } elsif ($props =~ /^([^,]+),\s*(\d+)$/s) { # nombre y limite.
                $nombre = $1;
                $limite = $2;
            } elsif ($props =~ /^(\d+)$/s) { # sin nombre, limite.
                $limite = $1;
            } else {
                $nombre = $props;
            }
        }

        $nombre = "" if ($nombre eq '""' || $nombre eq "''");

        my @fid_array = split(/\|/, $fids);
        my %fidhash;
        foreach my $fid (@fid_array) {
            if (defined($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$fid})) {
                $fidhash{$fid} = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$fid}{'label'};
            }
        }

        # Si existe un limite global, se aplica.
        $limite = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_AREA_MAX_ARTICS'} if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_AREA_MAX_ARTICS'} ne '');

        if (!defined($loops{$nro}{"limite"}) || $loops{$nro}{"limite"} < 1) {
            $loops{$nro}{"limite"} = int($limite);
        }
        if (!defined($loops{$nro}{"nombre"}) || $loops{$nro}{"nombre"} eq "") {
            $loops{$nro}{"nombre"} = $nombre;
        }

        if (!defined($loops{$nro}{"fids"})) {
            $loops{$nro}{"fids"} = \%fidhash;
        }
    }
    return %loops;
}


sub build_pagination {
    my %data = ('ult_reg' => $_[0]);
    my $sql = $_[1];
    my $param_ref = $_[2];

    $sql =~ s/select .+ from /select count(art_id) from /;
    $sql =~ s/order by .+ limit .+$//;

    my $total_query = "select count(*) from ($sql) total";

    my $tot_reg;
    my $salida = glib_dbi_03::ejecutar_sql_bind_param($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID}, $total_query, $param_ref, \($tot_reg));
    $salida->fetch;
    $salida->finish;

    $tot_reg = 0 if ($tot_reg <= 0);

    if ($data{'ult_reg'} == $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MAX_NRO_ARTIC'}) {
        $data{'ult_reg'} = $FORM{'_first_value'} + $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MAX_NRO_ARTIC'};
    } else {
        $data{'ult_reg'} = $tot_reg;
    }

    $FORM{'_first_value'}++;

    if ($tot_reg > $data{'ult_reg'}) {    # habilitar link siguiente
        $data{'next'} = $data{'ult_reg'};

        my $from_ultpag = $tot_reg - ($tot_reg % $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MAX_NRO_ARTIC'});
        $from_ultpag -= $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MAX_NRO_ARTIC'} if ($tot_reg % $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MAX_NRO_ARTIC'}) == 0;

        $data{'last'} = $from_ultpag;
    } else {
        $data{'next'} = -1;
    }

    if ($FORM{'_first_value'} > $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MAX_NRO_ARTIC'}) {    # habilitar link anterior

        $data{'prev'}  = ($FORM{'_first_value'} - 1) - $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MAX_NRO_ARTIC'};
        $data{'first'} = 0;

    } else {                                                     # deshabilitarlo.
        $data{'prev'} = -1;
    }

    if ($tot_reg == 0) {
        $data{'result'} = '';
    } else {
        $data{'result'} = "$FORM{'_first_value'}/$data{'ult_reg'}/$tot_reg";    # No hay para que informar cuantos encontro.
    }

    $tot_reg = 0 if ($tot_reg eq '');

    $data{'total'} = $tot_reg;

    return \%data;
}


sub check_artic_pub {
    my ($ts, $hash) = @_;
    my %data;

    if ($hash->{$ts}) {
        foreach my $edic (keys %{$hash->{$ts}}) {
            $data{$edic} = $hash->{$ts}->{$edic};
        }
    }

    return \%data;
}

# ---------------------------------------------------------------
sub build_json {
    my $xml_port_path = $_[0];

    my $orderby = '';
    if ($FORM{'_orden_lista'} eq 'PD') {
        $orderby = ' order by art_fechaphorap desc';
    } elsif ($FORM{'_orden_lista'} eq 'TD') {
        $orderby = ' order by art_titu desc';
    } elsif ($FORM{'_orden_lista'} eq 'CD') {
        $orderby = ' order by art_id desc';
    } elsif ($FORM{'_orden_lista'} eq 'SD') {
        $orderby = ' order by art_total_size desc';
    } elsif ($FORM{'_orden_lista'} eq 'PA') {
        $orderby = ' order by art_fechaphorap asc';
    } elsif ($FORM{'_orden_lista'} eq 'TA') {
        $orderby = ' order by art_titu asc';
    } elsif ($FORM{'_orden_lista'} eq 'CA') {
        $orderby = ' order by art_id asc';
    } elsif ($FORM{'_orden_lista'} eq 'SA') {
        $orderby = ' order by art_total_size asc';
    }

    my $art_table = lib_utils::get_table('art');
    my $urlf5_table = lib_utils::get_table('urlf5');
    my $sql = "select art_id, art_alta, art_idsecc1, art_idtemas1, art_idsubtemas1, art_dirfecha, art_titu, art_extension,";
    $sql .= " art_tipoficha, art_idusr, art_imag_size, art_fechap, art_horap, art_fechae,";
    $sql .= " art_horae, art_fechaphorap, art_total_size, art_disk_size, art_s3_size, art_modtime";
    my $join = " from $art_table ";
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
        $sql .= ", urlf5_url";
        $join .= " left join $urlf5_table on art_id = urlf5_subtypeid";
    }
    $sql .= $join;

    # filtros por multitags
    if (($FORM{'multitag_s'} =~ /^\d+$/) && ($FORM{'multitag_s'} > 0)) {
        my $multitag_art_s_table = lib_utils::get_table('multitag_art_s');
        $sql .= " left join $multitag_art_s_table on art_id = multitag_art_s_art_id";
    }

    if (($FORM{'multitag_t'} =~ /^\d+$/) && ($FORM{'multitag_t'} > 0)) {
        my $multitag_art_t_table = lib_utils::get_table('multitag_art_t');
        $sql .= " left join $multitag_art_t_table on art_id = multitag_art_t_art_id";
    }

    if (($FORM{'multitag_st'} =~ /^\d+$/) && ($FORM{'multitag_st'} > 0)) {
        my $multitag_art_st_table = lib_utils::get_table('multitag_art_st');
        $sql .= " left join $multitag_art_st_table on art_id = multitag_art_st_art_id";
    }

    my ($filtros, $filref, @params) = &genera_filtros();
    if ($filtros ne '') {
        $filtros = "where $filtros";
    }
    $sql .= " $filtros group by art_id $orderby limit $FORM{'_first_value'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MAX_NRO_ARTIC'}";

    lib_stdlog::print_err("sql[$sql]\n");

    my $salida = glib_dbi_03::ejecutar_sql_param($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID}, $sql, \@params);
    my $nro_filas = 0;
    my @artics;

    # quitamos el protocolo de la URL si lo trae
    $PUBLIC_SERVER_NAME = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'};

    $PUBLIC_SERVER_NAME = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_PROTOCOLO_FRONTEND'} ."://".$PUBLIC_SERVER_NAME;

    while (my $row = $salida->fetchrow_hashref) {
        if ($nro_filas < $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MAX_NRO_ARTIC'}) {
            glib_str_03::correct_encode_utf8($row);
            $row->{'art_titu_corto'} = lib_prontus::ajusta_nchars($row->{'art_titu'}, 62, 1);

            my $artic_url = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_ARTIC . '/' . $row->{'art_dirfecha'} . $prontus_varglb::DIR_PAG . '/' . $row->{'art_id'} . '.' . $row->{'art_extension'};

            if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
                my %artic_data = (
                    'fid' => $row->{'art_tipoficha'},
                    'url' => $row->{'urlf5_url'},
                    'ts' => $row->{'art_id'},
                    'prontus_id'  => $prontus_varglb::PRONTUS_ID,
                    'mv' => '',
                    'ext' => $row->{'art_extension'}
                );

                $artic_url = lib_prontus::parse_filef('%%_fileurl%%', \%artic_data);
            }

            if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USAR_PUBLIC_SERVER_NAME_VER_ARTIC'} eq 'SI') {
                $artic_url = $PUBLIC_SERVER_NAME . $artic_url;
            }

            my $art_horap  = $row->{'art_horap'};
            if ($art_horap) {
                $art_horap = substr($art_horap, 0, 2) . ':' . substr($art_horap, 2, 4);
            } else {
                $art_horap = '00:00';
            }

            my $expiracion = "";
            if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CONTROL_FECHA'} eq 'SI' &&
                ($row->{'art_fechae'}) && ($row->{'art_fechae'} ne '9' x 8)) {
                my $art_horae  = $row->{'art_horae'};
                if ($art_horae) {
                    $art_horae = substr($art_horae, 0, 2) . ':' . substr($art_horae, 2, 4);
                } else {
                    $art_horae = '00:00';
                }
                $expiracion = glib_hrfec_03::des_normaliza_fecha($row->{'art_fechae'}) . ' ' . $art_horae;
            }

            my $users_nom = '';
            if (defined($prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$row->{'art_idusr'}}{'USERS_NOM'})) {
                $users_nom = $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$row->{'art_idusr'}}{'USERS_NOM'};
            }

            my %data = ('autor'                 => $users_nom,
                        'titular'               => lib_encodes::escape_xml($row->{'art_titu'}),
                        'titular_corto'         => lib_encodes::escape_xml($row->{'art_titu_corto'}),
                        'fechapub'              => glib_hrfec_03::des_normaliza_fecha($row->{'art_fechap'}) . ' ' . $art_horap,
                        'fechaexp'              => $expiracion,
                        'ts'                    => $row->{'art_id'},
                        'id'                    => int($row->{'art_id'}),
                        'disk_size'             => lib_prontus::format_bin_bytes($row->{'art_disk_size'}),
                        's3_size'               => lib_prontus::format_bin_bytes($row->{'art_s3_size'}),
                        'total_size'            => lib_prontus::format_bin_bytes($row->{'art_total_size'}),
                        'fid'                   => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$row->{'art_tipoficha'}}{'label'},
                        'fidplt'                => $row->{'art_tipoficha'},
                        'nom_seccion'           => $TABLA_SECC{$row->{'art_idsecc1'}}{'nombre'},
                        'id_seccion'            => int($row->{'art_idsecc1'}),
                        'nom_tema'              => $TABLA_TEMAS{$row->{'art_idtemas1'}}{'nombre'},
                        'id_tema'               => int($row->{'art_idtemas1'}),
                        'nom_subtema'           => $TABLA_SUBTEMAS{$row->{'art_idsubtemas1'}}{'nombre'},
                        'id_subtema'            => int($row->{'art_idsubtemas1'}),
                        'alta'                  => int($row->{'art_alta'}),
                        'art_url'               => $artic_url,
                        'tiene_vista'           => lib_helper::can_have_view($row->{'art_tipoficha'}),
                        'friendly_urls_version' => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'},
                        'tiene_fotos'           => 0
                       );

            # indica si el articulo es publicable segun su fecha de expiracion (si es que tiene);
            $data{'st_pub'} = lib_artic::get_potencialpub($row->{'art_alta'}, $row->{'art_fechap'}, $row->{'art_horap'}, $row->{'art_fechae'}, $row->{'art_horae'});
            $data{'portadas'} = &check_artic_pub($row->{'art_id'}, \%HASH_ARTIC_PUBS);

            my $xml_path = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_ARTIC . '/' . $row->{'art_dirfecha'} . '/xml/' . $row->{'art_id'} . '.xml';

            if (!-f $xml_path) {
                # articulo corrupto
                $data{'corrupto'} = 1;
                $data{'corrupto_msg'} = lib_lang::get_message('global_no_xml_file');
                $data{'corrupto_num'} = 0;
                $data{'ult_modif'} = 0;
            } else {
                $data{'corrupto'} = 0;
            }
            # fecha modificacion articulo
            my $modtime = 0;
            if(!$row->{'art_modtime'}) {
                $modtime = (stat($xml_path))[9];
                $modtime = glib_hrfec_03::time2ts($modtime);
            } else {
                $modtime = glib_hrfec_03::time2ts($row->{'art_modtime'});
            }
            $data{'ult_modif'} = $modtime;

            if ($row->{'art_imag_size'} > 0) {
                $data{'tiene_fotos'} = 1;
            }
            $data{'edit_url'} = "/$prontus_varglb::DIR_CGI_CPAN/prontus_art_ficha.cgi?_ts=$row->{'art_id'}&_prontus_id=$prontus_varglb::PRONTUS_ID";

            my $art_forbidden = 1;    # prohibido
            # Si SSO está activado
            if (!lib_profile::check_profile_access('art_view_all')) {
                if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ARTUSERS'}{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}}{$row->{'art_tipoficha'}}) {
                    # habilitado
                    $art_forbidden = 0;
                } else {
                    $art_forbidden = 1;
                }
            } else {
                $art_forbidden = 0;
            }
            # Ver si corresponde poner link para editar o no.
            my $editable = 1;
            if ($art_forbidden) {
                $editable = 0;
            }
            # Si el articulo es de otro usuario <> ''
            elsif (($row->{'art_idusr'} ne '')
                &&($row->{'art_idusr'} ne $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'})
                &&!lib_profile::check_profile_access('art_edit_others')) {
                $editable = 0;
            }

            $data{'editable'}     = $editable;
            $data{'current_area'} = $HASH_AREA{$row->{'art_id'}};

            push @artics, \%data;

            $nro_filas++;
        }
    }

    $salida->finish;

    my $dataref = &build_hash_art_area();
    my $hashref = &build_pagination($nro_filas, $sql, \@params);

    # Para la sección "Mis búsquedas"
    if ($FORM{'save_search'} eq 'true') {
        &guarda_busqueda();
    }

    my $port_modtime;
    if (-f $xml_port_path) {
        $port_modtime = (stat($xml_port_path))[9];
    }

    my $data = {'md5sum'        => $PORT_CHECKSUM,
                'pagination'    => $hashref,
                'areas'         => $dataref,
                'list'          => \@artics,
                'search_params' => $filref,
                'modtime'       => $port_modtime,
                'open_newtab'   => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ABRIR_FIDS_NEW_TAB'},
                'port_is_pub'   => $PORT_PUB
               };

    glib_html_03::print_json_result_hash($data);
}


sub build_json_artic_areas {
    my $dataref = &build_hash_art_area();
    $dataref->{md5sum} = $PORT_CHECKSUM;

    glib_html_03::print_json_result_hash($dataref);
}


sub build_hash_art_area {
    # arts publicados en esta portada.
    my @arr_art = (keys %HASH_PUB);
    @arr_art = sort { $HASH_AREA{$a} <=> $HASH_AREA{$b} or $HASH_ORDEN{$a} <=> $HASH_ORDEN{$b} or $b <=> $a } (@arr_art);

    my %hash;
    my @areas;

    foreach my $nro_area (sort { $a <=> $b } (keys %HASH_AREA_LOOPS)) {
        my $nom_area = $HASH_AREA_LOOPS{$nro_area}{"nombre"};
        my $artics_parsed;

        push @areas, {'area' => int($nro_area), 'nom' => $nom_area, 'fids' => $HASH_AREA_LOOPS{$nro_area}{"fids"}, 'limite' => $HASH_AREA_LOOPS{$nro_area}{"limite"}};

        foreach my $ts (@arr_art) {
            next if ($HASH_AREA{$ts} ne $nro_area);
            my $area  = $HASH_AREA{$ts};
            my $orden = $HASH_ORDEN{$ts};
            my $vb    = $HASH_VB{$ts};

            my %datahash = &get_artic_data_for_list($ts);
            $datahash{'orden'} = $orden;
            $datahash{'vb'}    = int($vb);

            if (!defined $hash{$area}) {
                my @tmp;
                push @tmp, \%datahash;
                $hash{$area} = \@tmp;
            } else {
                push @{$hash{$area}}, \%datahash;
            }

            # Imprimir solo los articulo que esten publicados con area y orden
            next if (($orden eq '0') || ($orden eq ''));
        }
    }

    my %returnhash = ('data' => \%hash,
                      'port' => $FORM{'_port'},
                      'info' => \@areas,
                      'open_newtab'   => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ABRIR_FIDS_NEW_TAB'},
                      'port_is_pub' => $PORT_PUB
                     );

    return \%returnhash;
}

# ---------------------------------------------------------------
sub genera_filtros {
    my ($filtros, $sql, $salida, $nom, $tablas);
    my @params;

    $FORM{'tipart'}  = glib_cgi_05::param('tipart');
    $FORM{'seccion'} = glib_cgi_05::param('seccion');
    $FORM{'tema'}    = glib_cgi_05::param('tema');
    $FORM{'subtema'} = glib_cgi_05::param('subtema');
    $FORM{'multitag_s'} = glib_cgi_05::param('multitag_s');
    $FORM{'multitag_t'} = glib_cgi_05::param('multitag_t');
    $FORM{'multitag_st'} = glib_cgi_05::param('multitag_st');
    $FORM{'autor'}   = glib_cgi_05::param('autor');
    $FORM{'titu'}    = glib_cgi_05::param('titu');

    $FORM{'bajada'}     = lc glib_cgi_05::param('bajada');
    $FORM{'dia'}      = glib_hrfec_03::normaliza_fecha(glib_cgi_05::param('dia'));
    $FORM{'diahasta'} = glib_hrfec_03::normaliza_fecha(glib_cgi_05::param('diahasta'));

    $FORM{'diapub'}      = glib_hrfec_03::normaliza_fecha(glib_cgi_05::param('diapub'));
    $FORM{'diapubhasta'} = glib_hrfec_03::normaliza_fecha(glib_cgi_05::param('diapubhasta'));

    $FORM{'diaexp'}      = glib_hrfec_03::normaliza_fecha(glib_cgi_05::param('diaexp'));
    $FORM{'diaexphasta'} = glib_hrfec_03::normaliza_fecha(glib_cgi_05::param('diaexphasta'));

    $FORM{'alta'}     = glib_cgi_05::param('alta');
    $FORM{'ts'} = glib_cgi_05::param('ts');

    $FORM{'autor'} =~ s/\"/\'/g;
    $FORM{'titu'} =~ s/'/\\'/g;
    $FORM{'bajada'} =~ s/\"/\'/g;

    my %fildata = ('tipart'       => $FORM{'tipart'},
                   'seccion'      => $FORM{'seccion'},
                   'tema'         => $FORM{'tema'},
                   'subtema'      => $FORM{'subtema'},
                   'multitag_s'   => $FORM{'multitag_s'},
                   'multitag_t'   => $FORM{'multitag_t'},
                   'multitag_st'  => $FORM{'multitag_st'},
                   'autor'        => $FORM{'autor'},
                   'titu'         => $FORM{'titu'},
                   'bajada'       => $FORM{'bajada'},
                   'dia'          => glib_cgi_05::param('dia'),
                   'diahasta'     => glib_cgi_05::param('diahasta'),
                   'diapub'       => glib_cgi_05::param('diapub'),
                   'diapubhasta'  => glib_cgi_05::param('diapubhasta'),
                   'diaexp'       => glib_cgi_05::param('diaexp'),
                   'diaexphasta'  => glib_cgi_05::param('diaexphasta'),
                   'alta'         => $FORM{'alta'},
                   'ts'           => $FORM{'ts'},
                   '_filas_x_pag' => $FORM{'_filas_x_pag'},
                   '_orden_lista' => $FORM{'_orden_lista'},
                  );

    $fildata{'dia'}          = '' if ($fildata{'dia'}         !~ /^\d{2}\/\d{2}\/\d{4}/);
    $fildata{'diahasta'}     = '' if ($fildata{'diahasta'}    !~ /^\d{2}\/\d{2}\/\d{4}/);
    $fildata{'diapub'}       = '' if ($fildata{'diapub'}      !~ /^\d{2}\/\d{2}\/\d{4}/);
    $fildata{'diapubhasta'}  = '' if ($fildata{'diapubhasta'} !~ /^\d{2}\/\d{2}\/\d{4}/);
    $fildata{'diaexp'}       = '' if ($fildata{'diaexp'}      !~ /^\d{2}\/\d{2}\/\d{4}/);
    $fildata{'diaexphasta'}  = '' if ($fildata{'diaexphasta'} !~ /^\d{2}\/\d{2}\/\d{4}/);

    foreach my $key (keys %fildata) {
        $fildata{$key} =~ s/[<>();:=]+//g;
    }

    $filtros = "1 = 1";

    if (!lib_profile::check_profile_access('art_view_all')) {
        my %fids_validos = lib_helper::get_valid_art_types();
        if (scalar keys %fids_validos > 0) {
            push @params, keys(%fids_validos);
            my $param_str = ', ?' x scalar keys(%fids_validos);
            $param_str = substr $param_str, 2;
            $filtros .= " and art_tipoficha in ($param_str) ";
        } else {
            $filtros .= " and 1 = 0";
            return ($filtros, \%fildata, @params);
        }
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ACTIVAR_FIDS_SIN_VISTA'} ne 'NO' && $FORM{'_visible'}) {
        my %fids_visibles = %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}->{'FIDS_CONTENIDO'}};
        if (scalar keys %fids_visibles > 0) {
            push @params, keys(%fids_visibles);
            my $param_str_visibles = ', ?' x scalar keys(%fids_visibles);
            $param_str_visibles = substr $param_str_visibles, 2;
            $filtros .= " and art_tipoficha in ($param_str_visibles) ";
        }
    }

    if ($FORM{'tipart'} =~ /^\w+$/) {    # Distinto de todos.
        push @params, $FORM{'tipart'};
        $filtros .= " and art_tipoficha = ? ";
    }

    if ($FORM{'seccion'} eq 'SS') {    # Los sin seccion
        $filtros .= ' and (art_idsecc1 = "0" and art_idsecc2 = "0" and art_idsecc3 = "0")';
    }

    if (($FORM{'seccion'} =~ /^\d+$/) && ($FORM{'seccion'} > 0)) {    # Distinto de todos.
        push @params, ($FORM{'seccion'}, $FORM{'seccion'}, $FORM{'seccion'});
        $filtros .= " and (art_idsecc1 = ? or art_idsecc2 = ? or art_idsecc3 = ?)";
    }

    if ($FORM{'tema'}) {                                              # Distinto de todos.
        push @params, ($FORM{'tema'}, $FORM{'tema'}, $FORM{'tema'});
        $filtros .= " and (art_idtemas1 = ? or art_idtemas2 = ? or art_idtemas3 = ?)";
    }

    if ($FORM{'subtema'}) {                                           # Distinto de todos.
        push @params, ($FORM{'subtema'}, $FORM{'subtema'}, $FORM{'subtema'});
        $filtros .= " and (art_idsubtemas1 = ? or art_idsubtemas2 = ? or art_idsubtemas3 = ?)";
    }

    # filtros por multitags
    my $multitag_art_s_table = lib_utils::get_table('multitag_art_s');
    my $multitag_art_st_table = lib_utils::get_table('multitag_art_st');
    my $multitag_art_t_table = lib_utils::get_table('multitag_art_t');
    if (($FORM{'multitag_s'} =~ /^\d+$/) && ($FORM{'multitag_s'} > 0)) {
        push @params, ($FORM{'multitag_s'});
        $filtros .= " and ($multitag_art_s_table.multitag_art_s_id = ?)";
    }

    if (($FORM{'multitag_t'} =~ /^\d+$/) && ($FORM{'multitag_t'} > 0)) {
        push @params, ($FORM{'multitag_t'});
        $filtros .= " and ($multitag_art_t_table.multitag_art_t_id = ?)";
    }

    if (($FORM{'multitag_st'} =~ /^\d+$/) && ($FORM{'multitag_st'} > 0)) {
        push @params, ($FORM{'multitag_st'});
        $filtros .= " and ($multitag_art_st_table.multitag_art_st_id = ?)";
    }

    $FORM{'autor'} =~ s/\+//g;
    $FORM{'autor'} =~ s/^ +//g;
    $FORM{'autor'} =~ s/ +$//g;
    $FORM{'autor'} =~ s/ {2,}/ /g;

    if ($FORM{'autor'} ne '') {
        my $autor4query = $FORM{'autor'};
        push @params, "%$autor4query%";
        $filtros .= " and art_autor like (?)";
    }

    $FORM{'titu'} =~ s/\+//g;
    $FORM{'titu'} =~ s/^ +//g;
    $FORM{'titu'} =~ s/ +$//g;
    $FORM{'titu'} =~ s/ {2,}/ /g;

    if ($FORM{'titu'} ne '') {
        my $titu4query = $FORM{'titu'};

        # eliminamos espacios al principio y final
        $titu4query =~ s/^\s+|\s+$//g;

        if ($titu4query =~ /^"(.*)"$/) {    # si el string de busqueda esta envuelto en " se busca completo
            my $string_busqueda = $1;
            # eliminamos las comillas que puedan estar en el interior del string de busqueda
            $string_busqueda =~ s/\"//g;
            # volvemos agregar las comillas que rodean el string de busqueda
            $titu4query = "%\"$string_busqueda\"%";
            push @params, $titu4query;
            $filtros .= " and art_titu like (?)";
        } else {
            $titu4query =~ s/\"/ /g;        # eliminamos las comillas que traiga el string completo
            $titu4query =~ s/[ ]+/ /g;      # reemplazamos multiples espacios por 1
            my @search_words = split(' ', $titu4query);
            $titu4query = '';

            foreach my $word (@search_words) {
                push @params, "\%$word%";
                $titu4query .= " and art_titu like ? ";
            }
            $filtros .= " $titu4query";
        }
    }

    $FORM{'bajada'} =~ s/\+//g;
    $FORM{'bajada'} =~ s/^ +//g;
    $FORM{'bajada'} =~ s/ +$//g;
    $FORM{'bajada'} =~ s/ {2,}/ /g;

    if ($FORM{'bajada'} ne '') {
        my $baja4query = $FORM{'bajada'};
        push @params, "%$baja4query%";
        $filtros .= " and art_baja like (?)";
    }

    if ($FORM{'dia'} ne '' && $FORM{'diahasta'} eq '') {
        push @params, $FORM{'dia'};
        $filtros .= " and art_dirfecha = ?";
        my $dia_desnorm = glib_hrfec_03::des_normaliza_fecha($FORM{'dia'});
    } elsif ($FORM{'dia'} ne '' && $FORM{'diahasta'} ne '') {
        push @params, ($FORM{'dia'}, $FORM{'diahasta'});
        $filtros .= " and (art_dirfecha between ? and ?)";
    }

    if ($FORM{'diapub'} ne '' && $FORM{'diapubhasta'} eq '') {
        push @params, $FORM{'diapub'};
        $filtros .= " and art_fechap = ? ";
        my $dia_desnorm = glib_hrfec_03::des_normaliza_fecha($FORM{'diapub'});
    } elsif ($FORM{'diapub'} ne '' && $FORM{'diapubhasta'} ne '') {
        push @params, ($FORM{'diapub'}, $FORM{'diapubhasta'});
        $filtros .= " and (art_fechap between ? and ?)";
    }

    if ($FORM{'diaexp'} ne '' && $FORM{'diaexphasta'} eq '') {
        push @params, $FORM{'diaexp'};
        $filtros .= " and art_fechae = ?";
    } elsif ($FORM{'diaexp'} ne '' && $FORM{'diaexphasta'} ne '') {
        push @params, ($FORM{'diaexp'}, $FORM{'diaexphasta'});
        $filtros .= " and (art_fechae between ? and ?)";
    }

    if ($FORM{'alta'} ne '') {    # Distinto de todos.
        my $alta_value = $FORM{'alta'};
        # Cuando se niega el alta, queda con '' y no con '0'
        $alta_value = '' if ($alta_value eq '0');
        push @params, $alta_value;
        $filtros .= " and art_alta = ?";
    }

    if ($FORM{'ts'} ne '') {
        push @params, $FORM{'ts'};
        $filtros .= " and art_id = ?";
    }

    # OCULTAR ARTICS AJENOS AUTOMATICAMENTE
    if (!lib_profile::check_profile_access('art_view_others')) {
        push @params, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'};
        $filtros .= " and art_idusr = ? ";
    }

    # lib_stdlog::print_err("filtros[$filtros]\n");
    # lib_stdlog::print_err("params @params\n");

    return ($filtros, \%fildata, @params);
}

# -------------------------------------------------------------------------
# Registra los parámetros de una búsqueda para reusar posteriormente.
sub guarda_busqueda {
    my %search;
    # Si se llego al limite no se pueden guardar mas
    my $total = lib_search::get_total_mis_busquedas($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'});

    if ($total >= $prontus_varglb::MAX_MY_SEARCH) {
        return;
    }

    $search{'name_search'} = $FORM{'name_search'};

    if ($search{'name_search'} eq '') {
        $search{'name_search'} = lib_lang::get_interpolated_message("port_art_list_search_num", ($total + 1));
    }

    $search{'seccion'}      = $FORM{'seccion'};
    $search{'tema'}         = $FORM{'tema'};
    $search{'subtema'}      = $FORM{'subtema'};
    $search{'seccion'}      = '' if ($search{'seccion'} eq '0');
    $search{'tema'}         = '' if ($search{'tema'} eq '0');
    $search{'subtema'}      = '' if ($search{'subtema'} eq '0');

    $search{'multitag_s'}   = $FORM{'multitag_s'};
    $search{'multitag_t'}   = $FORM{'multitag_t'};
    $search{'multitag_st'}  = $FORM{'multitag_st'};
    $search{'multitag_s'}   = '' if ($search{'multitag_s'} eq '0');
    $search{'multitag_t'}   = '' if ($search{'multitag_t'} eq '0');
    $search{'multitag_st'}  = '' if ($search{'multitag_st'} eq '0');

    $search{'tipart'}       = $FORM{'tipart'};
    $search{'autor'}        = $FORM{'autor'};
    $search{'titu'}         = $FORM{'titu'};
    $search{'ts'}           = $FORM{'ts'};

    $search{'bajada'}       = $FORM{'bajada'};
    $search{'dia'}          = glib_cgi_05::param('dia');
    $search{'diahasta'}     = glib_cgi_05::param('diahasta');
    $search{'diapub'}       = glib_cgi_05::param('diapub');
    $search{'diapubhasta'}  = glib_cgi_05::param('diapubhasta');
    $search{'diaexp'}       = glib_cgi_05::param('diaexp');
    $search{'diaexphasta'}  = glib_cgi_05::param('diaexphasta');

    $search{'alta'}          = $FORM{'alta'};

    my %search_real;
    foreach my $key (keys %search) {
        next if ($search{$key} eq '');
        $search_real{$key} = $search{$key};
    }

    my $texto = JSON::encode_json(\%search_real);
    utf8::decode($texto);

    my $file = lib_search::get_file_mis_busquedas($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'});
    glib_fildir_03::write_file($file, $texto);
}

# --------------------------------------------------------------------
sub generar_hash_articulos_pub {
    my $path_xml = $_[0];

    if (-f $path_xml) {
        my $buffer_port_xml = glib_fildir_03::read_file($path_xml);

        # Si no está el parámetro se asume como publicada independiente si el archivo en site no existe.
        $PORT_PUB = lib_ports::get_port_pub($buffer_port_xml);

        # Rescatar la info de c/artic de la seccion
        my %rowartics = lib_ports::get_rowartics($buffer_port_xml);
        # articulos publicados en la portada
        foreach my $ts (keys %rowartics) {
            $HASH_AREA{$ts}  = $rowartics{$ts}{'area'};
            $HASH_ORDEN{$ts} = $rowartics{$ts}{'ord'};
            $HASH_VB{$ts}  = $rowartics{$ts}{'vb'};
            # Indicador de si el articulo esta o no publicado al guardar la portada
            $HASH_PUB{$ts} = $rowartics{$ts}{'pub'};
        }
    }
}

sub get_artic_data_for_list {
    my $ts = $_[0];

    my $art_table = lib_utils::get_table('art');
    my $urlf5_table = lib_utils::get_table('urlf5');
    my $sql = "select art_id, art_alta, art_idsecc1, art_dirfecha, art_titu, art_extension,";
    $sql .= " art_tipoficha, art_idusr, art_fechae, art_horae, art_fechaehorae";
    $sql .= " art_fechap, art_horap, art_fechaphorap, art_modtime";
    my $join = " from $art_table ";
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
        $sql .= ", urlf5_url";
        $join .= " left join $urlf5_table on art_id = urlf5_subtypeid";
    }
    $sql .= $join;
    $sql .= ' where art_id = ?';

    my @params = ($ts);
    my $salida = glib_dbi_03::ejecutar_sql_param($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID}, $sql, \@params);
    my $nro_filas = 0;
    my @artics;

    my $row = $salida->fetchrow_hashref;

    my $corrupto   = 0;
    my $corrupto_msg = '';
    my $corrupto_num = '';

    my $xml_path = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_ARTIC . '/' . $row->{'art_dirfecha'} . '/xml/' . $row->{'art_id'} . '.xml';
    my $modtime = 0;
    if (!-f $xml_path) {
        $corrupto = 1;
        $corrupto_msg = lib_lang::get_message('global_no_xml_file');
        $corrupto_num = 0;
    } elsif(!$row->{'art_modtime'}) {
        $modtime = (stat($xml_path))[9];
        $modtime = glib_hrfec_03::time2ts($modtime);
    } else {
        $modtime = glib_hrfec_03::time2ts($row->{'art_modtime'});
    }

    my $titulo = $row->{'art_titu'};
    $titulo = lib_encodes::escape_xml($titulo);

    my $artic_url = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_ARTIC . '/' . $row->{'art_dirfecha'} . $prontus_varglb::DIR_PAG . '/' . $row->{'art_id'} . '.' . $row->{'art_extension'};
    my $edit_url = "/$prontus_varglb::DIR_CGI_CPAN/prontus_art_ficha.cgi?_ts=$ts&_prontus_id=$prontus_varglb::PRONTUS_ID";

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
        # Arma friendly url para hacer el purge
        my %artic_data = (
            'fid' => $row->{'art_tipoficha'},
            'url' => $row->{'urlf5_url'},
            'ts' => $ts,
            'prontus_id' => $prontus_varglb::PRONTUS_ID,
            'mv' => '',
            'ext' => $row->{'art_extension'}
        );

        $artic_url = lib_prontus::parse_filef('%%_fileurl%%', \%artic_data);
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USAR_PUBLIC_SERVER_NAME_VER_ARTIC'} eq 'SI') {
        $artic_url = $PUBLIC_SERVER_NAME . $artic_url;
    }

    my $expiracion = "";
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CONTROL_FECHA'} eq 'SI' &&
        ($row->{'art_fechae'}) && ($row->{'art_fechae'} ne '9' x 8)) {
        if ($row->{'art_horae'}) {
            $row->{'art_horae'} = substr($row->{'art_horae'}, 0, 2) . ':' . substr($row->{'art_horae'}, 2, 4);
        } else {
            $row->{'art_horae'} = '00:00';
        }
        $expiracion = glib_hrfec_03::des_normaliza_fecha($row->{'art_fechae'}) . ' ' . $row->{'art_horae'};
    }

    # prohibido
    my $art_forbidden = 1;
    if (!lib_profile::check_profile_access('art_view_all')) {
        if (defined($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ARTUSERS'}{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}}{$row->{'art_tipoficha'}})) {
            # habilitado
            $art_forbidden = 0;
        } else {
            $art_forbidden = 1;
        }
    } else {
        $art_forbidden = 0;
    }

    # Ver si corresponde poner link para editar o no.
    my $editable = 1;
    if ($art_forbidden) {
        $editable = 0;
    }
    # Si el articulo es de otro usuario <> ''
    elsif ( ($row->{'art_idusr'} ne '')
        &&($row->{'art_idusr'} ne $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'})
        &&!lib_profile::check_profile_access('art_edit_others')) {
        $editable = 0;
    }

    my $st_pub;
    # Si el articulo existe en la portada y esta publicado, mostrar ese estado en vez del "real" para que
    # sea consistente con lo que se ve en el admin y en el html.
    # Esto da lo mismo si esta habilitado el guardar portadas al actualizar articulos.
    if (exists $HASH_ORDEN{$ts}) {
        $st_pub = $HASH_PUB{$ts};
    } else {
        # indica si el articulo es publicable segun su fecha de expiracion (si es que tiene);
        $st_pub = lib_artic::get_potencialpub($row->{'art_alta'}, $row->{'art_fechap'}, $row->{'art_horap'}, $row->{'art_fechae'}, $row->{'art_horae'});
    }

    my %data = ('titular'       => $titulo,
                'titular_corto' => lib_prontus::ajusta_nchars($titulo, 62, 1),
                'fechapub'      => glib_hrfec_03::des_normaliza_fecha($row->{'art_fechap'}) . ' ' . $row->{'art_horap'},
                'fechaexp'      => $expiracion,
                'ts'            => $ts,
                'id'            => int($ts),
                'fid'           => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$row->{'art_tipoficha'}}{'label'},
                'fidplt'        => $row->{'art_tipoficha'},
                'nom_seccion'   => $TABLA_SECC{$row->{'art_idsecc1'}}{'nombre'},
                'alta'          => int($row->{'art_alta'}),
                'art_url'       => $artic_url,
                'edit_url'      => $edit_url,
                'corrupto'      => $corrupto,
                'corrupto_msg'  => $corrupto_msg,
                'portadas'      => &check_artic_pub($ts, \%HASH_ARTIC_PUBS),
                'tiene_vista'   => lib_helper::can_have_view($row->{'art_tipoficha'}),
                'st_pub'        => $st_pub,
                'editable'      => $editable,
                'ult_modif'     => $modtime
               );

    return %data;
}
