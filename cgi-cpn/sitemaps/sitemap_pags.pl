#!/usr/bin/perl

# -------------------------------COMENTARIO GLOBAL---------------
# SCRIPT.
# -----------
# sitemap_pags.pl

# ---------------------------------------------------------------
# UBICACION.
# -----------
# /cgi-cpn/

# ---------------------------------------------------------------
# PROPOSITO.
# -----------
# Genera Sitemap del sitio con las páginas más recientes

# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# via cron o consola
# $ARGV[0]: Document Root del Servidor. Ej:  /sites/prontus.cl/web
# $ARGV[1]: Nombre del prontus. Ej:  noticias

# ---------------------------------------------------------------
# ARCHIVOS DE SALIDA.
# ------------------------
# $prontus_varglb::DIR_SERVER.$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} .'/'. $lib_sitemap::XML_PAGS_INDEX
# $prontus_varglb::DIR_SERVER.$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $lib_sitemap::PATH_DIR .$lib_sitemap::XML_PAGS_NAME_TEMPLATE.".gz"

# ---------------------------------------------------------------
# Tablas.
# ------------------------
# BD: 'prontus_nots'. Tabla: 'ART'
# ---------------------------------------------------------------

# ---------------------------------------------------------------
# HISTORIAL DE VERSIONES.
# ---------------------------
# Revisar historial en la release

# ---------------------------------------------------------------
# TODO.
# ---------------------------
# Revisar ToDo en la release

# -------------------------------BEGIN SCRIPT--------------------
# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
use utf8;
use strict;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibsProntus = $Bin;
    unshift(@INC,$pathLibsProntus);
    $pathLibsProntus =~ s/\/[^\/]+\/?$//;
    unshift(@INC,$pathLibsProntus); # Para dejar disponibles las librerias de prontus
}

##libs##
use lib_stdlog;
lib_stdlog::set_stdlog($0, 51200);
use prontus_varglb;
prontus_varglb::init();

use DBI;
use File::Copy;
use IO::Compress::Gzip qw(gzip $GzipError) ;
use JSON;
use Time::Local;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_str_03;
use lib_bd;
use lib_lang;
use lib_maxrunning;
use lib_prontus;
use lib_sitemap;
use lib_urlf5;
use lib_utils;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# ---------------------------------------------------------------
my $DOCUMENT_ROOT;
my $PRONTUS_ID;
my $PROTOCOL;
my $ANIO_MES;
my $SEPARAR_SITEMAPS;

main:{
    lib_utils::setUp();
    $DOCUMENT_ROOT = $ARGV[0];
    $PRONTUS_ID = $ARGV[1];
    $ANIO_MES = $ARGV[2];

    if (scalar @ARGV < 2) {
        print lib_lang::get_message('global_insufficient_arguments');
        print "perl $0 <document_root> <prontus_id>\n";
        print "perl $0 <document_root> <prontus_id> <anio_mes>\n";
        print "anio_ mes: YYYYMM (202210)\n";
        exit;
    }

    if (lib_maxrunning::myselfRunningArgs() > 1) {
        print lib_lang::get_message('global_already_running'). "\n";
        exit;
    }

    $DOCUMENT_ROOT =~ s/\/$//g;
    if ($DOCUMENT_ROOT eq '' || $PRONTUS_ID eq '') {
        print lib_lang::get_message('sitemap_error_parameters');
        print "perl $0 <document_root> <prontus_id>\n";
        print "perl $0 <document_root> <prontus_id> <anio_mes>\n";
        print "anio_ mes: YYYYMM (202210)\n";
        exit;
    }

    if (!-d "$DOCUMENT_ROOT/$PRONTUS_ID") {
        print lib_lang::get_interpolated_message('sitemap_input_path_invalid', "[$DOCUMENT_ROOT/$PRONTUS_ID]");
        exit;
    }

    # Carga variables de configuracion de prontus.
    my $msg_load = lib_utils::load_config_by_id($PRONTUS_ID);
    if ($msg_load ne '') {
        print "Error: $msg_load\n";
        exit;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_PAGS'} eq 'NO') {
        print STDERR lib_lang::get_message('sitemap_pags_disabled');
        exit;
    }

    # Si no se han configurado FIDs a agrupar en sitemaps, terminamos.
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_ARTICULOS'} eq '') {
        print lib_lang::get_message('sitemap_error_no_arts'), "[SITEMAP_ARTICULOS]\n";
        exit;
    }

    # si está configurada la opción de separar sitemaps, debemos generar tres sets de archivos: uno
    # para sitemaps de URL, otro para imágenes, otro para videos.
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_PAGS_SEPARAR'}) {
        $SEPARAR_SITEMAPS = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_PAGS_SEPARAR'};
    }

    if ($ANIO_MES ne '' && $ANIO_MES !~ /^\d{6}$/) {
        print lib_lang::get_message('sitemap_anio_mes_info');
        print "Example: perl sitemap_pags.pl /var/www/prontus_next.cl/web prontus_noticias 202010\n";
        exit;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_PROTOCOLO_FRONTEND'} eq 'https'){
        $PROTOCOL = "https";
    } else {
        $PROTOCOL = "http";
    }

    my ($bd, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (!ref($bd)) {
        print STDERR $msg_err_bd, "\n";
        exit;
    }

    glib_fildir_03::check_dir($prontus_varglb::DIR_SERVER.$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $lib_sitemap::PATH_DIR );

    # generaremos el o los sitemaps a partir de estos templates.
    my @indexes = ($lib_sitemap::XML_PAGS_INDEX,);
    my @templates = ($lib_sitemap::XML_PAGS_NAME_TEMPLATE,);
    my @moldes = ($lib_sitemap::XML_PAGS_MOLDE2,);
    # Si se especifica generar sitemaps separados para imagenes y videos, agregamos estos a los respectivos arrays.
    if ($SEPARAR_SITEMAPS eq "SI") {
        push @templates, $lib_sitemap::XML_PAGS_NAME_TEMPLATE_IMAGE;
        push @templates, $lib_sitemap::XML_PAGS_NAME_TEMPLATE_VIDEO;

        push @indexes, $lib_sitemap::XML_PAGS_INDEX_IMAGE;
        push @indexes, $lib_sitemap::XML_PAGS_INDEX_VIDEO;

        push @moldes, $lib_sitemap::XML_PAGS_MOLDE2_IMAGE;
        push @moldes, $lib_sitemap::XML_PAGS_MOLDE2_VIDEO;
    }

    # los sitemaps se separan por meses y se recolectan en un index global.
    my @listaAniosMeses = ();
    if ($ANIO_MES) {
        push @listaAniosMeses, $ANIO_MES;
    } else {
        @listaAniosMeses = &getListaAniosMeses($bd);
    }
    my $maxIndexes = 500; # google acepta un máximo de 500 archivos de sitemap por index global.
    if (scalar @listaAniosMeses > $maxIndexes) {
        $#listaAniosMeses = $maxIndexes; # truncamos el array a ese máximo.
    }

    my $xml_port = &procesarPortadas($bd, $moldes[0]);
    my $agregarPorts = 0; # En la primera iteración adjuntamos las portadas.
    foreach my $anioMes (@listaAniosMeses) {
        foreach my $iter (0 .. $#templates) {
            my $template = $templates[$iter];
            my $molde = $moldes[$iter];
            my $xml_art = &procesarArticulos($bd, $anioMes, $molde);
            if ($agregarPorts == 0) {
                $xml_art = $xml_port . $xml_art;
                $agregarPorts = 1;
            }
            $xml_art =~ s/%%images%%//;
            $xml_art =~ s/%%videos%%//;
            if ($xml_art ne '') {
                &generarSiteMap($xml_art, $anioMes, $template);
            } else {
                &borrarSiteMap($anioMes, $template);
            }
        }
    }
    # iteramos de este modo para poder revisar a la vez los otros arrays.
    for my $iter (0 .. $#templates) {
        my @archivos_sitemap = &getAniosMesesConSitemap($templates[$iter]);
        # ahora generamos los archivos globales
        &generarIndex(\@archivos_sitemap, $templates[$iter], $lib_sitemap::XML_GLOBAL_MOLDE2, $indexes[$iter]);
    }
    }

# Devuelve un array con los años/meses de archivos sitemap existentes.
# Parámetros:
# - el template a usar.
# Retorna:
#   array ('yyyymm', 'yyyymm', 'yyyymm', ...)
sub getAniosMesesConSitemap {
    my $template = $_[0];
    my @files = glib_fildir_03::lee_dir($prontus_varglb::DIR_SERVER.$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $lib_sitemap::PATH_DIR);
    my @archivos_sitemap = ();
    my $path_tpl = "$template.gz";
    $path_tpl =~ s/%%anio_mes%%/\\d{6}/;
    foreach my $archivo (@files) {
        next if ($archivo !~ m/$path_tpl/);
        $archivo =~ m/(\d{6})/;
        push @archivos_sitemap, $1;
    }
    return @archivos_sitemap;
}

# ---------------------------------------------------------------
# Obtiene una lista con todos los años y meses que contienen artículos
# Parámetros:
#   referencia a conexión a db
# Retorna:
#   Array de strings: [aaaamm, aaaamm, aaaamm, aaaamm,...]
sub getListaAniosMeses {
    my $BD = $_[0];

    my $art_table = lib_utils::get_table('art');
    my $sql = "select distinct substring(art_id, 1, 6) from $art_table where art_alta = 1 and art_indexar = 1 order by art_id desc";
    my $anioMes;
    my $salida = glib_dbi_03::ejecutar_sql_bind($BD, $sql, \($anioMes));

    my @listaAniosMeses = ();
    while ($salida->fetch) {
        push @listaAniosMeses, $anioMes;
    }

    $salida->finish;

    return @listaAniosMeses;
}

# Procesa los artículos y genera un string con los nodos del
# xml asociado a las Portadas. Lee las portadas desde un arreglo
# validando su existencia.
# Nota: Las portadas ya no se procesan - AVP 2020-10-02
# Parámetros:
# - una referencia al objeto de conexión a base de datos.
# Retorna:
# - una string con los nodos.
sub procesarPortadas {
    my $BD = $_[0];
    my $molde = $_[1];
    my $fecha = lib_sitemap::getFecha();
    my $nomedic = lib_sitemap::getEdicVigente($DOCUMENT_ROOT, $PRONTUS_ID);
    my $xml_port = '';

    my %urlf5list;
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
        my %options = (
            'type'      => 'port'
        );
        my $urlf5list_ref = lib_urlf5::get_url_list($BD, \%options);
        %urlf5list = %{$urlf5list_ref};
    }

    my @portadas = split(/,/, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_PORTADAS'});
    foreach my $port (@portadas) {
        my $multiedicion = 0;
        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTI_EDICION'} eq 'NO') {
            $multiedicion = 0;
        } else {
            $multiedicion = 1;
            # buscamos si es portada  base
            foreach my $bport (@{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'BASE_PORTS'}}) {
                if ($port eq $bport) {
                    # portada no tiene multi edicion
                    $multiedicion = 0;
                    last;
                }
            }
        }

        my $portada;
        my $port_friendly;
        # si la portada tiene ediciones usamos la edicion vigente obtenida anteriormente
        if ($multiedicion) {
            $portada = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_EDIC/$nomedic/port/$port";

        } else {
            # si la portada no tiene ediciones usamos base
            $portada = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_EDIC/base/port/$port";
            if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
                if (exists $urlf5list{$portada}) {
                    $port_friendly = $urlf5list{$portada};
                }
            }

        }
        $xml_port = $xml_port . &crearNodoUrl($BD, '', $portada, $fecha, 'hourly', '1.0', $port_friendly, $molde);
    }
    return $xml_port;
}

# ---------------------------------------------------------------
# Procesa los artículos y genera un string con los nodos del
# xml asociado a los artículos. Lee los tipos de artículos válidos
# desde un arreglo y luego busca artículos que sean de dichos tipos
# en la Base de Datos. Tabla  ART.
#   Parámetros:
#   una referencia al objeto de conexión a base de datos.
#   string aaaamm
#   molde a usar para cada nodo.
#   Retorna: Un string con los nodos.
sub procesarArticulos {
    my ($BD, $anioMes, $molde) = @_;
    my ($art_dirfecha, $art_id, $art_fid, $art_ext, $fechap, $urlf5);
    my $xml_art = '';

    my @params;
    my $art_table = lib_utils::get_table('art');
    my $urlf5_table = lib_utils::get_table('urlf5');
    my $sql = "select art_dirfecha, art_id, art_tipoficha, art_extension, art_fechap, urlf5_url from $art_table";
    $sql .= " left join $urlf5_table on (art_id = urlf5_subtypeid)";

    # Para la Fecha de publicacion y control de Alta
    my $fechaHora = substr(glib_hrfec_03::get_dtime_pack4(), 0, 12);
    push(@params, $anioMes);
    push(@params, $fechaHora);
    my $sql2 =' (substring(art_dirfecha, 1, 6) = ?) and (art_fechaphorap <= ?) and (art_alta="1") and (art_indexar="1") ';

    # Para los filtros de Articulo
    my @sitemap_articulos_saved = split(/,/, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_ARTICULOS'});
    my $filtro_fichas = '';
    foreach my $ficha (@sitemap_articulos_saved) {
        push @params, $ficha;
        $filtro_fichas = $filtro_fichas . " or art_tipoficha = ? ";
    }
    $filtro_fichas =~ s/^ or //;
    $sql2 .= ' and (' . $filtro_fichas . ')' if ($filtro_fichas);

    # Para el control fecha
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CONTROL_FECHA'} eq 'SI') {
        push(@params, $fechaHora, $fechaHora);
        $sql2 .= ' and ( (art_fechaehorae >= ?) ';
        $sql2 .= ' or((art_fechaehorae < ?) and (art_soloportadas = "1")) )';
    }

    # Si realmente vienen filtros, se concatenan
    if ($sql2 ne '') {
        $sql = $sql . ' where ' . $sql2;
    }

    # Finalmente, el order by
    $sql = $sql . " order by art_fechap desc ";
    #~ print STDERR "SQL [$sql]\n";

    my $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($art_dirfecha, $art_id, $art_fid, $art_ext, $fechap, $urlf5));
    while ($salida->fetch) {
        my $art = '/'.$PRONTUS_ID . '/site/artic/'.$art_dirfecha.'/pags/'.$art_id.'.'.$art_ext;
        my $art_friendly;

        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
            # Arma friendly url
            my %artic_data = (
                'fid' => $art_fid,
                'url' => $urlf5,
                'ts' => $art_id,
                'prontus_id'  => $PRONTUS_ID,
                'mv' => '',
                'ext' => $art_ext
            );

            $art_friendly = lib_prontus::parse_filef("%%_fileurl%%", \%artic_data);
        }

        $xml_art .= &crearNodoUrl($BD, $art_id, $art, '', '', '0.5', $art_friendly, $molde);
    }
    $salida->finish;

    return $xml_art;
}

# Para un artículo, devuelve un bloque xml con la información de sus imágenes y videos desde la tabla asset.
# parámetros:
# 0) ref a BD
# 1) TS del artículo
# retorna:
# 0) hash con los bloques de xml de video e imagen separados.
sub buscarMultimedia {
    my ($BD, $ts) = @_;
    my $base_url = $PROTOCOL.'://'.$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'};

    my $art_table = lib_utils::get_table('art');
    my $asset_table = lib_utils::get_table('asset');
    my $sql = "select art_titu, art_baja, art_fechap, art_horap, art_fechae, art_horae, asset_file, asset_type, asset_search_foto as asset_thumbnail, asset_placement from $art_table left join $asset_table on art_id = asset_art_id";
    # para discriminar assets. Buscamos asset_file is null para no excluir artículos que puedan no tener nada.
    $sql .= ' where asset_art_id = ?';
    $sql .= ' and (asset_file is null or (asset_type in("foto", "video") and (asset_placement in ("fotofija_cuerpo", "fotofija_galeria_principal", "fotofija_sitemap", "video"))))';
    my @params = ($ts);
    my ($titular, $bajada, $fechac, $fechap, $horap, $fechae, $horae, $url_media, $tipo_media, $screenshot, $ubicacion);
    my $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($titular, $bajada, $fechap, $horap, $fechae, $horae, $url_media, $tipo_media, $screenshot, $ubicacion));

    $fechac = substr($ts, 0, 8);

    glib_str_03::correct_encode_utf8_string($titular);
    glib_str_03::correct_encode_utf8_string($bajada);

    my %xml_fragments = ('video'=>'', 'image'=>'');
    my ($fecha_pub, $fecha_exp);
    while ($salida->fetch) {
        next if ($url_media eq '' || $url_media eq 'NULL');
        my ($img_buffer, $vid_buffer);
        $fecha_pub = lib_sitemap::getFechaNews($fechap, $horap);
        if ($fechae ne '' && $fechae ne '99999999') {
            $fecha_exp = lib_sitemap::getFechaNews($fechae, $horae);
        } else {
            $fecha_exp = '';
        }
        if ($tipo_media eq 'foto') {
            $url_media =~ s/(foto_\d+)\_(.*)$/$1\/$2/si;
        }

        if ($tipo_media eq 'video') {
            $url_media = "$base_url/$prontus_varglb::PRONTUS_ID/site$prontus_varglb::DIR_EXMEDIA/$fechac$prontus_varglb::DIR_MMEDIA/$url_media";
            my $video_screenshot = $url_media;
            $video_screenshot =~ s/.mp4$/.jpg/;
            $video_screenshot =~ s|/mmedia/|/thumbs/|;
            # si la imagen en db está vacía, usamos el path a la screenshot generada por Prontus.
            if ($screenshot eq '') {
                $screenshot = $video_screenshot;
            }
            if ($bajada eq '') {
                $bajada = $titular;
            }
            $vid_buffer = $lib_sitemap::XML_GLOBAL_VIDEO;
            $vid_buffer =~ s/%%thumbnail%%/$screenshot/;
            $vid_buffer =~ s/%%title%%/<![CDATA[$titular]]>/;
            $vid_buffer =~ s/%%description%%/<![CDATA[$bajada]]>/;
            $vid_buffer =~ s/%%content_loc%%/$url_media/;
            $vid_buffer =~ s/%%publication_date%%/$fecha_pub/;
            if ($fecha_exp) {
                $vid_buffer =~ s/%%expiration_date%%/\n\t\t<video:expiration_date>$fecha_exp<\/video:expiration_date>/;
            } else {
                $vid_buffer =~ s/%%expiration_date%%//; # este dato no debe ir si no tiene fecha exp.
            }
            $vid_buffer =~ s/%%.*%%//g;
            $xml_fragments{'videos'} .= $vid_buffer;
        } elsif ($tipo_media eq 'foto') {
            $url_media = "$base_url/$prontus_varglb::PRONTUS_ID/site$prontus_varglb::DIR_ARTIC/$fechac$prontus_varglb::DIR_IMAG/$url_media";
            $img_buffer = $lib_sitemap::XML_GLOBAL_IMAGE;
            $img_buffer =~ s/%%loc%%/$url_media/;
            $img_buffer =~ s/%%title%%/<![CDATA[$titular]]>/;
            $img_buffer =~ s/%%.*%%//g;
            $xml_fragments{'images'} .= $img_buffer;
        }
    }
    return %xml_fragments;
}

# Crea un Nodo de portada o Artículo
#   0) ref a BD.
#   1) Timestamp del artículo
#   2) Ruta al archivo desde la raíz del sitio
#   3) Fecha de la última modificación
#   4) Frecuencia de actualización. Este dato no es considerado por Google: https://support.google.com/webmasters/answer/183668?ref_topic=4581190#sitemapformat
#   5) Prioridad dentro del sitio. Este dato no es considerado por Google
#   6) URL friendly
#   7) bloque template a usar.
# nota: las portadas ya no se generan.
# Retorna:
#   bloque XML
sub crearNodoUrl {
    my ($BD, $ts, $loc, $lastmod, $freq, $prior, $friendly, $molde) = (@_);
    my $xml_temp = '';
    if(-f $DOCUMENT_ROOT . $loc) {
        # En el caso que vengan vacios, se debe obtener desde el archivo
        $lastmod = lib_sitemap::getFechaArchivo($DOCUMENT_ROOT . $loc) unless($lastmod);
        # $freq = lib_sitemap::getFrecuencia($DOCUMENT_ROOT . $loc) unless($freq);
        if ($friendly && $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
            $loc = $friendly;
        }
        $loc = $PROTOCOL.'://'.$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'} . $loc;
        $xml_temp = $molde;
        $xml_temp =~ s/%%loc%%/$loc/;
        $xml_temp =~ s/%%lastmod%%/$lastmod/;
        my %fragmentos_img_video = &buscarMultimedia($BD, $ts);
        if (!$SEPARAR_SITEMAPS || $SEPARAR_SITEMAPS eq 'NO') { # un solo sitemap.
            $xml_temp =~ s/%%images%%/$fragmentos_img_video{'images'}/;
            $xml_temp =~ s/%%videos%%/$fragmentos_img_video{'videos'}/;
        } else {
            if ($molde =~ /%%images%%%%videos%%/) { # este sitemap solamente contiene el bloque de URL.
                $xml_temp =~ s/%%images%%%%videos%%//;
            } elsif ($molde =~ /%%images%%/) { # sitemap con las imagenes
                $xml_temp =~ s/%%images%%/$fragmentos_img_video{'images'}/;
            } elsif ($molde =~ /%%videos%%/) { # sitemap con los videos.
                $xml_temp =~ s/%%videos%%/$fragmentos_img_video{'videos'}/;
            }
        }

        # ahora integramos la URL. Si el sitemap está separado en global, video, imagenes, y no hay imágenes o video, descartamos este ítem de esos archivos según corresponda.
        if ($SEPARAR_SITEMAPS eq 'SI') {
            if ($molde =~ /%%images%%/ && $molde !~ /%%images%%%%videos%%/ && !$fragmentos_img_video{'images'}) { # sitemap con las imagenes
                $xml_temp =~ s/%%url%%.*%%\/url%%//s;
            } elsif ($molde =~ /%%videos%%/ && $molde !~ /%%images%%%%videos%%/ && !$fragmentos_img_video{'videos'}) { # sitemap con los videos.
                $xml_temp =~ s/%%url%%.*%%\/url%%//s;
            } else {
                $xml_temp =~ s/%%\/?url%%//g;
            }
        }
    }
    return $xml_temp;
}

# Escribe en disco el contenido del string entregado como
# parámetro. (Le agrega el inicio y el fin), dentro de un zip.
#   0) String con los nodos de portadas y artículos
#   1) el año y mes a procesar.
#   2) el template a usar como path.
sub generarSiteMap {
    my ($xml, $anioMes, $template) = @_;
    my $xml_total = $lib_sitemap::XML_PAGS_MOLDE1;
    $xml = lib_prontus::convert_typography_quotes($xml);
    $xml_total =~ s/%%content%%/$xml/;
    my $gzip_filename = $prontus_varglb::DIR_SERVER.$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $lib_sitemap::PATH_DIR .$template.".gz";
    $gzip_filename =~ s/%%anio_mes%%/$anioMes/;
    my $obj_zip = new IO::Compress::Gzip($gzip_filename) or die "Falló la compresion con gzip: $GzipError\n";
    # convierte texto de xml a octetos internos para no tener problemas de codificacion al comprimir
    # o sea se manejan como bytes binarios
    utf8::encode($xml_total);
    print $obj_zip $xml_total;
    close $obj_zip;

    return 1;

}
# borra el archivo de sitemap indicado
#   0) el año y mes a procesar.
#   1) el template a usar como path.
sub borrarSiteMap {
    my ($anioMes, $template) = @_;
    my $gzip_filename = $prontus_varglb::DIR_SERVER.$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $lib_sitemap::PATH_DIR .$template.".gz";
    $gzip_filename =~ s/%%anio_mes%%/$anioMes/;
    unlink $gzip_filename if (-f $gzip_filename);
}

# Genera un indice de sitemaps según
# https://support.google.com/webmasters/answer/75712?visit_id=637273939996212081-1472635633&rd=1
# Parámetros:
#   ref a array de meses generados
#   string con el nombre de template a usar.
#   string con el molde a usar.
#   string con el index a usar.
# Retorna: booleano.
sub generarIndex {
    my ($generados, $template, $molde, $index) = @_;
    my $xml_total = $lib_sitemap::XML_GLOBAL_MOLDE1;
    my $xml_nodo = $molde;

    my $path_gz_sitemap = $PROTOCOL.'://'.$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'} . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $lib_sitemap::PATH_DIR .$template.".gz";
    my $file_gz_sitemap = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $lib_sitemap::PATH_DIR .$template.".gz";

    my $xml = '';
    foreach my $anioMes (@$generados) {
        my $path_parcial = $path_gz_sitemap;
        $path_parcial =~ s/%%anio_mes%%/$anioMes/g;

        my $current_gz = $file_gz_sitemap;
        $current_gz =~ s/%%anio_mes%%/$anioMes/g;

        my $sitemap_parcial = $xml_nodo;
        $sitemap_parcial =~ s/%%loc%%/$path_parcial/;

        # aplica fecha de modificacion del sitemap
        my $lastmod = glib_hrfec_03::epochToISO8601((stat($current_gz))[9]);
        $sitemap_parcial =~ s/%%lastmod%%/$lastmod/;

        $xml .= $sitemap_parcial;
    }
    $xml_total =~ s/%%content%%/$xml/;

    my $path_xml_index = $prontus_varglb::DIR_SERVER.$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} .'/'. $index;
    glib_fildir_03::write_file($path_xml_index, $xml_total);
}
