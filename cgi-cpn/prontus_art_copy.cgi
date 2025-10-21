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
# Copiar un artículo con todos sus elementos.
#
# ---------------------------------------------------------------

# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
use strict;
use utf8;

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
use Session;
use Time::Local;
use URI::Escape;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_encodes;
use lib_friendly;
use lib_helper;
use lib_lang;
use lib_mam;
use lib_parser;
use lib_ports;
use lib_profile;
use lib_prontus;
use lib_tags;
use lib_tax;
use lib_urlf5;
use lib_users;
use lib_utils;
use lib_waitlock;
use prontus_auth;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# -------------

our %FORM = ();

main: {
    lib_utils::setUp();

    # Rescatar parametros recibidos
    glib_cgi_05::new();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');
    # valida el identificador de prontus
    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_prontus_id'));
    }

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # user check
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }
    if (!lib_profile::check_profile_access('art_publish')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    # Debe venir si o si el TS
    $FORM{'_ts'} = glib_cgi_05::param('_ts');
    if ($FORM{'_ts'} !~ /^\d{14}$/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_article'));
    }

    my $oldts = $FORM{'_ts'};

    # crea lock al xml del articulo original, para evitar que sea modificado mientras creamos la copia
    my $xml_path = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_ARTIC/".substr($oldts, 0, 8)."/xml/$oldts.xml";
    my $lock = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_LOCKS'}/$oldts.mutex";
    my ($status, $fh, $data) = lib_waitlock::lock_file($lock);
    if (!$status) {
        glib_html_03::print_json_result(0, lib_lang::get_message($fh). $data);
    }

    # Crear el nuevo TS
    my $newts = &generar_nuevo_ts();

    # Copia de XML, HTML y otros elementos con el nuevo TS (mmedia, archivos, etc)
    &copia_archivos($oldts, $newts);

    # libera xml de articulo original
    my $result;
    ($status, $result, $data) = lib_waitlock::unlock_file($lock, $fh);
    if (!$status) {
        glib_html_03::print_json_result(0, lib_lang::get_message($result). $data);
    }

    # asegura xml de nuevo articulo
    $xml_path = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_ARTIC/".substr($newts, 0, 8)."/xml/$newts.xml";
    $lock = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_LOCKS'}/$newts.mutex";
    ($status, $fh, $data) = lib_waitlock::lock_file($lock);
    if (!$status) {
        glib_html_03::print_json_result(0, lib_lang::get_message($fh). $data);
    }

    # Reemplazo dentro del XML ts, dejar sin ALTA y el titular con (copia) al final
    &editar_nuevo_artic($oldts, $newts);

    lib_tags::clear_tags_hash();

    # Insertar en BD y en los tags
    my $artic_obj = &actualizar_bd($newts, $xml_path, $lock, $fh);

    # Generar el HTML del nuevo articulo
    &generar_html($artic_obj);

    my $fullpath_artic = $artic_obj->get_fullpath_artic($artic_obj->{campos}->{'_plt'});

    ($status, $result, $data) = lib_waitlock::unlock_file($lock, $fh);
    if (!$status) {
        glib_html_03::print_json_result(0, lib_lang::get_message($result). $data);
    }

    # Regenerar el DAM
    lib_prontus::call_dam2save($fullpath_artic);

    # Ejecutar Post Procesos de artículo
    $artic_obj->exec_post_proceso_art($fullpath_artic, 1);

    # Borra cache de no publicados
    lib_ports::borrar_json_artic_pubs();

    # Regenerar taxonomía, tags y relacionados
    # NOTA: Esto por ahora no se hace ya que el artículo no tiene Alta

    # Si todo sale bien, se debe devolver el nuevo TS, el FILE y el FID

    my %hash = ('status' => '1',
        'msg' => '',
        'ts' => $newts);
    glib_html_03::print_json_result_hash(\%hash);
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# -------------
sub generar_nuevo_ts {
    my $ts = glib_hrfec_03::get_dtime_pack4();
    my $fechac = substr($ts, 0, 8);

    while (-f "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}/artic/$fechac/xml/$ts" . '.xml') {
        $ts = glib_hrfec_03::suma_segs($ts, 1);
        $fechac = substr($ts, 0, 8);
    }

    return $ts;
}

# --------------------------------------------------------------------------------------------------
# Saca una copia fisica de un articulo y lo copia en otro
sub copia_archivos {
    my ($oldts, $newts) = @_;

    my $oldfechac = substr($oldts, 0, 8);
    my $newfechac = substr($newts, 0, 8);

    my $dir_base = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_ARTIC;
    my $dir_base_mm = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_EXMEDIA;
    my $dir_base_asoc = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_ASOCFILE;

    # Se crean los nuevos directorios
    my $res = 1;
    glib_html_03::print_json_result(0, lib_lang::get_message('artic_error_creating_paths')) unless(glib_fildir_03::check_dir("$dir_base/$newfechac"));
    glib_html_03::print_json_result(0, lib_lang::get_message('artic_error_creating_paths')) unless(glib_fildir_03::check_dir("$dir_base/$newfechac/xml"));
    glib_html_03::print_json_result(0, lib_lang::get_message('artic_error_creating_paths')) unless(glib_fildir_03::check_dir("$dir_base/$newfechac$prontus_varglb::DIR_PAG"));
    glib_html_03::print_json_result(0, lib_lang::get_message('artic_error_creating_paths')) unless(glib_fildir_03::check_dir("$dir_base/$newfechac$prontus_varglb::DIR_IMAG"));
    glib_html_03::print_json_result(0, lib_lang::get_message('artic_error_creating_paths')) unless(glib_fildir_03::check_dir("$dir_base_asoc/$newfechac"));
    glib_html_03::print_json_result(0, lib_lang::get_message('artic_error_creating_paths')) unless(glib_fildir_03::check_dir("$dir_base_mm/$newfechac$prontus_varglb::DIR_MMEDIA"));
    glib_html_03::print_json_result(0, lib_lang::get_message('artic_error_creating_paths')) unless(glib_fildir_03::check_dir("$dir_base_mm/$newfechac$prontus_varglb::DIR_MMEDIA"));

    # Se copia el XML
    File::Copy::copy("$dir_base/$oldfechac/xml/$oldts.xml", "$dir_base/$newfechac/xml/$newts.xml");

    # Se copia el HTML y los relacionados manuales
    my @pags = glib_fildir_03::lee_dir("$dir_base/$oldfechac$prontus_varglb::DIR_PAG");
    foreach my $file (@pags) {
        if ($file =~ /^$oldts(.*?)$/) {
            my $newfile = $newts.$1;
            File::Copy::copy("$dir_base/$oldfechac$prontus_varglb::DIR_PAG/$file", "$dir_base/$newfechac$prontus_varglb::DIR_PAG/$newfile");
        }
    }

    # Los archivos adjuntos
    if(-d "$dir_base_asoc/$oldfechac/$oldts") {
        glib_fildir_03::check_dir("$dir_base_asoc/$newfechac/$newts");
        glib_fildir_03::copy_tree("$dir_base_asoc/$oldfechac", $oldts, "$dir_base_asoc/$newfechac", $newts);
        # Se renombran por si las moscas
        my @asoc = glib_fildir_03::lee_dir("$dir_base_asoc/$newfechac/$newts");
        foreach my $file (@asoc) {
            if ($file =~ /^(.*?)$oldts(.*?)$/) {
                my $newasoc = $1.$newts.$2;
                File::Copy::move("$dir_base_asoc/$newfechac/$newts/$file", "$dir_base_asoc/$newfechac/$newts/$newasoc");
            }
        }
    }

    # Se copian las imagenes
    my @imags = glib_fildir_03::lee_dir("$dir_base/$oldfechac$prontus_varglb::DIR_IMAG");
    foreach my $file (@imags) {
        if($file =~ /^(.*?)$oldts(\_*[a-zA-Z0-9\_\.\-]*?\.[a-zA-Z]+)$/) {
            my $newimage = $file;
            $newimage =~ s/$oldts/$newts/g;
            # lib_stdlog::print_err("$dir_base/$oldfechac$prontus_varglb::DIR_IMAG/$file", "$dir_base/$newfechac$prontus_varglb::DIR_IMAG/$newimage\n");
            File::Copy::copy("$dir_base/$oldfechac$prontus_varglb::DIR_IMAG/$file", "$dir_base/$newfechac$prontus_varglb::DIR_IMAG/$newimage");
        }
    }

    # Se copian los multimedia
    my @mmedia = glib_fildir_03::lee_dir("$dir_base_mm/$oldfechac$prontus_varglb::DIR_MMEDIA");
    foreach my $file (@mmedia) {
        if($file =~ /^(.*?)$oldts(\.\w+)$/) {
            my $newmmedia = $1.$newts.$2;
            File::Copy::copy("$dir_base_mm/$oldfechac$prontus_varglb::DIR_MMEDIA/$file", "$dir_base_mm/$newfechac$prontus_varglb::DIR_MMEDIA/$newmmedia");
        }
    }
    # Se copian los thumbs y asociados
    my @thumbs = glib_fildir_03::lee_dir("$dir_base_mm/$oldfechac$prontus_varglb::DIR_THUMBS");
    foreach my $file (@thumbs) {
        if($file =~ /^(.*?)$oldts(\.\w+)$/) {
            my $newmmedia = $file;
            $newmmedia =~ s/$oldts/$newts/g;
            File::Copy::copy("$dir_base_mm/$oldfechac$prontus_varglb::DIR_THUMBS/$file", "$dir_base_mm/$newfechac$prontus_varglb::DIR_THUMBS/$newmmedia");
        }
    }
};
# --------------------------------------------------------------------------------------------------
# Reemplazo dentro del XML ts, dejar sin ALTA y el titular con (copia) al final
sub editar_nuevo_artic {
    my ($oldts, $newts) = @_;

    my $oldfechac = substr($oldts, 0, 8);
    my $newfechac = substr($newts, 0, 8);

    my $filexml = $prontus_varglb::DIR_SERVER
            . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}
            . $prontus_varglb::DIR_ARTIC
            . "/$newfechac/xml/$newts.xml";

    my $buffer = glib_fildir_03::read_file($filexml);
    if($buffer eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('artic_error_cant_read_xml', $filexml));
    }

    # se actualiza el Titular
    my %campos_xml = lib_prontus::getCamposXml($buffer, '_txt_titular,_slug,_url');
    my $nuevo_tag = "<_txt_titular>\n<![CDATA[(Copia de) " . $campos_xml{'_txt_titular'}."]]>\n</_txt_titular>";
    $buffer =~ s/<_txt_titular>\s*.*?\s*<\/_txt_titular>/$nuevo_tag/s;

    # se actualiza el slug
    if ($campos_xml{'_slug'} ne '') {
        # para que el nuevo slug cumple las reglas definidas
        $campos_xml{'_slug'} = lib_prontus::ajusta_titular_friendly('copia-de-'.$campos_xml{'_slug'});
        $nuevo_tag = "<_slug>" . $campos_xml{'_slug'}."</_slug>";
        $buffer =~ s/<_slug>.*?<\/_slug>/$nuevo_tag/s;
    }

    if ($campos_xml{'_url'} ne '') {
        $buffer =~ s/<_url>.*?<\/_url>//s;
    }

    my $propietario = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'};
    $buffer =~ s/<_users_id>.*?<\/_users_id>/<_users_id>$propietario<\/_users_id>/s;

    my $autor = '';
    my ($res, $err_msg) = lib_users::load_user_data($propietario, 1);
        # si la carga falla no terminamos la cgi para que el usuario no pierda su trabajo
    if (!$res) {
        lib_stdlog::print_err("Error al cargar datos de usuario [$err_msg]\n");
    } else {
        $autor = $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$propietario}{'USERS_NOM'};
    }

    $buffer =~ s/<_autor>.*?<\/_autor>/<_autor>$autor<\/_autor>/s;

    # Se deja el articulo sin el alta
    $buffer =~ s/<_alta>.*?<\/_alta>/<_alta><\/_alta>/s;

    # Tentativamente se cambian TODAS las instancias de los TS
    # TODO: Analizar si realmente se debe hacer esto de manera tan brusca
    $buffer =~ s/$oldts/$newts/g;
    $buffer =~ s|/$oldfechac/|/$newfechac/|g;

    glib_fildir_03::write_file($filexml, $buffer);
}

# --------------------------------------------------------------------------------------------------
sub actualizar_bd {
    my ($newts, $xml_path, $lock, $fh) = @_;

    my $art_id = 0;
    my $hash_datos;

    # Conectar a BD
    my ($base, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (! ref($base)) {
        glib_html_03::print_json_result(0, $msg_err_bd);
    }

    my ($status, $result, $data) = lib_waitlock::unlock_file($lock, $fh);
    if (!$status) {
        glib_html_03::print_json_result(0, lib_lang::get_message($result). $data);
    }

    my $artic_obj = Artic->new(
        'prontus_id'         => $prontus_varglb::PRONTUS_ID,
        'public_server_name' => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
        'cpan_server_name'   => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
        'ts'                 => $newts,
        'campos'             => $hash_datos)
         || glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR));

    $artic_obj->{xml_data} = glib_fildir_03::read_file($artic_obj->{fullpath_xml});

    # calculamos desde el disco para obtener un dato preciso
    my ($disk_size, $imag_size, $asset_size, $media_size) = $artic_obj->get_disk_size();

    my ($s3_size, $s3_media_size, $s3_asset_size) = (0, 0, 0);

    my $total_size = $s3_size + $disk_size;
    $artic_obj->update_art_size($total_size, $disk_size, $imag_size, $asset_size, $media_size);
    $artic_obj->update_s3_size($s3_size, $s3_media_size, $s3_asset_size);

    $artic_obj->_flush_xml();

    $art_id = $artic_obj->art_insert_bd($base);

    if (!$art_id) {
        unlink $artic_obj->{fullpath_xml};
        glib_html_03::print_json_result(0, lib_lang::get_message('artic_error_cant_get_uid'));
    }

    $artic_obj->tags2bd($base, 1) || return $Artic::ERR;
    # guardamos los campos de multitag en la db
    $artic_obj->multitags2bd($base, 1) || return $Artic::ERR;

    lib_utils::write_log(lib_lang::get_message('global_copy_label'), lib_lang::get_message('artic_label'), lib_lang::get_interpolated_message('artic_copy_from_to', $FORM{'_ts'}, $newts), $prontus_varglb::USERS_USR);

    return $artic_obj;
}

# --------------------------------------------------------------------------------------------------
sub generar_html {
    my $artic_obj = $_[0];

    # Fuerza a que se lea el XML porque cuando se hizo el new, se setearon algunas vars pero no todas.
    %{$artic_obj->{xml_content}} = ();

    # Generar vista principal (a partir del xml)
    $artic_obj->generar_vista_art('')
            || glib_html_03::print_json_result(0, $Artic::ERR);

    # Generar vistas secundarias (a partir del xml)
    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        $artic_obj->generar_vista_art($mv)
                || glib_html_03::print_json_result(0, $Artic::ERR);
    }
}
