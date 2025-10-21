#!/usr/bin/perl

# -------------------------------COMENTARIO GLOBAL---------------
# ---------------------------------------------------------------
# SCRIPT.
# -----------
# sitemap_news.pl

# ---------------------------------------------------------------
# UBICACION.
# -----------
# /cgi-cpn/

# ---------------------------------------------------------------
# PROPOSITO.
# -----------
# Genera Sitemap del sitio con las noticias más recientes

# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# via cron o consola
# $ARGV[0]: Document Root del Servidor. Ej:  /sites/prontus.cl/web
# $ARGV[1]: Ruta del prontus en el sitio. Ej:  noticias
# $ARGV[2]: (opcional) Nombre del sitio. Ej:  www.prontus.cl

# ---------------------------------------------------------------
# ARCHIVOS DE SALIDA.
# ------------------------
# $prontus_varglb::DIR_SERVER.$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . '/' .$lib_sitemap::XML_NEWS_INDEX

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
use JSON;
use Time::Local;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_str_03;
use lib_bd;
use lib_encodes;
use lib_lang;
use lib_maxrunning;
use lib_prontus;
use lib_sitemap;
use lib_utils;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# ---------------------------------------------------------------

my $DOCUMENT_ROOT;
my $PRONTUS_ID;
my $SITENAME;
my $PROTOCOL;

main:{
    lib_utils::setUp();
    $DOCUMENT_ROOT = $ARGV[0];
    $PRONTUS_ID = $ARGV[1];
    $SITENAME = $ARGV[2];

    if (scalar @ARGV < 2) {
        print lib_lang::get_message('global_insufficient_arguments');
        print "perl $0 <document_root> <prontus_id>\n";
        print "perl $0 <document_root> <prontus_id> <sitename>\n";
        exit;
    }

    if (lib_maxrunning::myselfRunningArgs() > 1) {
        print lib_lang::get_message('global_already_running'). "\n";
        exit;
    }

    if ($DOCUMENT_ROOT eq '' || $PRONTUS_ID eq '') {
        print lib_lang::get_message('sitemap_error_parameters');
        print "perl $0 <document_root> <prontus_id>\n";
        print "perl $0 <document_root> <prontus_id> <sitename>\n";
        exit;
    }

    if (!-d "$DOCUMENT_ROOT/$PRONTUS_ID") {
        print lib_lang::get_interpolated_message('sitemap_input_path_invalid', "[$DOCUMENT_ROOT/$PRONTUS_ID]");
        exit;
    }

    # Carga variables de configuracion de prontus.
    my $msg_load = lib_utils::load_config_by_id($PRONTUS_ID);
    if ($msg_load ne '') {
        print STDERR "$msg_load\n";
        exit;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS'} eq 'NO') {
        print STDERR lib_lang::get_message('sitemap_news_disabled');
        exit;
    }

    # Si no se han configurado FIDs a agrupar en sitemaps, terminamos.
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_ARTICULOS_NEWS'} eq '') {
        print lib_lang::get_message('sitemap_error_no_arts'), "[SITEMAP_ARTICULOS_NEWS]\n";
        exit;
    }

    $SITENAME = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_SITENAME'} unless($SITENAME);

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_PROTOCOLO_FRONTEND'} eq 'https'){
        $PROTOCOL= "https";
    } else {
        $PROTOCOL = "http";
    }

    # los campos se usan en minusculas
    $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_IMG_PORT'} = lc $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_IMG_PORT'};
    $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_CAPTION_PORT'} = lc $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_CAPTION_PORT'};
    $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_IMG_ART'} = lc $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_IMG_ART'};
    $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_CAPTION_ART'} = lc $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_CAPTION_ART'};

    my $xml_art = &procesarArticulos();
    # print STDERR "xml_art: $xml_art\n";

    if ($xml_art ne '') {
        &generarSiteMap($xml_art);
    }
    # print STDERR "Generación de sitemap_news termina correctamente\n";
};

# ---------------------------------------------------------------
# Procesa los artículos y genera un string con los nodos del
# xml asociado a los artículos. Lee los tipos de artículos válidos
# desde un arreglo y luego busca artículos que sean de dichos tipos
# en la Base de Datos. Tabla  ART.
#   Retorna: Un string con los nodos.
sub procesarArticulos {
    my ($art_titu, $art_dirfecha, $art_id, $art_fid, $art_ext, $secc, $tema, $stema, $art_fechaphorap, $urlf5);
    my $xml_art = '';
    my ($fechap, $horap);

    $lib_sitemap::offsetGMT = lib_sitemap::getOffsetGMT();

    # Generacion inicial de las paginas correspondientes a cada dia desde que hay noticias.
    my ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (!ref($BD)) {
        print STDERR $msg_err_bd, "\n";
        exit;
    }

    my $art_table = lib_utils::get_table('art');
    my $secc_table = lib_utils::get_table('secc');
    my $temas_table = lib_utils::get_table('temas');
    my $subtemas_table = lib_utils::get_table('subtemas');
    my $urlf5_table = lib_utils::get_table('urlf5');
    my $sql = "select art_titu, art_dirfecha, art_id, art_tipoficha, art_extension, art_fechap, art_horap, art_fechaphorap, urlf5_url, secc_nom, temas_nom, subtemas_nom from $art_table";
    $sql .= " left join $urlf5_table on (art_id = urlf5_subtypeid)";
    $sql .= " left join $secc_table on (secc_id = art_idsecc1)";
    $sql .= " left join $temas_table on (temas_id = art_idtemas1)";
    $sql .= " left join $subtemas_table on (subtemas_id = art_idsubtemas1)";

    my $sql2 = '';
    my @params = ();
    # Para la Fecha de publicacion
    my $fechahora = substr(glib_hrfec_03::get_dtime_pack4(), 0, 12);
    push @params, $fechahora;
    $sql2 = $sql2 .  " (art_fechaphorap <= ?)";

    # Para el control de Alta
    $sql2 = $sql2 . ' and (art_alta="1")';

    # Para los filtros de Articulo
    my $filtro_fichas;
    my @sitemap_articulos_news_saved = split(/,/, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_ARTICULOS_NEWS'});
    foreach my $ficha (@sitemap_articulos_news_saved) {
        push @params, $ficha;
        $filtro_fichas = $filtro_fichas . " or art_tipoficha= ?";
    }
    $filtro_fichas =~ s/^ or //;
    $sql2 = $sql2 . ' and (' . $filtro_fichas . ')' if ($filtro_fichas);

    # Para el control fecha
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CONTROL_FECHA'} eq 'SI') {
        push @params, $fechahora;
        push @params, $fechahora;
        $sql2 = $sql2 . " and ( (art_fechaehorae >= ?) ";
        $sql2 = $sql2 . " or((art_fechaehorae < ?) and (art_soloportadas = '1')) )";
    }

    # Si realmente vienen filtros, se concatenan
    if ($sql2 ne '') {
        $sql = $sql . ' where ' . $sql2;
    }

    # Se calcula un desfase de 1 hora y media a peticion de ALD
    my $desfase = lib_sitemap::getDesfaseHoras(0);
    if($desfase) {
        push @params, $desfase;
        $sql = $sql . " and art_fechaphorap <= ? ";
    }

    # Segun Google, se deben incluir notas de los últimos 2 dias
    my $maxhours = lib_sitemap::getMaxHoursLimit();
    if($maxhours) {
        push @params, $maxhours;
        $sql = $sql . " and art_fechaphorap >= ? ";
    }

    $sql = $sql . " order by art_fechaphorap desc limit ".$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NRO_MAX_NEWS'};
    # print STDERR "SQL [$sql]\n";

    my $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($art_titu, $art_dirfecha, $art_id, $art_fid, $art_ext, $fechap, $horap, $art_fechaphorap, $urlf5, $secc, $tema, $stema));
    my $counter = 1;
    while ($salida->fetch) {
        glib_str_03::correct_encode_utf8_string($art_titu);
        glib_str_03::correct_encode_utf8_string($secc);
        glib_str_03::correct_encode_utf8_string($tema);
        glib_str_03::correct_encode_utf8_string($stema);

        my $art = '/'.$PRONTUS_ID . '/site/artic/'.$art_dirfecha.'/pags/'.$art_id.'.'.$art_ext;
        my $keywords = lib_sitemap::getKeyWords($secc, $tema, $stema);
        my $pubdate = lib_sitemap::getFechaNews($fechap, $horap);
        my $titu = lib_prontus::saca_tags_rets($art_titu);
        $titu = lib_encodes::escape_xml($titu);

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

        # Para las imagenes de google news
        my $hashrefimages = &getDataImages($art_id);

        $xml_art = $xml_art . &crearNodoUrl($art, $titu, $keywords, $pubdate, $art_friendly, $hashrefimages);
        $counter++;
    };
    $salida->finish;
    return $xml_art;
}

# ---------------------------------------------------------------
# Obtiene la informacion necesaria para las imagenes
sub getDataImages {
    my $art_id = $_[0];

    my $hashrefimages = {};
    my $strToXml = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_IMG_PORT'},$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_CAPTION_PORT'},$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_IMG_ART'},$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_CAPTION_ART'}";
    $strToXml =~ s/,{2,}/,/g;
    $strToXml =~ s/^,//g;
    $strToXml =~ s/,$//g;

    $strToXml = $strToXml;
    # print "[$art_id] -> strToXml[$strToXml]\n";

    if($strToXml) {
        my $fechac = substr($art_id, 0, 8);
        my $pathxml = "$DOCUMENT_ROOT/$PRONTUS_ID/site/artic/$fechac/xml/$art_id.xml";

        if(-f $pathxml) {
            my $xmlbuffer = glib_fildir_03::read_file($pathxml);
            my %hashprontus = lib_prontus::getCamposXml($xmlbuffer, $strToXml);

            if($hashprontus{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_IMG_PORT'}}) {

                # print "NEWS_IMG_PORT[$hashprontus{$lib_sitemap::NEWS_IMG_PORT}]\n";

                $hashrefimages->{'img_port'} = $hashprontus{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_IMG_PORT'}};
                if($hashprontus{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_CAPTION_PORT'}}) {
                    $hashrefimages->{'caption_port'} = $hashprontus{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_CAPTION_PORT'}};
                }
            }
            if($hashprontus{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_IMG_ART'}}) {

                # print "NEWS_IMG_ART[$hashprontus{$lib_sitemap::SITEMAP_NEWS_IMG_ART}]\n";

                $hashrefimages->{'img_art'} = $hashprontus{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_IMG_ART'}};
                if($hashprontus{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_CAPTION_ART'}}) {
                    $hashrefimages->{'caption_art'} = $hashprontus{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_CAPTION_ART'}};
                }
            }
        }
    }
    return $hashrefimages;
}


# ---------------------------------------------------------------
# Crea un Nodo de portada o Artículo
#   0) Ruta al archivo desde la raíz del sitio
#   1) Titular del artículo
#   2) Keywords asociadas al artículo
#   3) Fecha de modificación del artículo
#   4) Friendly URL
#   5) Hashref a los datos de las imagenes
sub crearNodoUrl {
    my ($loc, $titu, $keywords, $pubdate, $art_friendly, $hashrefimages) = (@_);
    my $xml_temp;

    if (-f $DOCUMENT_ROOT . $loc) {
        $loc = $art_friendly if ($art_friendly);
        $loc = $PROTOCOL.'://'.$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'} . $loc;
        $xml_temp = $lib_sitemap::XML_NEWS_MOLDE2;
        $xml_temp =~ s/%%loc%%/$loc/;
        $xml_temp =~ s/%%titular%%/<![CDATA[$titu]]>/;
        $xml_temp =~ s/%%keywords%%/<![CDATA[$keywords]]>/;
        $xml_temp =~ s/%%pub_date%%/$pubdate/;
        $xml_temp =~ s/%%sitename%%/<![CDATA[$SITENAME]]>/g;

        $xml_temp = &parseImage($xml_temp, 'art', $hashrefimages->{'img_art'}, $hashrefimages->{'caption_art'});
        $xml_temp = &parseImage($xml_temp, 'port', $hashrefimages->{'img_port'}, $hashrefimages->{'caption_port'});
    };
    return $xml_temp;
}

# ---------------------------------------------------------------
sub parseImage {
    my ($xml_temp, $tag, $img, $caption) = @_;
    $caption = lib_encodes::escape_xml($caption);

    if ($img) {
        $img = $PROTOCOL."://$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'}$img" unless($img =~ /^$PROTOCOL?:/);
        if($xml_temp =~ /%%if_img_$tag%%(.*?)%%\/if_img_$tag%%/s) {
            my $minibuffer = $1;
            $minibuffer =~ s/%%img_$tag%%/$img/g;
            if($caption) {
                $minibuffer =~ s/%%if_caption%%(.*?)%%\/if_caption%%/$1/sg;
            } else {
                $minibuffer =~ s/%%if_caption%%(.*?)%%\/if_caption%%//sg;
            }
            $minibuffer =~ s/%%caption_$tag%%/<![CDATA[$caption]]>/g;
            $minibuffer =~ s/%%caption%%/<![CDATA[$caption]]>/g;

            $xml_temp =~ s/%%if_img_$tag%%(.*?)%%\/if_img_$tag%%/$minibuffer/sg;
        }
    } else {
        $xml_temp =~ s/%%if_img_$tag%%(.*?)%%\/if_img_$tag%%//sg;
    }

    return $xml_temp;
}
# ---------------------------------------------------------------
# Escribe en Disco el contenido del String entregado como
# parámetro. (Le agrega el inicio y el fin).
#   0) String con los nodos de portadas y artículos
sub generarSiteMap {
    my ($xml) = $_[0];
    my $xml_total = $lib_sitemap::XML_NEWS_MOLDE1;
    $xml_total =~ s/%%content%%/$xml/;
    my $path_xml = $prontus_varglb::DIR_SERVER.$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . '/' .$lib_sitemap::XML_NEWS_INDEX;

    glib_fildir_03::check_dir($prontus_varglb::DIR_SERVER.$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'});

    glib_fildir_03::write_file($path_xml, $xml_total);
}
