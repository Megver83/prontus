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
# Importar tags a Prontus, desde un archivo xml que debe encontrarse en
# $prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/tax_import.xml

# El formato del archivo es el sgte:
# <?xml version='1.0' encoding='utf-8'?>
# <taxdata>
# <seccion id='2'>
# <nom>Mundo</nom>
# <mostrar>SI</mostrar>
# <port></port>
# <posmapa>1</posmapa>
# </seccion>
# <seccion id='1'>
# <nom>Países</nom>
# <mostrar>SI</mostrar>
# <port>/prueba_url?test2=testt</port>
# <posmapa>2</posmapa>
# <tema id='1'>
# <nom>Gobierno</nom>
# <mostrar>SI</mostrar>
# <port>/prueba_url_tema</port>
# <posmapa>1</posmapa>
# <subtema id='12'>
# <nom>TaxPrueba18416</nom>
# <mostrar>SI</mostrar>
# <port></port>
# <posmapa>1</posmapa>
# </subtema>
# </tema>
# </seccion>
# </taxdata>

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
# Via system desde prontus_tax_import.cgi
# ---------------------------------------------------------------
# PLANTILLAS HTML UTILIZADAS.
# ----------------------------
# No utiliza.
# ---------------------------------------------------------------
# ---------------------------------------------------------------
# TABLAS UTILIZADAS.
# -------------------
# ART (BD prontus)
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
use glib_str_03;
use lib_bd;
use lib_encodes;
use lib_lang;
use lib_lock;
use lib_logproc;
use lib_parser;
use lib_prontus;
use lib_setbd;
use lib_tax;
use lib_urlf5;
use lib_utils;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# -------------
my ($BD, $LOCK_FILE);
my ($TOT_REGS, $OK_REGS) = (0, 0);
my (%ID_MAYOR, %NOMBRES);

main: {
    lib_utils::setUp();
    if (scalar @ARGV < 2) {
        print lib_lang::get_message('global_insufficient_arguments');
        print lib_lang::get_interpolated_message("tax_import_real_use", $0);
        exit;
    }

    if ($ARGV[0] && $ARGV[1]) {
        $prontus_varglb::DIR_SERVER = $ARGV[0];
        $prontus_varglb::PRONTUS_ID = $ARGV[1];
    }

    if (!-d $prontus_varglb::DIR_SERVER) {
        print STDERR lib_lang::get_message('global_error_invalid_dir')."\n";
        exit;
    }

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        print STDERR "$msg_load\n";
        exit;
    }

    $lib_logproc::LOG_FILE = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/prontus_tax_import_log.html";
    $lib_logproc::JS_FILE  = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/result_tax_import.json";

    # Bloqueo
    $LOCK_FILE = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/semaforo_tax_import";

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

    my ($data_file) = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/tax_import.xml";
    my $archivo = glib_fildir_03::read_file($data_file);
    my ($err) = lib_prontus::valid_xml_import($archivo);

    if ($err) {
        lib_logproc::finishLoading(lib_lang::get_message('global_import_error_invalid_xml'));
        lib_logproc::handle_error(lib_lang::get_message('global_import_error_invalid_xml'));
    }

    lib_logproc::add_to_log_count(lib_lang::get_message('global_import_delete_db'));

    # se dropea la tabla de secc
    my $table_name = lib_utils::get_table('secc');
    if (lib_setbd::existe_tabla($BD, $table_name)) {
        my $sql = "drop table $table_name";
        glib_dbi_03::ejecutar_sql($BD, $sql);
        if ($BD->errstr) {
            print STDERR lib_lang::get_message('global_error_table_delete') ." $table_name [$sql][$!][".$BD->errstr."]\n";
            my $msg_delete = lib_lang::get_message('tax_import_real_error_deleting_secc');
            lib_logproc::finishLoading($msg_delete);
            lib_logproc::handle_error($msg_delete);
        }
    }

    # Re-crear estructura de la tabla
    my ($msg_ret, $hay_err) = lib_setbd::crear_tabla_secc($BD);
    lib_logproc::add_to_log(lib_lang::get_message($msg_ret));
    if ($hay_err) {
        lib_logproc::finishLoading(lib_lang::get_interpolated_message('regenerabd_real_fail_creating_structure', 'secc'));
        lib_logproc::handle_error(lib_lang::get_interpolated_message('regenerabd_real_fail_creating_structure', 'secc'));
    }

    # ----------------
    # se dropea la tabla de temas
    $table_name = lib_utils::get_table('temas');
    if (lib_setbd::existe_tabla($BD, $table_name)) {
        my $sql = "drop table $table_name";
        glib_dbi_03::ejecutar_sql($BD, $sql);
        if ($BD->errstr) {
            print STDERR lib_lang::get_message('global_error_table_delete') ." $table_name [$sql][$!][".$BD->errstr."]\n";
            my $msg_delete = lib_lang::get_message('tax_import_real_error_deleting_tema');
            lib_logproc::finishLoading($msg_delete);
            lib_logproc::handle_error($msg_delete);
        }
    }

    # Re-crear estructura de la tabla
    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_temas($BD);
    lib_logproc::add_to_log(lib_lang::get_message($msg_ret));
    if ($hay_err) {
        lib_logproc::finishLoading(lib_lang::get_interpolated_message('regenerabd_real_fail_creating_structure', 'temas'));
        lib_logproc::handle_error(lib_lang::get_interpolated_message('regenerabd_real_fail_creating_structure', 'temas'));
    }

    # ----------------
    # se dropea la tabla de secc
    $table_name = lib_utils::get_table('subtemas');
    if (lib_setbd::existe_tabla($BD, $table_name)) {
        my $sql = "drop table $table_name";
        glib_dbi_03::ejecutar_sql($BD, $sql);
        if ($BD->errstr) {
            print STDERR lib_lang::get_message('global_error_table_delete') ." $table_name [$sql][$!][".$BD->errstr."]\n";
            my $msg_delete = lib_lang::get_message('tax_import_real_error_deleting_subtema');
            lib_logproc::finishLoading($msg_delete);
            lib_logproc::handle_error($msg_delete);
        }
    }

    # Re-crear estructura de la tabla
    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_subtemas($BD);
    lib_logproc::add_to_log(lib_lang::get_message($msg_ret));
    if ($hay_err) {
        lib_logproc::finishLoading(lib_lang::get_interpolated_message('regenerabd_real_fail_creating_structure', 'subtemas'));
        lib_logproc::handle_error(lib_lang::get_interpolated_message('regenerabd_real_fail_creating_structure', 'subtemas'));
    }

    &tax_import($archivo);

    lib_logproc::add_to_log_count(lib_lang::get_message('global_import_ending'));
    lib_logproc::writeRule();

    $TOT_REGS = '0' if ($TOT_REGS eq '');
    $OK_REGS = '0' if ($OK_REGS eq '');

    lib_logproc::add_to_log(lib_lang::get_interpolated_message('global_processed_status_correct', $TOT_REGS, $OK_REGS));
    lib_logproc::add_to_log_finish(lib_lang::get_message('global_finalized'));

    # REGENERA EL MAPA
    lib_tax::make_mapa('', $BD); # rotulos tax

    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        lib_tax::make_mapa($mv, $BD);
    }

    # Genera tax en archivo json, para ser incluído en FIDs
    lib_tax::generar_json($BD);

    $BD->disconnect;

    lib_logproc::finishLoading('');

    # Elimina el bloqueo y termina ejecucion.
    &lib_lock::unlock_file($lock_obj, $LOCK_FILE);
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# ---------------------------------------------------------------
sub importa_tax_level {
    my ($tipo, $id_level, $id_superlevel, $xml_segment) = @_;

    $TOT_REGS++;

    # Si viene id deben ser solo digitos.
    if ($id_level !~ /^[0-9]*$/) {
        $xml_segment=~s/>/&gt;/g;              # >
        $xml_segment=~s/</&lt;/g;              # <
        &saltar_reg(lib_lang::get_message('global_import_invalid_id') . " [$TOT_REGS] $tipo id=$id_level" . $xml_segment);
        &saltar_reg($xml_segment);
        return 0;
    }

    if (($id_superlevel !~ /^[0-9]+$/) && ($tipo ne 'seccion')) {
        $xml_segment=~s/>/&gt;/g;              # >
        $xml_segment=~s/</&lt;/g;              # <
        &saltar_reg(lib_lang::get_message('global_import_invalid_id') . " [$TOT_REGS] $tipo id=$id_level" . $xml_segment);
        return 0;
    }

    my ($nom, %nom_vistas, $mostrar, $port, $posmapa, $nom4vistas);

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

    # mostrar
    if ($xml_segment =~ /<mostrar>SI<\/mostrar>/i) {
        $mostrar = 1;
    } else {
        $mostrar = 0;
    }


    # posicion (posmapa) debe ser numerico
    if ($xml_segment =~ /<posmapa>(\d+)<\/posmapa>/is) {
        $posmapa = 1 if ($posmapa < 1);
    } else {
        $xml_segment=~s/>/&gt;/g;              # >
        $xml_segment=~s/</&lt;/g;              # <
        &saltar_reg($xml_segment);
        &saltar_reg(lib_lang::get_message('global_import_invalid_pos') . " [$TOT_REGS] $tipo id=$id_level" . $xml_segment);
        return 0;
    }

    # port
    if ($xml_segment =~ /<port>(.*?)<\/port>/is) {
        $port = lib_prontus::despulga_item_tax($1);
        $port = lib_encodes::unescape_xml($port);
    } else {
        $port = '';
    }

    # nombres de taxlevel en otras vistas
    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        my $nom_envista;
        if ($xml_segment =~ /<nom-$mv>(.*?)<\/nom-$mv>/is) {
            $nom_envista = $1;
            $nom_envista = lib_prontus::despulga_item_tax($nom_envista);
            $nom_envista = lib_encodes::unescape_xml($nom_envista);
        }
        $nom_envista = $nom if (!$nom_envista);
        $nom4vistas .= "$mv\t$nom_envista\n";
    }

    $nom4vistas =~ s/\n$//; # elimina \n sobrante

    # inserta
    my $ret;
    $ret = &insert_secc($id_level, $nom, $mostrar, $port, $posmapa, $nom4vistas) if ($tipo eq 'seccion');
    $ret = &insert_tema($id_level, $nom, $id_superlevel, $mostrar, $port, $posmapa, $nom4vistas) if ($tipo eq 'tema');
    $ret = &insert_subtema($id_level, $nom, $id_superlevel, $mostrar, $port, $posmapa, $nom4vistas) if ($tipo eq 'subtema');
    if ($ret) {
        $OK_REGS++;  # Total de reg. insertados normalmente
    } else {
        $xml_segment=~s/>/&gt;/g;              # >
        $xml_segment=~s/</&lt;/g;              # <
        lib_logproc::add_to_log_count(lib_lang::get_message('global_import_error_insert') . " [$TOT_REGS] $tipo id=$id_level ($DBI::errstr) $xml_segment");
        return 0;
    }

    return 1;
}

# ---------------------------------------------------------------
sub get_id_mayor {
    my $buffer_xml = $_[0];
    my ($tipo) = $_[1]; # seccion \ tema \ subtema
    my $id_mayor = 0;

    # Obtiene el mayor id q venga de seccion o de tema o de subtema
    while ($buffer_xml =~ /<$tipo +id *= *["']([0-9]+)["']>.+?<\/$tipo>/isg) {
        my $id = $1;
        next if ($id !~ /^[0-9]+$/);
        $id_mayor = $id if ($id > $id_mayor);
    }

    return $id_mayor;
}

# ---------------------------------------------------------------
sub tax_import {
    # Columna 0: Id de sección.
    # Columna 1: Nombre de sección.
    # Columna 2: Id de tema.
    # Columna 3: Nombre de tema.
    # Columna 4: Id de subtema.
    # Columna 5: Nombre de subtema.
    # Columna 6: Mostrar
    # Columna 7: Portada
    # Columna 8: Orden
    # Si el valor es 0 o /no/i, entonces no hay que mostrarla.
    # Si es vacío o distinto que 0 o /no/i, entonces SI hay que mostrarla.
    # Al exportar, se exporta con 'no' o 'si'.
    my $buffer_xml = $_[0];
    my ($sql, $ret, $linea);

    lib_logproc::add_to_log_count(lib_lang::get_message('global_import_processing_file') );

    $buffer_xml =~ s/(\r\n)/\n/g;
    $buffer_xml =~ s/\r//g;

    my (@data, $i, %secciones,%temas,%subtemas, @filas);
    my ($id_s, $id_t, $id_st);
    my ($id_s_curr, $id_t_curr, $id_st_curr);
    my ($nom_s, $nom_t, $nom_st, $mostrar, $port, $orden);

    # obtiene los id mayores de cada tax level para poder asignar id a los reg. nuevos
    $ID_MAYOR{'seccion'} = &get_id_mayor($buffer_xml, 'seccion');
    $ID_MAYOR{'tema'} = &get_id_mayor($buffer_xml, 'tema');
    $ID_MAYOR{'subtema'} = &get_id_mayor($buffer_xml, 'subtema');

    $TOT_REGS = 0;

    while ($buffer_xml =~ /<seccion +id *= *["']([0-9]*)["']>(.+?)<\/seccion>/isg) {
        $id_s = $1;
        my $seccion = $2;
        my $temas;
        if ($seccion =~ s/(<tema +id *= *["'][0-9]*["']>.+<\/tema>)//s) {
            $temas = $1;
        }

        # si no viene id asigno uno nuevo
        if (!$id_s) {
            $ID_MAYOR{'seccion'}++;
            $id_s = $ID_MAYOR{'seccion'};
        }

        next if (!&importa_tax_level('seccion', $id_s, '', $seccion));

        while ($temas =~ /<tema +id *= *["']([0-9]*)["']>(.+?)<\/tema>/isg) {
            $id_t = $1;
            my $tema = $2;
            my $subtemas;

            # si no viene id asigno uno nuevo
            if (!$id_t) {
                $ID_MAYOR{'tema'}++;
                $id_t = $ID_MAYOR{'tema'};
            }

            if ($tema =~ s/(<subtema +id *= *["'][0-9]*["']>.+<\/subtema>)//s) {
                $subtemas = $1;
            }

            next if (!&importa_tax_level('tema', $id_t, $id_s, $tema));

            while ($subtemas =~ /<subtema +id *= *["']([0-9]*)["']>(.+?)<\/subtema>/isg) {
                $id_st = $1;
                my $subtema = $2;

                # si no viene id asigno uno nuevo
                if (!$id_st) {
                    $ID_MAYOR{'subtema'}++;
                    $id_st = $ID_MAYOR{'subtema'};
                }

                next if (!&importa_tax_level('subtema', $id_st, $id_t, $subtema));
            }
        }
    }
}

sub insert_secc {
    my ($id, $nom, $mostrar, $port, $orden, $nom4vistas) = @_;
    my ($sql, $ret);
    my @params;

    @params = ($id, $nom, $mostrar, $port, $orden, $nom4vistas);
    my $secc_table = lib_utils::get_table('secc');
    $sql = "insert into $secc_table (secc_id, secc_nom, secc_mostrar, secc_port, secc_orden, secc_nom4vistas) values(?, ?, ?, ?, ?, ?)";

    $ret = glib_dbi_03::ejecutar_sql_param($BD, $sql, \@params);
    if ($BD->errstr) {
        add_to_log(lib_lang::get_message('global_import_error_insert_s') . " [".$BD->errstr."]\n");
        return '';
    }

    return $ret;
}

sub insert_tema {
    my ($id, $nom, $id_s, $mostrar, $port, $orden, $nom4vistas) = @_;
    my ($sql, $ret);
    my @params;

    my $temas_table = lib_utils::get_table('temas');
    $sql = "insert into $temas_table (temas_id, temas_nom, temas_idsecc, temas_mostrar, temas_port, temas_orden, temas_nom4vistas) values(?, ?, ?, ?, ?, ?, ?)";
    @params = ($id, $nom, $id_s, $mostrar, $port, $orden, $nom4vistas);

    $ret = glib_dbi_03::ejecutar_sql_param($BD, $sql, \@params);
    if ($BD->errstr) {
        add_to_log(lib_lang::get_message('global_import_error_insert_t') . " [".$BD->errstr."]\n");
        return '';
    }

    return $ret;
}

sub insert_subtema {
    my ($id, $nom, $id_t, $mostrar, $port, $orden, $nom4vistas) = @_;
    my ($sql, $ret);
    my @params;

    my $subtemas_table = lib_utils::get_table('subtemas');
    $sql = "insert into $subtemas_table (subtemas_id, subtemas_nom, subtemas_idtemas, subtemas_mostrar, subtemas_port, subtemas_orden, subtemas_nom4vistas) values(?, ?, ?, ?, ?, ?, ?)";
    @params = ($id, $nom, $id_t, $mostrar, $port, $orden, $nom4vistas);

    $ret = glib_dbi_03::ejecutar_sql_param($BD, $sql, \@params);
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
