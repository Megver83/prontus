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
# SCRIPT.
# -----------
# prontus_tags_ports.pl

# ---------------------------------------------------------------
# UBICACION.
# -----------
# /cgi-cpn/.

# ---------------------------------------------------------------
# PROPOSITO.
# -----------
# Generar portadas tagonomicas en modo batch, todas de una vez.
# ---------------------------------------------------------------
# LLAMADAS A SCRIPTS.
# ------------------------
# No registra

# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# como cron, con los sgtes. params:
# $ARGV[0] : Nombre del prontus (ej. prontus_noticias)
# $ARGV[1] : ids de tag a procesar, optativo, separados por /
# $ARGV[2] : fid específico a regenerar, optativo
# ---------------------------------------------------------------
# ARCHIVOS DE ENTRADA.
# ------------------------
# Plantillas:
# /<_prontus_id>/plantillas/tag/port/(all|<_fid>)[-<_mv>]/tagport[_<_id>].<ext>

# + all           : Aca van las plantillas por defecto.
# + <_fid>        : Aca van las plantillas que se utilizaran en caso de que se indique filtro
#                   por un tipo de articulo especifico, ademas de la tagonomia.
#                   Si no hay plantillas en la carpeta <fidname>, entonces se utilizan las de 'all'
# + <_id>         : optativo, sirven para utilizar una plantilla especifica para un id
#                   especifico. El caso simple es tagport.<ext>
# + -<_mv>        : optativo, para configurar plantillas distintas para cada vista

# Determinacion de la plantilla a usar:
# Se busca primero la plantilla mas especifica y si no se encuentra se va bajando hasta
# llegar a la plantilla basica .../all/tagport.html
# ---------------------------------------------------------------

# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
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

use Artic;
use DBI;
use File::Copy;
use HTML::Entities;
use JSON;
use POSIX;
use Time::Local;
use URI::Escape;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_str_03;
use lib_bd;
use lib_encodes;
use lib_helper;
use lib_lang;
use lib_parser;
use lib_prontus;
use lib_tags;
use lib_tax;
use lib_urlf5;
use lib_utils;
##/libs##

use Time::HiRes qw ( time ); # debug
close STDOUT;

# ---------------------------------------------------------------
# MAIN.
# ---------------------------------------------------------------

my ($LOOP, %FORM, $NOM_PRONTUS, %NOM_TAGS);
my %NOMBASE_PLTS;
my $FILASXPAG;

lib_utils::setUp();

if (! $ARGV[0] && ! $ARGV[1] && ! $ARGV[2]) {
    print "\n".lib_lang::get_message("global_no_parameters")."\n";
    exit;
}

if ((!-d "$prontus_varglb::DIR_SERVER") || ($prontus_varglb::DIR_SERVER eq '') ) {
    print lib_lang::get_message('tags_ports_webroot_not_found');
    exit;
}

$FORM{'prontus'} = $ARGV[0]; # obligatorio
$FORM{'tags_id'} = $ARGV[1]; # obligatorio, uno o mas IDs separados por /
$FORM{'fid_especif'} = $ARGV[2]; # optativo

&valida_param();

my $DIR_TAGPORT = '/tag/port';
my $DIR_TAGPORT_MACRO = '/tag/macros';

# Carga variables de configuracion de prontus.
my $msg_load = lib_utils::load_config_by_id($FORM{'prontus'});
if ($msg_load ne '') {
    print STDERR "$msg_load\n";
    exit;
}

my (%EXT_PORT_TMP, %BUF_PLT, %BUF_PLT_LOOP, %MSGS, %LOADED_NAMES_PLT);
my $RELDIR_PORT_DST = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$DIR_TAGPORT";
my $RELDIR_PORT_TMP = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}$DIR_TAGPORT";
my $RELDIR_PORT_MACROS = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}$DIR_TAGPORT_MACRO";
my $CURR_DTIME = glib_hrfec_03::get_dtime_pack4();
my $BD;

main: {
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'REGENERACION_TAX_TAG'} eq 'NO') {
        print STDERR __FILE__.lib_lang::get_message("tags_ports_regen_disabled");
        exit;
    }

    # Conectar a BD
    my ($msg_err_bd);
    ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();

    if (!ref($BD)) {
        print STDERR $msg_err_bd, "\n";
        exit;
    }
    $BD->{InactiveDestroy} = 1;

    my $ini_t = time; # debug
    $FILASXPAG = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAGPORT_ARTXPAG'};
    &generar_tagonomicas();
    my $delta_t = time - $ini_t;

    # print STDERR "exec_time[$delta_t]\n"; # debug
}


sub generar_tagonomicas {
    &carga_nombase_plts();

    my %fids2process = &get_fids2process();
    my @tags2process = split(/ *\/ */, $FORM{'tags_id'});

    foreach my $tag_id (@tags2process) {
        &generar_tagonomicas_thislevel($tag_id, \%fids2process, $BD);
    }

    $BD->disconnect;
}

# Obtiene nombre del que será el tpl de una portada.
# dado un directorio pasada como parámetro, devuelve el primer archivo que encuentra allí.
# @param string $ruta_dir un path absoluto
# @return string un nombre de archivo o ''.
sub get_tpl {
    my ($ruta_dir) = $_[0];
    glib_fildir_03::check_dir($ruta_dir);
    my @lisdir = glib_fildir_03::lee_dir($ruta_dir);
    # Elimina directorios . y ..
    @lisdir = grep !/^\./, @lisdir;

    foreach my $k (@lisdir) {
        if (-f "$ruta_dir/$k") {
            return $k;
        }
    }
    return '';
}

# Genera todas las portadas tag (de la 1..n) correspondientes
# a este nivel de tags, para todas las vistas declaradas y FIDs
# @param int $tag_id
# @param ref $ref_hash hash con los FID a procesar, formato $ref_hash{'nombre_fid'} => 1
# @param ref $base referencia al objeto DB.
sub generar_tagonomicas_thislevel {
    my ($tag_id, $ref_hash, $base) = @_;

    my %fids2process = %$ref_hash;

    # si se invoca sin fid, considera el filtro sin fid
    $fids2process{''} = 1 if ($FORM{'fid_especif'} eq '');

    # para uso normal desde el fid, en donde se invoca siempre con fid. Entonces si viene tags_id, genera para esos tags con el fid, pero tb. para los tags sin fid especifico
    $fids2process{''} = 1 if ($FORM{'tags_id'});

    my $dir_semaf = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN_DATA'}/tagport_smf";
    glib_fildir_03::check_dir($dir_semaf);
    my $pid_propio = $$;

    foreach my $fid (keys %fids2process) {

        # Escribe los semaforos de los id levels q va a utilizar (en realidad solo cambia el fid)
        # y borra los escritos por otros procesos para este mismo level, para provocar q aborten
        my $id_level = $tag_id . '_' . $fid;
        my @files2delete = glob("$dir_semaf/$id_level" . '.*');
        foreach my $file2delete (@files2delete) {

            if ($file2delete !~ /\.$pid_propio$/) {
                unlink $file2delete;

                # print STDERR "\n[$$] hice abortar al: $file2delete !\n";
            }
        }
        glib_fildir_03::write_file("$dir_semaf/$id_level.$pid_propio", '1');
    }

    # Obtiene nombre del tag y tb en las vistas
    my %tag_noms = lib_tags::get_tag_noms($base, $tag_id); # ret. hash indexado por la vista y value=nombre

    # parsea en todas las multivistas
    # incluye las mv y la normal
    my %vistas = %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}};
    # vista default
    $vistas{''} = 1;

    foreach my $fid (keys %fids2process) {
        my $id_level = $tag_id . '_' . $fid;
        if (-f "$dir_semaf/$id_level.$pid_propio") {
            # print STDERR "\n[$$] PROCESAR LEVEL[$id_level] iniciando\n";
        } else {
            # print STDERR "\n[$$] PROCESAR LEVEL[$id_level] hasta aca no mas llegamos!\n";
            return;
        }
        my ($filtros, @params) = lib_tags::genera_filtros_tagports($tag_id, $fid, $CURR_DTIME);
        my $tot_artics = &get_tot_artics($filtros, \@params, $base);
        # print STDERR "[$$] PROCESANDO LEVEL [$tag_id, $fid] - tot[$tot_artics]\n"; # - filtro[$filtros]\n";

        if ($tot_artics == 0) {
            # borra paginas sin articulos si existen
            foreach my $mv (keys %vistas) {
                my $reldir_port_dst = &get_pathr_dst($fid, $mv);

                my $dir = "$prontus_varglb::DIR_SERVER$reldir_port_dst";
                my @pags = glob("$dir/*$tag_id*");
                foreach my $pag (@pags) {
                    next if ($pag !~ /\/[a-z0-9]+_$tag_id\_\d+\.\w+$/);
                    unlink $pag;
                    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CACHE_PURGE_TAGPORT'} eq 'SI') {
                        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CACHE_PURGE_TAGPORT_MV'} eq 'SI') {
                            lib_prontus::purge_cache($pag);
                        } else {
                            # Si está desactivada la opción de hacer purge a la vistas, solo se hace a la principal.
                            lib_prontus::purge_cache($pag) if ($mv eq '');
                        }
                    }
                }
            }
            if (-f "$dir_semaf/$id_level.$pid_propio") {
                unlink "$dir_semaf/$id_level.$pid_propio";
                next;
            }
        }

        if ($filtros ne '') {
            $filtros = " where $filtros";
        }
        my $tagsart_table = lib_utils::get_table('tagsart');
        my $art_table = lib_utils::get_table('art');
        my $sql = "select art_id, art_tipoficha from $art_table, $tagsart_table $filtros".
            " order by $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAGPORT_ORDEN'} limit 0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAGPORT_MAXARTICS'}";

        my ($art_id, $art_tipoficha);
        my $salida = glib_dbi_03::ejecutar_sql_bind_param($base, $sql, \@params, \($art_id, $art_tipoficha));
        my $nro_filas = 0;
        my $nro_pag = 0;
        my %filas;

        # print STDERR "[$$] FETCHING:\n";
        while ($salida->fetch) {
            # si el FID no debe generar vistas, tampoco generamos tags.
            next if (!lib_helper::can_have_view($art_tipoficha));

            my $nro_pag_to_write;
            $nro_filas++;
            if (-f "$dir_semaf/$id_level.$pid_propio") {
                $nro_pag_to_write = $nro_pag + 1;
                # print STDERR "\r                   pag[$nro_pag_to_write] row[$nro_filas]";
                # sleep (1) if ($nro_filas > 98);
            } else {
                # print STDERR "\n[$$] FETCHING: hasta aca no mas llegamos!\n";
                return;
            }

            foreach my $mv (keys %vistas) {
                foreach my $nombase_plt (keys %NOMBASE_PLTS) {
                    # Obtiene plantilla, de acuerdo al nivel tagonomico especificado, fid y mv
                    my @loops_plt = &get_loops_plt($tag_id, $fid, $mv, $nombase_plt);
                    next if (!@loops_plt);

                    # print STDERR "art[$art_id][$art_xml_fields{$art_id}]\n";
                    my $loop_id = 0;
                    foreach my $loop_plt (@loops_plt) {
                        my $fila = lib_parser::generar_fila($art_id, $loop_plt, $nro_filas, $tot_artics, $mv, $nro_pag_to_write);

                        $filas{"$mv|$nombase_plt"}[$loop_id] .= $fila;
                        $loop_id++;
                    }
                }
            }

            # escribir la pag actual y cambiar a la pagina siguiente
            if ($nro_filas >= $FILASXPAG) {
                $nro_pag++; # avanza pag
                &write_pag($fid, $tot_artics, $nro_pag, $tag_id, \%filas, \%tag_noms);
                $nro_filas = 0; # resetea conta de filas para empezar del ppio en la pagina que viene.
                %filas = ();
            }
        }

        $nro_pag++; # avanza pag
        &write_pag($fid, $tot_artics, $nro_pag, $tag_id, \%filas, \%tag_noms);

        $salida->finish;
        if (-f "$dir_semaf/$id_level.$pid_propio") {
            unlink "$dir_semaf/$id_level.$pid_propio";

            # print STDERR "\n[$$] PROCESAR LEVEL[$id_level] proceso completado OK!\n";
        }
    }
}

# ---------------------------------------------------------------
# Obtiene buffers de los loops del tpl de la portada tipo tema, de acuerdo a id + fid y mv.
sub get_loops_plt {
    my ($tag_id, $fid, $mv, $nombase_plt) = @_;
    my ($dir_macros) = "$prontus_varglb::DIR_SERVER$RELDIR_PORT_MACROS";

    # Si fue cargado el tpl, lo retorna
    my $key_hash = "$tag_id|$fid|$mv|$nombase_plt";
    return @{$BUF_PLT_LOOP{$key_hash}} if ($BUF_PLT_LOOP{$key_hash});

    # Si no, lo obtiene.
    my $plt = &obtiene_plt($tag_id, $fid, $mv, $nombase_plt);

    return () if (!$plt);

    # print STDERR "determinando plt para s[$secc_id]t[$temas_id]st[$subtemas_id]fid[$fid]mv[$mv] -> plt[$plt]\n";

    if ($LOADED_NAMES_PLT{$plt}) { # si ya fue leida esta plt para algun otro key_hash, lo saco de ahi
        my $key_hash_anterior = $LOADED_NAMES_PLT{$plt};
        push(@{$BUF_PLT_LOOP{$key_hash}}, @{$BUF_PLT_LOOP{$key_hash_anterior}});
        $BUF_PLT{$key_hash} = $BUF_PLT{$key_hash_anterior};
        return @{$BUF_PLT_LOOP{$key_hash}};
    }

    my $buffer = glib_fildir_03::read_file($plt);

    $buffer = lib_parser::add_macros($buffer, $dir_macros);

    my @loops = ();
    while ($buffer =~ /%%loop%%(.*?)%%\/loop%%/sg) {
        push(@loops, $1);
    }

    # Carga en ram plantillas
    push( @{$BUF_PLT_LOOP{$key_hash}}, @loops);
    $BUF_PLT{$key_hash} = $buffer;
    $LOADED_NAMES_PLT{$plt} = $key_hash;

    return @loops;
}

# ---------------------------------------------------------------
# Obtiene buffer del tpl de la portada tipo tema, de acuerdo a s, t y st.
sub get_buffer_plt {
    my ($tag_id, $fid, $mv, $nombase_plt) = @_;
    my ($dir_macros) = "$prontus_varglb::DIR_SERVER$RELDIR_PORT_MACROS";

    # Si fue cargado el tpl, lo retorna
    my $key_hash = "$tag_id|$fid|$mv|$nombase_plt";
    return $BUF_PLT{$key_hash} if ($BUF_PLT{$key_hash});

    # Si no, lo obtiene.
    my $plt = &obtiene_plt($tag_id, $fid, $mv, $nombase_plt);

    return '' if (!$plt);

    # si ya fue leida esta plt para algun otro key_hash, lo saco de ahi para no leer de nuevo de FS
    if ($LOADED_NAMES_PLT{$plt}) {
        my $key_hash_anterior = $LOADED_NAMES_PLT{$plt};
        push(@{$BUF_PLT_LOOP{$key_hash}}, @{$BUF_PLT_LOOP{$key_hash_anterior}});
        $BUF_PLT{$key_hash} = $BUF_PLT{$key_hash_anterior};
        return $BUF_PLT{$key_hash};
    }

    my $buffer = glib_fildir_03::read_file($plt);

    $buffer = lib_parser::add_macros($buffer, $dir_macros);

    my @loops = ();
    while ($buffer =~ /%%loop%%(.*?)%%\/loop%%/sg) {
        push(@loops, $1);
    }

    # Carga en ram plantillas
    push(@{$BUF_PLT_LOOP{$key_hash}}, @loops);
    $BUF_PLT{$key_hash} = $buffer;
    $LOADED_NAMES_PLT{$plt} = $key_hash;

    return $buffer;
}


# ---------------------------------------------------------------
# Obtiene nombre del q sera el tpl de la portada tipo tema, de acuerdo a id.
#  O sea, si la tagonomia de entrada es:
#  id=iN
#  Se busca si existe una plantilla que se llame tagport_iN.html
#  Si no existe, se usa tagport.html
# La plantilla es del tipo:
# /<_prontus_id>/plantillas/tag/port/(all|<_fid>)[-<_mv>]/tagport[_<_id>].<ext>
sub obtiene_plt {
    my ($tag_id, $fid, $mv, $nombase_plt) = @_;

    my ($dir_plt) = "$prontus_varglb::DIR_SERVER$RELDIR_PORT_TMP";
    glib_fildir_03::check_dir($dir_plt);

    # Obtiene extension (con punto) de la plantilla a usar.
    my ($nombase, $ext_port_tmp) = lib_utils::split_nom_y_extension($nombase_plt);
    $ext_port_tmp = '.' . $ext_port_tmp;

    # deja guardada la extension de la plantilla, para usarla al grabar la pagina.
    my $key_hash = "$tag_id|$fid|$mv|$nombase_plt";
    $EXT_PORT_TMP{$key_hash} = $ext_port_tmp;

    my ($plt);

    # Intenta obtener plantilla para filtro por fid
    if ($fid) {
        my $dir_plt_fid = $dir_plt . "/$fid";
        if ($mv) {
            my $dir_plt_fid_vista = $dir_plt_fid . '-' . $mv;
            $plt = &obtiene_plt_x_tag($tag_id, $dir_plt_fid_vista, $ext_port_tmp, $nombase);

            return $plt if (-f $plt);

            # return ''; # si no hay plantilla para la vista, retorna vacio
        } else {
            $plt = &obtiene_plt_x_tag($tag_id, $dir_plt_fid, $ext_port_tmp, $nombase);
            return $plt if ( -f $plt);
        }
    }

    # Ahora la intenta obtener sin filtro de fid
    my $dir_plt_all = $dir_plt . '/all';

    if ($mv) {
        # Intenta con la vista
        my $dir_plt_all_vista = $dir_plt_all . '-' . $mv;
        $plt = &obtiene_plt_x_tag($tag_id, $dir_plt_all_vista, $ext_port_tmp, $nombase);
        return $plt if (-f $plt);
        return ''; # si no hay plantilla para la vista, retorna vacio
    } else {

        # intenta obtener plantilla estandar
        $plt = &obtiene_plt_x_tag($tag_id, $dir_plt_all, $ext_port_tmp, $nombase);
        return $plt if (-f $plt);
    }

    # No se enontro ninguna plantilla
    return '';
}


# ---------------------------------------------------------------
# Obtiene nombres de las multiples plantillas, las lee siempre del /all
sub carga_nombase_plts {
    my ($ruta_dir) = "$prontus_varglb::DIR_SERVER$RELDIR_PORT_TMP/all";
    glib_fildir_03::check_dir($ruta_dir);
    my @lisdir = glib_fildir_03::lee_dir($ruta_dir);
    @lisdir = grep !/^\./, @lisdir; # Elimina directorios . y ..

    foreach my $k (@lisdir) {
        if ((-f "$ruta_dir/$k") && ($k =~ /^([a-z]+\.\w+)$/)) {
            $NOMBASE_PLTS{$1} = 1;
        }
    }
}

# ---------------------------------------------------------------
# Obtiene nombre de plantilla tagonomica, de acuerdo a id.
#  O sea, si tagonomia de entrada es:
#  id=iN
#  Se busca si existe una plantilla que se llame tagport_iN.<ext>
#  Si no existe, se usa tagport.<ext>
sub obtiene_plt_x_tag {
    my ($tag_id, $ruta_dir, $ext_port_tmp, $nombase) = @_;
    my $tpl;

    # Busca de la plantilla mas especifica a la mas general
    $tpl = "$ruta_dir/$nombase\_$tag_id" . $ext_port_tmp;
    return $tpl if (-f $tpl);

    $tpl = "$ruta_dir/$nombase$ext_port_tmp";
    return $tpl if (-f $tpl);

    # return $ruta_dir;
    return '';
}

# ---------------------------------------------------------------
# escribe pagina en todas las vistas incluida la normal
sub write_pag {
    my ($fid, $tot_artics, $nro_pag, $tag_id, $filas_hashref, $tag_noms_hashref) = @_;
    my %filas = %$filas_hashref;
    my %tag_noms = %$tag_noms_hashref;

    # incluye las mv y la normal
    my %vistas;
    %vistas = %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}};
    $vistas{''} = 1;
    foreach my $mv (keys %vistas) {
        foreach my $nombase_plt (keys %NOMBASE_PLTS) {
            next if ((!$filas{"$mv|$nombase_plt"}) && ($nro_pag > 1)); # para evitar pagina sobrante sin items
            # Obtiene plantilla, de acuerdo al nivel tagonomico especificado, fid y mv
            my $pagina = &get_buffer_plt($tag_id, $fid, $mv, $nombase_plt);
            next if (!$pagina);

            # Solo para filtros. Si estan configuradas las plantillas, solo se consideran esas.
            if (substr($fid, 0, 4) eq 'fil_'
                && defined $lib_tags::CFG_FIL_TAGPORT{$fid}{'PLANTILLAS'}
                && !defined $lib_tags::CFG_FIL_TAGPORT{$fid}{'PLANTILLAS'}{$nombase_plt}) {
                next;
            }

            ($pagina, $MSGS{"$mv|$nombase_plt"}) = &carga_mensajes($pagina);
            $pagina =~ s/%%_totartics%%/$tot_artics/g;
            my $key_hash = "$tag_id|$fid|$mv|$nombase_plt";

            # warn "$key_hash lista[$lista]";
            my $reldir_port_dst = &obtiene_dir_destino_rel($fid, $mv);
            my ($nombase, $extension) = lib_utils::split_nom_y_extension($nombase_plt);

            $pagina =~ s/%%_plt_nom%%/$nombase/g;
            $pagina =~ s/%%_plt_ext%%/$extension/g;
            if ($fid) {
                $pagina =~ s/%%_tag_fid%%/$fid/g;
            } else {
                $pagina =~ s/%%_tag_fid%%/all/g;
            }

            $extension = '.' . $extension;
            foreach my $loop (@{$filas{"$mv|$nombase_plt"}}) {
                $pagina =~ s/%%loop%%(.*?)%%\/loop%%/$loop/s;
            }

            $pagina = &incluir_nros_pag($tot_artics, $pagina, $nro_pag, $tag_id, $mv, $reldir_port_dst, $extension, $nombase);

            # reemplazar variables globales
            $pagina = lib_parser::parse_globals($pagina, '');

            $pagina =~ s/%%_nropagina%%/$nro_pag/g;
            $pagina =~ s/%%_vista%%/$mv/g;
            $pagina =~ s/%%_mv%%/$mv/g;

            $pagina =~ s/%%_tag_id%%/$tag_id/g;

            my $tag_nom = $tag_noms{$mv};
            $pagina =~ s/%%_tag_nom%%/$tag_nom/g;

            # Parsea marcas
            # %%_prevpag%% (numero pagina anterior)
            # %%_nextpag%% (numero pagina siguiente)
            # %%_prevlink%% (link a pagina anterior)
            # %%_nextlink%% (link a pagina siguiente)
            #
            # Quedan vacios si no hay mas paginas.
            #
            my ($prevpag, $nextpag, $prevlink, $nextlink);
            ($pagina, $prevpag, $nextpag, $prevlink, $nextlink) = &incluir_next_y_prev($tot_artics, $pagina, $nro_pag, $tag_id, $mv, $reldir_port_dst, $extension, $nombase);

            my %claves = (
                '_nropagina' => $nro_pag,
                '_vista' => $mv,
                '_mv' => $mv,
                '_tag_id' => $tag_id,
                '_tag_nom' => $tag_nom,
                '_tag_fid' => $fid,
                '_nextpag' => $nextpag,
                '_prevpag' => $prevpag,
                '_nextlink' => $nextlink,
                '_prevlink' => $prevlink,
                '_totartics' => $tot_artics
            );

            $pagina = lib_parser::procesa_condicional($pagina, \%claves);

            $pagina = lib_prontus::parser_custom_function($pagina);
            $pagina = lib_prontus::parse_includes($pagina);

            $pagina =~ s/%%.*?%%//sg;

            # Escribe pagina
            my $fullpath_dir = "$prontus_varglb::DIR_SERVER$reldir_port_dst";

            glib_fildir_03::check_dir($fullpath_dir);
            my $k = "$fullpath_dir/$nombase" . '_'. $tag_id. '_' . $nro_pag. $extension;

            glib_fildir_03::write_file($k, $pagina);

            if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CACHE_PURGE_TAGPORT'} eq 'SI') {
                if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CACHE_PURGE_TAGPORT_MV'} eq 'SI') {
                    lib_prontus::purge_cache($k);
                } else {
                    # Si está desactivada la opción de hacer purge a la vistas, solo se hace a la principal.
                    if ($mv eq '') {
                        lib_prontus::purge_cache($k);
                    }
                }
            }
        }
    }
}

# ---------------------------------------------------------------
# Obtiene directorio de destino (relativo al doc root) donde sera almacenada
# la portada tagonomica generada
sub obtiene_dir_destino_rel {
    my ($fid, $mv) = @_;
    my $reldir_port_dst = $RELDIR_PORT_DST;

    if ($fid) {
        $reldir_port_dst .= "/$fid";
    } else {
        $reldir_port_dst .= '/all';
    }

    if ($mv) { # nombre de la vista.
        $reldir_port_dst .= '-' . $mv;
    }

    return $reldir_port_dst;
}

# ---------------------------------------------------------------
sub incluir_nros_pag {
    my ($tot_artics, $pagina, $nro_pag, $tag_id, $mv, $reldir_port_dst, $extension, $nombase) = @_;
    my $msgs_aux = $MSGS{"$mv|$nombase$extension"};
    my %msgs = %$msgs_aux;

    my ($tpl_nropag) = '<a href="%%lnk%%">%%cnro_pag%%</a>';
    my ($tpl_nropag2) = '<span class="actual">%%cnro_pag%%</span>';
    my $tpl_separador = '...';

    my $cnro_pag = 0;
    my $html_nros_pag = '';
    my $i;

    # Carga configuaracion.
    my %cfg_paginacion;
    while ($pagina =~ /<!--\s*CONFIG\s*(\w+)\s*=\s*(.+?)\s*-->/sg) {
        my $name = uc $1;
        my $value = $2;

        #print STDERR "name[$name] value[$value]\n";

        $tpl_nropag = $value if ($name eq 'HTML_NRO_PAG');
        $tpl_nropag2 = $value if ($name eq 'HTML_PAG_ACTUAL');
        $tpl_separador = $value if ($name eq 'HTML_SEPARADOR');
    }

    # Quitar comentarios de configuración.
    $pagina =~ s/<!--\s*CONFIG\s*(\w+)\s*=\s*(.+?)\s*-->//sg;

    my $nro_paginas_totales = POSIX::ceil($tot_artics / $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAGPORT_ARTXPAG'});
    my ($ini, $fin, $nextlink, $prevlink);

    $pagina =~ s/%%_tot_pags%%/$nro_paginas_totales/sg;

    $ini = 1;
    $fin = $nro_paginas_totales;

    my $current_link;

    for ($i = 0; $i < $tot_artics; $i++) {
        if (((($i % $FILASXPAG) == 0) && ($i >= $FILASXPAG)) || ($i == 0)) {
            $cnro_pag++;
            my $tpl_nropag_aux;
            my $lnk = "$reldir_port_dst/$nombase" . '_'. $tag_id. '_' . $cnro_pag. $extension;

            if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
                $lnk = lib_urlf5::get_link_tag($BD, "$reldir_port_dst/$nombase" . '_'. $tag_id. '_' . $cnro_pag . $extension, $cnro_pag);

                if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_INCLUDE_VIEW_NAME'} eq 'SI' && $mv ne '') {
                    my $vista = $mv;
                    $vista =~ s/-/\//sg;
                    $vista = "/$vista";

                    $lnk = $vista . $lnk;
                }
            }

            if ($cnro_pag == $nro_pag) {
                $current_link = $lnk;
                $tpl_nropag_aux = $tpl_nropag2;
            } else {
                $tpl_nropag_aux = $tpl_nropag;
            }

            $tpl_nropag_aux =~ s/%%lnk%%/$lnk/g;
            $tpl_nropag_aux =~ s/%%cnro_pag%%/$cnro_pag/g;
            $html_nros_pag .= "$tpl_nropag_aux\n";
        }
    }

    if ($html_nros_pag ne '') {
        $pagina =~ s/%%_html_nros_pag%%/ $html_nros_pag /g;
    } else {
        $pagina =~ s/%%_html_nros_pag%%//g;
        $pagina =~ s/%%_msg%%.*?%%\/_msg%%/$msgs{'no_results'}/sg;
    }

    $pagina =~ s/%%_current_link%%/$current_link/sg;

    if ($pagina =~ /(%%_tag_url\(['"](.*?)['"],\s*['"](.*?)['"]\)%%)/) {
        my $tag_func = $1;
        my $tag_filtro = $2;
        my $tag_plt = $3;
        my $old_tag_url = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}/tag/port/$tag_filtro/$tag_plt\_$tag_id\_1.html";
        my $tag_url = lib_urlf5::get_link_tag($BD, $old_tag_url, 0);

        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_INCLUDE_VIEW_NAME'} eq 'SI' && $mv ne '') {
            $tag_url = "/$mv$tag_url";
        }

        $pagina =~ s/\Q$tag_func\E/$tag_url/sg;
    }

    return $pagina;
}

# ---------------------------------------------------------------
sub incluir_next_y_prev {
    my ($tot_artics, $pagina, $nro_pag, $tag_id, $mv, $reldir_port_dst, $extension, $nombase) = @_;
    my $nro_paginas_totales = POSIX::ceil($tot_artics / $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAGPORT_ARTXPAG'});
    my ($prevpag, $nextpag, $prevlink, $nextlink);

    $nextpag = ($nro_pag + 1) if (($nro_pag + 1) <= $nro_paginas_totales);
    $prevpag = ($nro_pag - 1) if (($nro_pag - 1) > 0);

    if ($prevpag) {
        $prevlink = "$reldir_port_dst/$nombase" . '_'. $tag_id. '_' . $prevpag. $extension;

        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
            $prevlink = lib_urlf5::get_link_tag($BD, "$reldir_port_dst/$nombase" . '_'. $tag_id. '_' . $prevpag . $extension, $prevpag);
        }
    }

    if ($nextpag) {
        $nextlink = "$reldir_port_dst/$nombase" . '_'. $tag_id. '_' . $nextpag. $extension;

        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
            $nextlink = lib_urlf5::get_link_tag($BD, "$reldir_port_dst/$nombase" . '_'. $tag_id. '_' . $nextpag . $extension, $nextpag);
        }
    }

    $pagina =~ s/%%_prevpag%%/$prevpag/g;
    $pagina =~ s/%%_nextpag%%/$nextpag/g;
    $pagina =~ s/%%_prevlink%%/$prevlink/g;
    $pagina =~ s/%%_nextlink%%/$nextlink/g;

    return ($pagina, $prevpag, $nextpag, $prevlink, $nextlink);
}

# ---------------------------------------------------------------
sub get_tot_artics {
    my $filtros = $_[0];
    my @params = @{$_[1]};
    my $base = $_[2];

    if ($filtros ne '') {
        $filtros = "where $filtros";
    }

    my $tagsart_table = lib_utils::get_table('tagsart');
    my $art_table = lib_utils::get_table('art');
    my $sql = "select count(art_id) from $art_table, $tagsart_table $filtros";

    my $count_art;
    my $salida = glib_dbi_03::ejecutar_sql_bind_param($base, $sql, \@params, \($count_art));
    $salida->fetch;
    $salida->finish;
    $count_art = '0' if $count_art eq '';
    $count_art = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAGPORT_MAXARTICS'} if ($count_art > $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAGPORT_MAXARTICS'});
    return $count_art;
}

# ---------------------------------------------------------------
sub valida_param {
    my $sintaxis = lib_lang::get_interpolated_message('tags_ports_use', $0);

    if ( (!-d "$prontus_varglb::DIR_SERVER/$FORM{'prontus'}") || ($FORM{'prontus'} eq '')  || ($FORM{'prontus'} =~ /^\//) )  {
        print STDERR "\n".lib_lang::get_message("global_error_invalid_dir");
        print STDERR lib_lang::get_interpolated_message('tags_ports_use_clarify', $sintaxis);
        exit;
    }

    # valida el identificador de prontus
    if ($FORM{'prontus'} eq '' || !lib_utils::valida_prontus($FORM{'prontus'})) {
        print lib_lang::get_message('global_invalid_prontus_id') . "\n";
        exit;
    }

    if ($FORM{'tags_id'} !~ /^[0-9]+(\/[0-9]+)*$/) {
        print STDERR lib_lang::get_interpolated_message("tags_ports_invalid_id", $sintaxis);
        exit;
    }

    if ($FORM{'fid_especif'} !~ /^[\w\-\.]*$/) {
        print STDERR lib_lang::get_interpolated_message("tags_ports_invalid_fid", $sintaxis);
        exit;
    }

}

# -------------------------------------------------------------------------#
# Busca, inicializa y elimina mensajes dentro de la plantilla.
# Carga hash de mensajes
#     <!-- MSG xxx = xxx -->
sub carga_mensajes {

    my ($plantilla) = $_[0];
    my %msgs;

    # Mensajes por defecto.
    $msgs{'no_results'} = lib_lang::get_message('tags_ports_no_results_found');

    while ($plantilla =~ /<!--\s*MSG\s*(\w+)\s*=\s*(.+?)\s*-->/sg) {
        $msgs{$1} = $2;
    }

    # Elimina mensajes de la plantilla.
    $plantilla =~ s/<!--\s*MSG\s*(\w+)\s*=\s*(.+?)\s*-->//sg;

    return ($plantilla, \%msgs);
}

# ---------------------------------------------------------------
# Obtiene fids para los cuales se generaran portadas tagonomicas.
# Estos son solo los que cuenten con plantilla tagonomica en el dir correspondiente:
# /<_prontus_id>/plantillas/tag/port/<_fid>[-<_mv>]/tagport[_<_tag_id>].<ext>
sub get_fids2process {

    my %fids;

    if ($FORM{'fid_especif'} ne '') {
        my $fname = $FORM{'fid_especif'};
        $fids{$fname} = 1;
    } else {
        my %multivistas = %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}};
        $multivistas{''} = 1; # item artificial para procesar tb. la vista default

        foreach my $fid_name (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}}) { # key = 'fid_general:General(general.php)'
            foreach my $mv (keys %multivistas) {
                $mv = '-' . $mv if ($mv ne '');
                my $dir = "$prontus_varglb::DIR_SERVER$RELDIR_PORT_TMP/$fid_name$mv";
                next if (!-d $dir);
                my $plt = &get_tpl($dir);
                next if ( (!-f "$dir/$plt") || (!$plt));
                $fids{$fid_name} = 1;
            }
        }
    }

    # Se agregan como fids los filtros para usar la misma logica.
    my @listado_filtros = &get_tagport_fil();

    foreach my $fil (@listado_filtros) {
        $fids{$fil} = $1;
    }

    return %fids;
}

#-----------------------------------------------------------------------
sub get_tagport_fil {
    my ($ruta_dir) = "$prontus_varglb::DIR_SERVER$RELDIR_PORT_TMP";
    my @listado = glob("$ruta_dir/fil_*");
    my @filtros;

    foreach my $dir (@listado) {
        if ($dir =~ /fil_(.*?)$/) {
            push @filtros, "fil_" . $1;
            &cargar_fil_cfg("$dir/filtros.cfg", "fil_" . $1);
        }

    }

    return @filtros;
}

# ---------------------------------------------------------------
# Obtiene directorio de destino (relativo al doc root) donde sera almacenada
# la portada tagonomica generada
sub get_pathr_dst {
    my ($fid, $mv) = @_;
    my $reldir_port_dst = $RELDIR_PORT_DST;
    if ($fid) {
        $reldir_port_dst .= "/$fid";
    } else {
        $reldir_port_dst .= '/all';
    }
    if ($mv) { # nombre de la vista.
        $reldir_port_dst .= '-' . $mv;
    }
    return $reldir_port_dst;
}
