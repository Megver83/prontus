#!/usr/bin/perl

# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html

# -------------------------------COMENTARIO GLOBAL---------------
# SCRIPT.
# -----------
# prontus_cron_list.pl
#
# UBICACION.
# -----------
# /cgi-cpn/.
#
# PROPOSITO.
# -----------
# Generar listados de artículos bajo ciertos criterios en modo batch
#
# LLAMADAS A SCRIPTS.
# ------------------------
# No registra
#
# INVOCACIONES ACEPTADAS.
# ------------------------
# como cron, con los sgtes. params:
# $ARGV[0] : Nombre del prontus (ej. prontus_noticias)
# $ARGV[1] : fid/s/t/st para generar solo para esa taxonomia y fid, optativo
#
# ARCHIVOS DE ENTRADA.
# ------------------------
# Plantillas:
# /<_prontus_id>/plantillas/list/port/
# Se procesan todas las plantillas del directorio.
# Dentro de la plantilla iran marcas para indicar que irá en dicho listado.
# Formato de las Marcas: <!-- CONFIG <name>=<value> -->
# names posibles: LIST_MAXARTICS,LIST_SECCION,LIST_TEMA,LIST_SUBTEMA,LIST_FIDS,LIST_ORDEN,
#
# ARCHIVOS DE SALIDA.
# ------------------------
# /<prontus_dir>/site/list/port/
#
# Tablas.
# ------------------------
# BD: la configurada en Prontus. Tablas: 'ART', 'SECC', 'TEMAS', 'SUBTEMAS'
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
use lib_ports;
use lib_prontus;
use lib_tags;
use lib_tax;
use lib_urlf5;
use lib_utils;
##/libs##

my ($LOOP, %FORM, $NOM_PRONTUS, %TABLA_TEM, %TABLA_STEM, %TABLA_SECC);
my %NOMBASE_PLTS;
my %CONTENT_PLTS;
my %CONFIG_PLTS;

my (%EXT_PORT_TMP, %BUF_PLT, %BUF_PLT_LOOP, %MSGS, %LOADED_NAMES_PLT);
my ($RELDIR_LIST_DST, $RELDIR_LIST_TMP, $RELDIR_LIST_MACROS, $CURR_DTIME);

main: {
    lib_utils::setUp();

    if ( (!-d $prontus_varglb::DIR_SERVER) || ($prontus_varglb::DIR_SERVER eq '') )  {
        print STDERR "\n".lib_lang::get_message('global_docroot_invalid')."\n\n".lib_lang::get_message('cron_list_docroot_not_determined')."\n";
        exit;
    }
    $FORM{'prontus'} = $ARGV[0];
    $FORM{'params_especif'} = $ARGV[1]; # optativo: fid/s/t/st para generar solo para esa taxonomia y fid

    if ($FORM{'prontus'} eq '') {
        print lib_lang::get_message('global_wrong_arguments'). "\n";
        print "prontus_cron_list.pl <prontus_id> fid/s/t/st\n";
        exit;
    }

    ($FORM{'fid_especif'}, $FORM{'seccion_especif'}, $FORM{'tema_especif'}, $FORM{'subtema_especif'}) = split(/\//, $FORM{'params_especif'});

    &valida_param();

    # Carga variables de configuracion de prontus.
    my $msg_load = lib_utils::load_config_by_id($FORM{'prontus'});
    if ($msg_load ne '') {
        print STDERR "$msg_load\n";
        print "Error: $msg_load\n";
        exit;
    }

    $RELDIR_LIST_DST = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_LIST";
    $RELDIR_LIST_TMP = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}$prontus_varglb::DIR_LIST";
    $RELDIR_LIST_MACROS = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}$prontus_varglb::DIR_LIST_MACROS";
    $CURR_DTIME = glib_hrfec_03::get_dtime_pack4();

    # Conectar a BD
    my ($base, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (!ref($base)) {
        print STDERR $msg_err_bd, "\n";
        exit;
    }
    $base->{mysql_auto_reconnect} = 1;

    # precarga tabla de temas en hash global para uso posterior reiterado.
    %TABLA_SECC = lib_tax::carga_hash_seccion($base);
    %TABLA_TEM = lib_tax::carga_hash_temas($base);
    %TABLA_STEM = lib_tax::carga_hash_subtemas($base);

    &carga_nombase_plts();

    &carga_plantillas();

    foreach my $plt (keys %NOMBASE_PLTS) {
        if($CONTENT_PLTS{$plt}) {
            my $hash_ref = $CONFIG_PLTS{$plt};
            my %config = %$hash_ref;

            my $maxartics   = $config{'LIST_MAXARTICS'};
            my $orden       = $config{'LIST_ORDEN'};
            my $seccion     = $config{'LIST_SECCION'};
            my $tema        = $config{'LIST_TEMA'};
            my $subtema     = $config{'LIST_SUBTEMA'};
            my $fids        = $config{'LIST_FIDS'};
            my $tags        = $config{'LIST_TAGS'};

            if ($FORM{'params_especif'}) {
                next if (!&test_taxo($FORM{'seccion_especif'}, $seccion));
                next if (!&test_taxo($FORM{'tema_especif'}, $tema));
                next if (!&test_taxo($FORM{'subtema_especif'}, $subtema));

                if ($FORM{'fid_especif'} eq '' || $fids ne '') {
                    my $res = grep(/^$FORM{'fid_especif'}$/, split(/,/, $fids));

                    unless($res) {
                        next;
                    }
                }
            }

            # Crear tabla temporal con articulos a excluir.
            my $nom_tabla_exclude = lib_prontus::set_exclude_port_table($config{'LIST_EXCLUDE_PORT'}, $config{'LIST_EXCLUDE_PORT_AREA'}, $base);

            # print STDERR "Procesando: $seccion, $tema, $subtema, $fids... \n";
            &procesar_plantilla($seccion, $tema, $subtema, $fids, $tags, $plt, $maxartics, $orden, $base, $nom_tabla_exclude);
        } else {
            print STDERR lib_lang::get_interpolated_message('global_empty_template', $plt)."\n";
        }
    }
}

sub procesar_plantilla {
    # Genera todas las portadas tax (de la 1..n) correspondientes
    # a este nivel taxonomico, para todas las vistas declaradas y fids.
    my ($secc_id, $temas_id, $subtemas_id, $fids, $tags, $nombase_plt, $maxartics, $orden, $base, $nom_tabla_exclude) = @_;
    my %filas = ();
    my ($filtros, @params) = &crear_filtros_list($secc_id, $temas_id, $subtemas_id, $fids, $CURR_DTIME, $nom_tabla_exclude, $tags);

    # print STDERR "PID[$$] PROCESANDO LEVEL [$secc_id, $temas_id, $subtemas_id, $fids] - filtro[$filtros]\n";

    $maxartics = int $maxartics;
    if ($maxartics == 0) {
        $maxartics = 10;
    }

    my $sql = "select art_id, art_tipoficha ";
    my $art_table = lib_utils::get_table('art');
    if ($tags) {
        my $tagsart_table = lib_utils::get_table('tagsart');
        $sql .= "from $tagsart_table left join $art_table on (tagsart_idart=art_id) where $filtros order by $orden limit $maxartics";
    } else {
        $sql .= "from $art_table where $filtros order by $orden limit $maxartics";
    }

    my $tot_artics = &get_tot_artics($filtros, $tags, \@params, $base);
    if ($tot_artics > $maxartics) {
        $tot_artics = $maxartics;
    }

    # print STDERR "sql[$sql]\n";
    my ($art_id, $art_tipoficha);
    my $salida = glib_dbi_03::ejecutar_sql_bind_param($base, $sql, \@params, \($art_id, $art_tipoficha));

    my $nro_filas = 0;
    my $buffer = $CONTENT_PLTS{$nombase_plt};

    my %LOOPS = ();
    my $counter = 1;

    while ($buffer =~ s/%%loop%%(.*?)%%\/loop%%/##loop$counter##/s) {
        $LOOPS{"##loop$counter##"} = $1;
        $counter++;
    }

    $CONTENT_PLTS{$nombase_plt} = $buffer;

    unless(scalar(keys %LOOPS)) {
        print STDERR lib_lang::get_interpolated_message('cron_list_template_no_loop', $nombase_plt)."\n";
        &write_pag($nombase_plt, $secc_id, $temas_id, $subtemas_id, $tot_artics, \%filas, \%LOOPS);
        return;
    }

    while ($salida->fetch) {
        # si el FID no debe generar vistas, tampoco generamos listados.
        next if (!lib_helper::can_have_view($art_tipoficha));

        $nro_filas++;
        # print STDERR "nombase_plt[$nombase_plt] art_id[$art_id]\n";

        # parsea esta fila en todas las multivistas
        foreach my $loopname (keys %LOOPS) {
            my $loop_plt = $LOOPS{$loopname};

            # print STDERR "art[$art_id][$art_xml_fields{$art_id}]\n";
            my $fila = lib_parser::generar_fila($art_id, $loop_plt, $nro_filas, $tot_artics, 1);

            $filas{"$nombase_plt|$loopname"} .= $fila;
        }
    }

    &write_pag($nombase_plt, $secc_id, $temas_id, $subtemas_id, $tot_artics, \%filas, \%LOOPS);
    $salida->finish;
}

sub write_pag {
    my ($nombase_plt, $secc_id, $temas_id, $subtemas_id, $tot_artics, $filas_hashref, $loops_hasref) = @_;
    my %filas = %$filas_hashref;
    my %loops = %$loops_hasref;

    my $pagina = $CONTENT_PLTS{$nombase_plt};
    if (!$pagina) {
        print STDERR lib_lang::get_interpolated_message('global_empty_template', $nombase_plt);
        return;
    }

    # print STDERR "Parseando plantilla: tot_artics[$tot_artics]\n";
    $pagina =~ s/%%_totartics%%/$tot_artics/g;
    my ($nombase, $extension) = lib_utils::split_nom_y_extension($nombase_plt);
    $extension = '.' . $extension;

    foreach my $loopname (keys %loops) {
        #print STDERR "loopname[$loopname]\n";
        $pagina =~ s/$loopname/$filas{"$nombase_plt|$loopname"}/g;
    }

    # reemplazar variables globales
    $pagina = lib_parser::parse_globals($pagina, '');

    # Se parsean todas las marcas de seccion, tema y subtema.
    $pagina =~ s/%%_seccion[1-3]%%/$secc_id/g;
    $pagina =~ s/%%_tema[1-3]%%/$temas_id/g;
    $pagina =~ s/%%_subtema[1-3]%%/$subtemas_id/g;

    my $secc_nom = $TABLA_SECC{$secc_id}{'nombre'};
    $pagina =~ s/%%_nom_seccion[1-3]%%/$secc_nom/g;

    my $temas_nom = $TABLA_TEM{$temas_id}{'nombre'};
    $pagina =~ s/%%_nom_tema[1-3]%%/$temas_nom/g;

    my $subtemas_nom = $TABLA_STEM{$subtemas_id}{'nombre'};
    $pagina =~ s/%%_nom_subtema[1-3]%%/$subtemas_nom/g;

    $pagina = lib_prontus::parser_custom_function($pagina);

    $pagina = lib_prontus::parse_includes($pagina);

    $pagina =~ s/%%.*?%%//sg;

    # Escribe pagina
    my $fullpath_dir = "$prontus_varglb::DIR_SERVER$RELDIR_LIST_DST";

    glib_fildir_03::check_dir($fullpath_dir);
    my $nomfile = "$fullpath_dir/" . $nombase_plt;

    glib_fildir_03::write_file($nomfile, $pagina);
    lib_prontus::purge_cache($nomfile);
}

sub get_tot_artics {
    my ($filtros, $tags, $params_ref, $base) = @_;

    my $art_table = lib_utils::get_table('art');
    my $sql = "select count(art_id) ";
    if ($tags) {
        my $tagsart_table = lib_utils::get_table('tagsart');
        $sql .= "from $tagsart_table left join $art_table on (tagsart_idart=art_id) where $filtros";
    }else {
        $sql .= "from $art_table where $filtros";
    }

    # print STDERR "$sql contar[$sql]";
    my $count_art;
    my $salida = glib_dbi_03::ejecutar_sql_bind_param($base, $sql, $params_ref, \($count_art));
    $salida->fetch;
    $salida->finish;

    $count_art = 0 if $count_art eq '';

    return $count_art;
}

sub carga_plantillas {
    my ($ruta_dir) = "$prontus_varglb::DIR_SERVER$RELDIR_LIST_TMP";
    my ($dir_macros) = "$prontus_varglb::DIR_SERVER$RELDIR_LIST_MACROS";

    foreach my $k (keys %NOMBASE_PLTS) {

        my $tmpl = "$ruta_dir/$k";
        if(-f $tmpl) {
            my $buffer = glib_fildir_03::read_file($tmpl);
            $buffer = lib_parser::add_macros($buffer, $dir_macros);
            $CONTENT_PLTS{$k} = $buffer

        } else {
            print STDERR lib_lang::get_interpolated_message('global_empty_template', " $ruta_dir/$k")."\n";
            $CONTENT_PLTS{$k} = '';
        }
    }
    &carga_config();
}

# Obtiene nombres de las multiples plantillas, las lee siempre del /all
sub carga_nombase_plts {
    my $ruta_dir = "$prontus_varglb::DIR_SERVER$RELDIR_LIST_TMP";

    if(!-d $ruta_dir) {
        print STDERR "\n".lib_lang::get_interpolated_message('global_missing_dir_template', $ruta_dir)."\n";
        exit;
    }
    my @lisdir = glib_fildir_03::lee_dir($ruta_dir);
    @lisdir = grep !/^\./, @lisdir; # Elimina directorios . y .. y lo que empiece con punto

    foreach my $k (@lisdir) {
        # print STDERR "NOMBASE_PLTS: $k\n";
        if ((-f "$ruta_dir/$k") && ($k =~ /^(\w+\.\w+)$/)) {
            # Si está activa friendly 5 se toman las plantillas de la configuración.
            if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
                # ignora las plantillas que no estan en la configuración.
                next if (!$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'LIST_PLTS'}{$1});
            }

            $NOMBASE_PLTS{$1} = 1;
        }
    }
}

# Busca, inicializa y elimina mensajes dentro de la plantilla.
# Carga hash de mensajes
#     <!-- MSG xxx = xxx -->
# Parámetros:
# 0: plantilla.
sub carga_mensajes {
    my($plantilla) = $_[0];
    # Mensajes por defecto.
    my %msgs = ('no_results' => lib_lang::get_message('cron_list_no_results_found'));

    while ($plantilla =~ /<!--\s*MSG\s*(\w+)\s*=\s*(.+?)\s*-->/sg) {
        $msgs{$1} = $2;
    }

    # Elimina mensajes de la plantilla.
    $plantilla =~ s/<!--\s*MSG\s*(\w+)\s*=\s*(.+?)\s*-->\n?//sg;

    return ($plantilla, \%msgs);
}

# Busca, inicializa y elimina mensajes dentro de la plantilla.
# Carga hash de configuraciones: MAXARTICS,SECCION,TEMA,SUBTEMA,FIDS,ORDEN
#     <!-- CONFIG xxx = xxx -->
sub carga_config {
    my %config_default;
    $config_default{'LIST_MAXARTICS'} = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'LIST_MAXARTICS'};
    $config_default{'LIST_SECCION'} = '';
    $config_default{'LIST_TEMA'} = '';
    $config_default{'LIST_SUBTEMA'} = '';
    $config_default{'LIST_FIDS'} = '';
    $config_default{'LIST_TAGS'} = ''; # listado de tags, separados por coma.
    $config_default{'LIST_ORDEN'} = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'LIST_ORDEN'};

    $config_default{'LIST_EXCLUDE_PORT'} = '';
    $config_default{'LIST_EXCLUDE_PORT_AREA'} = '';

    foreach my $k (keys %CONTENT_PLTS) {
        my %config = %config_default;
        my $plantilla = $CONTENT_PLTS{$k};
        while ($plantilla =~ /<!--\s*CONFIG\s*(\w+)\s*=\s*(.*?)\s*-->/sg) {
            my $name = $1;
            my $value = $2;

            if ($name eq 'LIST_ORDEN') {
                $value = &get_taxport_orden($value);

            } elsif ($name eq 'LIST_MAXARTICS') {
                $value =~ s/[^\d]//g;
                $value = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'LIST_MAXARTICS'} unless($value);

            } elsif ($name eq 'LIST_SECCION' || $name eq 'LIST_TEMA' || $name eq 'LIST_SUBTEMA' || $name eq 'LIST_EXCLUDE_PORT_AREA' || $name eq 'LIST_TAGS') {
                $value =~ s/[^\d,]//isg;
                $value =~ s/,{2,}/,/g;
                $value =~ s/^,+//g;
                $value =~ s/,+$//g;
            } elsif ($name eq 'LIST_EXCLUDE_PORT') {
                my $path_xml = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_EDIC . $prontus_varglb::DIR_BASEEDIC. "/xml/$value";

                if ($value !~ /\.xml$/) {
                    $value = '';
                } elsif (!-f $path_xml) {
                    $value = '';
                } else {
                    $value = $path_xml;
                }
            }

            $config{$name} = $value;
        }

        # Elimina mensajes de la plantilla.
        $plantilla =~ s/<!--\s*CONFIG\s*(\w+)\s*=\s*(.+?)\s*-->\n?//sg;
        $CONTENT_PLTS{$k} = $plantilla;
        $CONFIG_PLTS{$k} = \%config;
    }
}

# Genera segmento variable del sql para encontrar los articulos.
# Aplica a portadas tax normales y a portadillas de calendarios taxonomicos
sub crear_filtros_list {
    my ($id_secc1, $id_tema1, $id_subtema1, $fid, $curr_dtime, $nom_tabla_exclude, $tags) = @_;

    $id_secc1 =~ s/"/""/g;
    $id_tema1 =~ s/"/""/g;
    $id_subtema1 =~ s/"/""/g;

    my $fechahora_12c = substr($curr_dtime, 0 , 12);

    my $filtros = '';
    my @params;

    if ($id_secc1) {
        my @ids_secc = split(/,/, $id_secc1);
        push @params, @ids_secc;
        my $placeholders = ',?' x scalar @ids_secc;
        $placeholders = substr($placeholders, 1);
        $filtros = "(art_idsecc1 in ($placeholders)";

        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXONOMIA_NIVELES'} >= 2) {
            push @params, @ids_secc;
            $filtros .= " or art_idsecc2 in ($placeholders)";
        }

        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXONOMIA_NIVELES'} == 3) {
            push @params, @ids_secc;
            $filtros .= " or art_idsecc3 in ($placeholders)";
        }
        $filtros .= ")";

        if ($id_tema1) { # Distinto de todos.
            if ($filtros ne '') {
                my @ids_tema = split(/,/, $id_tema1);
                push @params, @ids_tema;
                $placeholders = ',?' x scalar @ids_tema;
                $placeholders = substr($placeholders, 1);
                $filtros .= " and (art_idtemas1 in ($placeholders)";

                if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXONOMIA_NIVELES'} >= 2) {
                    push @params, @ids_tema;
                    $filtros .= " or art_idtemas2 in ($placeholders)";
                }

                if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXONOMIA_NIVELES'} == 3) {
                    push @params, @ids_tema;
                    $filtros .= " or art_idtemas3 in ($placeholders)";
                }
                $filtros .= ")";
            }
            if ($id_subtema1) { # Distinto de todos.
                if ($filtros ne '') {
                    my @ids_subtema = split(/,/, $id_subtema1);
                    push @params, @ids_subtema;
                    $placeholders = ',?' x scalar @ids_subtema;
                    $placeholders = substr($placeholders, 1);

                    $filtros .= " and (art_idsubtemas1 in ($placeholders)";

                    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXONOMIA_NIVELES'} >= 2) {
                        push @params, $id_subtema1;
                        $filtros .= " or art_idsubtemas2 in ($placeholders)";
                    }

                    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXONOMIA_NIVELES'} == 3) {
                        push @params, $id_subtema1;
                        $filtros .= " or art_idsubtemas3 in ($placeholders)";
                    }
                    $filtros .= ")";
                }
            }
        }
    }

    if ($fid) {
        my @arrfids = split /,/, $fid;
        my $str = '';
        foreach my $f (@arrfids) {
            push @params, $f;
            $str = $str . "art_tipoficha = ? or ";
        }
        $str =~ s/ or $//;
        $filtros .= " and " if ($filtros);
        $filtros .= " ($str) ";
    }

    if ($tags) {
        $filtros .= " and " if ($filtros);
        my @ids_tags = split(/,/, $tags);
        push @params, @ids_tags;
        my $placeholders = ',?' x scalar @ids_tags;
        $placeholders = substr($placeholders, 1);
        $filtros .= "tagsart_idtags in ($placeholders)";
    }

    $filtros .= " and " if ($filtros);
    push @params, $fechahora_12c;
    $filtros .= " (art_fechaphorap <= ?) ";

    # siempre hay al menos 1 filtro
    $filtros .= " and (art_alta = \"1\") ";

    if ($nom_tabla_exclude) {
        $filtros .= " and art_id not in (select exclude_art_id from $nom_tabla_exclude)";
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CONTROL_FECHA'} eq 'SI') {
        push @params, $fechahora_12c;
        push @params, $fechahora_12c;
        $filtros .= " and ( (art_fechaehorae >= ?) or ( (art_fechaehorae < ?) and (art_soloportadas = \"1\") ) )";
    }

    return ($filtros, @params);
}

sub get_taxport_orden {
    my $taxport_orden = $_[0];
    my $orden_default = $_[1];

    my $taxport_orden_new;
    my $taxport_orden_err;

    if ($taxport_orden =~ /^(PUBLICACION|TITULAR|CREACION)\((ASC|DESC)\)$/) {
        if ($1 eq 'PUBLICACION') {
            $taxport_orden_new = "art_fechap $2, art_horap $2";
        } elsif ($1 eq 'TITULAR') {
            $taxport_orden_new = "art_titu $2";
        } elsif ($1 eq 'CREACION') {
            $taxport_orden_new = "art_id $2";
        } else {
            $taxport_orden_err = 1;
        }
    } else {
        $taxport_orden_err = 1;
    }

    if ($taxport_orden_err) {
        print STDERR lib_lang::get_message('cron_list_taxport_cfg_error')."\n";
        return $orden_default;
    }
    if(!$taxport_orden_new) {
        $taxport_orden_new = $orden_default;
    }

    return $taxport_orden_new;
}

sub valida_param {
    $FORM{'seccion_especif'} =~ s/[^\d]//g;

    $FORM{'tema_especif'} =~ s/[^\d]//g;

    $FORM{'subtema_especif'} =~ s/[^\d]//g;

    $FORM{'fid_especif'}  =~ s/[^\w]//g;
}

sub test_taxo {
    my ($secc, $strseccs) = @_;

    return 1 unless($secc);
    return 1 if ($strseccs eq '');

    my $res = grep(/^$secc$/, split(/,/, $strseccs));

    if ($res) {
        return 1;
    }

    return 0;
}
