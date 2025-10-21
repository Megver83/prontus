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
# Presentar las opciones de configuración para sitemap
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Desde el web sin parametros o pasando por parametro el dir., relativo a la raiz del publicador, que se quiere examinar.
# ---------------------------------------------------------------

# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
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
use Session;
use URI::Escape;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_parser;
use lib_profile;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();

    # Rescatar parametros recibidos
    glib_cgi_05::new();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(1);
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('config')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
    }

    # Generar pagina final
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_conf_sitemap.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    # Se parsean variables
    $pagina =~ s/%%users_id%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}/g;

    # Se parsean las vars de configuracion.
    $pagina = &parseaVarsCfg($pagina);
    $pagina = &parseaVarsPort($pagina);
    $pagina = &parseaVarsSitemap($pagina);

    lib_utils::print_html($pagina);
}

sub parseaVarsCfg {
    my $pagina = $_[0];
    my ($loop, $buffer, $temp);

    # -sitemap.cfg.
    #
    #Lee fids desde SITEMAP_ARTICULOS en sitemap.cfg.
    #
    my @sitemap_articulos_saved = ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_ARTICULOS'});
    my @sitemap_articulos_news_saved = ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_ARTICULOS_NEWS'});

    # -art.cfg

    # Lee directorio de plantillas de artículo.
    my $dir_plt = $prontus_varglb::DIR_SERVER . '/' . $prontus_varglb::PRONTUS_ID . '/plantillas/artic/fecha/pags/';
    glib_fildir_03::check_dir($dir_plt);
    my @plts_listado = glib_fildir_03::lee_dir($dir_plt);

    $buffer = '';
    $pagina =~ /<!--LOOP_FID_ITEM-->(.*?)<!--\/LOOP_FID_ITEM-->/s;
    $loop = $1;

    my $cont = 1;
    my %fids_utilizados;
    my %hash_plantillas_helper; # usado para convertir un array de plantillas en hash y buscar fácilmente entre ellas.

    foreach my $fid (sort keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}}) {
        $temp = $loop;
        $temp =~ s/%%num%%/$cont/g;
        $temp =~ s/%%archivofid%%/$fid/g;
        $temp =~ s/%%nombrefid%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$fid}{'label'}/g;

        # Aca modificar si esta seleccionado o no para poner el sitemap.
        if ( grep( /$fid/, @sitemap_articulos_saved ) ) {
            $temp =~ s/%%contenido_checked%%/checked/g;
        } else {
            $temp =~ s/%%contenido_checked%%//g;
        }

        if ( grep( /$fid/, @sitemap_articulos_news_saved ) ) {
            $temp =~ s/%%news_contenido_checked%%/checked/g;
        } else {
            $temp =~ s/%%news_contenido_checked%%//g;
        }

        $fids_utilizados{$fid.'.html'} = 1;

        my $options_select = "";
        my %options_selected;
        my $num_options_selected = 0;
        $temp =~ s/%%plantillasfid%%/$options_select/g;

        # Paralelas.
        $options_select = "";
        $num_options_selected = 0;
        $buffer = $buffer . $temp;
        $cont++;
    }

    $pagina =~ s/<!--LOOP_FID_ITEM-->.*?<!--\/LOOP_FID_ITEM-->/$buffer/sg;

    return $pagina;
}

sub parseaVarsPort {
    my ($pagina2) = $_[0];
    my ($loop, $buffer, $temp);
    my @sitemap_portadas_saved = ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_PORTADAS'});

    $buffer = '';
    $pagina2 =~ /<!--LOOP_PORT_PLTS-->(.*?)<!--\/LOOP_PORT_PLTS-->/s;
    $loop = $1;

    my $portada_counter = 0;
    foreach my $port (sort keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}}) {
        next if ($port =~ /^\./);

        $temp = $loop;
        $temp =~ s/%%portada%%/$port/g;

        my $name = $port;
        $name = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$port}{'label'} if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$port}{'label'} ne '');
        $name = ($name);
        $temp =~ s/%%portada_nom%%/$name/g;
        $temp =~ s/%%numport%%/$portada_counter/g;

        if ( grep( /$port/, @sitemap_portadas_saved ) ) {
            $temp =~ s/%%portada_checked%%/checked/g;
        }

        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTI_EDICION'} eq 'SI')  {
            if (grep(/$port/, @{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'BASE_PORTS'}})) {
                $temp =~ s/%%portada_multi%%/NO/g;
            } else {
                ## multiedicion esta activado y la portada no está en baseports, por lo tanto
                ## activa multiedicion en sitemap.
                $temp =~ s/%%portada_multi%%/SI/g;
            }
        } else {
            $temp =~ s/%%portada_multi%%/NO/g;
        }

        $buffer = $buffer . $temp;
        $portada_counter++;
    }

    $pagina2 =~ s/<!--LOOP_PORT_PLTS-->.*?<!--\/LOOP_PORT_PLTS-->/$buffer/sg;

    return $pagina2;
};

sub parseaVarsSitemap {
    my $pagina = $_[0];

    my ($loop, $buffer);
    my $temp = $pagina;

    my $SITEMAP_NEWS_IMG_PORT =   $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_IMG_PORT'};
    my $SITEMAP_NEWS_IMG_ART =  $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_IMG_ART'};
    my $SITEMAP_NEWS_CAPTION_PORT =  $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_CAPTION_PORT'};
    my $SITEMAP_NEWS_CAPTION_ART =  $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS_CAPTION_ART'};
    my $SITEMAP_NRO_MAX_NEWS =    $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NRO_MAX_NEWS'};

    my $SITEMAP_SITENAME =   $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_SITENAME'};

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_PAGS'} eq 'SI') {
        $temp =~ s/%%sitemap_pags_si%%/ checked="checked"/g;
        $temp =~ s/%%sitemap_pags_no%%//g;
    } else {
        $temp =~ s/%%sitemap_pags_si%%//g;
        $temp =~ s/%%sitemap_pags_no%%/ checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_PAGS_SEPARAR'} eq 'SI') {
        $temp =~ s/%%sitemap_pags_separar_si%%/ checked="checked"/g;
        $temp =~ s/%%sitemap_pags_separar_no%%//g;
    } else {
        $temp =~ s/%%sitemap_pags_separar_si%%//g;
        $temp =~ s/%%sitemap_pags_separar_no%%/ checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SITEMAP_NEWS'} eq 'SI') {
        $temp =~ s/%%sitemap_news_si%%/ checked="checked"/g;
        $temp =~ s/%%sitemap_news_no%%//g;
    } else {
        $temp =~ s/%%sitemap_news_si%%//g;
        $temp =~ s/%%sitemap_news_no%%/ checked="checked"/g;
    }

    if ($SITEMAP_NEWS_IMG_PORT eq '') {
        $temp =~ s/%%sitemap_news_img_port%%//g;
    } else {
        $temp =~ s/%%sitemap_news_img_port%%/$SITEMAP_NEWS_IMG_PORT/g;
    }

    if ($SITEMAP_NEWS_IMG_ART eq '') {
        $temp =~ s/%%sitemap_news_img_art%%//g;
    } else {
        $temp =~ s/%%sitemap_news_img_art%%/$SITEMAP_NEWS_IMG_ART/g;
    }

    if ($SITEMAP_NEWS_CAPTION_PORT eq '') {
        $temp =~ s/%%sitemap_news_caption_port%%//g;
    } else {
        $temp =~ s/%%sitemap_news_caption_port%%/$SITEMAP_NEWS_CAPTION_PORT/g;
    }

    if ($SITEMAP_NEWS_CAPTION_ART eq '') {
        $temp =~ s/%%sitemap_news_caption_art%%//g;
    } else {
        $temp =~ s/%%sitemap_news_caption_art%%/$SITEMAP_NEWS_CAPTION_ART/g;
    }

    if ($SITEMAP_NRO_MAX_NEWS eq '') {
        $temp =~ s/%%sitemap_nro_max_news%%//g;
    } else {
        $temp =~ s/%%sitemap_nro_max_news%%/$SITEMAP_NRO_MAX_NEWS/g;
    }

    if ($SITEMAP_SITENAME eq '') {
        $temp =~ s/%%sitemap_sitename%%//g;
    } else {
        $temp =~ s/%%sitemap_sitename%%/$SITEMAP_SITENAME/g;
    }

    return $temp;
}
