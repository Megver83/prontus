#!/usr/bin/perl
use cPanelUserConfig;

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
# Armar y desplegar en el browser la ficha para editar o ingresar un Articulo.

# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
# No registra.
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# 1) Nuevo: /[cgi-cpn]/prontus_art_ficha.cgi?_prontus_id=[PRONTUS]
#
# 2) Editar /[cgi-cpn]/prontus_art_ficha.cgi?_ts=[TS]&_fid=[FID]&_prontus_id=[PRONTUS]
#
# ---------------------------------------------------------------
# PLANTILLAS HTML UTILIZADAS.
# ------------------------
# La plantilla de cada FID instalado.
# ---------------------------------------------------------------

# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
use strict;
use utf8;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibsProntus = $Bin;
    unshift(@INC, $pathLibsProntus);
    $pathLibsProntus = "$Bin/xcoding";
    unshift(@INC, $pathLibsProntus);
    $pathLibsProntus = "$Bin/multitag";
    unshift(@INC, $pathLibsProntus);
}

##libs##
use lib_stdlog;
lib_stdlog::set_stdlog($0, 51200);
use prontus_varglb;
prontus_varglb::init();

use Artic;
use DBI;
use File::Copy;
use JSON;
use POSIX;
use Session;
use URI::Escape;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_encodes;
use lib_fid;
use lib_helper;
use lib_lang;
use lib_parser;
use lib_profile;
use lib_prontus;
use lib_quota;
use lib_search;
use lib_tags;
use lib_tax;
use lib_thumb;
use lib_users;
use lib_utils;
use lib_xcoding;
use prontus_auth;
##/libs##

#use Data::Dumper;

# variables globales del script
our $BD = undef;
our %ID_SECCIONES = undef;
our %ID_TEMAS = undef;
our %ID_SUBTEMAS = undef;
our %FORM = undef;
our %TABLA_SECC = undef;
our %TABLA_TEMAS = undef;
our %TABLA_SUBTEMAS = undef;

# ---------------------------------------------------------------
# MAIN.
# -------------

main: {
    lib_utils::setUp();

    # Rescatar parametros recibidos.
    glib_cgi_05::new();

    $FORM{'_ts'}   = glib_cgi_05::param('_ts') || '';
    $FORM{'_fid'}  = glib_cgi_05::param('_fid') || '';

    $FORM{'_edic'} = glib_cgi_05::param('_edic');
    $FORM{'_port'} = glib_cgi_05::param('_port');
    $FORM{'_area'} = glib_cgi_05::param('_area');
    my $strict = glib_cgi_05::param('_strict') || 0;

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');
    # valida el identificador de prontus
    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message('global_invalid_prontus_id'));
    }

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(1);
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    my $art_asigned = scalar lib_helper::get_valid_art_types();
    if (!lib_profile::check_profile_access('art_publish') or $art_asigned == 0) {
        lib_prontus::redirect_home();
    }

    lib_xcoding::init();

    # Se lee el titular que habí­a antes, para no perderlo
    $FORM{'_txt_titular'} = lib_prontus::get_codetext_value(lib_prontus::get_minitext_value(glib_cgi_05::param('_txt_titular')));

    # Validar quota
    my $msg_err_quota = lib_quota::check_quota_suficiente();
    lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_err_quota, 1) if ($msg_err_quota);

    # Conectar a BD
    my $msg_err_bd;
    ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (! ref($BD)) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_err_bd);
    }

    # Carga la tablas de taxonomia
    %TABLA_SECC = lib_tax::carga_hash_seccion($BD);
    %TABLA_TEMAS = lib_tax::carga_hash_temas($BD);
    %TABLA_SUBTEMAS = lib_tax::carga_hash_subtemas($BD);

    # Artículo Nuevo
    my $pagina;
    if ($FORM{'_ts'} eq '') {
        my %art_tipos = lib_helper::get_valid_art_types();
        if (!defined($art_tipos{$FORM{'_fid'}})) {
            $FORM{'_fid'} = 0;
        }
        $FORM{'_fid'} = lib_fid::get_first_fid(\%art_tipos) if (!$FORM{'_fid'});

        my $path_ficha = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'} . "/fid/$FORM{'_fid'}.html";
        # Validar que exista el fid del tipo de articulo.
        if (!-f $path_ficha) {
            lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_interpolated_message("art_ficha_invalid_type", $FORM{'_fid'}));
        }
        $pagina = &carga_buffer_fid($path_ficha, lib_helper::can_have_view($FORM{'_fid'}));

        if ($FORM{'_fid'} && $strict) {
            # Restringe tipo de articulo a crear
            $pagina =~ s/%%_fid_label%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$FORM{'_fid'}}{'label'}/g;
            $pagina =~ s/%%_fid%%/$FORM{'_fid'}/g;
            $pagina =~ s/<!--FID-SELECT-->.*?<!--\/FID-SELECT-->//sg;
        }
        # Generar combo con tipos de articulos
        elsif ($pagina =~ /<!--FID-SELECT-->(.*?)<!--\/FID-SELECT-->/s) {
            my $combo_tipos = lib_prontus::generar_select_fids(\%art_tipos, $1, $FORM{'_fid'},);
            $pagina =~ s/<!--FID-SELECT-->.*?<!--\/FID-SELECT-->/$combo_tipos/sg;
            $pagina =~ s/<!--FID-INPUT-->.*?<!--\/FID-INPUT-->//sg;
        }

        # Cod html correspondiente a la combo de templates de articulos
        if ($pagina =~ /<!--PLT-SELECT-->(.*?)<!--\/PLT-SELECT-->/s) {
            my $combo_plantillas = &generar_combo_plantillas($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$FORM{'_fid'}}{'plt'}, '', $1);
            $pagina =~ s/<!--PLT-SELECT-->.*?<!--\/PLT-SELECT-->/$combo_plantillas/sg;
            $pagina =~ s/<!--PLT-INPUT-->.*?<!--\/PLT-INPUT-->//sg;
        }

        # Reemplazar marcas privadas
        # procesamiento de s3
        $pagina =~ s/%%_s3%%/0/g;

        $pagina =~ s/<!--INFO-GRAPH-->.*?<!--\/INFO-GRAPH-->//sg;

        # Para no perder el titular ingresado antes de cambiar el tipo de articulo
        $pagina =~ s/%%_saved_titular%%/$FORM{'_txt_titular'}/g;

        # Agrega el vtxt
        $pagina = &add_vtxt($pagina, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$FORM{'_fid'}}{'plt'}[0]);
        $pagina = &incluye_control_fecha($pagina);
        $pagina = &incluye_fotosfijas($pagina);
        $pagina = &incluye_asocfiles($pagina);
        $pagina = &incluye_multimedia($pagina);

        my $ts_default = glib_hrfec_03::get_dtime_pack4();
        my $fecha_default = substr($ts_default, 0, 8);
        my $hora_default = substr($ts_default, 8, 2).':'. substr($ts_default, 10, 2);
        $pagina =~ s/%%_fechap%%/$fecha_default/g;
        $pagina =~ s/%%_horap%%/$hora_default/g;

        $pagina =~ s/%%loop_fotos%%.*?%%\/loop_fotos%%//sg;
        $pagina =~ s/<!--VERMAS IMAGENES-->.*?<!--\/VERMAS IMAGENES-->//sg;
        $pagina =~ s/%%_size_total%%/0/g;

        for (my $i = 1 ; $i < 4 ; $i++) {
            $pagina =~ s/%%_tema$i%%/0/g;
            $pagina =~ s/%%_subtema$i%%/0/g;
        }

        $pagina =~ s/%%_file%%//g;

        # salidas paralelas
        $pagina =~ s/<!--LIST_PAGSPAR-->.*?<!--\/LIST_PAGSPAR-->//sg;

        # Alta control
        my $acceso_alta = lib_profile::check_profile_access('art_alta');
        if ($acceso_alta) {
            $pagina =~ s/<!--ALTA_HIDDEN-->.*?<!--\/ALTA_HIDDEN-->//sg;
            $pagina =~ s/%%_alta_check%%//g;
        } else {
            $pagina =~ s/%%_alta_check%%/ disabled/g;
            $pagina =~ s/<!--\/?ALTA_HIDDEN-->//g;
        }
        $pagina =~ s/%%_alta%%/0/g;

        # Indexar control, articulos nuevos siempre se indexan
        # usuario no tiene acceso a cambiar el stado de indexacion, valor se mantiene
        if (!lib_profile::check_profile_access('art_index')) {
            $pagina =~ s/<!--\/?INDEXAR_HIDDEN-->//g;
            $pagina =~ s/<!--INDEXAR_CHECK-->.*?<!--\/INDEXAR_CHECK-->//sg;
        }
        # si el fid es indexable se muestran las opciones al usuario
        elsif (&es_fid_indexable($FORM{'_fid'})) {
            $pagina =~ s/<!--\/?INDEXAR_CHECK-->//g;
            $pagina =~ s/<!--INDEXAR_HIDDEN-->.*?<!--\/INDEXAR_HIDDEN-->//sg;
            $pagina =~ s/%%_indexar_check%%/checked="checked"/g;
        }
        # se esconde la opcion para articulos que no estan incluidos en la configuracion de un buscador
        # se guardda valor 1 por defecto
        else {
            $pagina =~ s/<!--\/?INDEXAR_HIDDEN-->//g;
            $pagina =~ s/<!--INDEXAR_CHECK-->.*?<!--\/INDEXAR_CHECK-->//sg;
        }
        $pagina =~ s/%%_indexar_value%%/1/g;


        # Control para priorizar artículos en resultados de búsqueda elasticsearch.
        # para periodistas aparece disabled
        # artículos nuevos normalmente quedan desindexados.
        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_HABILITADO'} eq 'NO') {
            $pagina =~ s/<!--ELASTICSEARCH_HABILITADO-->.*?<!--\/ELASTICSEARCH_HABILITADO-->//sg;
        } else {
            $pagina =~ s/<!--\/?ELASTICSEARCH_HABILITADO-->//g;
        }

        if (!lib_profile::check_profile_access('art_index')) {
            $pagina =~ s/%%_priorizar_check%%/ disabled/g;
            $pagina =~ s/<!--\/?PRIORIZAR_HIDDEN-->//g;
        } else {
            $pagina =~ s/<!--PRIORIZAR_HIDDEN-->.*?<!--\/PRIORIZAR_HIDDEN-->//sg;
            $pagina =~ s/%%_priorizar_check%%//g;
        }
        $pagina =~ s/%%_priorizar%%/0/g;

        # solo portadas y publicar vistas, nuevo artic
        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CONTROL_FECHA'} eq 'SI') {
            $pagina =~ s/%%_soloportadas%%/ checked="checked"/g;
            $pagina =~ s/%%_publicarvistas%%/ checked="checked"/g;
        }

        # se parsea la publicacion directa
        $pagina =~ s/%%_direct_edic%%/$FORM{'_edic'}/;
        $pagina =~ s/%%_direct_port%%/$FORM{'_port'}/;
        $pagina =~ s/%%_direct_area%%/$FORM{'_area'}/;
        $pagina =~ s/%%_relac4fid%%/''/;

        # para artículos nuevos el posting a redes sociales está deshabilitado, ya que el TS y el artículo aún no existen.
        $pagina =~ s/%%_postear_a_facebook%%//;
        $pagina =~ s/%%_facebook_picture_wall%%//;
        $pagina =~ s/%%_postear_a_twitter%%//;
        $pagina =~ s/%%_twitter_picture_wall%%//;
        $pagina =~ s/%%_postear_a_youtube%%//;
    }

    # Modificar
    elsif ($FORM{'_ts'} && $FORM{'_ts'} =~ /^\d{14}/) {
        $pagina = &cargar_campos($FORM{'_ts'});
    } else {
        # ts no es valido
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_interpolated_message("art_ficha_invalid_article", $FORM{'_ts'}));
    }

    # Agregamos variables de config para SEO
    $pagina =~ s/%%_seo_name_titular%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_NAME_TITULAR'}/;
    $pagina =~ s/%%_seo_name_descripcion%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_NAME_DESCRIPCION'}/;
    $pagina =~ s/%%_seo_name_cuerpo%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_NAME_CUERPO'}/;
    $pagina =~ s/%%_seo_name_slug%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_NAME_SLUG'}/;

    $pagina =~ s/%%_seo_min_caracteres_titular%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MIN_CARACTERES_TITULAR'}/;
    $pagina =~ s/%%_seo_max_caracteres_titular%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MAX_CARACTERES_TITULAR'}/;
    $pagina =~ s/%%_seo_min_palabras_titular%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MIN_PALABRAS_TITULAR'}/;
    $pagina =~ s/%%_seo_max_palabras_titular%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MAX_PALABRAS_TITULAR'}/;

    $pagina =~ s/%%_seo_min_caracteres_descripcion%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MIN_CARACTERES_DESCRIPCION'}/;
    $pagina =~ s/%%_seo_max_caracteres_descripcion%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MAX_CARACTERES_DESCRIPCION'}/;
    $pagina =~ s/%%_seo_min_palabras_descripcion%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MIN_PALABRAS_DESCRIPCION'}/;
    $pagina =~ s/%%_seo_max_palabras_descripcion%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MAX_PALABRAS_DESCRIPCION'}/;

    $pagina =~ s/%%_seo_min_caracteres_cuerpo%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MIN_CARACTERES_CUERPO'}/;
    $pagina =~ s/%%_seo_max_caracteres_cuerpo%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MAX_CARACTERES_CUERPO'}/;
    $pagina =~ s/%%_seo_min_palabras_cuerpo%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MIN_PALABRAS_CUERPO'}/;
    $pagina =~ s/%%_seo_max_palabras_cuerpo%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MAX_PALABRAS_CUERPO'}/;

    $pagina =~ s/%%_seo_min_caracteres_slug%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MIN_CARACTERES_SLUG'}/;
    $pagina =~ s/%%_seo_max_caracteres_slug%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MAX_CARACTERES_SLUG'}/;

    # Ajustes comunes al fid despues de cargar datos de artículo o crear nuevo
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CAPTCHA_OBLIGATORIO'} eq 'SI') {
        $pagina =~ s|<!--CAPTCHA_OBLIGATORIO_NO-->.*?<!--/CAPTCHA_OBLIGATORIO_NO-->||s;
        $pagina =~ s|<!--/?CAPTCHA_OBLIGATORIO-->||g;
    } else {
        $pagina =~ s|<!--CAPTCHA_OBLIGATORIO-->.*?<!--/CAPTCHA_OBLIGATORIO-->||s;
        $pagina =~ s|<!--/?CAPTCHA_OBLIGATORIO_NO-->||g;
    }

    # Si el artículo no tiene vista, no mostrar los botones Ver ni Previsualizar
    if (!lib_helper::can_have_view($FORM{'_fid'})) {
        $pagina =~ s|%%_friendly\d%%.*?%%/_friendly\d%%||sg;
        $pagina =~ s|<!--ESCONDER_VER-->.*?<!--/ESCONDER_VER-->||s;
        $pagina =~ s|<!--ESCONDER_PREVIEW-->.*?<!--/ESCONDER_PREVIEW-->||s;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_APP'} ne 'SI') {
        $pagina =~ s|<!--SNP_APP-->.*?<!--/SNP_APP-->||s;
    }

    my $max_upload_size = (defined($ENV{'MAX_UPLOAD_SIZE'}) && $ENV{'MAX_UPLOAD_SIZE'})?$ENV{'MAX_UPLOAD_SIZE'}:0;
    $max_upload_size = lib_prontus::convert_dec_to_bytes($max_upload_size);
    $pagina =~ s/%%_max_upload_size%%/$max_upload_size/g;

    # Acciones comunes para el fid
    my $dir_fecha = substr($FORM{'_ts'}, 0, 8);
    $pagina =~ s/%%_dir_fecha%%/$dir_fecha/;

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXONOMIA_NIVELES'} > 0) {
        my $combo_tax = &carga_combostax();
        $pagina =~ s/%%_taxonomia%%/$combo_tax/;
    }

    my $epoch = glib_hrfec_03::get_epoch_from_ts($FORM{'_ts'});
    $pagina =~ s/%%_ts_epoch%%/$epoch/g;

    # Reemplaza TS, FECHAC, FECHACLONG, FECHACSHRT
    # paso 1 para que imprima "Nuevo"
    $pagina = lib_prontus::replace_tsdata($pagina, $FORM{'_ts'}, lib_lang::get_message('art_ficha_new_label') );

    # Borrar marcas sobrantes
    # si no se parseo el titular intentamos el titular anterior
    if ($FORM{'_txt_titular'} ne '') {
        $pagina =~ s/%%_txt_titular%%/$FORM{'_txt_titular'}/g;
    }
    # si aun no se parseo el titular, parseo algo de relleno
    my $placeholder = lib_lang::get_message('art_ficha_no_title'). ' ' . (time - $prontus_varglb::URL_NUMBER);
    $pagina =~ s/%%_txt_titular%%/$placeholder/g;

    # parsear SERVER_NAME
    $pagina =~ s/%%_server_name%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'}/g;
    $pagina =~ s/%%_frontend_protocol%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_PROTOCOLO_FRONTEND'}:\/\//g;

    # parsea ubic del cgi-bin ya que ahi esta la cgi de upload de fotos
    $pagina =~ s/%%_dir_cgi_public%%/$prontus_varglb::DIR_CGI_PUBLIC/g;
    # parsea ubic del cgi-cpan
    $pagina =~ s/%%_dir_cgi_cpan%%/$prontus_varglb::DIR_CGI_CPAN/g;

    if (keys(%{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}})) {
        $pagina =~ s/%%_multi_vista%%//g;
    } else {
        $pagina =~ s/%%_multi_vista%%/hidden/g;
    }
    my $friendly_ver = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'};
    if ($friendly_ver ne 'N') {
    # se parsea el numero de version de friendly urls en uso
        $pagina =~ s/%%_friendly_urls_ver%%/$friendly_ver/g;
        if (!exists $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_EXCLUDE_FID'}{$FORM{'_fid'}}) {
            $pagina =~ s/%%_has_friendly%%(.*?)%%\/_has_friendly%%/$1/sg;
        } else {
            $pagina =~ s/%%_has_friendly%%.*?%%\/_has_friendly%%//sg;
        }

        if ($friendly_ver eq '5') {
            if (!exists $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_EXCLUDE_FID'}{$FORM{'_fid'}}) {
                $pagina =~ s/%%_friendly5%%(.*?)%%\/_friendly5%%/$1/sg;
            } else {
                $pagina =~ s/%%_friendly5%%(.*?)%%\/_friendly5%%//sg;
            }
            my $max = $prontus_varglb::URL_MAX_LENGTH - 5;
            $pagina =~ s/%%_max_f5%%/$max/g;
        } else {
            $pagina =~ s/%%_friendly5%%(.*?)%%\/_friendly5%%//sg;
        }
    } else {
        $pagina =~ s/%%_friendly5%%.*?%%\/_friendly5%%//sg;
        $pagina =~ s/%%_has_friendly%%.*?%%\/_has_friendly%%//sg;
    }

    $pagina =~ s/%%vtxt_image_size_limit%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'VTXT_IMAGE_SIZE_LIMIT'}/g;

    $pagina = &parsea_menu($pagina);

    # posting a redes sociales
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FACEBOOK_POST'} eq 'SI' &&
        $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FB_APP_ID'} ne '' &&
        $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FB_APP_SECRET'} ne '' &&
        $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FB_ACCESS_TOKEN'} ne ''){
        $pagina =~ s/%%_postear_a_facebook%%/si/;
        $pagina =~ s/%%_facebook_picture_wall%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FB_PICTURE_WALL'}/;
    } else {
        $pagina =~ s/%%_facebook_post%%.*?%%\/_facebook_post%%//sg;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TWITTER_POST'} eq 'SI' &&
        $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TT_ID'} ne '' &&
        $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TT_CONSUMER_KEY'} ne '' &&
        $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TT_CONSUMER_SECRET'} ne '' &&
        $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TT_AUTH_TOKEN'} ne '' &&
        $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TT_AUTH_TOKEN_SECRET'} ne '') {
        $pagina =~ s/%%_postear_a_twitter%%/si/s;
        $pagina =~ s/%%_twitter_picture_wall%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TT_PICTURE_WALL'}/;
    } else {
        $pagina =~ s/%%_twitter_post%%.*?%%\/_twitter_post%%//sg;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_POST'} eq 'SI' &&
        $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_APPNAME'} ne '' &&
        $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_CLIENT_ID'} ne '' &&
        $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_CLIENT_SECRET'} ne '' &&
        $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_OAUTH_TOKEN'} ne '') {
        $pagina =~ s/%%_postear_a_youtube%%/si/s;
    } else {
        $pagina =~ s/%%_youtube_post%%.*?%%\/_youtube_post%%//sg;
    }

    # Mostrar u ocultar panel de análisis pagespeed de acuerdo a si el artículo está publicado
    # y si está habilitado el análisis SEO.
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_API_HABILITADO'} eq 'SI') {
        $pagina =~ s/<!--\/?PAGESPEED_HABILITADO-->//g;
    } else {
        $pagina =~ s/<!--PAGESPEED_HABILITADO-->.*?<!--\/PAGESPEED_HABILITADO-->//sg;
    }

    # Obtener listado de plantillas de cards para el VTXT.
	my $listaDirJson = "{}";
    my $vtxtPluginProntusCard = "";
    my $vtxtToolbarProntusCard = "";

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'VTXT_PRONTUS_CARDS'} eq 'SI') {
		$listaDirJson = &obtener_plts_prontus_cards();
        $pagina =~ s/%%if_prontuscard_enabled%%/1/g;
    } else {
        $pagina =~ s/%%if_prontuscard_enabled%%/0/g;
    }

    $pagina =~ s/%%_vtxt_cards_pltlist%%/$listaDirJson/s;

    # localización de textos de la plantilla
    $pagina = lib_utils::parser_language_function($pagina);

    # elimina marcas y tags no parseados
    $pagina =~ s/%%.+?%%//g;
    # restituye los %% escritos por el usuario al interior de los campos
    $pagina =~ s/&#37;&#37;/%%/g;

    # quita espacios al final de los tags y antes del incio de un tag
    $pagina =~ s/>[\x0a\x0d ]+</>\x0a</sg;

    lib_utils::print_html($pagina);
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# ---------------------------------------------------------------

# Reemplaza las marcas de campo fijas de la ficha de articulo.
# Luego detecta los nombres de los controles del formulario y para c/u busca su equivalente
# del tipo <!--name--><!--/name--> dentro de la pag. del articulo correspondiente y luego
# los reemplaza en la ficha del articulo.
# Retorna la ficha con todas las marcas reemplazadas.
sub obtener_plts_prontus_cards {
	my $cardsPltDir = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/plantillas/vtxt/cards";

	glib_fildir_03::check_dir($cardsPltDir);

	my @listaDir = glib_fildir_03::lee_dir($cardsPltDir);
	@listaDir = grep !/^\./, @listaDir;
	@listaDir = map { $_ =~ s/(.*?)\.\w+/$1/g; $_ } @listaDir;

    my @lista;
    my @listaFid;

    foreach my $item (@listaDir) {
        if (-f "$cardsPltDir/$item.html") {
            push @lista, $item;
        }

        if ($item eq $FORM{'_fid'} && -d "$cardsPltDir/$item") {
	        my @listaDirFid = glib_fildir_03::lee_dir("$cardsPltDir/$item");
            @listaDirFid = grep !/^\./, @listaDirFid;
            @listaDirFid = map { $_ =~ s/(.*?)\.\w+/$1/g; $_ } @listaDirFid;

            foreach my $item2 (@listaDirFid) {
                push @listaFid, "$item/$item2";
            }

        }
    }

    @listaDir = (@listaFid, @lista);

	my $listaDirJson = &JSON::encode_json(\@listaDir);

    return $listaDirJson;
}

sub cargar_campos {
    my $ts = $_[0];

    # Cargar artículo.
    my $artic_obj;
    unless($artic_obj = Artic->new('document_root'      => $prontus_varglb::DIR_SERVER,
                                   'prontus_id'         => $prontus_varglb::PRONTUS_ID,
                                   'public_server_name' => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
                                   'cpan_server_name'   => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
                                   'no_check_dirs'      => 1,
                                   'ts'                 => $ts)
        ){
        lib_stdlog::print_err("[$FORM{'ts'}][$prontus_varglb::PRONTUS_ID][error] ", lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR), "\n");
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR));
    }

    my %campos_xml = $artic_obj->get_xml_content();

    my $fid = $campos_xml{'_fid'};
    $FORM{'_fid'} = $fid;

    # chequea si usuario tiene acceso a este tipo de fid
    if (!lib_profile::check_profile_access('art_view_all')) {
        my %art_tipos = lib_helper::get_valid_art_types();
        if (!defined($art_tipos{$fid})) {
            lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_interpolated_message("art_ficha_insufficient_permission_edit", $fid));
        }
    }

    my $path_ficha = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'} . "/fid/$fid.html";

    # Validar tipo de articulo.
    if (!defined($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$fid}) || !-f $path_ficha) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_interpolated_message("art_ficha_article_corrupt", $fid));
    }

    # Cargar plantilla del FID
    my $pagina = &carga_buffer_fid($path_ficha, lib_helper::can_have_view($fid));

    # Generar combo con plantillas de articulos
    if ($pagina =~ m|<!--PLT-SELECT-->(.*?)<!--/PLT-SELECT-->|s) {
        my $combo_plantillas = &generar_combo_plantillas($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$fid}{'plt'}, $campos_xml{'_plt'}, $1);
        $pagina =~ s|<!--PLT-SELECT-->.*?<!--/PLT-SELECT-->|$combo_plantillas|sg;
        $pagina =~ s|<!--PLT-INPUT-->.*?<!--/PLT-INPUT-->||sg;
    }

    if (!$campos_xml{'_s3_size'}) {
        $pagina =~ s|<!--GRAPH-S3-->.*?<!--/GRAPH-S3-->||sg;
    }

    # Agrega el vtxt
    $pagina = &add_vtxt($pagina, $campos_xml{'_plt'});
    $pagina = &incluye_control_fecha($pagina);
    $pagina = &incluye_fotosfijas($pagina);
    $pagina = &incluye_asocfiles($pagina);
    $pagina = &incluye_multimedia($pagina);

    # Mostrar glosa de tipo de articulo
    $pagina =~ s/%%_fid_label%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$fid}{'label'}/g;
    $pagina =~ s|<!--FID-SELECT-->.*?<!--/FID-SELECT-->||sg;

    # Recupera los tags asignados a este articulo, los nombres ya vienen escapeados para html
    my $tags_for_fid = lib_tags::get_tags_for_fid($BD, $ts, $campos_xml{'_tags'});
    $pagina =~ s/%%_tags4fid%%/$tags_for_fid/g;

    # Recupera los relacionados asignados a este artículo, con los nombres listos para html
    my $relac_for_fid = '{}';
    if ($campos_xml{'_tax'} ne '') {
        $relac_for_fid = JSON::encode_json(lib_tax::get_relac_for_fid($BD, $campos_xml{'_tax'}));
        utf8::decode($relac_for_fid);
    }
    $pagina =~ s/%%_relac4fid%%/$relac_for_fid/g;

    $pagina = lib_prontus::replace_mtime($pagina, $artic_obj->{fullpath_xml}, $campos_xml{'_modtime'});

    my $marca_file = $artic_obj->get_rel_path_artic($campos_xml{'_plt'});
    $pagina =~ s/%%_file%%/$marca_file/g;

    # datos de fotos
    my (%fotos_controls, %fotos_hidden, %fotos_size);
    my $titular;    # se rescata mas abajo

    # se lee plantilla para banco de imagenes
    my $moldeBancoImg     = lib_utils::load_cpan_core_plt("fid/macro_banco_imagenes.html");
    my $moldeBancoImg2    = lib_utils::load_cpan_core_plt("fid/macro_banco_imagenes_noimg.html");

    # carga la plantilla de archivos adjuntos (multimedia, asocfile, htmlfile)
    my $plt_tmp    = lib_utils::load_cpan_core_plt("fid/file_attachments.html");
    my ($mmedia_plt, $asocfile_plt) = ('', '');
    if ($plt_tmp =~ m|<!--MULTIMEDIA-->(.*?)<!--/MULTIMEDIA-->|s){
        $mmedia_plt = $1;
    }

    if ($plt_tmp =~ m|<!--ASOCFILE-->(.*?)<!--/ASOCFILE-->|s){
        $asocfile_plt = $1;
    }

    # Parsear plantillas de correo para prontus form.
    if ($pagina =~ m|<!--FORM_MAIL_PLT-->(.*?)<!--/FORM_MAIL_PLT-->|) {
        my $form_mail_plt_options = '';
        my $form_mail_plt_path = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/plantillas/extra/form/email/$fid";
        # lib_stdlog::print_err("form_mail_plt_path[$form_mail_plt_path]\n");

        if (-d $form_mail_plt_path) {
            my $template_option = $1;
            my @pltfiles = glib_fildir_03::lee_dir($form_mail_plt_path);

            foreach my $pltfile (@pltfiles) {
                next if (substr($pltfile, 0, 1)  eq '.');
                my $tmp = $template_option;

                $tmp =~ s/%%_form_mail_plt%%/$pltfile/g;

                $form_mail_plt_options .= $tmp;
            }
        }
        $pagina =~ s|<!--FORM_MAIL_PLT-->.*?<!--/FORM_MAIL_PLT-->|$form_mail_plt_options|sg;
    }

    # alta control
    my $status = '';
    if (lib_profile::check_profile_access('art_alta')) {
        $pagina =~ s|<!--ALTA_HIDDEN-->.*?<!--/ALTA_HIDDEN-->||sg;
    } else {
        $pagina =~ s/%%_alta_value%%/$campos_xml{'_alta'}/g;
        $pagina =~ s|<!--/?ALTA_HIDDEN-->||g;
        $status = 'disabled="disabled"';
    }

    if ($campos_xml{'_alta'}) {
        $pagina =~ s/%%_alta_check%%/checked="checked" $status/g;
        $pagina =~ s/%%_alta%%/1/g;
    } else {
        $pagina =~ s/%%_alta%%/0/g;
        $pagina =~ s/%%_alta_check%%/$status/g;
        $pagina =~ s|<!--ESCONDER_VER-->.*?<!--/ESCONDER_VER-->||;
    }
    $pagina =~ s/%%_alta%%/$campos_xml{'_alta'}/g;

    # indexar control
    $status = '';
    if (!lib_profile::check_profile_access('art_index')) {
        $pagina =~ s/%%_indexar_value%%/$campos_xml{'_indexar'}/g;
        $pagina =~ s|<!--/?INDEXAR_HIDDEN-->||g;
        $status = 'disabled="disabled"';
    } elsif (! &es_fid_indexable($fid)) { # si el campo no es indexable se deshabilita y su valor queda en 0.
        $pagina =~ s/%%_indexar_value%%/0/g;
        $pagina =~ s|<!--/?INDEXAR_HIDDEN-->||g;
        $status = 'disabled="disabled"';
    } else {
        $pagina =~ s|<!--INDEXAR_HIDDEN-->.*?<!--/INDEXAR_HIDDEN-->||sg;
    }
    if ($campos_xml{'_indexar'}) {
        $pagina =~ s/%%_indexar_check%%/checked="checked" $status/g;
    } else {
        $pagina =~ s/%%_indexar_check%%/$status/g;
    }
    $pagina =~ s/%%_indexar%%/$campos_xml{'_indexar'}/g;

    # priorizar control
    $status = '';
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_HABILITADO'} eq 'NO') {
        $pagina =~ s|<!--ELASTICSEARCH_HABILITADO-->.*?<!--/ELASTICSEARCH_HABILITADO-->||sg;
    } else {
        $pagina =~ s|<!--/?ELASTICSEARCH_HABILITADO-->||g;
    }
    if (!lib_profile::check_profile_access('art_index')) {
        $pagina =~ s/%%_priorizar_value%%/$campos_xml{'_priorizar'}/g;
        $pagina =~ s|<!--/?PRIORIZAR_HIDDEN-->||g;
        $status = 'disabled="disabled"';
    } else {
        $pagina =~ s|<!--PRIORIZAR_HIDDEN-->.*?<!--/PRIORIZAR_HIDDEN-->||sg;
    }

    if ($campos_xml{'_priorizar'}) {
        $pagina =~ s/%%_priorizar_check%%/checked="checked" $status/g;
    } else {
        $pagina =~ s/%%_priorizar_check%%/$status/g;
    }
    $pagina =~ s/%%_priorizar%%/$campos_xml{'_priorizar'}/g;

    # opciones control fecha
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CONTROL_FECHA'} eq 'SI') {
        # solo portadas
        if ($campos_xml{'_soloportadas'}) {
            $pagina =~ s/%%_soloportadas%%/ checked="checked"/g;
        } else {
            $pagina =~ s/%%_soloportadas%%//g;
        }

        # publicar vistas
        if ($campos_xml{'_publicarvistas'}) {
            $pagina =~ s/%%_publicarvistas%%/ checked="checked"/g;
        } else {
            $pagina =~ s/%%_publicarvistas%%//g;
        }
    } else {
        $pagina =~ s/%%_soloportadas%%//g;
        $pagina =~ s/%%_publicarvistas%%//g;
    }

    for (my $i = 1; $i <= 3; $i++) {
        $ID_SECCIONES{"_seccion$i"} = $campos_xml{"_seccion$i"};
        $ID_TEMAS{"_tema$i"} = $campos_xml{"_tema$i"};
        $ID_SUBTEMAS{"_subtema$i"} = $campos_xml{"_subtema$i"};
    }

    # user_id del articulo va en un hidden en la ficha a continuacion del tag form.
    unless($campos_xml{'_users_id'}) {
        $campos_xml{'_users_id'} = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'};
    }
    $pagina =~ s/%%_users_id%%/$campos_xml{'_users_id'}/;

    my $tag_hidden_img = '';
    my $vtxt_image_size_limit = int($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'VTXT_IMAGE_SIZE_LIMIT'});
    foreach my $nom_campo (keys %campos_xml) {
        my $valor_campo = $campos_xml{$nom_campo};
        # lib_stdlog::print_err("nom_campo[$nom_campo] - valor_campo[$valor_campo]\n");

        my @temp = split(/_/, $nom_campo);
        my $tagtype = $temp[0]?$temp[0]: '_'. $temp[1];

        if ($tagtype eq 'rdo' or $tagtype eq 'chk') {
            $pagina =~ s/%%$nom_campo%%/$valor_campo/g;
            my $type = ($tagtype eq 'rdo')?'radio':'checkbox';
            $pagina = &procesar_obj_seleccion($pagina, $type, $nom_campo, $valor_campo);
        }
        elsif ($tagtype eq 'cmb') {
            $pagina =~ s/%%$nom_campo%%/$valor_campo/g;
            $pagina = &procesar_select($pagina, $nom_campo, $valor_campo);
        }
        elsif ($tagtype eq 'vtxt') {
            # para preservar entidades html
            $valor_campo = lib_prontus::escape_html_vtxt($valor_campo);
            # Enmascara para preservar %%
            $valor_campo =~ s/%%/&#37;&#37;/sg;
            $pagina =~ s/%%$nom_campo%%/$valor_campo/g;
        }
        elsif ($tagtype eq 'txt' or $tagtype eq '_txt') {
            # se guarda el titular original sin escapear para generar la friendly url correctamente
            $titular = $valor_campo if ($nom_campo eq '_txt_titular');

            my $valor_campo_original = $valor_campo;
            # Dentro del buffer se sustituyen los segmentos html por marcas del tipo %%HTML[1]%%
            # las que despues de los 'unformats' seran sustituidas por los contenidos reales.
            # para preservar entidades html
            $valor_campo = lib_prontus::escape_html_vtxt($valor_campo_original);

            # Enmascara para preservar %%
            $valor_campo =~ s/%%/&#37;&#37;/sg;
            $pagina =~ s/%%$nom_campo%%/$valor_campo/g;
        }

        # Rescatar Fotografias.
        elsif ($tagtype eq 'foto') {
            # Rescatar si foto es original
            if ($campos_xml{"_o$nom_campo"}) {
                $tag_hidden_img .= '<input type="hidden" name="' . "_o$nom_campo" . '" value="' . $campos_xml{"_o$nom_campo"}. "\" />\n";
            }

            # Rescatar tiempo de modificacion de foto
            if ($campos_xml{"_m$nom_campo"}) {
                $tag_hidden_img .= '<input type="hidden" name="' . "_m$nom_campo" . '" value="' . $campos_xml{"_m$nom_campo"}. "\" />\n";
            }

            # Rescatar anchos de fotos
            if ($campos_xml{"_w$nom_campo"}) {
                $tag_hidden_img .= '<input type="hidden" name="' . "_w$nom_campo" . '" value="' . $campos_xml{"_w$nom_campo"}. "\" />\n";
            }

            # Rescatar altos de fotos.
            if ($campos_xml{"_h$nom_campo"}) {
                $tag_hidden_img .= '<input type="hidden" name="' . "_h$nom_campo" . '" value="' . $campos_xml{"_h$nom_campo"}. "\" />\n";
            }

            # Rescatar tamaño de fotos.
            if ($campos_xml{"_b$nom_campo"}) {
                $tag_hidden_img .= '<input type="hidden" name="' . "_b$nom_campo" . '" value="' . $campos_xml{"_b$nom_campo"}. "\" />\n";
            }

            if ($campos_xml{"_nom$nom_campo"}) {
                my $nom_foto = $campos_xml{"_nom$nom_campo"};
                unless (defined($campos_xml{"_b$nom_campo"})) {
                    $campos_xml{"_b$nom_campo"} = -s $artic_obj->{dst_foto}  . "/$nom_foto";
                }

                my $kbytes_foto = glib_str_03::bytes2kb($campos_xml{"_b$nom_campo"});
                my $relpath_foto = $artic_obj->{path_base} . $prontus_varglb::DIR_IMAG . "/" . $nom_foto;
                my $path_friendly_foto = $relpath_foto;
                $path_friendly_foto =~ s/(.*\/foto_\d+)\_(.*)$/$1\/$2/;
                # Se parsean los campos principales
                my $bufferBancoImg = $moldeBancoImg;
                $bufferBancoImg =~ s/%%nom_campo%%/$nom_campo/g;
                $bufferBancoImg =~ s/%%nom_foto%%/$nom_foto/g;
                $bufferBancoImg =~ s/%%relpath_foto%%/$relpath_foto/g;
                $bufferBancoImg =~ s/%%path_friendly_foto%%/$path_friendly_foto/g;
                $bufferBancoImg =~ s/%%wfoto%%/$campos_xml{"_w$nom_campo"}/g;
                $bufferBancoImg =~ s/%%hfoto%%/$campos_xml{"_h$nom_campo"}/g;

                if ($vtxt_image_size_limit > 0 && $campos_xml{"_b$nom_campo"} > $vtxt_image_size_limit * 1024) {
                    $bufferBancoImg =~ s/%%size_limit_alert%%/size_limit_alert/g;
                    $bufferBancoImg =~ s/%%size_limit_alert_container%%/nextred/g;
                } else {
                    $bufferBancoImg =~ s/%%size_limit_alert%%//g;
                    $bufferBancoImg =~ s/%%size_limit_alert_container%%//g;
                }

                my $img_type = lib_thumb::get_imag_extension($relpath_foto);
                if (!lib_prontus::can_edit_img($img_type)) {
                    $bufferBancoImg =~ s/%%disable_edit%%/disabled/g;
                } else {
                    $bufferBancoImg =~ s/%%disable_edit%%//g;
                }

                # Para los campos hidden de las fotos que no se desplegaran
                my $bufferBancoImg2 = $moldeBancoImg2;
                $bufferBancoImg2 =~ s/%%nom_campo%%/$nom_campo/g;
                $bufferBancoImg2 =~ s/%%nom_foto%%/$nom_foto/g;
                $bufferBancoImg2 =~ s/%%relpath_foto%%/$relpath_foto/g;
                $bufferBancoImg2 =~ s/%%wfoto%%/$campos_xml{"_w$nom_campo"}/g;
                $bufferBancoImg2 =~ s/%%hfoto%%/$campos_xml{"_h$nom_campo"}/g;

                $nom_foto =~ /(.*?)\.(\w+)$/;
                my $nom_foto_wo_ext = $1;
                my $foto_ext = $2;

                $bufferBancoImg =~ s/%%nom_foto_wo_ext%%/$nom_foto_wo_ext/g;
                $bufferBancoImg =~ s/%%foto_ext%%/$foto_ext/g;
                $bufferBancoImg =~ s/%%tamano%%/$kbytes_foto/g;

                if ($artic_obj->{xml_data}=~ /$relpath_foto/i || $artic_obj->{xml_data}=~ /$path_friendly_foto/i) {
                    $bufferBancoImg =~ s|<!--FOTO_SIN_USAR-->.*?<!--/FOTO_SIN_USAR-->||s;
                }

                # Se guarda el loop
                $fotos_controls{$nom_campo} = $bufferBancoImg;
                $fotos_hidden{$nom_campo}   = $bufferBancoImg2;
            }
        }

        # Rescatar arch. multimedia
        elsif ($tagtype eq 'multimedia') {
            # buscamos solo tags multimedia_(video|audio)\d+$
            next if (index($temp[1], '.') > -1);

            unless($campos_xml{"$nom_campo.bytes"}) {
                $campos_xml{"$nom_campo.bytes"} = -s "$artic_obj->{dst_multimedia}/$valor_campo";
            }

            my $kbytes = glib_str_03::bytes2kb($campos_xml{"$nom_campo.bytes"});

            my $relpath_mm = $artic_obj->{path_multimedia} . "/$valor_campo";
            my $aux = $mmedia_plt;
            $aux =~ s/%%_valor_campo.bytes%%/$campos_xml{"$nom_campo.bytes"}/g;
            $aux =~ s/%%_tamano%%/$kbytes/g;
            $aux =~ s/%%_relpath_file%%/$relpath_mm/g;
            $aux =~ s/%%_nom_campo%%/$nom_campo/g;
            $aux =~ s/%%_valor_campo%%/$valor_campo/g;

            if ($campos_xml{"$nom_campo.total"}) {
                $aux =~ s/%%_valor_campo.total%%/$campos_xml{"$nom_campo.total"}/g;
            } else {
                my $media_size = 0;
                # buscamos todos los archivos multimedia.
                # multimedia: datos del video y thumbs
                my @file_list = glob ("$artic_obj->{dst_mm_thumbs}/$nom_campo$ts*");
                foreach my $file (@file_list) {
                    $media_size += -s $file;
                }

                # multimedia: videos y calidades
                @file_list = glob ("$artic_obj->{dst_multimedia}/$nom_campo$ts*");
                foreach my $file (@file_list) {
                    if (-d $file) {
                        my @subdir_file_list = glob ($file. '/*');
                        foreach my $sub_file (@subdir_file_list) {
                            $media_size += -s $sub_file;
                        }
                    } else {
                        $media_size += -s $file;
                    }
                }
                $aux =~ s/%%_valor_campo.total%%/$media_size/g;
                $campos_xml{"$nom_campo.total"} = $media_size;
            }

            if ($campos_xml{"$nom_campo.s3"}) {
                $aux =~ s/%%_valor_campo.s3%%/$campos_xml{"$nom_campo.s3"}/g;
            }

            my $subtype = substr($temp[1], 0, 5);
            if ($subtype eq 'video') {
                $aux =~ s/<!--AUDIO_ONLY-->.*<!--\/AUDIO_ONLY-->//sg;

                my ($width, $height, $vcodec, $acodec, $vbitrate, $abitrate, $fps, $duration);
                if ($campos_xml{"$nom_campo.vbitrate"}) {
                    $width = $campos_xml{"$nom_campo.width"};
                    $height = $campos_xml{"$nom_campo.height"};
                    $vcodec = $campos_xml{"$nom_campo.vcodec"};
                    $acodec = $campos_xml{"$nom_campo.acodec"};
                    $vbitrate = $campos_xml{"$nom_campo.vbitrate"};
                    $abitrate = $campos_xml{"$nom_campo.abitrate"};
                    $fps = $campos_xml{"$nom_campo.fps"};
                    $duration = $campos_xml{"$nom_campo.duration_hms"};
                } else {
                    ($width, $height, $vcodec, $acodec, $vbitrate, $abitrate, $fps, $duration) = lib_xcoding::get_info_media("$prontus_varglb::DIR_SERVER$relpath_mm");
                    $duration = lib_xcoding::format_time($duration);
                }

                my $resolucion = $width . "x" . $height;
                $aux =~ s/%%_duracion%%/$duration/g;
                $aux =~ s/%%_resolucion%%/$resolucion/g;
                $aux =~ s/%%_vbitrate%%/$vbitrate kb\/s/g;
                $aux =~ s/%%_abitrate%%/$abitrate kb\/s/g;
                $aux =~ s/%%_fps%%/$fps/g;
                $aux =~ s/%%_acodec%%/$acodec/g;
                $aux =~ s/%%_vcodec%%/$vcodec/g;
            } elsif ($subtype eq 'audio') {
                $aux =~ s/<!--VIDEO_ONLY-->.*<!--\/VIDEO_ONLY-->//sg;

                my ($width, $height, $vcodec, $acodec, $vbitrate, $abitrate, $fps, $duration);
                if ($campos_xml{"$nom_campo.abitrate"}) {
                    $acodec = $campos_xml{"$nom_campo.acodec"};
                    $abitrate = $campos_xml{"$nom_campo.abitrate"};
                    $duration = $campos_xml{"$nom_campo.duration_hms"};
                } else {
                    ($width, $height, $vcodec, $acodec, $vbitrate, $abitrate, $fps, $duration) = lib_xcoding::get_info_media("$prontus_varglb::DIR_SERVER$relpath_mm");
                    $duration = lib_xcoding::format_time($duration);
                }

                $aux =~ s/%%_duracion%%/$duration/g;
                $aux =~ s/%%_abitrate%%/$abitrate kb\/s/g;
                $aux =~ s/%%_acodec%%/$acodec/g;
            } else {
                $aux =~ s|<!--VIDEO_ONLY-->.*<!--/VIDEO_ONLY-->||sg;
                $aux =~ s|<!--AUDIO_ONLY-->.*<!--/AUDIO_ONLY-->||sg;
                $aux =~ s|<!--VER_MAS-->.*<!--/VER_MAS-->||sg;
            }

            $pagina =~ s/%%\Q$nom_campo\E%%/$aux/g;
        }

        # Rescatar arch. generico asociado
        elsif ($tagtype eq 'asocfile') {
            my $relpath_af =  $artic_obj->{path_asocfile} . "/$ts/$valor_campo";

            unless ($campos_xml{"$nom_campo.bytes"}) {
                $campos_xml{"$nom_campo.bytes"} = -s ($artic_obj->{dst_base_asoc} . "/$ts/$valor_campo");
            }
            my $kbytes = glib_str_03::bytes2kb($campos_xml{"$nom_campo.bytes"});
            my $aux = $asocfile_plt;
            $aux =~ s/%%_relpath_file%%/$relpath_af/g;
            $aux =~ s/%%_tamano%%/$kbytes/g;
            $aux =~ s/%%_nom_campo%%/$nom_campo/g;
            $aux =~ s/%%_valor_campo%%/$valor_campo/g;
            $aux =~ s/%%_valor_campo.bytes%%/$campos_xml{"$nom_campo.bytes"}/g;

            if ($campos_xml{"$nom_campo.s3"}) {
                $aux =~ s/%%_valor_campo.s3%%/$campos_xml{"$nom_campo.s3"}/g;
            }
            $pagina =~ s/%%\Q$nom_campo\E%%/$aux/g;
        }
        else {
            # es necesario escapearlos para que se carguen correctamente en el fid
            # y no rompan el html
            $valor_campo = lib_prontus::escape_html_vtxt($valor_campo);
            $pagina =~ s/%%$nom_campo%%/$valor_campo/g;
        }
    } # while
    # agrega tags hidden que necesitan las fotos
    $pagina =~ s/(<form[^>]+name=\"_mainFidForm\"[^>]+>)/$1\n$tag_hidden_img/;


    # Reemplaza fotos en el banco de imagenes
    my $nro_fotos_banco = 0;
    my ($loop_fotos_result, $hidden_fotos_result) = ('', '');
    # loop de fotos, solo ubicacion, el control ya esta armados
    foreach my $nom_campo (sort { $b cmp $a } keys %fotos_controls) {
        # $prontus_varglb::BANCO_IMG_MAX es constante global, no por prontus
        if ($nro_fotos_banco >= $prontus_varglb::BANCO_IMG_MAX) {
            $hidden_fotos_result .= $fotos_hidden{$nom_campo};
        } else {
            $loop_fotos_result .= $fotos_controls{$nom_campo};
        }
        $nro_fotos_banco++;
    }
    $pagina =~ s|%%loop_fotos%%|$loop_fotos_result|;
    $pagina =~ s/%%_hidden_fotos%%/$hidden_fotos_result/g;

    # Para el total de imagenes del banco de imagenes
    my $txt_total_fotos;
    $txt_total_fotos = lib_lang::get_interpolated_message("art_ficha_total_photos", $nro_fotos_banco) if ($nro_fotos_banco);
    $pagina =~ s/%%total_banco_imagenes%%/$txt_total_fotos/g;
    $pagina =~ s/%%nro_total_banco_imagenes%%/$nro_fotos_banco/g;

    # Para el mensaje de que faltan imagenes
    if ($nro_fotos_banco > $prontus_varglb::BANCO_IMG_MAX) {
        $pagina =~ s|<!--/?VERMAS IMAGENES-->||g;
    } else {
        $pagina =~ s|<!--VERMAS IMAGENES-->.*?<!--/VERMAS IMAGENES-->||sg;
    }

    my $size_total = lib_prontus::format_bin_bytes($campos_xml{'_total_size'});
    $pagina =~ s/%%_size_total%%/$size_total/g;

    # links a multivistas
    my $ext = lib_utils::get_file_extension($campos_xml{'_plt'});
    if (keys(%{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}})) {
        if ($pagina =~ m|<!--MULTIVISTAS-->(.*?)<!--/MULTIVISTAS-->|s) {
            my $template_mv = $1;
            my $list_mvs;
            my $fullpath_mv;

            foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
                my $iter = $template_mv;
                $fullpath_mv = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}/artic/".substr($FORM{'_ts'}, 0, 8)."$prontus_varglb::DIR_PAG-$mv/$FORM{'_ts'}.$ext";
                $iter =~ s/%%_multivista_nombre%%/$mv/g;
                $iter =~ s/%%_multivista_url%%/$fullpath_mv/g;
                $list_mvs .= $iter;
            }
            $pagina =~ s|<!--MULTIVISTAS-->.*?<!--/MULTIVISTAS-->|$list_mvs|sg;
        }
    } else {
        $pagina =~ s|<!--MULTIVISTAS-->.*?<!--/MULTIVISTAS-->||sg;
    }

    # links a vistas paralelas
    my $fullpath_pagspar = "$artic_obj->{dst_pagspar}/$artic_obj->{ts}_*";
    my @pagspar = glob($fullpath_pagspar);

    if (scalar @pagspar) {
        if ($pagina =~ m|<!--LIST_PAGSPAR-->(.+?)<!--/LIST_PAGSPAR-->|s) {
            my $template_pagspar = $1;
            my $list_pagspar;
            foreach my $pag_par (@pagspar) {
                my $iter = $template_pagspar;
                $pag_par =~ s/^$prontus_varglb::DIR_SERVER//sg;
                $iter =~ s/%%_pag_par%%/$pag_par/g;
                $list_pagspar .= $iter;
            }
            $pagina =~ s|<!--LIST_PAGSPAR-->.+?<!--/LIST_PAGSPAR-->|$list_pagspar|sg;
        }
    } else {
        $pagina =~ s|<!--LIST_PAGSPAR-->.*?<!--/LIST_PAGSPAR-->||sg;
    }

    # Arma friendly url
    my %artic_data = (
        'fid' => $campos_xml{'_fid'},
        'url' => $campos_xml{'_url'},
        'ts' => $artic_obj->{ts},
        'prontus_id'  => $artic_obj->{prontus_id},
        'mv' => '',
        'ext' => $ext
    );
    my $fileurl = lib_prontus::parse_filef('%%_fileurl%%', \%artic_data);

    $pagina =~ s/%%_fileurl%%/$fileurl/g;
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq 'N') {
        my $msg = lib_lang::get_message('global_friendly_url_disabled');
        $pagina =~ s/%%_fileurlinfo%%/$msg/g;
    } else {
        $pagina =~ s/%%_fileurlinfo%%/$fileurl/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USAR_PUBLIC_SERVER_NAME_VER_ARTIC'} eq 'SI') {
        my $protocolo = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_PROTOCOLO_FRONTEND'} . "://";
        my $server_name = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'};
        $pagina =~ s/%%_fileurl_abs%%/$protocolo$server_name$fileurl/g;
    } else {
        $pagina =~ s/%%_fileurl_abs%%/$fileurl/g;
    }

    $pagina = lib_prontus::parse_includes($pagina);
    return $pagina;
}

sub carga_combostax {
    my $tax_plt    = lib_utils::load_cpan_core_plt("fid/tax_combos.html");

    my ($lista, $combo_plt, $option_plt) = ('', '', '');
    # Cod html correspondiente a la combo de secciones
    if ($tax_plt =~ /<!--SELECT-->(.*?)<!--\/SELECT-->/s) {
        $combo_plt = $1;
    }
    if ($tax_plt =~ /<!--OPTION-->(.*?)<!--\/OPTION-->/s) {
        $option_plt = $1;
    }
    $tax_plt =~ s/<!--SELECT-->.*?<!--\/SELECT-->//s;

    # nivel 1 tax esta presente por la validacion anterior
    for (my $i = 1; $i < 4; $i++) {
        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXONOMIA_NIVELES'} < $i) {
            $tax_plt =~ s/<!--TAX_LVL_$i-->.*?<!--\/TAX_LVL_$i-->//s;
        } else {
            my $lista = '';
            foreach my $id_secc ( sort {$a <=> $b} (keys(%TABLA_SECC)) ) {
                next if ($id_secc eq '');
                # omite secciones que no se deben mostrar, excepto si
                # el artículo tiene esta seccion, para que se pueda mantener publicada
                next if ($TABLA_SECC{$id_secc}{'mostrar'} ne 1 && $ID_SECCIONES{'_seccion' . $i} ne $id_secc);
                my $option = $option_plt;
                $option =~ s/%%_option_value%%/$id_secc/g;
                $option =~ s/%%_label%%/$TABLA_SECC{$id_secc}{'nombre'}/g;
                $lista .= $option;
                if ($ID_SECCIONES{'_seccion' . $i} eq $id_secc) {
                    $lista =~ s/%%_selected%%/selected=\"selected\"/g;
                } else {
                    $lista =~ s/%%_selected%%//g;
                }
            }
            my $combo = $combo_plt;
            $combo =~ s/<!--OPTION-->.*?<!--\/OPTION-->/$lista/s;
            $combo =~ s/%%_n%%/$i/;
            $tax_plt =~ s/%%_seccion$i%%/$combo/;
        }
    }
    return $tax_plt;
}

# Generar combo de tipos de articulos, obteniendo la informacion desde
# el hash global definido en el arch. de configuracion.
# Retorna : Lista de seleccion con datos, lista para imprimirla.
sub generar_combo_seccion {
    my %art_tipos    = %{$_[0]};
    my $selected_fid = $_[1];
    my $plt          = $_[2];

    my $lista = '';
    if ($plt =~ /<!--FID-OPTION-->(.*?)<!--\/FID-OPTION-->/s) {
        my $option = $1;
        foreach my $tipo (sort keys %art_tipos) {
            $lista .= $option;
            $lista =~ s/%%_fid_option_value%%/$tipo/g;
            $lista =~ s/%%_fid_label%%/$art_tipos{$tipo}/g;
            if ($selected_fid eq $tipo) {
                $lista =~ s/%%_fid_selected%%/selected=\"selected\"/g;
            }
        }
        $plt =~ s/<!--FID-OPTION-->.*?<!--\/FID-OPTION-->/$lista/s;
        return $plt;
    } else {
        return '';
    }
}

# Generar combo de plantillas de articulos, obteniendo la informacion desde
# el hash global definido en el arch. de configuracion.
# Retorna : Lista de seleccion con datos, lista para imprimirla.
sub generar_combo_plantillas {
    my $art_plts     = $_[0];
    my $selected_plt = $_[1];
    my $plt          = $_[2];

    my $lista = '';
    if ($plt =~ /<!--PLT-OPTION-->(.*?)<!--\/PLT-OPTION-->/s) {
        my $option = $1;
        foreach my $item (@{$art_plts}) {
            $lista .= $option;
            $lista =~ s/%%_plt_option_value%%/$item/g;
            my $label = $item;
            $label =~ s/\..*//;
            $lista =~ s/%%_plt_label%%/$label/g;
            if ($selected_plt eq $item) {
                $lista =~ s/%%_plt_selected%%/selected=\"selected\"/g;
            } else {
                $lista =~ s/%%_fid_selected%%//g;
            }
        }
        $plt =~ s/<!--PLT-OPTION-->.*?<!--\/PLT-OPTION-->/$lista/s;
        return $plt;
    } else {
        return '';
    }
}

sub incluye_control_fecha {
    my $buffer = $_[0];
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CONTROL_FECHA'} ne 'SI') {
        $buffer =~ s/<!--CONTROL_FECHA-->.*?<!--\/CONTROL_FECHA-->//is;
    }
    return $buffer;
}

sub procesar_obj_seleccion {
    my ($pag, $tipo, $nom_campo, $valor_campo) = @_;

    my $pag_aux = $pag;
    while ($pag_aux =~ /(<input[^>]+type *= *['"]$tipo['"][^>]*>)/g) {
        my $tag = $1;
        my ($name, $value) = ('','');
        # ubica control con nombre correspondiente. y
        # chequea si el value corresponde.
        if ($tag =~ /name *= *['"]$nom_campo['"]/ && $tag =~ /value *= *['"]$valor_campo['"]/) {
            # Compone el tag.
            my $tag_original = $tag;
            $tag =~ s/(\/?>)$/ checked="checked" $1/;
            $pag =~ s/\Q$tag_original\E/$tag/;
        }
    }
    return $pag;
}

sub procesar_select {
    my ($pag, $nom_campo, $valor_campo) = @_;
    my $pag_aux     = $pag;
    while ($pag_aux =~ m|(<select[^>]+>.+?</select *>)|sg) {
        my $tag    = $1;
        # ubica control con nombre correspondiente.
        if ($tag =~ /name *= *['"]$nom_campo['"]/s) {
            my $tag_original = $tag;

            # remueve actual seleccionado en caso de haberlo.
            $tag =~ s/selected(="selected")?//s;

            # Posiciona en el option correspondiente
            $tag =~ s/value *= *["']$valor_campo["']/value="$valor_campo" selected="selected" /s;
            $pag =~ s/\Q$tag_original\E/$tag/s;
        }
    }
    return $pag;
}

# Analiza la plantilla del artículo y agrega los css y estilos encontrados
sub add_vtxt {
    my ($textpag, $tpl_artic) = @_;
    my $include4vtxt = $prontus_varglb::DIR_SERVER . $prontus_varglb::DIR_CORE . "/vtxt/include_common.html";
    $include4vtxt = glib_fildir_03::read_file($include4vtxt);

    # Lee la plantilla del artículo para distintas tareas
    my $path_tpl = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'} . $prontus_varglb::DIR_ARTIC . $prontus_varglb::DIR_FECHA . $prontus_varglb::DIR_PAG . "/$tpl_artic";
    my $buffer = glib_fildir_03::read_file($path_tpl);
    $buffer = lib_parser::parse_globals($buffer, '');
    # carga macros del articulo
    my $dir_macros_art = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}$prontus_varglb::DIR_ARTIC$prontus_varglb::DIR_FECHA$prontus_varglb::DIR_MACROS";
    # se hace utf8::encode y posteriormente utf8::decode, para aumentar la velocidad de procesamiento de las regexp
    utf8::encode($buffer);
    $buffer = lib_parser::add_macros($buffer, $dir_macros_art);
    utf8::decode($buffer);

    # Css por defecto que incluye prontus
    my $base_css = "$prontus_varglb::DIR_CORE/vtxt/editor/plugins/prontus_insert/css/content.min.css?%%_prontus_version_corta%%,$prontus_varglb::DIR_CORE/vtxt/editor/plugins/prontus_cards/css/style.css?%%_prontus_version_corta%%,$prontus_varglb::DIR_CORE/vtxt/editor/plugins/html_insert/css/content.min.css?%%_prontus_version_corta%%,$prontus_varglb::DIR_CORE/css/vtxt_extras.css?%%_prontus_version_corta%%";

    # Obtiene los path de css desde la plantilla del artículo
    my $path_css_artic = &get_css_artic($path_tpl, $buffer);

    # Obtiene los path de css desde los includes
    my $other_css_found = &get_css_in_includes($path_tpl, $buffer);
    if ($other_css_found) {
        $path_css_artic .= ',' if ($path_css_artic);
        $path_css_artic .= $other_css_found;
    }

    # carga  y procesa los css del articulo antes de agregar css base de prontus
    my $art_css = &load_css($path_css_artic);
    if ($path_css_artic) {
        $path_css_artic = "$base_css,$path_css_artic";
    } else {
        $path_css_artic = $base_css;
    }

    $include4vtxt =~ s/%%_path_css_artic%%/$path_css_artic/g;

    my $custom_estilos = &get_estilos_vtxt($art_css);
    $include4vtxt =~ s/%%_custom_estilos%%/$custom_estilos/g;

    my $custom_estilos_table = &get_custom_estilos($art_css, 'vtxt_table');
    $custom_estilos_table = '' if (!$custom_estilos_table);
    $include4vtxt =~ s/%%_custom_estilos_table%%/$custom_estilos_table/g;

    my $custom_estilos_tr = &get_custom_estilos($art_css, 'vtxt_tr');
    $custom_estilos_tr = '' if (!$custom_estilos_tr);
    $include4vtxt =~ s/%%_custom_estilos_tr%%/$custom_estilos_tr/g;

    my $custom_estilos_td = &get_custom_estilos($art_css, 'vtxt_td');
    $custom_estilos_td = '' if (!$custom_estilos_td);
    $include4vtxt =~ s/%%_custom_estilos_td%%/$custom_estilos_td/g;

    my $custom_estilos_img = &get_custom_estilos($art_css, 'vtxt_img');
    $custom_estilos_img = '' if (!$custom_estilos_img);
    $include4vtxt =~ s/%%_custom_estilos_img%%/$custom_estilos_img/g;

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORMATO_HTML_VTXT'} eq 'XHTML') {
        $include4vtxt =~ s/%%_formato_html_vtxt%%/xhtml/g;
    } else { # DTD HTML5, default.
        $include4vtxt =~ s/%%_formato_html_vtxt%%/html/g;
    }
    # elimina "," sobrantes
    $include4vtxt =~ s/},\]/}]/g;

    # parsea globales al final
    $include4vtxt = lib_parser::parse_globals($include4vtxt, '');

    ### Activar o desactivar corrector ortográfico :
    ##  Recordar que el php debe tener instalados los siguientes paquetes
    ##
    ##  php5-enchant php5-pspell
    ##
    ## Incluir diccionarios de sistema asi como tambien archivos huspell
    ## en prontus/cpan/vtxt/editor/plugins/spellchecker/dicts

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ENABLE_SPELL_CHECKER'} eq 'SI') {
        $include4vtxt =~ s/%%if_spellchecker_enabled%%/1/g;
    } else {
        $include4vtxt =~ s/%%if_spellchecker_enabled%%/0/g;
    }

    $textpag =~ s/%%_init_vtxt%%/$include4vtxt/;
    $textpag =~ s/%%_path_css_artic%%/$path_css_artic/g;

    return $textpag;
}

# Incluye html para fotos fijas en el fid
sub incluye_fotosfijas {
    my $textpag = $_[0];
    my $tpl_ff     = lib_utils::load_cpan_core_plt("fid/include_fotofija.html");
    my $textpag_aux = $textpag;
    while ($textpag_aux =~ /(%%fotofija_(\w+?)\((\d+) *\, *(\d+)\,? *(.*?)(, *(\d))?\)%%)/sg) {    # %%fotofija_art(w,h)%%
        # lib_stdlog::print_err("[$1][$2][$3][$4][$5]\n");
        my $full_match = $1;
        my $name       = $2;
        my $w          = $3;
        my $h          = $4;
        my $label      = (defined($5) && $5 ne '') ? $5 : $name;
        my $cuadrar    = (defined($7) && $7 ne '') ? 1 : 0;
        my $bloque_ff  = $tpl_ff;
        $bloque_ff =~ s/##name##/$name/g;
        $bloque_ff =~ s/##label##/$label/g;
        $bloque_ff =~ s/##w##/$w/g;
        $bloque_ff =~ s/##h##/$h/g;

        if ($cuadrar == 1) {
            $bloque_ff =~ s/##cuadrar_checked##/ checked="checked"/g;
        } else {
            $bloque_ff =~ s/##cuadrar_checked##//g;
        }

        $textpag   =~ s/\Q$full_match\E/$bloque_ff/igs;
    }

    return $textpag;
}

# procesa la página buscando marcas %%asocfile_*%% y %%ext_asocfile_*%%
# Incluye html para archivos adjuntos en el fid
sub incluye_asocfiles {
    my $textpag = $_[0];
    utf8::encode($textpag);

    # procesamos asocfiles extendidos primero:
    # %%asocfile_1(Texto asocfile)%%
    # <div>Custom HTML</div>
    # %%/asocfile_1%%
    my $tpl_ff = lib_utils::load_cpan_core_plt("fid/include_asocfile.html");
    utf8::encode($tpl_ff);
    my $textpag_aux = $textpag;
    # %%asocfile_1(Archivo asociado 1)%%
    #     <div class="col-md-1 number-list">1</div>
    #         <!-- /input-group -->
    #     </div>
    # %%/asocfile_1%%
    while ($textpag_aux =~ m|(%%asocfile_(\w+)\((.+?) *\)%%(.*)%%/asocfile_\2%%)|sg) {
        # lib_stdlog::print_err("[$1][$2][$3][$4][$5]\n");
        my $full_match  = $1;
        my $id          = $2;
        my $label       = $3;
        my $custom_html = $4;
        my $bloque_ff   = $tpl_ff;

        $label = $id if (!$label);

        $bloque_ff =~ s/##id##/$id/g;
        $bloque_ff =~ s/##label##/$label/g;
        $bloque_ff =~ s/##custom_html##/$custom_html/g;
        $bloque_ff =~ s|<!-- /?CUSTOM_HTML -->||g;
        $textpag   =~ s/\Q$full_match\E/$bloque_ff/gs;
    }

    $textpag_aux = $textpag;

    # ahora procesamos los ASOCFILE normales.
    # %%asocfile_1(label)%%
    while ($textpag_aux =~ /(%%asocfile_(\w+)\((.+?) *\)%%)/g) {
        # lib_stdlog::print_err("[$1][$2][$3][$4][$5]\n");
        my $full_match = $1;
        my $id       = $2;
        my $label       = $3;
        my $bloque_ff  = $tpl_ff;

        $label = $id if (!$label);

        $bloque_ff =~ s/##id##/$id/g;
        $bloque_ff =~ s/##label##/$label/g;
        $bloque_ff =~ s|<!-- CUSTOM_HTML -->.*<!-- /CUSTOM_HTML -->||sg;
        $textpag   =~ s/\Q$full_match\E/$bloque_ff/gs;
    }
    utf8::decode($textpag);

    return $textpag;
}

# Incluye html para contenido multimedia  en el fid
sub incluye_multimedia {
    my $textpag = $_[0];
    my $tpl_ff     = lib_utils::load_cpan_core_plt("fid/include_multimedia.html");
    my $textpag_aux = $textpag;
    # %%multimedia_video1(label)%%
    while ($textpag_aux =~ /(%%multimedia_([a-zA-z]+)(\d+)\((.+?) *\)%%)/g) {
        # lib_stdlog::print_err("[$1][$2][$3][$4][$5]\n");
        my $full_match = $1;
        my $id       = "$2$3";
        my $type     = lc($2);
        my $label    = $4;
        my $bloque_ff  = $tpl_ff;

        $label = $id if (!$label);
        if ($type eq 'video') {
            $bloque_ff =~ s|<!--AUDIO-->.*<!--/AUDIO-->||sg;
            $bloque_ff =~ s|<!--/?VIDEO-->||g;
        }
        if ($type eq 'audio') {
            $bloque_ff =~ s|<!--VIDEO-->.*?<!--/VIDEO-->||sg;
            $bloque_ff =~ s|<!--/?AUDIO-->||g;
        }
        $bloque_ff =~ s|<!--AUDIO-->.*<!--/AUDIO-->||sg;
        $bloque_ff =~ s|<!--VIDEO-->.*<!--/VIDEO-->||sg;

        $bloque_ff =~ s/##id##/$id/g;
        $bloque_ff =~ s/##type##/$type/g;
        $bloque_ff =~ s/##label##/$label/g;
        $textpag   =~ s/\Q$full_match\E/$bloque_ff/gs;
    }
    return $textpag;
}

sub parsea_menu {
    my $buffer = $_[0];
    my $x = 0;
    my $tpl_menu            = lib_utils::load_cpan_core_plt("fid/prontus_fid_menu.html");
    my $tpl_menu_single     = lib_utils::load_cpan_core_plt("fid/prontus_fid_menu_single.html");
    my $tpl_menu_submenu    = lib_utils::load_cpan_core_plt("fid/prontus_fid_menu_submenu.html");

    if ($buffer =~ m|(%%menu%%(.*?)%%/menu%%)|sg) {
        my $full = $1;
        my $menu = $2;
        my $x = 1;
        my ($output, $params, $item, $name, $tab, $loop);
        my ($soutput, $sparams, $sname, $stab);

        while ($menu =~ m#%%item\(([^%]+)\)%%(%%/item%%|\s*(%%subitem.+?)%%/item%%)?#sg) {
            $params = $1;
            $item = $3;
            ($name, $tab) = split ',', $params;

            $name =~ s/\s+$//sg;
            $name =~ s/^\s+//sg;
            $tab =~ s/\s+//sg;

            if ($item eq '') {
                my $tmp_single = $tpl_menu_single;

                $tmp_single =~ s/%%tab%%/$tab/sg;
                $tmp_single =~ s/%%name%%/$name/sg;
                $output .= $tmp_single;
            } else {
                # submenu
                my $tmp_submenu = $tpl_menu_submenu;
                $tmp_submenu =~ s/%%main_name%%/$name/sg;
                $tmp_submenu =~ s/%%main_id%%/$x/sg;

                $tmp_submenu =~ m|%%loop_submenu%%(.+?)%%/loop_submenu%%|s;
                $loop = $1;
                $soutput = '';

                while ($item =~ m|%%subitem\(([^)]+)\)%%(%%/subitem%%)?|sg) {
                    $sparams = $1;
                    ($sname, $stab) = split ',', $sparams;

                    $sname =~ s/\s+$//sg;
                    $sname =~ s/^\s+//sg;
                    $stab =~ s/\s+//sg;

                    my $tmp_loop = $loop;
                    $tmp_loop =~ s/%%id_submenu%%/$stab/sg;
                    $tmp_loop =~ s/%%rotulo_submenu%%/$sname/sg;

                    $soutput .= $tmp_loop;
                }

                $tmp_submenu =~ s|%%loop_submenu%%.*?%%/loop_submenu%%|$soutput|sg;
                $output .= $tmp_submenu;

                $x++;
            }
        }

        my $tmp_menu = $tpl_menu;

        $tmp_menu =~ s/%%prontus_menu%%/$output/g;
        $buffer =~ s|%%menu%%.*?%%/menu%%|$tmp_menu|sg;
    }

    return $buffer;
}

# carga en un buffer todos los los .css detectados.
sub load_css {
    my $lista_css = $_[0];                     # p ej.: /prontus_dev/css/articulo.css,/prontus_dev/css/global.css
    my @css       = split(/\,/, $lista_css);
    my $estilos = '';
    # Primero rescatar los segmentos marcados dentro de los .css
    foreach my $k (@css) {
        $k =~ s/\,//g;
        $k =~ s/\?\S+//g;

        next if (!$k);
        next if ($k =~ /^http/);
        next if ($k =~ /^\/\//);

        my $buf = glib_fildir_03::read_file("$prontus_varglb::DIR_SERVER$k");
        $estilos .= "\n$buf";
    }
    return lib_parser::ajusta_crlf($estilos);
}

# Obtiene todos los estilos que aparezcan marcados entre /*<tipo>*/ y /*/<tipo>*/ o similar
# en todos los .css detectados.
sub get_custom_estilos {
    my $buffer_css = $_[0];
    my $tipo = $_[1];
    my $estilos;

    # Primero rescatar los segmentos marcados dentro de los .css
    while ($buffer_css =~ m|/\*$tipo\*/(.+?)/\*/$tipo\*/|igs) {
        $estilos .= "\n$1";
    }

    # Segundo, disponerlos a la manera requerida por tinymce
    # formato: https://www.tiny.cloud/docs/general-configuration-guide/filter-content/#stylemerging
    # https://www.tiny.cloud/docs/plugins/table/#table_class_list
    # https://www.tiny.cloud/docs/plugins/table/#table_cell_class_list
    # https://www.tiny.cloud/docs/plugins/table/#table_row_class_list
    # https://www.tiny.cloud/docs/plugins/image/#image_class_list
    my $plt_estilos_vtxt = "{ title: '%%nom_estilo%%', value: '%%nom_estilo%%'},";

    my $estilos_vtxt;
    my %estilos_incluidos;
    while ($estilos =~ /(\w+[\w\-]*?)[ \n]*?(\/\*.*?\*\/)?[ \n]*?\{/isg) {
        my $nom_estilo = $1;
        if (!exists $estilos_incluidos{$nom_estilo}) {    # para evitar incluir nombres de estilos que se puedan repetir
            # lib_stdlog::print_err("nom_estilo[$nom_estilo]\n");
            my $estilo_vtxt = $plt_estilos_vtxt;
            $estilo_vtxt =~ s/%%nom_estilo%%/$nom_estilo/g;
            $estilos_vtxt .= $estilo_vtxt;
            $estilos_incluidos{$nom_estilo} = 1;
        }
    }
    $estilos_vtxt =~ s/\,$//;
    return $estilos_vtxt;
}

# Obtiene todos los estilos que aparezcan marcados entre /*vtxt*/ y /*/vtxt*/ o similar
# en todos los .css detectados.
sub get_estilos_vtxt {
    my $buffer_css = $_[0];
    my $estilos;
    # Primero rescatar los segmentos marcados dentro de los .css
    while ($buffer_css =~ m|/\*vtxt\*/(.+?)/\*/vtxt\*/|igs) {
        $estilos .= "\n$1";
    }

    # Segundo, disponerlos a la manera requerida por tinymce
    # formato : { title: '%%nom_estilo%%', inline:'span', classes: '%%nom_estilo' },
    my $plt_estilos_vtxt = "{ title: '%%nom_estilo%%', inline: 'span', classes: '%%nom_estilo%%'},";

    my $estilos_vtxt;
    my %estilos_incluidos;
    while ($estilos =~ m|(\w+[\w\-]*?)[ \n]*?(/\*.*?\*/)?[ \n]*?\{|sg) {
        my $nom_estilo = $1;
        if (!exists $estilos_incluidos{$nom_estilo}) {    # para evitar incluir nombres de estilos que se puedan repetir
            # lib_stdlog::print_err("nom_estilo[$nom_estilo]\n");
            my $estilo_vtxt = $plt_estilos_vtxt;
            $estilo_vtxt =~ s/%%nom_estilo%%/$nom_estilo/g;
            $estilos_vtxt .= $estilo_vtxt;
            $estilos_incluidos{$nom_estilo} = 1;
        }
    }

    $estilos_vtxt =~ s/\,$//;
    return $estilos_vtxt;
}

# Obtiene CSSs del articulo separados por coma para incluirlos en el vtxt
sub get_css_artic {
    my ($path_tpl, $buffer) = @_;
    my ($paths, $elcss, $ellink) = ('','','');

    # elimina posibles comentarios y comando ssi
    $buffer =~ s/<!--.*?-->//gs;
    while ($buffer =~ /(<link [^>]*?href=["']([^>]+?)["'][^>]*?>)/isg) {
        $ellink = $1;
        $elcss  = $2;
        next unless ($ellink =~ /rel="stylesheet"/i);
        # lib_stdlog::print_err("css[$elcss]\n");
        $elcss = &relative2abs($path_tpl, $elcss);
        $elcss =~ s/,/%2C/g; # para tomar en cuenta googlefonts
        $paths .= "$elcss,";
    }
    $paths =~ s/\,$//;
    return $paths;
}

# Busca en el buffer posibles includes SSI o PHP de archivos html, dentro de ellos busca tags <link>, y los agrega al bloque de css para agregar al vtxt.
# El path al include SSI o PHP debe estar dentro de un directorio "*css*".
# Hace dos pasadas por el buffer, buscando primero includes SSI, luego includes PHP.
sub get_css_in_includes {
    my ($path_tpl, $buffer) = @_;
    my ($included_file, $inner_buffer, $elcss, $ellink);
    my $paths = '';
    while ($buffer =~ /<!--#\s*include\s*(?:file|virtual)=["']([^"']+?\.(?:html|php))["']/ig) {
        $included_file = $1;
        # no lee archivos que depende del parseo de alguna marca
        next if ($included_file =~ /%%/);
        my $inner_buffer = glib_fildir_03::read_file("$prontus_varglb::DIR_SERVER$included_file");

        # elimina posibles comentarios y comando ssi
        $inner_buffer =~ s/<!--.*?-->//gs;
        while ($inner_buffer =~ /(<link [^>]*?href=["']([^>]+?)["'][^>]*?>)/isg) {
            $ellink = $1;
            $elcss  = $2;
            next unless ($ellink =~ /rel="stylesheet"/i);
            # lib_stdlog::print_err("css[$elcss]\n");
            $elcss = &relative2abs($path_tpl, $elcss);
            $elcss =~ s/,/%2C/g; # para tomar en cuenta googlefonts
            $paths .= "$elcss,";
        }
    }
    while ($buffer =~ /<\?php\s*(?:include(?:_once)?|require(?:_once)?)\s*\(?\s*["'](.+?\.(?:html|php))["']\s*\)?\s*;?\s*\?>/ig) {
        $included_file = $1;
        # no lee archivos que depende del parseo de alguna marca
        next if ($included_file =~ /%%/);
        my $inner_buffer = glib_fildir_03::read_file("$prontus_varglb::DIR_SERVER$included_file");

        # elimina posibles comentarios y comando ssi
        $inner_buffer =~ s/<!--.*?-->//gs;
        while ($inner_buffer =~ /(<link [^>]*?href=["']([^>]+?)["'][^>]*?>)/isg) {
            $ellink = $1;
            $elcss  = $2;
            next unless ($ellink =~ /rel="stylesheet"/i);
            # lib_stdlog::print_err("css[$elcss]\n");
            $elcss = &relative2abs($path_tpl, $elcss);
            $elcss =~ s/,/%2C/g; # para tomar en cuenta googlefonts
            $paths .= "$elcss,";
        }
    }
    $paths =~ s/\,$//;
    return $paths;
}

# Transforma un link relativo a absoluto respecto de la raiz del webserver
# y respecto de la ubicacion del archivo en que el link va inserto.
sub relative2abs {
    my ($ubic_artic)   = $_[0];    # path relativo al webserver del archivo en que el link va inserto.
    my ($link2convert) = $_[1];

    return $link2convert if ($link2convert =~ /^\//);
    return $link2convert if ($link2convert =~ /^http/);

    # Elimina el nombre del archivo para dejar solo el dir hasta el /
    $ubic_artic =~ s/\/\w+.*$/\//;

    my $abs_ubic = $ubic_artic;
    while ($link2convert =~ /(\.\.\/)(\w.*)/g) {
        my $part1 = $1;
        my $part2 = $2;
        $abs_ubic =~ s/\w+\/$//;

        # lib_stdlog::print_err("part1[$part1] - part2[$part2]\n");
        $link2convert =~ s/$part1$part2/$part2/;
    }
    return "$abs_ubic$link2convert";
}

sub carga_buffer_fid {
    my ($path_ficha, $tiene_vistas) = @_;

    # Cargar plantilla del FID
    my $buffer = glib_fildir_03::read_file($path_ficha);

    $buffer =~ s/%25%25/%%/g;
    $buffer = lib_fid::parsea_paneles($buffer);
    $buffer = lib_fid::add_macros_fid($buffer, '', $tiene_vistas);
    $buffer =~ s/%25%25/%%/g;

    # procesamos marca loop_artic
    $buffer = lib_parser::procesa_loop_artic($buffer, '##');

    $buffer = lib_utils::set_coreplt_ppal($buffer, 1);

    $buffer = lib_helper::parse_vistas($buffer);

    return $buffer;
}

# Revisa según la config del buscador y de elasticsearch si el FID pasado es indexable o no.
# @param string $fid_name
# @return bool
sub es_fid_indexable {
    my $fid_name = $_[0];
    my $fids_indexar;

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_HABILITADO'} eq 'SI') {
        $fids_indexar = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_FIDS'};
    } else {
        my %cfg_buscador = &lib_search::get_config("$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/buscador_prontus.cfg");
        $fids_indexar = $cfg_buscador{'FIDS'};
    }

    return $fids_indexar =~ /$fid_name/;
}
