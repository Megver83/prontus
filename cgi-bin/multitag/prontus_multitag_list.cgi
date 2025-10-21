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
# Genera una pagina del listado de multitag, si existe una pagina
# generada anteriormente en el cache, entrega esa, sino genera una
# nueva
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
# NO
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# solo web
# ---------------------------------------------------------------
# PLANTILLAS HTML UTILIZADAS.
# ----------------------------
# Ninguna
# ---------------------------------------------------------------
# ---------------------------------------------------------------
# TABLAS UTILIZADAS.
# -------------------
# multitag_art_s
# multitag_art_st
# multitag_art_t
# multitag_s
# multitag_st
# multitag_t
# -------------------------------BEGIN SCRIPT---------------
# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
use strict;
use utf8;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibs = $Bin;
    unshift(@INC, $pathLibs);

    $pathLibs =~ s/\/[^\/]+$//;
    unshift(@INC,$pathLibs);

    $pathLibs =~ s/\/[^\/]+$/\/cgi\-cpn/;
    unshift(@INC,$pathLibs);
}

##libs##
use lib_stdlog;
lib_stdlog::set_stdlog($0, 51200);
use prontus_varglb;
prontus_varglb::init();

use Artic;
use DBI;
use File::Copy;
use HTML::Entities;
use JSON;
use POSIX;
use Time::Local;
use URI::Escape;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_str_03;
use lib_bd;
use lib_encodes;
use lib_helper;
use lib_lang;
use lib_maxrunning;
use lib_parser;
use lib_prontus;
use lib_tags;
use lib_tax;
use lib_urlf5;
use lib_utils;
##/libs##

main: {
    lib_utils::setUp();
    glib_cgi_05::new();

    # Soporta un maximo de n copias corriendo.
    if (lib_maxrunning::maxExcedido(40)) {
        lib_utils::print_html(' ', 0, "Status: 404 Not Found\r\n");
    }

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('prontus_id');
    if ($prontus_varglb::PRONTUS_ID eq '') {
        &multitag_error(lib_lang::get_message('multitag_list_missing_prontus_id'));
    }

    my %FORM = ();
    $FORM{'s'} = lc(glib_cgi_05::param('s'));
    $FORM{'t'} = lc(glib_cgi_05::param('t'));
    $FORM{'st'} = lc(glib_cgi_05::param('st'));
    if ($FORM{'s'} eq '' && $FORM{'t'} eq '' && $FORM{'st'} eq '') {
        &multitag_error(lib_lang::get_message('multitag_list_missing_tax'));
    }

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_html(' ', 0, "Status: 404 Not Found\r\n");
    }

    $FORM{'plantilla'} = glib_cgi_05::param('plt');
    $FORM{'p'} = glib_cgi_05::param('p');
    $FORM{'mv'} = glib_cgi_05::param('mv') || '';

    $FORM{'p'} = 1 if ($FORM{'p'} !~ /^\d+$/);
    $FORM{'p'} = 1 if (!$FORM{'p'});

    # deja solo letras y guiones
    $FORM{'s'} =~ s/[^\w\-]+//g;
    $FORM{'t'} =~ s/[^\w\-]+//g;
    $FORM{'st'} =~ s/[^\w\-]+//g;


    if (defined($ENV{'REQUEST_URI'}) && $ENV{'REQUEST_URI'} =~ /^\/cgi\-/) {
        lib_stdlog::print_err(lib_lang::get_message('global_direct_cgi_call')."\n");
        lib_utils::print_html(' ', 0, "Status: 404 Not Found\r\n");
    }

    my ($bd, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (!ref($bd)) {
        &multitag_error($msg_err_bd);
    }

    my $plt_dir = $prontus_varglb::DIR_SERVER. $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}."/multitag/port";
    my $cache_dir = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_MULTITAG;

    my $mv = $FORM{'mv'};

    my $plt = "$plt_dir/$FORM{'plantilla'}.html";
    my $plt_default = "$plt_dir/default.html";

    if ($mv && $mv ne '') {
        $plt_default = "$plt_dir-$mv/default.html";
        $plt = "$plt_dir-$mv/$FORM{'plantilla'}.html";
    }
    $plt = $plt_default if (!-f $plt);

    if (!-f $plt) {
        &multitag_error(lib_lang::get_interpolated_message("global_error_template_not_found", $plt));
    }
    if (!-e $cache_dir){
        #si no existe el directorio se crea.
        mkdir $cache_dir;
    }

    my ($nom_s, $id_s, $friendly_s, $nom4vistas_s) = &get_info_s($bd, $FORM{'s'});
    my ($nom_t, $id_t, $friendly_t, $nom4vistas_t) = &get_info_t($bd, $FORM{'t'});
    my ($nom_st, $id_st, $friendly_st, $nom4vistas_st) = &get_info_st($bd, $FORM{'st'});
    my $pagina = glib_fildir_03::read_file($plt);

    if ($FORM{'s'} && !$nom_s) {
        &multitag_error(lib_lang::get_interpolated_message("global_tax_s_not_found", $FORM{'s'}));
    }

    if ($FORM{'t'} && !$nom_t) {
        &multitag_error(lib_lang::get_interpolated_message("global_tax_t_not_found", $FORM{'t'}));
    }

    if ($FORM{'st'} && !$nom_st) {
        &multitag_error(lib_lang::get_interpolated_message("global_tax_st_not_found", $FORM{'st'}));
    }

    my $filter = $id_s.'_'.$id_t.'_'.$id_st.'_'.$FORM{'p'} .'_' .$mv;
    my $pagina_cache = &get_cache($plt, $filter, $cache_dir);

    if ($pagina_cache) {
        # lib_utils::print_html($pagina_cache, 0);
    }

    $pagina = &buscar_articulos($bd, $pagina, $FORM{'mv'}, $FORM{'p'}, $FORM{'prontus_id'}, $FORM{'s'}, $FORM{'t'}, $FORM{'st'}, $FORM{'plantilla'});
    $pagina = lib_parser::parse_globals($pagina, '');
    $pagina =~ s/%%_s%%/$FORM{'s'}/g;
    $pagina =~ s/%%_t%%/$FORM{'t'}/g;
    $pagina =~ s/%%_st%%/$FORM{'st'}/g;

    $pagina =~ s/%%_nom_s%%/$nom_s/g;
    $pagina =~ s/%%_nom_t%%/$nom_t/g;
    $pagina =~ s/%%_nom_st%%/$nom_st/g;

    $pagina =~ s/%%_friendly_s%%/$friendly_s/g;
    $pagina =~ s/%%_friendly_t%%/$friendly_t/g;
    $pagina =~ s/%%_friendly_st%%/$friendly_st/g;

    $pagina =~ s/%%_mv%%/$mv/g;

    my %campos = (
        '_s'                => $FORM{'s'},
        '_t'                => $FORM{'t'},
        '_t'                => $FORM{'st'},
        '_nom_s'            => $nom_s,
        '_nom_t'            => $nom_t,
        '_nom_st'           => $nom_st,
        '_friendly_s'       => $friendly_s,
        '_friendly_t'       => $friendly_t,
        '_friendly_st'      => $friendly_st,
        '_mv'               => $mv
    );

    # procesar nombres para multivista
    if ($nom4vistas_s) {
        utf8::encode($nom4vistas_s);
        my $obj = eval{JSON::decode_json($nom4vistas_s)};
        my $text;
        if (defined($obj->{$mv}) && $obj->{$mv} ne '') {
            $text = $obj->{$mv};
        } else {
            $text = $campos{'_nom_s'};
        }
        $campos{'_nom_s_' . $mv} = $text;
        $pagina =~ s/%%_nom_s_$mv%%/$text/g;
    }
    if ($nom4vistas_t) {
        utf8::encode($nom4vistas_t);
        my $obj = eval{JSON::decode_json($nom4vistas_t)};
        my $text;
        if (defined($obj->{$mv}) && $obj->{$mv} ne '') {
            $text = $obj->{$mv};
        } else {
            $text = $campos{'_nom_t'};
        }
        $campos{'_nom_t_' . $mv} = $text;
        $pagina =~ s/%%_nom_t_$mv%%/$text/g;
    }
    if ($nom4vistas_st) {
        utf8::encode($nom4vistas_st);
        my $obj = eval{JSON::decode_json($nom4vistas_st)};
        my $text;
        if (defined($obj->{$mv}) && $obj->{$mv} ne '') {
            $text = $obj->{$mv};
        } else {
            $text = $campos{'_nom_st'};
        }
        $campos{'_nom_st_' . $mv} = $text;
        $pagina =~ s/%%_nom_st_$mv%%/$text/g;
    }

    $pagina = lib_parser::procesa_condicional($pagina, \%campos);
    $pagina = &parse_include($pagina);

    # elimina marcas no parseadas
    $pagina =~ s/%%.*?%%//sg;

    &guarda_cache($pagina, $filter, $plt, $cache_dir);

    lib_utils::print_html($pagina, 0);
}

# Buscar articulos en las tablas segun corresponda.
# Un articulo puede estar en todas las tablas.
#
sub buscar_articulos {
    my ($bd, $pagina, $mv, $p, $prontus_id, $s, $t, $st, $plt) = @_;

    my $loop = '';
    if ($pagina =~ /%%loop%%(.*?)%%\/loop%%/s) {
        $loop = $1;
    }

    my ($sql, @params) = &get_query($s, $t, $st);
    my $total = &get_total($bd, $sql, @params);
    my ($filtro, $total_pags) = &get_filtro_paginacion($total, $p);
    $sql = "$sql $filtro";
    # lib_stdlog::print_err("sql[$sql] $total filtro[$filtro] total_pags[$total_pags]\n");

    my $output = '';
    my $loopcounter = 1;
    my $art_id;
    my $salida = glib_dbi_03::ejecutar_sql_bind_param($bd, $sql, \@params, \($art_id));
    while ($salida->fetch) {
        my $fila_content = lib_parser::generar_fila($art_id, $loop, $loopcounter, $total, $mv, $p);
        $output .= $fila_content;
        $loopcounter++;
    }
    $salida->finish;

    $pagina =~ s/%%loop%%.*?%%\/loop%%/$output/sg;

    if (!$output) {
        $pagina =~ s/<!--RESULTADOS-->.*?<!--\/RESULTADOS-->//sg;
    } else {
        $pagina =~ s/<!--SIN_RESULTADOS-->.*?<!--\/SIN_RESULTADOS-->//sg;
    }

    $pagina = parsea_paginacion($pagina, $total_pags, $p, $prontus_id, $s, $t, $st, $mv, $plt);

    return $pagina;
}

sub parsea_paginacion {
    my ($pagina, $total, $page, $prontus_id, $s, $t, $st, $mv, $plt) = @_;

    if ($pagina =~ /%%paginacion%%(.*?)%%\/paginacion%%/s) {
        my $paginacion = $1;
        my $output;

        for (my $x = 1; $x <= $total; $x++) {
            my $tmp = $paginacion;
            my $link = "/cgi-bin/multitag/prontus_multitag_list.cgi" . &get_query_string($s, $t, $st, $mv, $plt) . "p=$x";
            my $link_friendly = &get_link_friendly($prontus_id, $s, $t, $st, $mv) . "/p/$x";

            $tmp =~ s/%%link%%/$link/g;
            $tmp =~ s/%%link_friendly%%/$link_friendly/g;
            $tmp =~ s/%%pag%%/$x/g;

            if ($page == $x) {
                $tmp =~ s/%%current%%/actual/g;
            } else {
                $tmp =~ s/%%current%%//g;
            }

            $output .= $tmp;
        }

        $pagina =~ s/%%paginacion%%.*?%%\/paginacion%%/$output/sg;
    }

    return $pagina;
}

sub get_total {
    my ($bd, $sql,@params) = @_;

    $sql =~ s/select .*? from/select count\(*\) from/;

    my $tot;
    my $salida = glib_dbi_03::ejecutar_sql_bind_param($bd, $sql, \@params, \($tot));
    $salida->fetch;
    $salida->finish;

    return $tot;
}

sub get_filtro_paginacion {
    my ($total, $p) = @_;
    my $sql;
    # usa la misma configuracion de las portadas tagonomicas
    my $item_x_pag = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAGPORT_ARTXPAG'};
    my $num_pags = POSIX::ceil($total / $item_x_pag);

    $p = $num_pags if ($num_pags && $p > $num_pags);

    $p = (int $p) - 1;
    my $limit = $p * $item_x_pag;

    $sql = " limit $limit, $item_x_pag";

    # lib_stdlog::print_err("[$total / $item_x_pag] num_pags[$num_pags]\n");
    return ($sql, $num_pags);
}

sub get_query {
    my ($s, $t, $st) = @_;
    my $sql;
    my @params;
    my $dthhmm_system = substr(glib_hrfec_03::get_dtime_pack4(), 0, 12);

    # estos parámetros se agregan al final al array @params.
    my $filtro_publicacion = " and art_fechaphorap <= ?";
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CONTROL_FECHA'} eq 'SI') {
        $filtro_publicacion .= " and ( art_fechaehorae >= ? or art_soloportadas = '1' )";
    }

    # obtenemos los FIDs con vista.
    my %fids_hash = lib_helper::get_fids_with_view();
    my @fids_con_vista;
    foreach my $fid (keys %fids_hash) {
        push @fids_con_vista, "'$fid'";
    }
    my $fids_string = join(',', @fids_con_vista);
    my $filtro_fids = '';
    $filtro_fids = " and art_tipoficha in ($fids_string) " if ($fids_string);

    my $art_table = lib_utils::get_table('art');
    my $multitag_art_s_table = lib_utils::get_table('multitag_art_s');
    my $multitag_art_st_table = lib_utils::get_table('multitag_art_st');
    my $multitag_art_t_table = lib_utils::get_table('multitag_art_t');
    my $multitag_s_table = lib_utils::get_table('multitag_s');
    my $multitag_st_table = lib_utils::get_table('multitag_st');
    my $multitag_t_table = lib_utils::get_table('multitag_t');
    # Solo seccion.
    if ($s ne '' && $t eq '' && $st eq '') {
        $sql = "select multitag_art_s_art_id from $multitag_art_s_table left join $art_table on (art_id=multitag_art_s_art_id) left join $multitag_s_table on (multitag_art_s_id=multitag_s_id)";
        $sql .= " where art_alta = '1' and multitag_s_friendly = ? $filtro_publicacion $filtro_fids order by art_fechaphorap desc, art_id desc";
        push(@params, $s);
    # Solo tema.
    } elsif ($s eq '' && $t ne '' && $st eq '') {
        $sql = "select multitag_art_t_art_id from $multitag_art_t_table left join $art_table on (art_id=multitag_art_t_art_id) left join $multitag_t_table on (multitag_art_t_id=multitag_t_id)";
        $sql .= " where art_alta = '1' and multitag_t_friendly = ? $filtro_publicacion $filtro_fids order by art_fechaphorap desc, art_id desc";
        push(@params, $t);
    # Solo subtema.
    } elsif ($s eq '' && $t eq '' && $st ne '') {
        $sql = "select multitag_art_st_art_id from $multitag_art_t_table left join $art_table on (art_id=multitag_art_st_art_id) left join $multitag_st_table on (multitag_art_st_id=multitag_st_id)";
        $sql .= " where art_alta = '1' and multitag_st_friendly = ? $filtro_publicacion $filtro_fids order by art_fechaphorap desc, art_id desc";
        push(@params, $st);
    # seccion y tema.
    } elsif ($s ne '' && $t ne '' && $st eq '') {
        $sql = "select multitag_art_s_art_id from $multitag_art_s_table left join $multitag_art_t_table on (multitag_art_s_art_id = multitag_art_t_art_id)";
        $sql .= " left join $art_table on (art_id=multitag_art_s_art_id) left join $multitag_s_table on (multitag_art_s_id=multitag_s_id)  left join $multitag_t_table on (multitag_art_t_id=multitag_t_id)";
        $sql .= " where art_alta = '1' and multitag_s_friendly = ? and multitag_t_friendly = ? $filtro_publicacion $filtro_fids order by art_fechaphorap desc, art_id desc";
        push(@params, $s);
        push(@params, $t);
    # seccion y subtema.
    } elsif ($s ne '' && $t eq '' && $st ne '') {
        $sql = "select multitag_art_s_art_id from $multitag_art_s_table left join $multitag_art_t_table on (multitag_art_s_art_id = multitag_art_st_art_id)";
        $sql .= " left join $art_table on (art_id=multitag_art_s_art_id) left join $multitag_s_table on (multitag_art_s_id=multitag_s_id) left join $multitag_st_table on (multitag_art_st_id=multitag_st_id)";
        $sql .= " where art_alta = '1' and multitag_s_friendly = ? and multitag_st_friendly = ? $filtro_publicacion $filtro_fids order by art_fechaphorap desc, art_id desc";
        push(@params, $s);
        push(@params, $st);
    # tema y subtema.
    } elsif ($s eq '' && $t ne '' && $st ne '') {
        $sql = "select multitag_art_t_art_id from $multitag_art_t_table left join $multitag_art_t_table on (multitag_art_t_art_id = multitag_art_st_art_id)";
        $sql .= " left join $art_table on (art_id=multitag_art_t_art_id) left join $multitag_t_table on (multitag_art_t_id=multitag_t_id) left join $multitag_st_table on (multitag_art_st_id=multitag_st_id)";
        $sql .= " where art_alta = '1' and multitag_t_friendly = ? and multitag_st_friendly = ? $filtro_publicacion $filtro_fids order by art_fechaphorap desc, art_id desc";
        push(@params, $t);
        push(@params, $st);
    # seccion, tema y subtema.
    } elsif ($s ne '' && $t ne '' && $st ne '') {
        $sql = "select multitag_art_s_art_id from $multitag_art_s_table left join $multitag_art_t_table on (multitag_art_s_art_id = multitag_art_t_art_id)";
        $sql .= " left join $multitag_art_t_table on (multitag_art_t_art_id = multitag_art_st_art_id) left join $art_table on (art_id=multitag_art_s_art_id)";
        $sql .= " left join $multitag_s_table on (multitag_art_s_id=multitag_s_id) left join $multitag_t_table on (multitag_art_t_id=multitag_t_id)";
        $sql .= " left join $multitag_st_table on (multitag_art_st_id=multitag_st_id) where art_alta = '1' and multitag_s_friendly = ?";
        $sql .= " and multitag_t_friendly = ? and multitag_st_friendly = ? $filtro_publicacion $filtro_fids order by art_fechaphorap desc, art_id desc";
        push(@params, $s);
        push(@params, $t);
        push(@params, $st);
    }

    # parametro del filtro de publicacion, es el ultimo del query aunque se arma primero
    push(@params, $dthhmm_system);
    push(@params, $dthhmm_system) if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CONTROL_FECHA'} eq 'SI');
    # lib_stdlog::print_err("$sql\n");
    return ($sql, @params);
}

sub get_query_string {
    my ($s, $t, $st, $mv, $plt) = @_;
    my $querystr = "?prontus_id=" . $prontus_varglb::PRONTUS_ID;
    $querystr .= "plt=$plt" if ($plt);
    $querystr .= "&s=$s" if ($s);
    $querystr .= "&t=$t" if ($t);
    $querystr .= "&st=$st" if ($st);
    $querystr .= "&mv=$mv" if ($mv);

    return $querystr;
}

sub get_link_friendly {
    my ($prontus_id, $s, $t, $st, $mv) = @_;

    my $link = '';
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'INCLUIR_PRONTUS_ID_URL'} eq 'SI') {
        $link .= '/'.$prontus_id;
    }
    if ($mv) {
        $link .= '/'.$mv;
    }

    $link .= "/seccion/$s" if ($s);
    $link .= "/tema/$t" if ($t);
    $link .= "/subtema/$st" if ($st);

    return $link;
}

sub multitag_error {
    my $msg = $_[0];
    lib_stdlog::print_err("$msg\n");
    lib_utils::print_html(' ', 0, "Status: 404 Not Found\r\n");
}

sub get_info_s {
    my ($bd, $s) = @_;
    my ($sql, $salida, $nom, $nom4vistas, $id, $friendly);

    return '' if (!$s);

    my @params = ($s);
    my $multitag_s_table = lib_utils::get_table('multitag_s');
    $sql = "select multitag_s_nombre, multitag_s_nom4vistas,multitag_s_id,multitag_s_friendly from $multitag_s_table where multitag_s_friendly = ? ";
    $salida = glib_dbi_03::ejecutar_sql_bind_param($bd, $sql, \@params, \($nom, $nom4vistas, $id, $friendly));
    $salida->fetch;
    $salida->finish;
    utf8::decode($nom);

    return ($nom, $id, $friendly, $nom4vistas);
}

sub get_info_t {
    my ($bd, $t) = @_;
    my ($sql, $salida, $nom, $nom4vistas, $id, $friendly);

    return '' if (!$t);

    my @params = ($t);
    my $multitag_t_table = lib_utils::get_table('multitag_t');
    $sql = "select multitag_t_nombre, multitag_t_nom4vistas,multitag_t_id,multitag_t_friendly from $multitag_t_table where multitag_t_friendly = ? ";
    $salida = glib_dbi_03::ejecutar_sql_bind_param($bd, $sql, \@params, \($nom, $nom4vistas, $id, $friendly));
    $salida->fetch;
    $salida->finish;
    utf8::decode($nom);

    return ($nom, $id, $friendly, $nom4vistas);
}

sub get_info_st {
    my ($bd, $st) = @_;
    my ($sql, $salida, $nom, $nom4vistas, $id, $friendly);

    return '' if (!$st);

    my @params = ($st);
    my $multitag_st_table = lib_utils::get_table('multitag_st');
    $sql = "select multitag_st_nombre, multitag_st_nom4vistas,multitag_st_id,multitag_st_friendly from $multitag_st_table where multitag_st_friendly = ? ";
    $salida = glib_dbi_03::ejecutar_sql_bind_param($bd, $sql, \@params, \($nom, $nom4vistas, $id, $friendly));
    $salida->fetch;
    $salida->finish;
    utf8::decode($nom);

    return ($nom, $id, $friendly, $nom4vistas);
}

sub get_cache {
    my ($plt, $filter, $cache_dir) = @_;
    my $nombre_plt = 'default.html';

    if ($plt =~ m|/(\w+\.\w+)$|) {
        $nombre_plt = $1;
    }

    my $cache_file = "$cache_dir/$filter\_$nombre_plt";
    my $mtime = (stat($cache_file))[9];
    my $diff = time - $mtime;

    if ($diff >= 300) {
        unlink $cache_file;
        return '';
    }

    if (-f $cache_file) {
        return glib_fildir_03::read_file($cache_file);
    }

    return '';
}

sub guarda_cache {
    my ($pagina, $filter, $plt, $cache_dir) = @_;
    my $nombre_plt = 'default.html';

    if ($plt =~ m|/(\w+\.\w+)$|) {
        $nombre_plt = $1;
    }

    my $output_file = "$cache_dir/$filter\_$nombre_plt";
    glib_fildir_03::write_file($output_file, $pagina);
}

sub parse_include {
    my $pagina = $_[0];

    while ($pagina =~ /(%%include\(['"](.+?)['"]\)%%)/sg) {
        my $include = $1;
        my $file = "$prontus_varglb::DIR_SERVER$2";
        my $buffer = '';

        if (-f $file) {
            $buffer = glib_fildir_03::read_file($file);
        }

        $pagina =~ s/\Q$include\E/$buffer/sg;
    }
    return $pagina;
}
