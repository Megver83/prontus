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
# prontus_regenera_tagport.pl

# ---------------------------------------------------------------
# UBICACION.
# -----------
# /cgi-cpn/.

# ---------------------------------------------------------------
# PROPOSITO.
# -----------
# Script encargado de regenerar todas las portadas tagonómicas.
# Por un tema de performance, no debe usarse como cron. Debe usarse para eventuales
# migraciones u otros eventos por el estilo.
#
#
# $ARGV[0] : Nombre del Prontus (ej. prontus_noticias)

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
use lib_maxrunning;
use lib_parser;
use lib_prontus;
use lib_tags;
use lib_tax;
use lib_urlf5;
use lib_utils;
##/libs##

# declaracion de variables globales
my (%FORM, %TABLA_TAGS, %NOMBASE_PLTS, %TAGS2PROCESS, %FIDS2PROCESS);
my ($FILASXPAG, $base);
my $DIR_TAGPORT = '/tag/port';
my $DIR_TAGPORT_MACRO = '/tag/macros';
my ($RELDIR_PORT_DST,$RELDIR_PORT_TMP,$RELDIR_PORT_MACROS,%EXT_PORT_TMP, %BUF_PLT, %BUF_PLT_LOOP, %MSGS, %LOADED_NAMES_PLT);
my $CURR_DTIME = glib_hrfec_03::get_dtime_pack4();

main:{
    lib_utils::setUp();
    # Soporta sólo 1 copia andando
    if (lib_maxrunning::maxExcedido(1)) {
        print lib_lang::get_message("global_error_server_busy_retry")."\n";
        exit;
    }
    $FORM{'prontus'} = $ARGV[0];
    $FORM{'fid2process'} = $ARGV[1];

    if (scalar @ARGV < 1) {
        print lib_lang::get_message('global_insufficient_arguments');
        exit;
    }

    $FORM{'prontus'} = $ARGV[0];
    $FORM{'fid2process'} = $ARGV[1];

    if ((!-d "$prontus_varglb::DIR_SERVER/$FORM{'prontus'}") || ($FORM{'prontus'} eq '')  || ($FORM{'prontus'} =~ /^\//))  {
        print "\n".lib_lang::get_message('global_error_invalid_dir');
        print lib_lang::get_message('regenera_global_use');
        exit;
    }

    # Carga variables de configuracion de prontus.
    my $msg_load = lib_utils::load_config_by_id($FORM{'prontus'});
    if ($msg_load ne '') {
        print STDERR $msg_load, "\n";
        exit;
    }

    $RELDIR_PORT_DST = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$DIR_TAGPORT";
    $RELDIR_PORT_TMP = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}$DIR_TAGPORT";
    $RELDIR_PORT_MACROS = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}$DIR_TAGPORT_MACRO";
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'REGENERACION_TAX_TAG'} eq 'NO') {
        print lib_lang::get_message("regenera_tagport_disabled")."\n";
        exit;
    }

    my $ini_t = time; # debug
    # Conectar a BD
    my $msg_err_bd;
    ($base, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (!ref($base)) {
        print $msg_err_bd, "\n";
        exit;
    }

    $FILASXPAG = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAGPORT_ARTXPAG'};

    # Se cargan todos los tags, de manera inteligente
    &cargar_tagports();

    # Se cargan las plantillas
    &carga_nombase_plts();

    # Se gegeneran las tagport
    foreach my $tag_id (keys %TAGS2PROCESS) {
        &generar_tagonomicas_thislevel($tag_id);
    }

    $base->disconnect;
}

# ---------------------------------------------------------------
# precarga tabla de tags en hash global para uso posterior reiterado.
sub cargar_tagports {
    %TABLA_TAGS = lib_tags::get_all_tags($base);
    %FIDS2PROCESS = &get_fids2process($base);

    # tag
    my $pid;
    my (@pid) = (); # PIDs de los procesos hijos.
    foreach my $tag_id (keys %TABLA_TAGS) {
        my ($tag_nom) = $TABLA_TAGS{$tag_id};
        if(!exists $TAGS2PROCESS{"$tag_id"}) {
            $TAGS2PROCESS{"$tag_id"} = 1;
        }
    }
}

# ---------------------------------------------------------------
# Obtiene fids para los cuales se generaran portadas tagonomicas.
# Estos son solo los que cuenten con plantilla tagonomica en el dir correspondiente:
# /<_prontus_id>/plantillas/tag/port/<_fid>[-<_mv>]/taxport[_<_seccion>][_<_tema>][_<_subtema>].<ext>
sub get_fids2process {
    my $base = $_[0];
    my %fidswithtag;
    my $fid;
    my $art_table = lib_utils::get_table('art');
    my $tagsart_table = lib_utils::get_table('tagsart');
    my $sql = "select $art_table.art_tipoficha from $art_table join $tagsart_table where $art_table.art_id=$tagsart_table.tagsart_idart group by $art_table.art_tipoficha";
    my $salida = glib_dbi_03::ejecutar_sql_bind($base, $sql, \($fid));
    while ($salida->fetch) {
        if (defined($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$fid})) {
            $fidswithtag{$fid} = 1;
        }
    }

    # Si viene por parametro el fid, se utiliza solo ese.
    if ($FORM{'fid2process'}) {

        if (!defined $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$FORM{'fid2process'}}) {
            print lib_lang::get_interpolated_message('regenera_global_fid_missing', $FORM{'fid2process'});
            exit;
        }

        if (defined $fidswithtag{$FORM{'fid2process'}}) {
            return ($FORM{'fid2process'} => 1);
        } else {
            print lib_lang::get_interpolated_message('regenera_tagport_no_articles_for_fid', $FORM{'fid2process'});
            exit;
        }
    }

    return %fidswithtag;
}


# ---------------------------------------------------------------
# Obtiene nombres de las multiples plantillas, las lee siempre del /all
sub carga_nombase_plts {
    my $ruta_dir = "$prontus_varglb::DIR_SERVER$RELDIR_PORT_TMP/all";
    glib_fildir_03::check_dir($ruta_dir);
    my @lisdir = glib_fildir_03::lee_dir($ruta_dir);
    @lisdir = grep !/^\./, @lisdir; # Elimina directorios . y ..

    foreach my $k (@lisdir) {
        if ((-f "$ruta_dir/$k") && ($k =~ /^([a-z0-9]+\.\w+)$/)) {
            $NOMBASE_PLTS{$1} = 1;
        }
    }

}

# ---------------------------------------------------------------
# Genera todas las portadas tax (de la 1..n) correspondientes
# a este nivel taxonomico, para todas las vistas declaradas y fids.
sub generar_tagonomicas_thislevel {
    my ($tag_id) = @_;

    # si se invoca sin fid, considera el filtro sin fid
    $FIDS2PROCESS{''} = 1 if ($FORM{'fid2process'} eq '');

    # para uso normal desde el fid, en donde se invoca siempre con fid.
    # Entonces si viene tags_id, genera para esos tags con el fid, pero tb. para los tags sin fid especifico
    $FIDS2PROCESS{''} = 1 if ($FORM{'fid2process'});

    my $dir_semaf = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN_DATA'}/tagport_smf";
    glib_fildir_03::check_dir($dir_semaf);
    my $pid_propio = $$;

    foreach my $fid (keys %FIDS2PROCESS) {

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

    # parsea en todas las multivistas
    # incluye las mv y la normal
    my %vistas = %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}};
    $vistas{''} = 1; # vista default

    # Obtiene nombre del tag y tb en las vistas
    my %tag_noms = lib_tags::get_tag_noms($base, $tag_id); # ret. hash indexado por la vista y value=nombre
    my $tagport_counter = 0;
    foreach my $fid (keys %FIDS2PROCESS) {
        $tagport_counter++;
        my $id_level = $tag_id . '_' . $fid;
        if (-f "$dir_semaf/$id_level.$pid_propio") {
            # print STDERR "\n[$$] PROCESAR LEVEL[$id_level] iniciando\n";
        } else {
            # print STDERR "\n[$$] PROCESAR LEVEL[$id_level] hasta aca no mas llegamos!\n";
            return;
        }
        my ($filtros, @params) = lib_tags::genera_filtros_tagports($tag_id, $fid, $CURR_DTIME);
        my $tot_artics = &get_tot_artics($filtros, \@params, $base);
        print STDERR lib_lang::get_interpolated_message('regenera_tagport_processing', $tagport_counter, $tag_id, $fid, $tot_artics); #"- filtro[$filtros]\n";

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
        my $sql = "select art_id from $art_table, $tagsart_table $filtros".
            "order by $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAGPORT_ORDEN'} limit 0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAGPORT_MAXARTICS'}";

        my $art_id;
        my $salida = glib_dbi_03::ejecutar_sql_bind_param($base, $sql, \@params, \($art_id));
        my $nro_filas = 0;
        my $nro_pag = 0;
        my %filas;

        # print STDERR "[$$] FETCHING:\n";
        while ($salida->fetch) {
            my $nro_pag_to_write;
            $nro_filas++;
            if (-f "$dir_semaf/$id_level.$pid_propio") {
                $nro_pag_to_write = $nro_pag + 1;
                # print STDERR "\r                   pag[$nro_pag_to_write] row[$nro_filas]\n";
            } else {
                # print STDERR "\n[$$] FETCHING: hasta aca no mas llegamos!\n";
                return;
            }

            foreach my $mv (keys %vistas) {
                foreach my $nombase_plt (keys %NOMBASE_PLTS) {
                    # Obtiene plantilla, de acuerdo al nivel taxonomico especificado, fid y mv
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

        $nro_pag++; # avanza pag para escribir la ultima
        &write_pag($fid, $tot_artics, $nro_pag, $tag_id, \%filas, \%tag_noms);

        $salida->finish;
        if (-f "$dir_semaf/$id_level.$pid_propio") {
            unlink "$dir_semaf/$id_level.$pid_propio";
            # print STDERR "\n[$$] PROCESAR LEVEL[$id_level] proceso completado OK!\n";
        }
    }
}

sub get_tot_artics {
    my ($filtros, $params_ref, $base) = @_;

    my $tagsart_table = lib_utils::get_table('tagsart');
    my $art_table = lib_utils::get_table('art');

    my $sql = "select count(art_id) from $art_table, $tagsart_table";
    if ($filtros ne '') {
        $sql .=" where $filtros";
    }

    my $count_art;
    my $salida = glib_dbi_03::ejecutar_sql_bind_param($base, $sql, $params_ref, \($count_art));
    $salida->fetch;
    $salida->finish;

    $count_art = '0' if $count_art eq '';
    $count_art = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAGPORT_MAXARTICS'} if ($count_art > $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAGPORT_MAXARTICS'});

    return $count_art;
}

# ---------------------------------------------------------------
sub get_loops_plt {

    # Obtiene buffers de los loops del tpl de la portada tipo tema, de acuerdo a id + fid y mv.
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
    push(@{$BUF_PLT_LOOP{$key_hash}}, @loops);
    $BUF_PLT{$key_hash} = $buffer;
    $LOADED_NAMES_PLT{$plt} = $key_hash;
    return @loops;

}

# ---------------------------------------------------------------
# Obtiene nombre del que sera el tpl de la portada tagonomica, de acuerdo a nombre de plantilla e id de tag
#  Se busca si existe una plantilla que se llame tagport.html
# La plantilla es del tipo:
# /<_prontus_id>/plantillas/tag/port/(all|<_fid>)[-<_mv>]/[<nom_plt>][_<tag_id>.<ext>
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

    # Intenta obtener plantilla para filtro por fid
    my ($plt);
    if ($fid) {
        my $dir_plt_fid = $dir_plt . "/$fid";
        if ($mv) {
            my $dir_plt_fid_vista = $dir_plt_fid . '-' . $mv;
            $plt = &obtienePltPorTag($tag_id, $dir_plt_fid_vista, $ext_port_tmp, $nombase);

            return $plt if (-f $plt);

            # return ''; # si no hay plantilla para la vista, retorna vacio
        } else {
            $plt = &obtienePltPorTag($tag_id, $dir_plt_fid, $ext_port_tmp, $nombase);
            return $plt if (-f $plt);
        }
    }

    # Ahora la intenta obtener sin filtro de fid
    my $dir_plt_all = $dir_plt . '/all';

    if ($mv) {

        # Intenta con la vista
        my $dir_plt_all_vista = $dir_plt_all . '-' . $mv;
        $plt = &obtienePltPorTag($tag_id, $dir_plt_all_vista, $ext_port_tmp, $nombase);
        return $plt if (-f $plt);
        return ''; # si no hay plantilla para la vista, retorna vacio
    } else {

        # intenta obtener plantilla estandar
        $plt = &obtienePltPorTag($tag_id, $dir_plt_all, $ext_port_tmp, $nombase);
        return $plt if (-f $plt);
    }

    # No se encontro ninguna plantilla
    return '';

}

# ---------------------------------------------------------------
# Obtiene nombre de plantilla taxonomica, de acuerdo a nombre y tag_id
#  Se busca si existe una plantilla que se llame <nom_plt>_<tag_id>.<ext>
#  Si no existe, se usa tagport.<ext>
sub obtienePltPorTag {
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
sub write_pag {
    my ($fid, $tot_artics, $nro_pag, $tag_id, $filas_hashref, $tag_noms_hashref) = @_;
    my %filas = %$filas_hashref;
    my %tag_noms = %$tag_noms_hashref;

    # escribe pagina en todas las vistas incluida la normal
    my %vistas; # incluye las mv y la normal
    %vistas = %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}};
    $vistas{''} = 1;
    foreach my $mv (keys %vistas) {
        foreach my $nombase_plt (keys %NOMBASE_PLTS) {
            next if ((!$filas{"$mv|$nombase_plt"}) && ($nro_pag > 1)); # para evitar pagina sobrante sin items
            # Obtiene plantilla, de acuerdo al nivel taxonomico especificado, fid y mv
            my $pagina = &get_buffer_plt($tag_id, $fid, $mv, $nombase_plt);
            next if (!$pagina);

            # Solo para filtros. Si estan configuradas las plantillas, solo se consideran esas.
            if (substr($fid, 0, 4) eq 'fil_'
                && defined $lib_tags::CFG_FIL_TAGPORT{$fid}{'PLANTILLAS'}
                && !defined $lib_tags::CFG_FIL_TAGPORT{$fid}{'PLANTILLAS'}{$nombase_plt}) {
                next;
            }

            ($pagina, $MSGS{"$mv|$nombase_plt"}) = &carga_mensajes($pagina); # 1.8
            $pagina =~ s/%%_totartics%%/$tot_artics/g;
            my $key_hash = "$tag_id|$fid|$mv|$nombase_plt";

            # warn "$key_hash lista[$lista]";
            my $reldir_port_dst = &get_pathr_dst($fid, $mv);
            my ($nombase, $extension) = lib_utils::split_nom_y_extension($nombase_plt);

            $pagina =~ s/%%_plt_nom%%/$nombase/g;
            $pagina =~ s/%%_plt_ext%%/$extension/g;
            $pagina =~ s/%%_tag_fid%%/$fid/g if ($fid);
            $pagina =~ s/%%_tag_fid%%/all/g if (!$fid);

            $extension = '.' . $extension;
            foreach my $loop (@{$filas{"$mv|$nombase_plt"}}) {
                $pagina =~ s/%%loop%%(.*?)%%\/loop%%/$loop/s;
            }

            $pagina = &incluir_nrosdepag($tot_artics, $pagina, $nro_pag, $tag_id, $mv, $reldir_port_dst, $extension, $nombase);

            # reemplazar variables globales
            $pagina = lib_parser::parse_globals($pagina, '');

            $pagina =~ s/%%_nropagina%%/$nro_pag/g;
            $pagina =~ s/%%_vista%%/$mv/g;
            $pagina =~ s/%%_tag_id%%/$tag_id/g;
            $pagina =~ s/%%_mv%%/$mv/g;

            my $tag_nom = $tag_noms{$mv};
            $pagina =~ s/%%_tag_nom%%/$tag_nom/g;

            my %claves = (
                '_nropagina' => $nro_pag,
                '_vista' => $mv,
                '_mv' => $mv,
                '_tag_id' => $tag_id,
                '_tag_nom' => $tag_nom,
                '_tag_fid' => $fid
            );

            $pagina = lib_parser::procesa_condicional($pagina, \%claves);

            $pagina = lib_prontus::parser_custom_function($pagina);

            $pagina = lib_prontus::parse_includes($pagina);

            $pagina =~ s/%%.*?%%//sg;

            # Escribe pagina
            my $fullpath_dir = "$prontus_varglb::DIR_SERVER$reldir_port_dst";

            glib_fildir_03::check_dir($fullpath_dir);
            my $k = "$fullpath_dir/$nombase" . '_'. $tag_id. '_' . $nro_pag. $extension;
            ## debug
            #if (! exists $HASH_FILES{$k}) {
            #    $HASH_FILES{$k} = 1;
            #} else {
            #    print STDERR "escrito de nuevo!![$k]\n";
            #};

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
# Obtiene buffer del tpl de la portada tagonomica, de acuerdo a nombre y tag_id.
sub get_buffer_plt {
    my ($tag_id, $fid, $mv, $nombase_plt) = @_;
    my ($dir_macros) = "$prontus_varglb::DIR_SERVER$RELDIR_PORT_MACROS";

    # Si fue cargado el tpl, lo retorna
    my $key_hash = "$tag_id|$fid|$mv|$nombase_plt";
    return $BUF_PLT{$key_hash} if ($BUF_PLT{$key_hash});

    # Si no, lo obtiene.
    my $plt = &obtiene_plt($tag_id, $fid, $mv, $nombase_plt);
    return '' if (!$plt);
    #print STDERR "\tplt[$plt]\n";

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

# -------------------------------------------------------------------------#
# Busca, inicializa y elimina mensajes dentro de la plantilla.
# Carga hash de mensajes
#     <!-- MSG xxx = xxx -->
sub carga_mensajes {

    my($plantilla) = $_[0];
    my %msgs;

    # Mensajes por defecto.
    $msgs{'no_results'} = 'No se encontraron resultados.';

    while ($plantilla =~ /<!--\s*MSG\s*(\w+)\s*=\s*(.+?)\s*-->/sg) {
        $msgs{$1} = $2;
    }

    # Elimina mensajes de la plantilla.
    $plantilla =~ s/<!--\s*MSG\s*(\w+)\s*=\s*(.+?)\s*-->//sg;

    return ($plantilla, \%msgs);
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

# ---------------------------------------------------------------
sub incluir_nrosdepag {
    my ($tot_artics, $pagina, $nro_pag, $tag_id, $mv, $reldir_port_dst, $extension, $nombase) = @_;
    my $msgs_aux = $MSGS{"$mv|$nombase$extension"};
    my %msgs = %$msgs_aux;

    my ($tpl_nropag) = '<a href="%%lnk%%">%%cnro_pag%%</a>';
    my ($tpl_nropag2) = '<span class="actual">%%cnro_pag%%</span>';
    my ($tpl_separador) = '...';

    my $cnro_pag = 0;
    my $html_nros_pag = '';
    my $i;

    # Carga configuracion.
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

    for ($i=0;$i<$tot_artics;$i++) {
        if (((($i % $FILASXPAG) == 0) && ($i >= $FILASXPAG)) || ($i == 0)) {
            $cnro_pag++;
            my $tpl_nropag_aux;
            my $lnk = "$reldir_port_dst/$nombase" . '_'. $tag_id. '_' . $cnro_pag. $extension;

            if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
                $lnk = lib_urlf5::get_link_tag($base, "$reldir_port_dst/$nombase" . '_'. $tag_id. '_' . $cnro_pag . $extension, $cnro_pag);

                if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_INCLUDE_VIEW_NAME'} eq 'SI' && $mv ne '') {
                    my $vista = $mv;
                    $vista =~ s/-/\//sg;
                    $vista = "/$vista";

                    $lnk = $vista . $lnk;
                }
            }

            if ($cnro_pag == $nro_pag) {
                $tpl_nropag_aux = $tpl_nropag2;
                $current_link = $lnk;
            }else{
                $tpl_nropag_aux = $tpl_nropag;
            }

            $tpl_nropag_aux =~ s/%%lnk%%/$lnk/g;
            $tpl_nropag_aux =~ s/%%cnro_pag%%/$cnro_pag/g;
            $html_nros_pag .= "$tpl_nropag_aux\n";
        }
    }

    if ($html_nros_pag ne '') {
        $pagina =~ s/%%_html_nros_pag%%/ $html_nros_pag /g;
    }else {
        $pagina =~ s/%%_html_nros_pag%%//g;
        $pagina =~ s/%%_msg%%.*?%%\/_msg%%/$msgs{'no_results'}/s;
    }

    $pagina =~ s/%%_current_link%%/$current_link/sg;

    if ($pagina =~ /(%%_tag_url\(['"](.*?)['"],\s*['"](.*?)['"]\)%%)/) {
        my $tag_func = $1;
        my $tag_filtro = $2;
        my $tag_plt = $3;
        my $old_tag_url = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}/tag/port/$tag_filtro/$tag_plt\_$tag_id\_1.html";
        my $tag_url = lib_urlf5::get_link_tag($base, $old_tag_url, 0);

        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_INCLUDE_VIEW_NAME'} eq 'SI' && $mv ne '') {
            $tag_url = "/$mv$tag_url";
        }

        $pagina =~ s/\Q$tag_func\E/$tag_url/sg;
    }

    return $pagina;
}
