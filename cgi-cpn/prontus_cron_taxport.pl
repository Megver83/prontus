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
use POSIX;
use Time::HiRes;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use lib_bd;
use lib_helper;
use lib_lang;
use lib_maxrunning;
use lib_tax;
use lib_utils;
##/libs##

my (%PARAMS);
my $BD;
my $RELDIR_PORT_TMP;
my $CURR_DTIME;
my %WORKERS2TRIGGER;
my $PATHNICE = '';
my $DIR_SEMAF;
my @FIRST_PAGE_CMD;
my @UNIQ_PAGE_CMD;
my $TS;

main:{
    lib_utils::setUp();
    if ((!-d "$prontus_varglb::DIR_SERVER") || ($prontus_varglb::DIR_SERVER eq '') )  {
        print "\n".lib_lang::get_message('global_error_invalid_dir')."\n\n".lib_lang::get_message('cron_taxport_params_use')."\n";
        exit;
    }

    $CURR_DTIME = glib_hrfec_03::get_dtime_pack4();

    $PARAMS{'prontus'} = $ARGV[0];
    $PARAMS{'params'} = $ARGV[1]; # fid/s/t/st para generar solo para esa taxonomia y fid
    $PARAMS{'ts'} = $ARGV[2]; # optativo: <ts> en formato: 20131008125012
    $PARAMS{'regen'} = $ARGV[3]; # modo regenerar, procesa all al indicar de forma explicita

    if (scalar @ARGV < 1) {
        print lib_lang::get_message('global_insufficient_arguments');
        exit;
    }

    ($PARAMS{'fid'}, $PARAMS{'s'}, $PARAMS{'t'}, $PARAMS{'st'}) = split(/\//, $PARAMS{'params'});

    &valida_param();

    # Carga variables de configuracion de prontus.
    my $msg_load = lib_utils::load_config_by_id($PARAMS{'prontus'});

    if ($msg_load ne '') {
        print STDERR "$msg_load\n";
        print "Error: $msg_load\n";
        exit;
    }

    $RELDIR_PORT_TMP = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}$prontus_varglb::DIR_TAXPORT";

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'REGENERACION_TAX_TAG'} eq 'NO') {
        print STDERR lib_lang::get_interpolated_message('cron_taxport_regen_disabled', $PARAMS{'prontus'}). "\n";
        exit;
    }

    # Se carga la configuracion local si existe
    lib_tax::carga_configuracion_local();

    $DIR_SEMAF = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN_DATA'}/taxport_smf";

    glib_fildir_03::check_dir($DIR_SEMAF);

    &conecta_db();

    lib_utils::get_path_nice();
    $PATHNICE = "$prontus_varglb::PATHNICE -n19 " if ($prontus_varglb::PATHNICE);

    my %fids2process = &get_fids2process();
    my $filter;

    foreach my $fid (keys %fids2process) {
        #print STDERR "fid[$fid]\n";
        &queue_procs(0, 0, 0, $fid, $PARAMS{'ts'});
        &queue_procs($PARAMS{'s'}, 0, 0, $fid, $PARAMS{'ts'}) if ($PARAMS{'s'});
        &queue_procs($PARAMS{'s'}, $PARAMS{'t'}, 0, $fid, $PARAMS{'ts'}) if ($PARAMS{'s'} && $PARAMS{'t'});
        &queue_procs($PARAMS{'s'}, $PARAMS{'t'}, $PARAMS{'st'}, $fid, $PARAMS{'ts'}) if ($PARAMS{'s'} && $PARAMS{'t'} && $PARAMS{'st'});
    }

    my $sleep_time = $$*10+100000;

    # ejecutamos las primeras paginas unicas
    foreach my $cmd (@UNIQ_PAGE_CMD) {
        # esperamos si hay muchos procesos simultaneos
        while (lib_tax::check_worker_running() >= ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXPORT_MAX_WORKERS'} + 1)) {
            sleep(1);
        }
        # si existe otro proceso igual corriendo, lo mata.
        # fid/seccion/tema/subtema
        my $pid = glib_fildir_03::read_file("$DIR_SEMAF/$cmd->{'semaf'}");

        if ($pid ne '') {
            print STDERR lib_lang::get_interpolated_message('cron_taxport_killing_proc', '', $cmd->{'semaf'})."\n";
            my $ret = `kill -9 $pid`;
            print STDERR lib_lang::get_interpolated_message('cron_taxport_killed_proc', $pid, $ret)."\n";
        }

        # se ejecuta el nuevo proceso
        print STDERR  lib_lang::get_interpolated_message('cron_taxport_update_single_page', $cmd->{'cmd'})."\n";

        system($cmd->{'cmd'});
        Time::HiRes::usleep($sleep_time);
    }

    foreach my $worker (keys %WORKERS2TRIGGER) {
        # Solo ejecuta el worker si no esta corriendo.
        my $pid = glib_fildir_03::read_file("$DIR_SEMAF/worker_$worker");

        $pid =~ s/^\s+|\s+$//g;

        # revisamos si el proceso corresponde a un worker
        if ($pid ne '') {
            my $data_pid = lib_maxrunning::isRunningPid($pid);

            $data_pid =~ s/^\s+|\s+$//g;

            if ($data_pid eq '') {
                # si no hay procesos corriendo con este pid se borra el semaforo y lanza el worker
                print STDERR lib_lang::get_interpolated_message('cron_taxport_no_process_for_pid', $pid)."\n";
                unlink("$DIR_SEMAF/worker_$worker");
            } elsif ($data_pid !~ /prontus_cron_taxport_worker.pl $prontus_varglb::PRONTUS_ID $worker/) {
                # si no es un proceso worker eliminamos el semaforo para lanzar el proceso correcto
                print STDERR lib_lang::get_interpolated_message('cron_taxport_pid_is_not_taxports', $pid)."\n";
                unlink("$DIR_SEMAF/worker_$worker");
            } else {
                print STDERR lib_lang::get_interpolated_message('cron_taxport_worker_was_running', $worker)."\n";
                next;
            }
        }

        my $cmd = "$PATHNICE /usr/bin/perl $Bin/prontus_cron_taxport_worker.pl $prontus_varglb::PRONTUS_ID $worker >/dev/null 2>&1 &";
        print STDERR "cmd[$cmd]\n";

        system($cmd);
        Time::HiRes::usleep($sleep_time);
    }

    # ejecutamos secuencialmente las primeras paginas
    foreach my $cmd (@FIRST_PAGE_CMD) {
        # si existe otro proceso igual corriendo, lo mata.
        # fid/seccion/tema/subtema
        my $pid = glib_fildir_03::read_file("$DIR_SEMAF/$cmd->{'semaf'}");

        if ($pid ne '') {
            print STDERR lib_lang::get_interpolated_message('cron_taxport_killing_proc', 1, $cmd->{'semaf'})."\n";
            my $ret = `kill -9 $pid`;
            print STDERR lib_lang::get_interpolated_message('cron_taxport_killed_proc', $pid, $ret)."\n";
        }

        # se ejecuta el nuevo proceso
        print STDERR lib_lang::get_interpolated_message('cron_taxport_update_first_page', $cmd->{'cmd'})."\n";
        system($cmd->{'cmd'});
    }

    $BD->disconnect;
}

sub get_fids2process {
    my %fids;

    my $dir = "$prontus_varglb::DIR_SERVER$RELDIR_PORT_TMP";
    if ($PARAMS{'fid'} ne '') {
        my $fname = $PARAMS{'fid'};
        if (-d "$dir/$fname" && $fname =~ /^(\w+)-?/) {
            $fids{$fname} = 1;
        }

        # Se agregan como fids los filtros para usar la misma logica.
        my @listado_filtros = lib_tax::load_taxport_fil();
        foreach my $fil (@listado_filtros) {
            $fids{$fil} = 1;
        }
    } else {
        # si no se indica fid, solo regenera "all"
        $fids{''} = 1;
    }

    $fids{''} = 1 if (!$PARAMS{'regen'});

    return %fids;
}

sub conecta_db {
    # Conectar a BD
    my $msg_err_bd;
    ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();

    if (!ref($BD)) {
        print STDERR $msg_err_bd, "\n";
        exit;
    }

    $BD->{mysql_auto_reconnect} = 1;
}

sub valida_param {
    if ((!-d "$prontus_varglb::DIR_SERVER/$PARAMS{'prontus'}") || ($PARAMS{'prontus'} eq '')  || ($PARAMS{'prontus'} =~ /^\//))  {
        print STDERR "\n".lib_lang::get_message('global_error_invalid_dir');
        print "\n".lib_lang::get_message('global_error_invalid_dir');
        print STDERR "\n".lib_lang::get_message('global_error_missing_param_prontus')."\n";
        print "\n".lib_lang::get_message('global_error_missing_param_prontus')."\n";;
        exit;
    }

    if ($PARAMS{'params'}) {
        if ($PARAMS{'params'} !~ /^[0-9A-Za-z_\-]*\/[0-9]*\/[0-9]*\/[0-9]*$/) {
            print STDERR "\n".lib_lang::get_message('global_error_invalid_params')."\n";
            exit;
        }

        $PARAMS{'s'} =~ s/[^0-9]//g;
        $PARAMS{'t'} =~ s/[^0-9]//g;
        $PARAMS{'st'} =~ s/[^0-9]//g;
        $PARAMS{'s'} = 0 if ($PARAMS{'s'} eq '');
        $PARAMS{'t'} = 0 if ($PARAMS{'t'} eq '');
        $PARAMS{'st'} = 0 if ($PARAMS{'st'} eq '');

        if ((!$PARAMS{'s'}) && (!$PARAMS{'fid'}) ) {
            $PARAMS{'params'} = '';
            $PARAMS{'t'} = 0;
            $PARAMS{'st'} = 0;
        }

        if (!$PARAMS{'s'}) {
            $PARAMS{'t'} = 0;
            $PARAMS{'st'} = 0;
        }

        if (!$PARAMS{'t'}) {
            $PARAMS{'st'} = 0;
        }
    }

    if ($PARAMS{'ts'}) {
        $PARAMS{'regen'} = 1 if($PARAMS{'ts'} =~ /RG/);
        $PARAMS{'ts'} = '' if($PARAMS{'ts'} !~ /\d{14}/);
    }
    $PARAMS{'regen'} = 1 if($PARAMS{'regen'} =~ /RG/);
}


sub queue_procs {
    my ($secc_id, $temas_id, $subtemas_id, $fid, $ts) = @_;
    my $id_level = $secc_id . '_' . $temas_id . '_' . $subtemas_id . '_' . $fid;
    my ($filtros, $params_ref) = lib_tax::genera_filtros_taxports($secc_id, $temas_id, $subtemas_id, $fid, $CURR_DTIME);
    my $taxport_order = &genera_orden_taxports($fid);
    my $tot_artics = &get_tot_artics($filtros, $params_ref, $BD);
    my $nro_paginas = POSIX::ceil($tot_artics / $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXPORT_ARTXPAG'});
    my @params = @{$params_ref};

    # ajustamos el id level en caso de que tenga 0s
    $id_level =~ s/^0_/_/ if ($secc_id eq '0');
    $id_level =~ s/(\d*)_0_(\d*)/$1__$2/ if ($temas_id eq '0');
    $id_level =~ s/(\d*)_(\d*)_0/$1_$2_/ if ($subtemas_id eq '0');

    if ($tot_artics == 0) {
        my $dir = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_TAXPORT";
        my @pags = glob("$dir/*/*$id_level*");
        foreach my $pag (@pags) {
            unlink $pag;
        }
        return;
    }

    if ($ts) {
        my $nro_pag = &get_pagina_artic($ts, $filtros, $params_ref, $nro_paginas, $taxport_order, $BD);

        if ($nro_pag) {
            my $cmd = "$PATHNICE /usr/bin/perl $Bin/prontus_cron_taxport_worker.pl $prontus_varglb::PRONTUS_ID $fid/$secc_id/$temas_id/$subtemas_id/$nro_pag >/dev/null 2>&1";
            my %proc = ('semaf' => "$id_level\_$nro_pag", 'cmd' => $cmd);
            push (@UNIQ_PAGE_CMD, \%proc);
        }
    } else {
        for (my $x = 1; $x <= $nro_paginas; $x++) {
            if ($x == 1) {
                my $cmd = "$PATHNICE /usr/bin/perl $Bin/prontus_cron_taxport_worker.pl $prontus_varglb::PRONTUS_ID $fid/$secc_id/$temas_id/$subtemas_id/1 >/dev/null 2>&1";

                # al final ejecutamos de forma continua todas las primeras paginas
                my %proc = ('semaf' => "$id_level\_$x", 'cmd' => $cmd);
                push(@FIRST_PAGE_CMD, \%proc);
            } else {
                &put_queue($secc_id, $temas_id, $subtemas_id, $fid, $x);
            }
        }
    }
}

sub get_pagina_artic {
    my ($ts, $filtro, $params_ref, $nro_paginas, $taxport_order, $base) = @_;
    my ($sql, $salida, $art_id);
    my @params = @{$params_ref};

    $filtro = "where $filtro" if ($filtro);

    my $art_table = lib_utils::get_table('art');
    for (my $p = 0; $p < $nro_paginas; $p++) {
        my $limit = $p * $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXPORT_ARTXPAG'};
        $sql = "select art_id from $art_table $filtro order by $taxport_order limit ?, ?";

        my @temp = @params;
        push @temp, $limit;
        push @temp, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXPORT_ARTXPAG'};

        $salida = glib_dbi_03::ejecutar_sql_bind_param($base, $sql, \@temp, \($art_id));

        while ($salida->fetch) {
            if ($art_id eq $ts) {
                return ($p + 1);
            }
        }

        $salida->finish;
    }

    return '';
}


sub put_queue {
    my ($secc_id, $temas_id, $subtemas_id, $fid, $pagina) = @_;
    my $dir_queue = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN_DATA'}/taxqueue";

    glib_fildir_03::check_dir($dir_queue);

    my $worker = &get_queue_worker($dir_queue); # buscar el worker que tiene menos trabajo.
    my $file = "$fid\_$secc_id\_$temas_id\_$subtemas_id\_$pagina.txt";

    # Si existe en otro worker, se elimina para hacerlo abortar.
    for (my $x = 1; $x <= $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXPORT_MAX_WORKERS'}; $x++) {
        if (-f "$dir_queue/$x\_$file") {
            print STDERR lib_lang::get_interpolated_message('cron_taxport_worker_aborted', $x, $file, $worker)."\n";
            unlink "$dir_queue/$x\_$file";
        } else {
            print STDERR lib_lang::get_interpolated_message('cron_taxport_worker_queued', $worker, $file)."\n";
        }
    }

    $WORKERS2TRIGGER{$worker} = 1;

    glib_fildir_03::write_file("$dir_queue/$worker\_$file", 1);
}

# devuelve el que tiene menos trabajo.
sub get_queue_worker {
    my $dir_queue = $_[0];
    my %workers;

    for (my $x = 1; $x <= $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXPORT_MAX_WORKERS'}; $x++) {
        my $wcl = `find $dir_queue -name '$x\_*' | wc -l`;
        chomp($wcl);
        $workers{$x} = $wcl;
    }

    my $min = (sort { $workers{$a} <=> $workers{$b} } keys %workers)[0];

    return $min;
}

sub genera_orden_taxports {
    my $fid = $_[0];

    if (substr($fid, 0, 4) eq 'fil_') {
        if (defined $lib_tax::CFG_FIL_TAXPORT{$prontus_varglb::PRONTUS_ID}{$fid}{'TAXPORT_ORDEN'} && $lib_tax::CFG_FIL_TAXPORT{$prontus_varglb::PRONTUS_ID}{$fid}{'TAXPORT_ORDEN'} ne '' ) {
            return $lib_tax::CFG_FIL_TAXPORT{$prontus_varglb::PRONTUS_ID}{$fid}{'TAXPORT_ORDEN'};
        } else {
            return $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXPORT_ORDEN'};
        }
    } else {
        return $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXPORT_ORDEN'};
    }
}

sub get_tot_artics {
    my ($filtros, $params_ref, $base) = @_;
    my $count_art;
    my @params = @{$params_ref};

    my $art_table = lib_utils::get_table('art');
    my $sql = "select count(art_id) from $art_table ";
    if ($filtros ne '') {
        $sql .= "where $filtros";
    }

    my $salida = glib_dbi_03::ejecutar_sql_bind_param($base, $sql, \@params, \($count_art));
    $salida->fetch;
    $salida->finish;

    $count_art = '0' if $count_art eq '';
    $count_art = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXPORT_MAXARTICS'} if ($count_art > $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXPORT_MAXARTICS'});

    return $count_art;
}
