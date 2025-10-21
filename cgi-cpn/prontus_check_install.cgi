#!/usr/bin/perl
# --------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# --------------------------------------------------------------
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
use glib_cgi_05;
use glib_fildir_03;
use glib_hrfec_03;
use glib_str_03;
use lib_lang;
use lib_parser;
use lib_setbd;
use lib_utils;
use lib_waitlock;
##/libs##

our %FORM = ();
our $PRONTUS_DIR_CREADO_POR_CGI = 0;
my %TRANSLATION_TABLE;

main: {
    lib_utils::setUp();

    my ($perfil, $id_usr, $pagina);

    my $purge = $lib_prontus::DISABLE_PURGE_CACHE;
    $lib_prontus::DISABLE_PURGE_CACHE = 1; # deshabilitar purge.

    # Rescatar parametros recibidos.
    glib_cgi_05::new();
    $FORM{'accion'} = glib_cgi_05::param('accion');
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id'); # ejemplo : /publicadores/prontus_noticias
    $FORM{'wizard'} = glib_cgi_05::param('wizard'); # 1 | 0: para saber si viene del wizard

    $pagina = lib_utils::load_cpan_core_plt("core/prontus_check_install.html");
    $pagina = lib_utils::set_coreplt_ppal_simple($pagina);

    my $tmp_result;

    # validaciones iniciales, antes de hacer nada: verifica Perl y Blowfish.
    my $version_perl = $];
    my $version_perl_minima = 5.008;
    if ($version_perl < $version_perl_minima) {
        my $error_perl = lib_lang::get_interpolated_message("check_install_wrong_perl", $version_perl_minima, $version_perl);
        my $checking_perl = lib_lang::get_message('check_install_checking_perl');
        $pagina =~ s/%%accion%%/$checking_perl/g;
        $pagina =~ s/%%resultados%%/$error_perl/g;
        $pagina =~ s/%%linea_check_error%%.*%%\/linea_check_error%%//gs;
        lib_utils::print_html($pagina);
    }

    &valida_param_install();

    if ($FORM{'accion'} == 1) {
        my $checking_writes = lib_lang::get_interpolated_message('check_install_checking_writes', $prontus_varglb::PRONTUS_ID);
        $pagina =~ s/%%accion%%/$checking_writes/g;
        $tmp_result = &check_write();
        $pagina =~ s/%%resultados%%/$tmp_result/g;
        $pagina =~ s/%%linea_check_error%%.*%%\/linea_check_error%%//gs;
    } elsif ($FORM{'accion'} == 2) {
        my $msg_check_create_table = lib_lang::get_message('check_install_check_create_table');
        $pagina =~ s/%%accion%%/$msg_check_create_table/g;
        $tmp_result = &crear_tabla();
        $pagina =~ s/%%resultados%%/$tmp_result/g;
        $pagina =~ s/%%linea_check_error%%.*%%\/linea_check_error%%//gs;
    } elsif ($FORM{'accion'} == 3) {
        my $msg_insert = lib_lang::get_message('check_install_test_insert');
        $pagina =~ s/%%accion%%/$msg_insert/g;
        $tmp_result = &escribir_registro();
        $pagina =~ s/%%resultados%%/$tmp_result/g;
        $pagina =~ s/%%linea_check_error%%.*%%\/linea_check_error%%//gs;
    } elsif ($FORM{'accion'} == 4) {
        my $msg_insert_lock = lib_lang::get_message('check_install_test_insert_lock');
        $pagina =~ s/%%accion%%/$msg_insert_lock/g;
        $tmp_result = &test_lock();
        $pagina =~ s/%%resultados%%/$tmp_result/g;
        $pagina =~ s/%%linea_check_error%%.*%%\/linea_check_error%%//gs;
    } elsif ($FORM{'accion'} == 5) {
        my $msg_inserts = lib_lang::get_interpolated_message('check_install_test_inserts', 10);
        $pagina =~ s/%%accion%%/$msg_inserts/g;
        $tmp_result = &escribir_n_registros();
        $pagina =~ s/%%resultados%%/$tmp_result/g;
        $pagina =~ s/%%linea_check_error%%.*%%\/linea_check_error%%//gs;
    } elsif ($FORM{'accion'} == 6) {
        my $msg_table_list = lib_lang::get_message('check_install_table_list');
        $pagina =~ s/%%accion%%/$msg_table_list/g;
        $tmp_result = &query_table();
        $pagina =~ s/%%resultados%%/$tmp_result/g;
        $pagina =~ s/%%linea_check_error%%.*%%\/linea_check_error%%//gs;
    } else {
        $pagina = lib_utils::load_cpan_core_plt("core/prontus_check_install_form.html");
        $pagina = lib_utils::set_coreplt_ppal_simple($pagina);
    }
    # restablece valor de purge original
    $lib_prontus::DISABLE_PURGE_CACHE = $purge;

    lib_utils::print_html($pagina);
}

# Chequear escritura de archivos.
#
# - Emular la escritura de un archivo con: html, xml, adjuntos, fotos y mm (todo)
# - Emular artic relac
# - Emular tax
# - Emular escritura de portada
# - Escribir en carpeta temp de la cgi
# - Escribir en cpan/data
#
# Crear carpetas si esto no existe.

# Site de articulos
sub check_write {
    my $dirfecha = glib_hrfec_03::get_date_pack4();
    my $ts = glib_hrfec_03::get_dtime_pack4();
    my $reldir_pags = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_ARTIC/$dirfecha/pags";
    my $reldir_img = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_ARTIC/$dirfecha/imag";
    my $reldir_mmedia = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_EXMEDIA/$dirfecha$prontus_varglb::DIR_MMEDIA";
    my $reldir_asocfile = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_ASOCFILE/$dirfecha/$ts";
    my $reldir_xml = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_ARTIC/$dirfecha/xml";

    my $plantilla = lib_utils::load_cpan_core_plt("core/check_write.html");
    $plantilla = lib_utils::set_coreplt_ppal_simple($plantilla);

    my ($result, $falla);

    ($result, $falla) = &write_file_test($reldir_pags);
    $plantilla =~ s/%%result_reldir_pags%%/$result/g;
    ($result, $falla) = &write_file_test($reldir_img);
    $plantilla =~ s/%%result_reldir_img%%/$result/g;
    ($result, $falla) = &write_file_test($reldir_mmedia);
    $plantilla =~ s/%%result_reldir_media%%/$result/g;
    ($result, $falla) = &write_file_test($reldir_asocfile);
    $plantilla =~ s/%%result_reldir_asocfile%%/$result/g;
    ($result, $falla) = &write_file_test($reldir_xml);
    $plantilla =~ s/%%result_reldir_xml%%/$result/g;

    # articulos relac
    ($result, $falla) = &write_file_test("$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_TAXONOMIA");
    $plantilla =~ s/%%result_art_relac%%/$result/g;

    # cpan/data y derivados
    ($result, $falla) = &write_file_test($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN_DATA'});
    $plantilla =~ s/%%result_dbm%%/$result/g;
    ($result, $falla) = &write_file_test("$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/log");
    $plantilla =~ s/%%result_cpan_log%%/$result/g;
    ($result, $falla) = &write_file_test("$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN_DATA'}/search");
    $plantilla =~ s/%%result_dbm_search%%/$result/g;
    ($result, $falla) = &write_file_test("$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_DBM'}/user_lock");
    $plantilla =~ s/%%result_dbm_user_lock%%/$result/g;
    ($result, $falla) = &write_file_test("$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_DBM'}/users");
    $plantilla =~ s/%%result_dbm_users%%/$result/g;
    ($result, $falla) = &write_file_test("$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs");
    $plantilla =~ s/%%result_dbm_procs%%/$result/g;

    # site ediciones
    ($result, $falla) = &write_file_test("$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_EDIC");
    $plantilla =~ s/%%result_dir_edic%%/$result/g;
    ($result, $falla) = &write_file_test("$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_EDIC/base");
    $plantilla =~ s/%%result_dir_edic_base%%/$result/g;
    ($result, $falla) = &write_file_test("$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_EDIC/base/port");
    $plantilla =~ s/%%result_dir_edic_base_port%%/$result/g;
    ($result, $falla) = &write_file_test("$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_EDIC/base/rss");
    $plantilla =~ s/%%result_dir_edic_base_rss%%/$result/g;
    ($result, $falla) = &write_file_test("$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_EDIC/base/xml");
    $plantilla =~ s/%%result_dir_edic_base_xml%%/$result/g;

    # port. tipo tema
    ($result, $falla) = &write_file_test("$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_TAXPORT");
    $plantilla =~ s/%%result_dir_edic_port_tema%%/$result/g;

    # temp
    my $temp_dir = "$prontus_varglb::DIR_SERVER/$prontus_varglb::DIR_CGI_CPAN/prontus_temp" ;
    ($result, $falla) = &write_file_test($temp_dir);
    $plantilla =~ s/%%result_dir_pesoscero%%/$result/g;

    # Si la invocacion vino del wizard es porque el dir prontus no existia
    # y lo tuve q crear para el test asi q ahora lo borro.
    if (($FORM{'wizard'}) && ($PRONTUS_DIR_CREADO_POR_CGI)) {
        glib_fildir_03::borra_dir("$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID");
        if (-d "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID") {
            &salir(lib_lang::get_interpolated_message('check_install_delete_dir_error', $prontus_varglb::PRONTUS_ID));
        } else {
            my $deleting_dir = lib_lang::get_interpolated_message('check_install_deleting_dir', $prontus_varglb::PRONTUS_ID);
            $plantilla =~ s/%%check_result%%/$deleting_dir/g;
        }
    }

    return $plantilla;
}

sub write_file_test {
    my $reldir = $_[0];
    my $result;
    my $falla = 0;

    if (!(glib_fildir_03::check_dir("$prontus_varglb::DIR_SERVER$reldir")) ) {
        $result = lib_lang::get_interpolated_message("check_install_missing_folder", $reldir);
        return $result;
    }

    my $file_test = "$prontus_varglb::DIR_SERVER$reldir/prueba.txt";
    glib_fildir_03::write_file($file_test, 'test');

    $result = "[$reldir/prueba.txt] ... ";

    if ( (-f $file_test) && (-s $file_test) )  {
        $result .= lib_lang::get_message('check_install_ok');
        $result .= lib_lang::get_message('check_install_deleting');
        if (unlink $file_test) {
            $result .= lib_lang::get_message('check_install_ok');
        } else {
            $result .= lib_lang::get_message('check_install_fail');
            $falla = 1;
        }
    } else {
        $result .= lib_lang::get_message('check_install_fail');
        $falla = 1;
    }

    return ($result, $falla);
}

sub query_table {
    my $base;
    my $plantilla = lib_utils::load_cpan_core_plt("core/check_query_table.html");
    $plantilla = lib_utils::set_coreplt_ppal_simple($plantilla);

    # Conectando con BD
    $plantilla =~ s/%%encabezado%%/Conectando con BD MySQL. Nombre BD: $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'NOM_BD'} \/ server: $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_BD'}/g;
    unless($base = DBI->connect("DBI:mysql:$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'NOM_BD'}:$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_BD'}", $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USER_BD'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PWD_BD'}) ) {
         &salir(lib_lang::get_interpolated_message('check_install_missing_db', $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'NOM_BD'}, DBI->errstr));
    }

    my $sql = "SELECT PRUEBA_ID, PRUEBA_TITULAR from PRUEBA";
    my ($id, $nom);
    my $salida = &local_sql_bind($base, $sql, \($id, $nom)) || &salir(lib_lang::get_interpolated_message('check_install_query_error', $sql, DBI->errstr));
    my ($loop, $looptmp, $looptot);
    $plantilla =~ /%%loop_registros%%(.*)%%\/loop_registros%%/g;
    $loop = $1;

    while ($salida->fetch) {
        $looptmp = $loop;
        $looptmp =~ s/%%registro%%/PRUEBA_ID[$id] - PRUEBA_TITULAR[$nom]/g;
        $looptot .= $looptmp;
    }

    $salida->finish;
    $base->disconnect;
    $plantilla =~ s/%%loop_registros%%.*%%\/loop_registros%%/$looptot/gs;

    return $plantilla;
}

#-------------------------------------------------------------------------#
# ejecuta una sentencia sql y devuelve su handler.
# Param entrada:
#  0) descriptor de la base de datos abierta.
#  1) sentencia SQL propiamente tal.
#  2) nombres de las variables asociadas a los campos.
#  retorno:
#  0) descriptor de la respuesta. (Usar solamente fetch para cargar las variables con las filas siguientes.
sub local_sql_bind {
    my $dbh = shift;
    my $sql = shift;
    my @var = (@_);
    my $sth;

    $sth = $dbh->prepare($sql) || return 0;

    $sth->execute || return 0;
    $sth->bind_columns(undef, (@var)) || return 0;

    return($sth);
}

sub escribir_n_registros {
    my $base;
    my $plantilla = lib_utils::load_cpan_core_plt("core/check_escribir_diez_reg.html");
    $plantilla = lib_utils::set_coreplt_ppal_simple($plantilla);
    # Conectando con BD
    $plantilla =~ s/%%encabezado%%/Conectando con BD MySQL. Nombre BD: $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'NOM_BD'} \/ server: $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_BD'}/g;
    $base = DBI->connect("DBI:mysql:$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'NOM_BD'}:$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_BD'}", $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USER_BD'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PWD_BD'}) || &salir(lib_lang::get_interpolated_message('check_install_missing_db', $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'NOM_BD'}, DBI->errstr));

    my $i;
    my ($loop, $looptmp, $looptot);
    $plantilla =~ /%%loop_registros%%(.*)%%\/loop_registros%%/g;
    $loop = $1;
    my $times = 10;
    for ($i = 1; $i <= $times; $i++) {
        $looptmp = $loop;
        my $sql = "insert into PRUEBA values(NULL, \"TEXTO DEL REGISTRO\")";
        $base->do($sql) || &salir(lib_lang::get_interpolated_message('check_install_insert_error', $i, $base->errstr));
        $looptmp =~ s/%%registro%%/registro nro. $i escrito OK/g;
        $looptot .= $looptmp;
    }

    $plantilla =~ s/%%loop_registros%%.*%%\/loop_registros%%/$looptot/gs;
    $base->disconnect;
    my $insert_records = lib_lang::get_interpolated_message('check_install_insert_records', $times);
    $plantilla =~ s/%%resultado%%/$insert_records/g;

    return $plantilla;
}

# Prueba de escribir un registro en la tabla PRUEBA.
sub escribir_registro {
    my $base;
    my $plantilla = lib_utils::load_cpan_core_plt("core/check_insert.html");
    $plantilla = lib_utils::set_coreplt_ppal_simple($plantilla);

    # Conectando con BD
    $plantilla =~ s/%%encabezado%%/Conectando con BD MySQL. Nombre BD: $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'NOM_BD'} \/ server: $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_BD'}/g;
    $base = DBI->connect("DBI:mysql:$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'NOM_BD'}:$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_BD'}", $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USER_BD'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PWD_BD'}) || &salir(lib_lang::get_interpolated_message('check_install_missing_db', $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'NOM_BD'}, DBI->errstr));

    my $sql;
    # Inserta registro en la tabla.
    $plantilla =~ s/%%preliminar%%/Escribiendo un registro en tabla PRUEBA/g;
    $sql = "insert into PRUEBA values(NULL, \"TEXTO DEL REGISTRO\")";
    $base->do($sql) || &salir(lib_lang::get_interpolated_message('check_install_insert_single_record_error', $base->errstr));
    $base->disconnect;
    my $record_msg = lib_lang::get_message("check_install_insert_single_record");
    $plantilla =~ s/%%resultado%%/$record_msg/g;

    return $plantilla;
}

    #Crear tabla de pruebas en la BD.
    #Tabla: PRUEBA. Columnas: PRUEBA_ID y PRUEBA_TITULAR.
    #Si no existe, se crea.
    #Si ya existe, se borra la que estaba antes.
    #Con MySQL si es MySQL, tomando los datos del cfg.
sub crear_tabla {
    my $base;
    my $plantilla = lib_utils::load_cpan_core_plt("core/check_create_table.html");
    $plantilla = lib_utils::set_coreplt_ppal_simple($plantilla);

    # Conectando con BD
    $plantilla =~ s/%%encabezado%%/Conectando con BD MySQL. Nombre BD: $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'NOM_BD'} \/ server: $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_BD'}/g;
    $base = DBI->connect("DBI:mysql:$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'NOM_BD'}:$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_BD'}", $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USER_BD'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PWD_BD'}) || &salir(lib_lang::get_interpolated_message('check_install_missing_db', $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'NOM_BD'}, $base->errstr));

    # Chequeando existencia
    my $sql;
    my $table_check = lib_lang::get_message('check_install_table_check');
    $plantilla =~ s/%%preliminar%%/$table_check/g;

    if (lib_setbd::existe_tabla($base, 'PRUEBA')) {
        my $table_exists = lib_lang::get_message('check_install_table_exists');
        $plantilla =~ s/%%existe_elimina%%/$table_exists/g;
        # SECC
        $sql = "drop table PRUEBA";
        $base->do($sql) || &salir(lib_lang::get_interpolated_message('check_install_delete_table_error', $base->errstr));
        my $table_deleted = lib_lang::get_message('check_install_table_deleted');
        $plantilla =~ s/%%existe_elimina_result%%/$table_deleted/g;
        $plantilla =~ s/%%check_existencia%%//g;
        $plantilla =~ s/%%\/check_existencia%%//g;
    } else {
        $plantilla =~ s/%%check_existencia%%.*%%\/check_existencia%%//gs;
    }

    # Crear tabla
    $plantilla =~ s/%%crear_tabla%%/Creando tabla 'PRUEBA'.../g;
    $sql = "CREATE TABLE PRUEBA (
                PRUEBA_ID int(5) NOT NULL auto_increment,
                PRUEBA_TITULAR varchar(128) NOT NULL default '',
                PRIMARY KEY  (PRUEBA_ID),
                KEY PRUEBA_TITULAR (PRUEBA_TITULAR)
            )";

    $base->do($sql) || &salir(lib_lang::get_interpolated_message('check_install_create_table_error', $base->errstr));
    my $table_created = lib_lang::get_message('check_install_table_created');
    $plantilla =~ s/%%result_crear_tabla%%/$table_created/g;

    $base->disconnect;
    return $plantilla;
}

sub test_lock {
    my $lock_file = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN_DATA'}/prueba.lock";
    my $plantilla = lib_utils::load_cpan_core_plt("core/check_insert_lock.html");
    $plantilla = lib_utils::set_coreplt_ppal_simple($plantilla);

    my $preliminar = lib_lang::get_interpolated_message('check_install_locking', $lock_file);
    my ($status, $fh, $data) = lib_waitlock::lock_file($lock_file);
    if (!$status) {
        $preliminar .= lib_lang::get_message('check_install_locking_error'). lib_lang::get_message($fh). $data;
    } else {
        $preliminar .= lib_lang::get_message('check_install_locking_ok');
    }
    $plantilla =~ s/%%preliminar%%/$preliminar/g;

    my $write_result = &escribir_registro();
    $plantilla =~ s/%%resultado%%/$write_result/g;

    my $postliminar = lib_lang::get_interpolated_message('check_install_unlocking', $lock_file);
    my $result;
    ($status, $result, $data) = lib_waitlock::unlock_file($lock_file, $fh);
    if (!$status) {
        $postliminar .= lib_lang::get_message('check_install_unlocking_error') . lib_lang::get_message($result). $data;
    } else {
        $postliminar .= lib_lang::get_message('check_install_unlocking_ok');
    }

    $plantilla =~ s/%%postliminar%%/$postliminar/g;

    return $plantilla;
}

sub valida_param_install {
    my $result;
    $prontus_varglb::PRONTUS_ID =~ s/\\/\//g;
    $prontus_varglb::PRONTUS_ID =~ s/\/$//g;

    if ( ($prontus_varglb::PRONTUS_ID eq '') || ($prontus_varglb::PRONTUS_ID eq '/') || ($prontus_varglb::PRONTUS_ID eq 'prontus') )  {
        &salir(lib_lang::get_message('check_install_invalid_dir'));
    }

    if ($FORM{'wizard'}) {
        # En este caso no debe existir la carpeta del prontus asi q se intenta crear.
        if (! -d "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID") {
            if ( ! (glib_fildir_03::check_dir("$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID")) ) {
                &salir(lib_lang::get_message('check_install_dir_missing_creating_error'));
            } else {
                $result = lib_lang::get_interpolated_message('check_install_dir_created', $prontus_varglb::PRONTUS_ID);
                $PRONTUS_DIR_CREADO_POR_CGI = 1;
            }
        } else {
            &salir(lib_lang::get_interpolated_message('check_install_dir_exists_error', $prontus_varglb::PRONTUS_ID));
        }

        # Cargar variables para emular carga de arch. de config
        $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} = "/$prontus_varglb::PRONTUS_ID$prontus_varglb::DIR_SITE";
        $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_DBM'} = "/$prontus_varglb::PRONTUS_ID$prontus_varglb::DIR_PATH_CPAN/data";
        $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN_DATA'} = "/$prontus_varglb::PRONTUS_ID$prontus_varglb::DIR_PATH_CPAN/data";
        $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}  = "/$prontus_varglb::PRONTUS_ID$prontus_varglb::DIR_PATH_CPAN";
    } else {
        if (! -d "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID") {
            &salir(lib_lang::get_interpolated_message('check_install_dir_missing_error', $prontus_varglb::PRONTUS_ID));
        }

        # Carga variables de configuracion.
        lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    }
}

sub salir {
    lib_utils::print_html($_[0]);
}
