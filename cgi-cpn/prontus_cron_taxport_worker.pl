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

my $BD;
my (%PARAMS, %FIDS);
my %NOMBASE_PLTS;
my $CURR_DTIME;
my $WORKER;
my $DIR_SEMAF;
my $RELDIR_PORT_DST;
my $RELDIR_PORT_TMP;
my (%BUF_PLT, %BUF_PLT_LOOP, %MSGS, %LOADED_NAMES_PLT);

main: {
    lib_utils::setUp();
    if ((!-d "$prontus_varglb::DIR_SERVER") || ($prontus_varglb::DIR_SERVER eq '')) {
        print STDERR "\n".lib_lang::get_message('global_docroot_invalid')."\n";
        exit;
    }

    $CURR_DTIME = glib_hrfec_03::get_dtime_pack4();

    $PARAMS{'prontus'} = $ARGV[0];
    $PARAMS{'params'} = $ARGV[1]; # puede ser el numero del worker o fid/s/t/st

    if (scalar @ARGV < 2) {
        print lib_lang::get_message('cron_taxport_worker_missing_args')."\n";
        exit;
    }
    ($PARAMS{'fid'}, $PARAMS{'s'}, $PARAMS{'t'}, $PARAMS{'st'}, $PARAMS{'pag'}) = split(/\//, $PARAMS{'params'});
    &valida_param();

    # Carga variables de configuracion de prontus.
    my $msg_load = lib_utils::load_config_by_id($PARAMS{'prontus'});
    if ($msg_load ne '') {
        print STDERR "$msg_load\n";
        exit;
    }

    $RELDIR_PORT_DST = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_TAXPORT";
    $RELDIR_PORT_TMP = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}$prontus_varglb::DIR_TAXPORT";
    $DIR_SEMAF = "$prontus_varglb::DIR_SERVER/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN_DATA'}/taxport_smf";

    glib_fildir_03::check_dir($DIR_SEMAF);

    # Conectar a BD
    my $msg_err_bd;
    ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (!ref($BD)) {
        print STDERR $msg_err_bd, "\n";
        exit;
    }

    &carga_nombase_plts();

    if ($PARAMS{'params'} =~ /^(\d+)$/) {
        $WORKER = $1;

        &procesa_queue_worker($WORKER);
    } else {
        my $dir = "$prontus_varglb::DIR_SERVER$RELDIR_PORT_TMP/$PARAMS{'fid'}";
        if (substr($PARAMS{'fid'}, 0, 4) eq 'fil_') {
            lib_tax::cargar_fil_cfg("$dir/filtros.cfg", $PARAMS{'fid'})
        }
        &generar_taxports_thislevel($PARAMS{'s'}, $PARAMS{'t'}, $PARAMS{'st'}, $PARAMS{'fid'}, $PARAMS{'pag'}, 1); # solo pagina 1.
    }
}

sub procesa_queue_worker {
    my $worker = $_[0];
    my $semaforo = "$DIR_SEMAF/worker_$worker";
    my $dir_queue = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN_DATA'}/taxqueue";

    exit if (-f $semaforo);

    glib_fildir_03::write_file($semaforo, $$);

    my @jobs = glob("$dir_queue/$worker\_*.txt");
    my $job;

    while (defined($job = shift @jobs)) {
        if (!-f $job) {
            print STDERR lib_lang::get_interpolated_message('cron_taxport_worker_job_taken', $$, $worker, $job)."\n";
            @jobs = glob("$dir_queue/$worker\_*.txt");
            next;
        }

        # Formato: $worker_$fid\_$secc_id\_$temas_id\_$subtemas_id\_$pagina.txt
        if ($job =~ /$dir_queue\/$worker\_([0-9A-Za-z_\-]*)_(\d*)_(\d*)_(\d*)_(\d*)\.txt$/) {
            my ($fid, $secc_id, $tema_id, $subtema_id, $pagina) = ($1, $2, $3, $4, $5);
            $secc_id = '' if ($secc_id eq '0');
            $tema_id = '' if ($tema_id eq '0');
            $subtema_id = '' if ($subtema_id eq '0');

            my $dir = "$prontus_varglb::DIR_SERVER$RELDIR_PORT_TMP/$fid";
            if (substr($fid, 0, 4) eq 'fil_') {
                lib_tax::cargar_fil_cfg("$dir/filtros.cfg", $fid);
            }

            &generar_taxports_thislevel($secc_id, $tema_id, $subtema_id, $fid, $pagina, 0);
        }

        unlink $job;

        if (!scalar @jobs) {

            # Buscar mas...
            @jobs = glob("$dir_queue/$worker\_*.txt");
        }
    }

    print STDERR lib_lang::get_interpolated_message('cron_taxport_worker_job_end', $$, $worker)."\n";

    unlink $semaforo;
}

# Obtiene nombres de las multiples plantillas, las lee siempre del /all
sub carga_nombase_plts {
    my $ruta_dir = "$prontus_varglb::DIR_SERVER$RELDIR_PORT_TMP/all";
    my @lisdir = glib_fildir_03::lee_dir($ruta_dir);
    @lisdir = grep !/^\./, @lisdir; # Elimina directorios . y ..

    foreach my $k (@lisdir) {
        if ((-f "$ruta_dir/$k") && ($k =~ /^([a-z]+\.\w+)$/)) {
            $NOMBASE_PLTS{$1} = 1;
        }
    }
}

sub generar_taxports_thislevel {
    my ($secc_id, $temas_id, $subtemas_id, $fid, $nro_pagina, $semaf) = @_;
    my $id_level = $secc_id . '_' . $temas_id . '_' . $subtemas_id . '_' . $fid . '_' . $nro_pagina;

    glib_fildir_03::write_file("$DIR_SEMAF/$id_level", $$) if ($semaf);

    print STDERR lib_lang::get_interpolated_message('cron_taxport_worker_job_processing', $$, $WORKER, $id_level)."\n";

    my ($params_ref, $sql, $tot_artics) = lib_tax::get_sql_and_total($secc_id, $temas_id, $subtemas_id, $fid, $CURR_DTIME, $BD);

    my @params = @{$params_ref};

    my $p = $nro_pagina - 1;
    my $limit = $p * $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXPORT_ARTXPAG'};

    %lib_tax::TABLA_SECC = lib_tax::carga_hash_seccion($BD, 0, $secc_id) if ($secc_id && !defined($lib_tax::TABLA_SECC{$secc_id}));
    %lib_tax::TABLA_TEM = lib_tax::carga_hash_temas($BD, 0, 0, $temas_id) if ($temas_id && !defined($lib_tax::TABLA_TEM{$temas_id}));
    %lib_tax::TABLA_STEM = lib_tax::carga_hash_subtemas($BD, 0, 0, $subtemas_id) if ($subtemas_id && !defined($lib_tax::TABLA_STEM{$subtemas_id}));

    my ($secc_nom, $secc_port, $temas_nom, $temas_port, $subtemas_nom, $subtemas_port, $tax_fixedurl) = lib_tax::get_name_ports($secc_id, $temas_id, $subtemas_id);

    push @params, $limit;
    push @params, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXPORT_ARTXPAG'};

    my $nro_filas = 0;
    my %filas;
    my ($art_id, $art_tipoficha);
    my $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($art_id, $art_tipoficha));

    while ($salida->fetch) {
        # Si el artículo no debe generar vistas, tampoco regeneramos taxports.
        next if (!lib_helper::can_have_view($art_tipoficha));
        $nro_filas++;

        # parsea esta fila en todas las multivistas
        my %vistas = %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}};
        $vistas{''} = 1; # vista default

        foreach my $mv (keys %vistas) {
            foreach my $nombase_plt (keys %NOMBASE_PLTS) {

                # Obtiene plantilla, de acuerdo al nivel taxonomico especificado, fid y mv
                my (@loops_plt) = &get_loops_plt($secc_id, $temas_id, $subtemas_id, $fid, $mv, $nombase_plt);
                next if (!@loops_plt);

                my $key_hash = "$secc_id|$temas_id|$subtemas_id|$fid|$mv|$nombase_plt";

                if (index($BUF_PLT{$key_hash}, '%%_no_paginar%%') > -1 && $nro_pagina > 1) {
                    next;
                }

                my $loop_id = 0;
                foreach my $loop_plt (@loops_plt) {
                    my $fila = lib_parser::generar_fila($art_id, $loop_plt, $nro_filas, $tot_artics, $mv, $nro_pagina);

                    $filas{"$mv|$nombase_plt"}[$loop_id] .= $fila;
                    $loop_id++;
                }
            }
        }
    }

    $salida->finish;

    &write_pag($tax_fixedurl, $fid, $secc_nom, $temas_nom, $subtemas_nom,
               $tot_artics, $nro_pagina, $secc_id, $temas_id, $subtemas_id,
               $secc_port, $temas_port, $subtemas_port, \%filas);

    unlink "$DIR_SEMAF/$id_level" if ($semaf);
}

sub write_pag {
    my ($tax_fixedurl, $fid, $secc_nom, $temas_nom, $subtemas_nom, $tot_artics, $nro_pag, $secc_id, $temas_id, $subtemas_id, $secc_port, $temas_port, $subtemas_port, $filas_hashref) = @_;
    my %filas = %$filas_hashref;

    # escribe pagina en todas las vistas incluida la normal
    my %vistas = %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}};
    $vistas{''} = 1;

    my ($entidad, $id) = lib_tax::load_seo_data($secc_id,$temas_id, $subtemas_id);

    foreach my $mv (keys %vistas) {
        foreach my $nombase_plt (keys %NOMBASE_PLTS) {
            next if ((!$filas{"$mv|$nombase_plt"}) && ($nro_pag > 1)); # para evitar pagina sobrante sin items
            # Obtiene plantilla, de acuerdo al nivel taxonomico especificado, fid y mv
            my $pagina = &get_buffer_plt($secc_id, $temas_id, $subtemas_id, $fid, $mv, $nombase_plt);

            next if (!$pagina);

            # Solo para filtros. Si estan configuradas las plantillas, solo se consideran esas.
            if (substr($fid, 0, 4) eq 'fil_'
                && defined $lib_tax::CFG_FIL_TAXPORT{$prontus_varglb::PRONTUS_ID}{$fid}{'PLANTILLAS'}
                && !defined $lib_tax::CFG_FIL_TAXPORT{$prontus_varglb::PRONTUS_ID}{$fid}{'PLANTILLAS'}{$nombase_plt}) {
                next;
            }

            # En estos casos sólo es válida la primera página
            my $key_hash = "$secc_id|$temas_id|$subtemas_id|$fid|$mv|$nombase_plt";
            if (index($BUF_PLT{$key_hash}, '%%_no_paginar%%') > -1 && $nro_pag > 1) {
                next;
            }

            foreach my $loop (@{$filas{"$mv|$nombase_plt"}}) {
                $pagina =~ s/%%loop%%(.*?)%%\/loop%%/$loop/s;
            }

            ($pagina, $MSGS{"$mv|$nombase_plt"}) = &carga_mensajes($pagina);
            my ($nombase, $extension) = lib_utils::split_nom_y_extension($nombase_plt);

            $pagina = lib_tax::parse_port($BD, $pagina, $mv, $tot_artics, $nro_pag, $nombase, $extension, $fid, $secc_nom, $temas_nom, $subtemas_nom, $secc_port, $temas_port, $subtemas_port, $secc_id, $temas_id, $subtemas_id, $tax_fixedurl, $MSGS{"$mv|$nombase_plt"}{'no_results'}, $entidad, $id);

            # Escribe pagina
            my $reldir_port_dst = &obtieneRelDirDestino($fid, $mv);
            my $fullpath_dir = "$prontus_varglb::DIR_SERVER$reldir_port_dst";

            glib_fildir_03::check_dir($fullpath_dir);

            my $k = "$fullpath_dir/$nombase" . '_'. $secc_id. '_' . $temas_id. '_' . $subtemas_id. "_$nro_pag.$extension";

            glib_fildir_03::write_file($k, $pagina);

            # Solo hacer purge de taxport si está habilitado.
            if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CACHE_PURGE_TAXPORT'} eq 'SI') {
                if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CACHE_PURGE_TAXPORT_MV'} eq 'SI') {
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


# Obtiene buffer del loop del tpl de la portada tipo tema, de acuerdo a s, t y st + fid y mv.
sub get_loops_plt {
    my ($secc_id, $temas_id, $subtemas_id, $fid, $mv, $nombase_plt) = @_;

    # Si fue cargado el tpl, lo retorna
    my $key_hash = "$secc_id|$temas_id|$subtemas_id|$fid|$mv|$nombase_plt";
    return @{$BUF_PLT_LOOP{$key_hash}} if ($BUF_PLT_LOOP{$key_hash});

    # Si no, lo obtiene.
    my $plt = &obtiene_plt($secc_id, $temas_id, $subtemas_id, $fid, $mv, $nombase_plt);
    return () if (!$plt);

    # si ya fue leida esta plt para algun otro key_hash, lo saco de ahi
    if ($LOADED_NAMES_PLT{$plt}) {
        my $key_hash_anterior = $LOADED_NAMES_PLT{$plt};
        push(@{$BUF_PLT_LOOP{$key_hash}}, @{$BUF_PLT_LOOP{$key_hash_anterior}});
        $BUF_PLT{$key_hash} = $BUF_PLT{$key_hash_anterior};
        return @{$BUF_PLT_LOOP{$key_hash}};
    }

    &load_process_template($plt, $key_hash);

    return @{$BUF_PLT_LOOP{$key_hash}};
}

sub get_buffer_plt {
    my ($secc_id, $temas_id, $subtemas_id, $fid, $mv, $nombase_plt) = @_;

    # Si fue cargado el tpl, lo retorna
    my $key_hash = "$secc_id|$temas_id|$subtemas_id|$fid|$mv|$nombase_plt";
    return $BUF_PLT{$key_hash} if ($BUF_PLT{$key_hash});

    # Si no, lo obtiene.
    my $plt = &obtiene_plt($secc_id, $temas_id, $subtemas_id, $fid, $mv, $nombase_plt);
    return '' if (!$plt);

    # si ya fue leida esta plt para algun otro key_hash, lo saco de ahi para no leer de nuevo de FS
    if ($LOADED_NAMES_PLT{$plt}) {
        my $key_hash_anterior = $LOADED_NAMES_PLT{$plt};
        push(@{$BUF_PLT_LOOP{$key_hash}}, @{$BUF_PLT_LOOP{$key_hash_anterior}});
        $BUF_PLT{$key_hash} = $BUF_PLT{$key_hash_anterior};
        return $BUF_PLT{$key_hash};
    }

    &load_process_template($plt, $key_hash);

    return $BUF_PLT{$key_hash};
}

sub load_process_template {
    my ($plt, $key_hash) = @_;
    my $buffer = glib_fildir_03::read_file($plt);
    my $dirmacros = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}$prontus_varglb::DIR_TAXPORT_MACROS";

    $buffer = lib_parser::add_macros($buffer, $dirmacros) if(-d $dirmacros);

    my @loops = ();
    while ($buffer =~ /%%loop%%(.*?)%%\/loop%%/sg) {
        push(@loops, $1);
    }

    # Carga en ram plantillas
    push(@{$BUF_PLT_LOOP{$key_hash}}, @loops);
    $BUF_PLT{$key_hash} = $buffer;
    $LOADED_NAMES_PLT{$plt} = $key_hash;
}

sub obtiene_plt {
    my ($secc_id, $temas_id, $subtemas_id, $fid, $mv, $nombase_plt) = @_;
    my $dir_plt = "$prontus_varglb::DIR_SERVER$RELDIR_PORT_TMP";

    # Obtiene extension (con punto) de la plantilla a usar.
    my ($nombase, $ext_port_tmp) = lib_utils::split_nom_y_extension($nombase_plt);
    $ext_port_tmp = '.' . $ext_port_tmp;

    if ($mv) {
        $mv = "-$mv";
    }

    return lib_tax::get_path_port_template($secc_id, $temas_id, $subtemas_id, $dir_plt, $fid, $mv, $ext_port_tmp, $nombase);
}

sub obtieneRelDirDestino {
    # Obtiene directorio de destino (relativo al doc root) donde sera almacenada
    # la portada taxonomica generada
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

sub carga_mensajes {
    # Busca, inicializa y elimina mensajes dentro de la plantilla.
    # Carga hash de mensajes
    #     <!-- MSG xxx = xxx -->

    my ($plantilla) = $_[0];
    my %msgs;

    # Mensajes por defecto.
    $msgs{'no_results'} = lib_lang::get_message('cron_taxport_worker_results_not_found');

    while ($plantilla =~ /<!--\s*MSG\s*(\w+)\s*=\s*(.+?)\s*-->/sg) {
        $msgs{$1} = $2;
    }

    # Elimina mensajes de la plantilla.
    $plantilla =~ s/<!--\s*MSG\s*(\w+)\s*=\s*(.+?)\s*-->//sg;

    return ($plantilla, \%msgs);
}

sub valida_param {
    $PARAMS{'s'} =~ s/[^0-9]//g;
    $PARAMS{'t'} =~ s/[^0-9]//g;
    $PARAMS{'st'} =~ s/[^0-9]//g;
    $PARAMS{'pag'} =~ s/[^0-9]//g;
    $PARAMS{'s'} = '' if ($PARAMS{'s'} eq '0');
    $PARAMS{'t'} = '' if ($PARAMS{'t'} eq '0');
    $PARAMS{'st'} = '' if ($PARAMS{'st'} eq '0');
    $PARAMS{'pag'} = 1 if ($PARAMS{'pag'} eq '');
}
