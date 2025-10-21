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
# Importar tags jerárquicos a Prontus, desde un archivo xml que debe encontrarse en
# $prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/multitags_import.xml

# El formato del archivo es el sgte:
# <?xml version='1.0' encoding='utf-8'?>
# <multitagsdata>
# <multitag_s id='1'>
#   <nom>Prueba Tag Secciones</nom>
#   <friendly>prueba-tag-seccion</friendly>
#   <estado>1</estado>
# </multitag_s>
# <multitag_t id='2'>
#   <nom>Prueba tag segundo tema</nom>
#   <friendly>prueba-tag-segundo-tema</friendly>
#   <estado>1</estado>
# </multitag_t>
# <multitag_st id='1'>
#   <nom>Prueba tag subtema</nom>
#   <friendly>prueba-tag-subtema</friendly>
#   <estado>1</estado>
# </multitag_st>
# ...
# </multitagsdata>

# Si se especifica id, el sistema lo utilizará. Si no, el sistema lo asignará automáticamente.

# Si el id ya existe, se sobreescribirá el nombre.

# En cada línea va un solo dato. No se mezclan secciones, temas y subtemas.

# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
# No registra.
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Via system desde prontus_multitag_import.cgi
# ---------------------------------------------------------------
# PLANTILLAS HTML UTILIZADAS.
# ----------------------------
# No utiliza.
# ---------------------------------------------------------------
# ---------------------------------------------------------------
# TABLAS UTILIZADAS.
# -------------------
# multitag*
# ---------------------------------------------------------------

# -------------------------------BEGIN SCRIPT---------------
# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ------------------------
use utf8;
use strict;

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
use LockFile::Simple;
use XML::Parser;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use lib_bd;
use lib_encodes;
use lib_lang;
use lib_lock;
use lib_logproc;
use lib_prontus;
use lib_setbd;
use lib_utils;
##/libs##

my ($BD, $LOCK_FILE);
my ($TOT_REGS, $OK_REGS) = (0 , 0);
my (%ID_MAYOR, %NOMBRES);
main:{
    lib_utils::setUp();

    if (scalar @ARGV < 1) {
        print lib_lang::get_message('global_use_instructions');
        print "perl $0 <prontus_id>\n";
    }

    $prontus_varglb::PRONTUS_ID = $ARGV[0];

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        print STDERR "$msg_load\n";
        exit;
    }

    my $dir_procs = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs";
    $lib_logproc::LOG_FILE = "$dir_procs/prontus_multitags_import_log.html";
    $lib_logproc::JS_FILE  = "$dir_procs/result_multitags_import.json";

    # Bloqueo
    $LOCK_FILE = "$dir_procs/semaforo_multitag_import";

    # Detecta semaforo.
    my $lock_obj = &lib_lock::lock_file($LOCK_FILE);
    if (!ref $lock_obj) { # si ya tiene un bloqueo anterior, aborta.
        lib_logproc::finishLoading(lib_lang::get_message('global_previous_import'));
        lib_logproc::handle_error(lib_lang::get_message('global_previous_import'));
    }

    # Mysql
    my ($msg_err_bd);
    ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (!ref($BD)) {
        lib_logproc::finishLoading($msg_err_bd);
        lib_logproc::handle_error($msg_err_bd);
    }

    lib_logproc::writeRule();
    lib_logproc::add_to_log_count(lib_lang::get_message('global_import_starting'));

    my ($data_file) = "$dir_procs/multitags_import.xml";
    my $archivo = glib_fildir_03::read_file($data_file);
    my ($err) = lib_prontus::valid_xml_import($archivo);
    if ($err) {
        lib_logproc::finishLoading(lib_lang::get_message('global_import_error_invalid_xml'));
        lib_logproc::handle_error(lib_lang::get_message('global_import_error_invalid_xml'));
    }

    lib_logproc::add_to_log_count(lib_lang::get_message('global_import_delete_db'));

    my $ret = 0;
    my $multitag_s_table = lib_utils::get_table('multitag_s');
    if (lib_setbd::existe_tabla($BD, $multitag_s_table)) {
        my $sql = "drop table $multitag_s_table";
        glib_dbi_03::ejecutar_sql($BD, $sql);
        if ($BD->errstr) {
            print STDERR lib_lang::get_message('global_error_table_delete') ." $multitag_s_table [$sql][$!][".$BD->errstr."]\n";
            lib_logproc::finishLoading(lib_lang::get_message('multitag_error_delete_secc'));
            lib_logproc::handle_error(lib_lang::get_message('multitag_error_delete_secc'));
            $ret = 0;
        } else {
            $ret = 1;
        }
    } else {
        $ret = 1;
    }

    if ($ret) {
        # Re-crear estructura de la tabla
        my ($msg_ret, $hay_err) = lib_setbd::crear_tabla_multitag_s($BD);
        if ($hay_err) {
            lib_logproc::finishLoading(lib_lang::get_message('multitag_error_table_s'));
            lib_logproc::handle_error(lib_lang::get_message('multitag_error_table_s'));
        }
    }

    my $multitag_t_table = lib_utils::get_table('multitag_t');
    if (lib_setbd::existe_tabla($BD, $multitag_t_table)) {
        my $sql = "drop table $multitag_t_table";
        glib_dbi_03::ejecutar_sql($BD, $sql);
        if ($BD->errstr) {
            print STDERR lib_lang::get_message('global_error_table_delete') ." $multitag_t_table [$sql][$!][".$BD->errstr."]\n";
            lib_logproc::finishLoading(lib_lang::get_message('multitag_error_delete_tem'));
            lib_logproc::handle_error(lib_lang::get_message('multitag_error_delete_tem'));
            $ret = 0;
        } else {
            $ret = 1;
        }
    } else {
        $ret = 1;
    }

    if ($ret) {
        # Re-crear estructura de la tabla
        my ($msg_ret, $hay_err) = lib_setbd::crear_tabla_multitag_t($BD);
        if ($hay_err) {
            lib_logproc::finishLoading(lib_lang::get_message('multitag_error_table_t'));
            lib_logproc::handle_error(lib_lang::get_message('multitag_error_table_t'));
        }
    }

    my $multitag_st_table = lib_utils::get_table('multitag_st');
    if (lib_setbd::existe_tabla($BD, $multitag_st_table)) {
        my $sql = "drop table $multitag_st_table";
        glib_dbi_03::ejecutar_sql($BD, $sql);
        if ($BD->errstr) {
            print STDERR lib_lang::get_message('global_error_table_delete') ." multitag_st [$sql][$!][".$BD->errstr."]\n";
            lib_logproc::finishLoading(lib_lang::get_message('multitag_error_delete_stem'));
            lib_logproc::handle_error(lib_lang::get_message('multitag_error_delete_stem'));
            $ret = 0;
        } else {
            $ret = 1;
        }
    } else {
        $ret = 1;
    }

    if ($ret) {
        # Re-crear estructura de la tabla
        my ($msg_ret, $hay_err) = lib_setbd::crear_tabla_multitag_st($BD);
        if ($hay_err) {
            lib_logproc::finishLoading(lib_lang::get_message('multitag_error_table_st'));
            lib_logproc::handle_error(lib_lang::get_message('multitag_error_table_st'));
        }
    }

    &multitag_import($archivo);

    lib_logproc::add_to_log_count(lib_lang::get_message('global_import_ending'));
    lib_logproc::writeRule();

    $TOT_REGS = '0' if ($TOT_REGS eq '');
    $OK_REGS = '0' if ($OK_REGS eq '');

    lib_logproc::add_to_log(lib_lang::get_interpolated_message('global_processed_status_correct', $TOT_REGS, $OK_REGS));
    lib_logproc::add_to_log_finish(lib_lang::get_message('global_finalized'));

    $BD->disconnect;

    lib_logproc::finishLoading('');

    # Elimina el bloqueo y termina ejecucion.
    &lib_lock::unlock_file($lock_obj, $LOCK_FILE);
} # main

# ---------------------------------------------------------------
# SUB-RUTINAS.
# ---------------------------------------------------------------
sub importa_multitag_level {
    my ($tipo, $id_level, $xml_segment) = @_;

    $TOT_REGS++;

    # Si viene id deben ser solo digitos.
    if ($id_level !~ /^[0-9]*$/) {
        $xml_segment=~s/>/&gt;/g;              # >
        $xml_segment=~s/</&lt;/g;              # <
        &saltar_reg(lib_lang::get_message('global_import_invalid_id') . " [$TOT_REGS] $tipo id=$id_level" . $xml_segment);
        &saltar_reg($xml_segment);
        return 0;
    }

    my ($nom, $friendly, $estado);

    # nom
    if ($xml_segment =~ /<nom>(.*?)<\/nom>/is) {
        $nom = lib_prontus::despulga_item_tax($1);
        $nom = lib_encodes::unescape_xml($nom);
    }

    if ($nom !~ /\w+/) {
        $xml_segment=~s/>/&gt;/g;              # >
        $xml_segment=~s/</&lt;/g;              # <
        &saltar_reg(lib_lang::get_message('global_import_invalid_name') . "[$TOT_REGS] $tipo id=$id_level" . $xml_segment);
        return 0;
    }
    if (exists $NOMBRES{"$tipo\t$id_level\t$nom"}) {
        $xml_segment=~s/>/&gt;/g;              # >
        $xml_segment=~s/</&lt;/g;              # <
        &saltar_reg(lib_lang::get_message('global_import_duplicated_name') . " [$TOT_REGS] $tipo id=$id_level" . $xml_segment);
        return 0;
    } else {
        $NOMBRES{"$tipo\t$id_level\t$nom"} = 1;
    }

    my %nombres_mv;
    foreach my $vista ( keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        if ($xml_segment =~ m|<nom-$vista>(.*?)</nom-$vista>|s) {
            $nombres_mv{$vista} = lib_prontus::despulga_item_tax($1);
            $nombres_mv{$vista} = lib_encodes::unescape_xml($nombres_mv{$vista});
        } else {
            $nombres_mv{$vista} = $nom;
        }
    }
    my $nom4vista = eval{JSON::encode_json(\%nombres_mv)};

    # friendly
    if ($xml_segment =~ /<friendly>(.*?)<\/friendly>/is) {
        $friendly = lib_prontus::despulga_item_tax($1);
    }

    if ((!$friendly) || ($friendly =~ /no/i)) { $friendly = ''; }

    # estado debe ser boolean
    if ($xml_segment =~ /<estado>(\d)<\/estado>/is) {
        $estado = lib_prontus::despulga_item_tax($1);
        $estado = 1 if ($estado ne "1" && $estado ne "0");
    } else {
        $xml_segment=~s/>/&gt;/g;              # >
        $xml_segment=~s/</&lt;/g;              # <
        &saltar_reg($xml_segment);
        &saltar_reg(lib_lang::get_message('global_import_invalid_pos') . " [$TOT_REGS] $tipo id=$id_level" . $xml_segment);
        return 0;
    }

    # inserta
    my $ret;
    $ret = &insert_secc($id_level, $nom, $friendly, $estado, $nom4vista) if ($tipo eq 's');
    $ret = &insert_tema($id_level, $nom, $friendly, $estado, $nom4vista) if ($tipo eq 't');
    $ret = &insert_subtema($id_level, $nom, $friendly, $estado, $nom4vista) if ($tipo eq 'st');
    if ($ret) {
        $OK_REGS++;  # Total de reg. insertados normalmente
    } else {
        # >
        $xml_segment=~s/>/&gt;/g;
        # <
        $xml_segment=~s/</&lt;/g;
        lib_logproc::add_to_log_count(lib_lang::get_message('global_import_error_insert') . " [$TOT_REGS] $tipo id=$id_level ($DBI::errstr) $xml_segment");
        return 0;
    }
    return 1;
}

# ---------------------------------------------------------------
sub get_id_mayor {
    my $buffer_xml = $_[0];
    my ($tipo) = $_[1]; # s | t | st
    my $id_mayor = 0;

    # Obtiene el mayor id q venga de seccion o de tema o de subtema
    while ($buffer_xml =~ /<multitag_$tipo +id *= *["']([0-9]+)["']>.+?<\/multitag_$tipo>/sg) {
        my $id = $1;
        next if ($id !~ /^[0-9]+$/);
        $id_mayor = $id if ($id > $id_mayor);
    }
    return $id_mayor;
}

# ---------------------------------------------------------------
sub multitag_import {
    my $buffer_xml = $_[0];
    my ($sql, $ret, $linea);

    lib_logproc::add_to_log_count(lib_lang::get_message('global_import_processing_file') );

    $buffer_xml =~ s/(\r\n)/\n/g;
    $buffer_xml =~ s/\r//g;

    my (@data, $i, %secciones, %temas, %subtemas, @filas);
    my ($id_s, $id_t, $id_st);
    my ($id_s_curr, $id_t_curr, $id_st_curr);
    my ($nom_s, $nom_t, $nom_st, $friendly, $estado);
    my ($seccion, $tema, $subtema);

    # obtiene los id mayores de cada tax level para poder asignar id a los reg. nuevos
    $ID_MAYOR{'seccion'} = &get_id_mayor($buffer_xml, 's');
    $ID_MAYOR{'tema'} = &get_id_mayor($buffer_xml, 't');
    $ID_MAYOR{'subtema'} = &get_id_mayor($buffer_xml, 'st');

    $TOT_REGS = 0;
    my $sub_buffer = '';
    while ($buffer_xml =~ /(<multitag_(?:s|t|st) +id *= *["'][0-9]*["']>.+?<\/multitag_(?:s|t|st)>)/sg) {
        $sub_buffer = $1;
        if ($sub_buffer =~ /<multitag_s +id *= *["']([0-9]*)["']>(.+?)<\/multitag_s>/s) {
            $id_s = $1;
            my $seccion = $2;

            # si no viene id asigno uno nuevo
            if (!$id_s) {
                $ID_MAYOR{'seccion'}++;
                $id_s = $ID_MAYOR{'seccion'};
            }

            next if (!&importa_multitag_level('s', $id_s, $seccion));
        } elsif ($sub_buffer =~ /<multitag_t +id *= *["']([0-9]*)["']>(.+?)<\/multitag_t>/s) {
            $id_t = $1;
            my $tema = $2;

            # si no viene id asigno uno nuevo
            if (!$id_t) {
                $ID_MAYOR{'tema'}++;
                $id_t = $ID_MAYOR{'tema'};
            }

            next if (!&importa_multitag_level('t', $id_t, $tema));
        } elsif ($sub_buffer =~ /<multitag_st +id *= *["']([0-9]*)["']>(.+?)<\/multitag_st>/sg) {
            $id_st = $1;
            my $subtema = $2;

            # si no viene id asigno uno nuevo
            if (!$id_st) {
                $ID_MAYOR{'subtema'}++;
                $id_st = $ID_MAYOR{'subtema'};
            }
            next if (!&importa_multitag_level('st', $id_st, $subtema));
        } else {
            next;
        }
    }
}

# ---------------------------------------------------------------
sub insert_secc {
    my ($id, $nom, $friendly, $estado, $nom4vista) = @_;

    my $multitag_s_table = lib_utils::get_table('multitag_s');
    my $sql = "insert into $multitag_s_table (multitag_s_id, multitag_s_nombre, multitag_s_nom4vistas, multitag_s_friendly, multitag_s_estado) values(?, ?, ?, ?, ?)";
    my @params = ($id, $nom, $nom4vista, $friendly, $estado);

    my $ret = glib_dbi_03::ejecutar_sql_param($BD, $sql, \@params);
    if ($BD->errstr) {
        add_to_log(lib_lang::get_message('global_import_error_insert_s') . " [".$BD->errstr."]\n");
        return '';
    }

    return $ret;
}

# ---------------------------------------------------------------
sub insert_tema {
    my ($id, $nom, $friendly, $estado, $nom4vista) = @_;

    my $multitag_t_table = lib_utils::get_table('multitag_t');
    my $sql = "insert into $multitag_t_table (multitag_t_id, multitag_t_nombre, multitag_t_nom4vistas, multitag_t_friendly, multitag_t_estado) values(?, ?, ?, ?, ?)";
    my @params = ($id, $nom, $nom4vista, $friendly, $estado);

    my $ret = glib_dbi_03::ejecutar_sql_param($BD, $sql, \@params);
    if ($BD->errstr) {
        add_to_log(lib_lang::get_message('global_import_error_insert_t') . " [".$BD->errstr."]\n");
        return '';
    }
    return $ret;
}

# ---------------------------------------------------------------
sub insert_subtema {
    my ($id, $nom, $friendly, $estado, $nom4vista) = @_;

    my $multitag_st_table = lib_utils::get_table('multitag_st');
    my $sql = "insert into $multitag_st_table (multitag_st_id, multitag_st_nombre, multitag_st_nom4vistas, multitag_st_friendly, multitag_st_estado) values(?, ?, ?, ?, ?)";
    my @params = ($id, $nom, $nom4vista, $friendly, $estado);

    my $ret = glib_dbi_03::ejecutar_sql_param($BD, $sql, \@params);
    if ($BD->errstr) {
        add_to_log(lib_lang::get_message('global_import_error_insert_st') . " [".$BD->errstr."]\n");
        return '';
    }
    return $ret;
}

# ---------------------------------------------------------------
sub saltar_reg {
    my $registro = $_[0];
    lib_logproc::add_to_log_count(lib_lang::get_interpolated_message('global_import_registry_error', $registro));
}
