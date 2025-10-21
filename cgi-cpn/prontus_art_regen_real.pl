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
# PROPOSITO .
# -----------
# Actualiza todos los articulos de un publicador en base a su template
# El path al archivo de configuracion va en duro en el script.

# -------------------------------BEGIN SCRIPT--------------------
# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
use utf8;
use strict;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibs = $Bin;
    unshift(@INC,$pathLibs);
}

##libs##
use lib_stdlog;
lib_stdlog::set_stdlog($0, 51200);
use prontus_varglb;
prontus_varglb::init();

use Artic;
use DBI;
use Digest::MD5;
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
use lib_friendly;
use lib_helper;
use lib_lang;
use lib_logproc;
use lib_mam;
use lib_maxrunning;
use lib_parser;
use lib_ports;
use lib_prontus;
use lib_tags;
use lib_tax;
use lib_urlf5;
use lib_utils;
use lib_waitlock;
##/libs##

# variables globales
our ($TOT_REGS, $TOT_REGS_CON_ERR, $TOT_DIRS) = (0, 0, 0);
our ($LOG_FILE, $PRONTUS_ID) = ('', '');
our %TAXONOMIAS_TO_REGEN;
our $DIRFECHA_INI; # DIR FECHA A PARTIR DEL CUAL EL SCRIPT DEBE PROCESAR
our $DIRFECHA_FIN;

our $FID_TYPES_STR;
our $MULTIVISTAS_STR;
our $TAXONOMIA_STR;

our %FILTAX;

our %FID_TYPES;
our %MULTIVISTAS_REGEN;
our $MULTIVISTAS_DEFAULT = 0;

our $SIGNO;
our $TS_VALIDATE;
# ------------------------------------------------------------------------------
# Los nuevos parametros de entrada son:
# $ARGV[0] -> Path absoluto al CFG, desde la raiz de la máquina
# $ARGV[1] -> Puede ser: >yyyymmdd  o <yyyymmdd  Ejemplo: '>20120101'
#    Si se usa yyyymmdd: se tomará >yyyymmdd
#    Si se usa @all: yyyymmdd, se tomará vacio
# $ARGV[2] -> Fids separados por coma. Ejemplo: fid_general,fid_link
#    En caso se quererlos todos, se puede usar: @all
# $ARGV[3] -> Multivistas separadas por coma. Ejemplo: movil,en
#    Para la vista principal se usa: @default
#    En caso se quererlos todos, se puede usar: @all o bien dejar vacio
# ------------------------------------------------------------------------------

main: {
    lib_utils::setUp();
    # Parametros de entrada
    if ($ARGV[0]) {
        $PRONTUS_ID         = $ARGV[0];
        $DIRFECHA_INI       = $ARGV[1];
        $FID_TYPES_STR      = $ARGV[2];
        $MULTIVISTAS_STR    = $ARGV[3];
        $TAXONOMIA_STR      = $ARGV[4];

        print STDERR "DIR_SERVER: [$prontus_varglb::DIR_SERVER]\n";
        print STDERR "PRONTUS_ID: [$PRONTUS_ID]\n";
        print STDERR "DIRFECHA_INI: [$DIRFECHA_INI]\n";
        print STDERR "FID_TYPES_STR: [$FID_TYPES_STR]\n";
        print STDERR "MULTIVISTAS_STR: [$MULTIVISTAS_STR]\n";
        print STDERR "TAXONOMIA_STR: [$TAXONOMIA_STR]\n";
    } else {
        print STDERR lib_lang::get_message('global_wrong_arguments'). "\n";
        print lib_lang::get_message('global_wrong_arguments'). "\n";
        exit;
    }

    # Deshabilitar el purge al regenerar artículos.
    $lib_prontus::DISABLE_PURGE_CACHE = 1;

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($PRONTUS_ID);
    if ($msg_load ne '') {
        print STDERR "$msg_load\n";
        print "Error: $msg_load\n";
        exit;
    }

    lib_utils::write_log(lib_lang::get_message('global_regen_label') , lib_lang::get_message('artic_label'), '');

    # Establece log file
    $lib_logproc::LOG_FILE = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/prontus_art_regen_log.html";
    $lib_logproc::JS_FILE  = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/result_art_regen.json";

    if (lib_maxrunning::maxExcedido(1)) {
        lib_logproc::finishLoading( lib_lang::get_message('artic_regen_already_running'), 1);
        exit;
    }

    # Init
    lib_logproc::updateStatus(1, lib_lang::get_message('global_starting_process'), 0, '');
    lib_logproc::writeRule();
    lib_logproc::add_to_log_count(lib_lang::get_message('artic_regen_start'));

    # Valida las fechas
    &valida_y_ajusta_fechaini();

    # Valida las multivistas
    &valida_y_ajusta_multivistas();

    # Valida los FIDs
    &valida_y_ajusta_fids();

    # Valida taxonomia.
    &valida_y_ajusta_taxonomia();

    # reparsea articulos en base a su tpl.
    &reparsea_artic();

    lib_logproc::add_to_log_count(lib_lang::get_message('artic_regen_finish'));
    lib_logproc::writeRule();

    $TOT_REGS = '0' if ($TOT_REGS eq '');
    $TOT_REGS_CON_ERR = '0' if ($TOT_REGS_CON_ERR eq '');

    print STDERR "TOT_REGS[$TOT_REGS]\n";
    print STDERR "TOT_REGS_CON_ERR[$TOT_REGS_CON_ERR]\n";

    lib_logproc::add_to_log(lib_lang::get_interpolated_message('global_processed_status_error', $TOT_REGS, $TOT_REGS_CON_ERR));
    lib_logproc::add_to_log_finish(lib_lang::get_message('global_finalized'));

    lib_logproc::updateStatus(1,  lib_lang::get_message('global_process_finished'), 1);
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# -------------
# Recorre todos los articulos via file system y repobla la BD.
sub reparsea_artic {
    # Conectar a BD
    my ($base, $msg_err_bd) = lib_bd::conectar_prontus_bd();

    if (!ref($base)) {
        my $error = lib_lang::get_interpolated_message('global_regen_abort', $msg_err_bd);
        lib_logproc::updateStatus(0, $error, 0, '');
        lib_logproc::handle_error($error);
    }

    my ($ruta_dir) = $prontus_varglb::DIR_SERVER
                   . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}
                   . $prontus_varglb::DIR_ARTIC;

    my @lisdir = glib_fildir_03::lee_dir($ruta_dir);

    @lisdir = grep !/^\./, @lisdir; # Elimina directorios . y ..
    @lisdir = grep !/edic/, @lisdir; # Elimina directorios edic

    # @lisdir = grep /^\d{8}$/, @lisdir; # Deja sólo los directorios con Dirfecha
    @lisdir = sort {$b <=> $a} (@lisdir);

    # Para cada dirfecha, primero procesa vista normal.
    $TOT_DIRS = 0;
    foreach my $dirfecha (@lisdir) {
        if ($DIRFECHA_INI ne '') {
            if ($SIGNO eq '>') {
                next if ($dirfecha < $DIRFECHA_INI);
            } elsif($SIGNO eq '<') {
                next if ($dirfecha > $DIRFECHA_INI);
            } elsif(($SIGNO eq '=') || ($SIGNO eq '#')){
                next if ($dirfecha != $DIRFECHA_INI);
            } elsif ($SIGNO eq '~' && $DIRFECHA_FIN ne ''){
                next if (($dirfecha < $DIRFECHA_INI) || (($dirfecha > $DIRFECHA_FIN)));
            }
        }

        if (-d "$ruta_dir/$dirfecha/xml") {
            $TOT_DIRS++;
            lib_logproc::updateStatus(1,
                lib_lang::get_interpolated_message('global_current_dir', "$dirfecha/xml"),
                0,
                lib_lang::get_interpolated_message('artic_regen_report', $TOT_DIRS, $TOT_REGS));
            lib_logproc::add_to_log_count(lib_lang::get_interpolated_message('global_current_dir', "$dirfecha/xml"));
            &procesa_files("$ruta_dir/$dirfecha/xml", $dirfecha, $base);
        }
    }

    # regenera taxonomia (artics relacionados)
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXONOMIA_NIVELES'} > 0) {
        lib_logproc::writeRule();
        lib_logproc::add_to_log_count(lib_lang::get_message('artic_regen_start_relac'));
        &regen_taxonomia(\%TAXONOMIAS_TO_REGEN, $base);
        lib_logproc::add_to_log_count(lib_lang::get_message('artic_regen_end_relac'));
    }

    $base->disconnect;
}

# ---------------------------------------------------------------
# Lee todos los articulos del directorio y los reparsea en base a su tpl.
sub procesa_files {
    my ($ruta_dir_xml, $art_dirfecha, $base) = @_;

    my @lisfile = glib_fildir_03::lee_dir($ruta_dir_xml);
    @lisfile = grep !/^\./, @lisfile; # Elimina directorios . y ..
    my $count_files_in_dir = 0;

    foreach my $k_xml (@lisfile) {
        $count_files_in_dir++;
        # Valida q el XML exista con largo <> 0 y que ademas su nombre corresponda a un timestamp valido.
        if ((-s "$ruta_dir_xml/$k_xml") && ($k_xml =~ /^(\d{14})\.(xml)$/) && (! -d "$ruta_dir_xml/$k_xml")) {
            my $ts = $1;

            #Validación TS articulo.
            if (($SIGNO eq '#')){
                next if( $ts != $TS_VALIDATE )
            }

            # deja vacio el hash para evitar algun problema de memoria al regenerar muchos articulos
            $lib_prontus::ARTICS{$prontus_varglb::PRONTUS_ID} = undef;

            $lib_prontus::ARTICS{$prontus_varglb::PRONTUS_ID}{$ts} = Artic->new(
                            'prontus_id'        => $prontus_varglb::PRONTUS_ID,
                            'public_server_name'=> $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
                            'cpan_server_name'  => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
                            'document_root'     => $prontus_varglb::DIR_SERVER,
                            'ts'                => $ts)
                        || &registra_artic_error("\t\t\t\t". lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR)." TS[$ts]");

            next if (!ref($lib_prontus::ARTICS{$prontus_varglb::PRONTUS_ID}{$ts}));

            # Carga hash de taxonomias para luego regenerar relacionados
            my %campos_xml = $lib_prontus::ARTICS{$prontus_varglb::PRONTUS_ID}{$ts}->get_xml_content();

            # Solo regenerar articulos con alta.
            if ($campos_xml{'_alta'} ne '1') {
                # borrar si existe.
                my $fullpath = $lib_prontus::ARTICS{$prontus_varglb::PRONTUS_ID}{$ts}->get_fullpath_artic($campos_xml{'_plt'});
                unlink $fullpath;

                # Borra las vistas generadas.
                foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
                    $fullpath = $lib_prontus::ARTICS{$prontus_varglb::PRONTUS_ID}{$ts}->get_fullpath_artic($campos_xml{'_plt'}, $mv);
                    unlink $fullpath;
                }

                next;
            }

            my $sec1 = $campos_xml{'_seccion1'};
            my $tem1 = $campos_xml{'_tema1'};
            my $sub1 = $campos_xml{'_subtema1'};
            my $alta = $campos_xml{'_alta'};

            if ($FID_TYPES_STR eq '' || $FID_TYPES{$campos_xml{'_fid'}}) {
                # si no hay filtro o la sección se matchea con el filtro, lo deja pasar.
                if ($TAXONOMIA_STR eq '' || exists $FILTAX{$sec1}) {
                    # si hay tema y el tema no matchea con el tema del filtro, pasar al siguiente.
                    next if (ref $FILTAX{$sec1} && !exists $FILTAX{$sec1}{$tem1});
                    next if (ref $FILTAX{$sec1} && ref $FILTAX{$sec1}{$tem1} && !exists $FILTAX{$sec1}{$tem1}{$sub1});

                    my $glob_path = '';

                    if ($MULTIVISTAS_DEFAULT) {
                        # Generar vista (a partir del xml)
                        if ($alta) {
                            $lib_prontus::ARTICS{$prontus_varglb::PRONTUS_ID}{$ts}->generar_vista_art('')
                                || &registra_artic_error("\t\t\t\tError: $Artic::ERR");
                        } else {
                            # borramos la vista normal de artículos que no tengan alta.
                            $glob_path = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}/artic/$art_dirfecha/pags/$ts.*";
                            unlink glob $glob_path or warn lib_lang::get_interpolated_message('artic_regen_unable_delete_file', $glob_path, $!);
                            # paralelas
                            $glob_path = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}/artic/$art_dirfecha/pagspar/$ts.*";
                            unlink glob $glob_path or warn lib_lang::get_interpolated_message('artic_regen_unable_delete_path', $glob_path, $!);
                        }
                    }

                    foreach my $mv (keys %MULTIVISTAS_REGEN) {
                        # Generar vista (a partir del xml)
                        if ($alta) {
                            $lib_prontus::ARTICS{$prontus_varglb::PRONTUS_ID}{$ts}->generar_vista_art($mv)
                                || &registra_artic_error("\t\t\t\tError: $Artic::ERR");
                        } else {
                            # borramos las multivistas de artículos que no tengan alta.
                            $glob_path = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}/artic/$art_dirfecha/pags-$mv/$ts*";
                            unlink glob $glob_path or warn lib_lang::get_interpolated_message('artic_regen_unable_delete_file', $glob_path, $!);
                            # paralelas
                            $glob_path = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}/artic/$art_dirfecha/pagspar-$mv/$ts*";
                            unlink glob $glob_path or warn lib_lang::get_interpolated_message('artic_regen_unable_delete_path', $glob_path, $!);
                        }
                    }

                    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
                        $lib_prontus::ARTICS{$prontus_varglb::PRONTUS_ID}{$ts}->genera_friendly_v5($base) || &registra_artic_error("\t\t\t\tError: $Artic::ERR");
                    }

                    my $secc4tax = $campos_xml{'_seccion1'};
                    my $tem4tax = $campos_xml{'_tema1'};
                    my $stem4tax = $campos_xml{'_subtema1'};

                    $secc4tax = '0' if ($secc4tax eq '');
                    $tem4tax = '0' if ($tem4tax eq '');
                    $stem4tax = '0' if ($stem4tax eq '');
                    $TAXONOMIAS_TO_REGEN{$secc4tax . '_' . $tem4tax . '_' . $stem4tax} = '1';

                    # Genera taxonomia manual.
                    if ($campos_xml{'_tax'} ne '') {
                        if ($alta) {
                            lib_tax::generar_relacionados_manualtax($campos_xml{'_tax'}, $lib_prontus::ARTICS{$prontus_varglb::PRONTUS_ID}{$ts}->{'dst_pags'}, $ts, $base, '');
                        }

                        # Ahora parsea articulos relacionados para MVs
                        foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
                            if ($alta) {
                                lib_tax::generar_relacionados_manualtax($campos_xml{'_tax'}, $lib_prontus::ARTICS{$prontus_varglb::PRONTUS_ID}{$ts}->{'dst_pags'}, $ts, $base, $mv);
                            }
                        }
                    }

                    $TOT_REGS++;
                }
            }
        }
    }

    lib_logproc::add_to_log("\t\t\t\t" . lib_lang::get_interpolated_message('global_regen_file_count', $count_files_in_dir)) if ($count_files_in_dir);
}

# --------------------------------------------------------------------
sub regen_taxonomia {
# Regenera articulos relacionados
    my ($taxonomia, $base) = @_;
    my ($secc, $tem, $stem);

    foreach my $tripleta (keys %$taxonomia) {
        ($secc, $tem, $stem) = split(/_/, $tripleta);
        $secc = '' if($secc eq '0');
        $tem = '' if($tem eq '0');
        $stem = '' if($stem eq '0');

        lib_tax::generar_relacionados($secc, $tem, $stem, $base, '');

        # Ahora parsea articulos relacionados para MVs
        foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
            lib_tax::generar_relacionados($secc, $tem, $stem, $base, $mv);
        }
    }
}

# ---------------------------------------------------------------
sub registra_artic_error {
    my $msg = $_[0];
    $TOT_REGS_CON_ERR++;
    lib_logproc::add_to_log($msg);
}

# ---------------------------------------------------------------
sub valida_y_ajusta_fechaini {
    $DIRFECHA_INI =~ s/"//sig;
    ($DIRFECHA_INI, $DIRFECHA_FIN) = split "/", $DIRFECHA_INI;

    if ($DIRFECHA_INI =~ /^([<~=>]?)(\d{8})$/) {
        $DIRFECHA_INI = $2;
        $SIGNO = $1;
    } elsif ($DIRFECHA_INI =~ /^([#]?)(\d{14})$/) {
        $TS_VALIDATE = $2;
        $DIRFECHA_INI =  substr($TS_VALIDATE, 0, 8);
        $SIGNO = $1;
    } else {
        $DIRFECHA_INI = '';
    }
}

# ---------------------------------------------------------------
sub valida_y_ajusta_multivistas {
    $MULTIVISTAS_STR =~ s/\s//g;

    if ($MULTIVISTAS_STR eq '' || $MULTIVISTAS_STR eq '@all') {
        %MULTIVISTAS_REGEN = %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}};
        $MULTIVISTAS_DEFAULT = 1;
        return;
    }

    my @splitresult = split(/,/, $MULTIVISTAS_STR);

    foreach my $mv (@splitresult) {
        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}{$mv}) {
            $MULTIVISTAS_REGEN{$mv} = 1;
        } elsif($mv eq '@normal') {
            $MULTIVISTAS_DEFAULT = 1;
        }
    }
}

# ---------------------------------------------------------------
sub valida_y_ajusta_fids {
    $FID_TYPES_STR =~ s/\s//g;

    # procesamos solamente los artículos que generan vistas.
    my %fids_hash = lib_helper::get_fids_with_view();
    my @fids_con_vista = keys %fids_hash;

    # print STDERR "chequeando fids: FID_TYPES[$FID_TYPES]\n";
    if ($FID_TYPES_STR eq '@all' || $FID_TYPES_STR eq '') {
        $FID_TYPES_STR = join(',', @fids_con_vista);
        %FID_TYPES = %fids_hash; # pasamos los fids que generan vista.
        return;
    }

    my @splitresult = split(/,/, $FID_TYPES_STR);
    foreach my $fid (@splitresult) {
        if (defined($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$fid}) && defined($fids_hash{$fid})) {
            $FID_TYPES{$fid} = 1;
        }
    }
}

# ---------------------------------------------------------------
sub valida_y_ajusta_taxonomia {
    $TAXONOMIA_STR =~ s/\s//g;

    # print STDERR "TAXONOMIA_STR[$TAXONOMIA_STR]\n";

    if ($TAXONOMIA_STR eq '0_0_0' || $TAXONOMIA_STR eq '') {
        $TAXONOMIA_STR = '';
        return;
    }

    if ($TAXONOMIA_STR !~ /(\d+)_(\d+)_(\d+)/) {
        return;
    }

    my ($s, $t, $st) = split(/_/, $TAXONOMIA_STR);

    if ($s && $t && $st) {
        $FILTAX{$s}{$t}{$st} = 1;
    } elsif ($s && $t) {
        $FILTAX{$s}{$t} = 1;
    } elsif ($s) {
        $FILTAX{$s} = 1;
    }
}
