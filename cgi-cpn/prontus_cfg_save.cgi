#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# https://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# https://www.prontus.cl/license.html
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
use Digest::MD5;
use File::Copy;
use JSON;
use Session;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_friendly;
use lib_lang;
use lib_ports;
use lib_profile;
use lib_prontus;
use lib_tags;
use lib_tax;
use lib_urlf5;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

our $BD = undef;

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos.

    glib_cgi_05::new();
    my %FORM;
    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');
    $prontus_varglb::PRONTUS_ID = $FORM{'_prontus_id'};

    # valida el identificador de prontus
    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_prontus_id'));
    }

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Control de usuarios obligatorio
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();

    # user no valido
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('config')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    # Conectar a BD
    my $msg_err_bd;
    ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (!ref($BD)) {
        glib_html_03::print_json_result(0, $msg_err_bd);
    }

    my @vistas = (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}});
    lib_friendly::init($prontus_varglb::DIR_SERVER, $prontus_varglb::DIR_FRIENDLY5, \@vistas);

    # Variables de configuracion validas.
    my %hash_defaultvars;

    # validacion:
    # -art.cfg <regex de validacion>;<valor defecto>;<tipo Multiples separados por | o Unico>, ej (SI|NO);NO;U
    $hash_defaultvars{'art'}{'FORM_PLTS'} = ';;M';
    $hash_defaultvars{'art'}{'FIDS_CONTENIDO'} = ';;U';
    $hash_defaultvars{'art'}{'FIDS_CALENDAR'} = ';;U';
    $hash_defaultvars{'art'}{'ACTIVAR_FIDS_SIN_VISTA'} = '(SI|NO);NO;U';

    # -bd.cfg
    $hash_defaultvars{'bd'}{'NOM_BD'} = '\w+;' . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'NOM_BD'} . ';U';
    $hash_defaultvars{'bd'}{'USER_BD'} = '\w+;' . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USER_BD'} . ';U';
    $hash_defaultvars{'bd'}{'PWD_BD'} = '\w+;' . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PWD_BD'} . ';U';
    $hash_defaultvars{'bd'}{'SERVER_BD'} = '\w+;' . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_BD'} . ';U';

    # -snp.cfg
    $hash_defaultvars{'snp'}{'SNP_APP'} = '(SI|NO);NO;U';
    $hash_defaultvars{'snp'}{'SNP_APP_SERVER_KEY'} = '[\w\_\-]+;;U';
    $hash_defaultvars{'snp'}{'SNP_API_SERVER'} = '[\w\_\-]+;;U';
    $hash_defaultvars{'snp'}{'SNP_API_KEY'} = '[\w\_\-]+;;U';
    $hash_defaultvars{'snp'}{'SNP_API_APP_ID'} = '[\w\_\-]+;;U';
    $hash_defaultvars{'snp'}{'SNP_API_CLIENT_ID'} = '[\w\_\-]+;;U';
    $hash_defaultvars{'snp'}{'SNP_APP_CUSTOM_CSS'} = '[\w\_\-\/\.]+;;U';
    $hash_defaultvars{'snp'}{'SNP_APP_ANALYTICS_UTM'} = '[\w\_\-\/\.]+;;U';
    $hash_defaultvars{'snp'}{'SNP_APP_FOTOFIJA'} = '[\w\_\-\/\.]+;;U';
    $hash_defaultvars{'snp'}{'SNP_APP_BOXMSG_BUTTON_SUBSCRIBE'} = '\w+;;U';
    $hash_defaultvars{'snp'}{'SNP_APP_BOXMSG_BUTTON_UNSUBSCRIBE'} = '\w+;;U';
    $hash_defaultvars{'snp'}{'SNP_APP_BOXMSG_SUBSCRIBE_INVITATION'} = '\w+;;U';
    $hash_defaultvars{'snp'}{'SNP_APP_BOXMSG_SUBSCRIBE_INVITATION'} = '\w+;;U';
    $hash_defaultvars{'snp'}{'SNP_APP_BOXMSG_SUBSCRIBED'} = '\w+;;U';
    $hash_defaultvars{'snp'}{'SNP_APP_BOXMSG_NOTIFICATION_DENIED'} = '\w+;;U';
    $hash_defaultvars{'snp'}{'SNP_APP_BOXMSG_NOT_SUPPORTED'} = '\w+;;U';
    $hash_defaultvars{'snp'}{'SNP_APP_MODAL_SHOW'} = '(SI|NO);NO;U';
    $hash_defaultvars{'snp'}{'SNP_APP_MODAL_DELAY'} = '\d+;;U';
    $hash_defaultvars{'snp'}{'SNP_APP_MODAL_ICON_IMG'} = '[\w\_\-\/\.]+;;U';
    $hash_defaultvars{'snp'}{'SNP_APP_MODAL_BODY_TEXT'} = '\w+;;U';
    $hash_defaultvars{'snp'}{'SNP_APP_MODAL_BUTTON_ACCEPT'} = '\w+;;U';
    $hash_defaultvars{'snp'}{'SNP_APP_MODAL_BUTTON_CANCEL'} = '\w+;;U';

    # -var.cfg
    $hash_defaultvars{'var'}{'ACTUALIZACIONES'} = '(SI|NO);SI;U';
    $hash_defaultvars{'var'}{'SERVER_SMTP'} = '\w+;localhost;U';
    $hash_defaultvars{'var'}{'PRONTUS_MAIL_DOMAIN'} = '\w+\.\w+$;altavoz.net;U';
    $hash_defaultvars{'var'}{'PUBLIC_SERVER_NAME'} = '\w+;;U';
    $hash_defaultvars{'var'}{'CPAN_SERVER_NAME'} = '\w+;;U';
    $hash_defaultvars{'var'}{'VTXT_RELPATH_LINK'} = '(SI|NO);SI;U';
    $hash_defaultvars{'var'}{'VTXT_IMAGE_SIZE_LIMIT'} = '^\d+$;0;U';
    $hash_defaultvars{'var'}{'CONTROL_FECHA'} = '(SI|NO);NO;U';
    $hash_defaultvars{'var'}{'FRIENDLY_INCLUDE_VIEW_NAME'} = '(SI|NO);NO;U';
    $hash_defaultvars{'var'}{'FRIENDLY_EXCLUDE_FID'} = '\w+;;M';
    $hash_defaultvars{'var'}{'FRIENDLY_V4_INCLUDE_PRONTUS_ID'} = '(SI|NO);SI;U';
    $hash_defaultvars{'var'}{'FRIENDLY_URLS_ENABLE'} = '(N|1|2|3|4|5);1;U';
    $hash_defaultvars{'var'}{'FRIENDLY_URLS_LARGO_TITULAR'} = '^\d+$;1;U';
    $hash_defaultvars{'var'}{'FRIENDLY_URL_PREFIX'} = '^[\w\-\_]+$;;U';
    $hash_defaultvars{'var'}{'INCLUIR_PRONTUS_ID_URL'} = '(SI|NO);NO;U';
    $hash_defaultvars{'var'}{'ARTIC_ACTUALIZA_PORTS'} = '(SI|NO);NO;U';
    $hash_defaultvars{'var'}{'FORMATO_HTML_VTXT'} = '(HTML|XHTML);HTML;U';
    $hash_defaultvars{'var'}{'VTXT_ENCODE_CHARS'} = '(SI|NO);SI;U';
    $hash_defaultvars{'var'}{'VTXT_PRONTUS_CARDS'} = '(SI|NO);SI;U';
    $hash_defaultvars{'var'}{'ENABLE_SPELL_CHECKER'} = '(SI|NO);SI;U';
    $hash_defaultvars{'var'}{'REGENERACION_TAX_TAG'} = '(SI|NO);SI;U';
    $hash_defaultvars{'var'}{'FORM_CSV_CHARSET'} = '(utf-8|iso-8859-1);utf-8;U';
    $hash_defaultvars{'var'}{'FORM_INCLUIR_ADJUNTO'} = '(SI|NO);SI;U';
    $hash_defaultvars{'var'}{'SERVER_PROTOCOLO_FRONTEND'} = '(https|http);http;U';
    $hash_defaultvars{'var'}{'SERVER_PROTOCOLO_CPAN'} = '(https|http);http;U';
    $hash_defaultvars{'var'}{'DEFAULT_LANGUAGE'} = '([a-z]{2});;U';
    $hash_defaultvars{'var'}{'HABILITAR_PLUGINS'} = '(SI|NO);NO;U';
    $hash_defaultvars{'var'}{'SEO_ACTIVO'} = '(SI|NO);NO;U';
    $hash_defaultvars{'var'}{'SEO_MV'} = '(SI|NO);NO;U';
    $hash_defaultvars{'var'}{'POST_PROCESO'} = '\w+;;U';
    $hash_defaultvars{'var'}{'MULTIVISTA'} = '\w+;;M';
    $hash_defaultvars{'var'}{'UPLOADS_PERMITIDOS'} = '\w+;' . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'UPLOADS_PERMITIDOS'} . ';U';
    $hash_defaultvars{'var'}{'USAR_PUBLIC_SERVER_NAME_VER_ARTIC'} = '(SI|NO);NO;U';
    $hash_defaultvars{'var'}{'SCRIPT_QUOTA'} = '\w+;;U';
    $hash_defaultvars{'var'}{'FOTO_MAX_PIXEL'} = ';;U';
    $hash_defaultvars{'var'}{'REDUCIR_CALIDAD_JPEGS'} = '(SI|NO);NO;U';
    $hash_defaultvars{'var'}{'NIVEL_OPTIMIZACION_JPG'} = '\d{1,3};85;U';
    $hash_defaultvars{'var'}{'BLOQUEO_EDICION'} = '\d+;;U';
    $hash_defaultvars{'var'}{'UPDATE_SERVER'} = ';https://www.prontus.cl;U';
    $hash_defaultvars{'var'}{'CAPTCHA_OBLIGATORIO'} = '(SI|NO);SI;U';
    $hash_defaultvars{'var'}{'RECAPTCHA_API_URL'} = ';;U';
    $hash_defaultvars{'var'}{'RECAPTCHA_SECRET_CODE'} = ';;U';
    $hash_defaultvars{'var'}{'RECAPTCHA_SITEKEY'} = ';;U';
    $hash_defaultvars{'var'}{'RECAPTCHA_V3_SCORE'} = '0(?:.\d+)?|1;0.5;U';
    $hash_defaultvars{'var'}{'ABRIR_FIDS_NEW_TAB'} = '(SI|NO);NO;U';
    $hash_defaultvars{'var'}{'PLAYER_EMBED_VIDEO'} = ';/prontus/front/player/video.html;U';
    $hash_defaultvars{'var'}{'PLAYER_EMBED_AUDIO'} = ';/prontus/front/player/audio.html;U';
    # Amazon S3
    $hash_defaultvars{'var'}{'S3_HABILITAR'} = '(SI|NO);NO;U';
    $hash_defaultvars{'var'}{'S3_ENDPOINT'} = '\w+;;U';
    $hash_defaultvars{'var'}{'S3_ACCESS_KEY'} = '\w+;;U';
    $hash_defaultvars{'var'}{'S3_SECRET_KEY'} = '\w+;;U';
    $hash_defaultvars{'var'}{'S3_BUCKET_NAME'} = '\w+;;U';
    $hash_defaultvars{'var'}{'S3_ANTIGUEDAD_MINIMA'} = '\d+;;U';
    $hash_defaultvars{'var'}{'S3_BUCKET_SIZE'} = '\d+;0;U';

    # -port.cfg
    $hash_defaultvars{'port'}{'MULTI_EDICION'} = '(SI|NO);NO;U';
    $hash_defaultvars{'port'}{'ADMIN_PORT'} = '(SI|NO);NO;U';
    $hash_defaultvars{'port'}{'PUBLIC_PORT'} = '(SI|NO);SI;U';
    $hash_defaultvars{'port'}{'EDICBASE_INI_SELECTED'} = '(SI|NO);NO;U';
    $hash_defaultvars{'port'}{'BASE_PORTS'} = ';;M';
    $hash_defaultvars{'port'}{'PORT_PLTS'} = ';;M';
    $hash_defaultvars{'port'}{'PORT_INI_SELECTED'} = ';;U';
    $hash_defaultvars{'port'}{'PORT_HOME'} = ';;U';
    $hash_defaultvars{'port'}{'PORT_AREA_MAX_ARTICS'} = '\d+;;U';

    # -usr.cfg
    $hash_defaultvars{'usr'}{'PRONTUS_SSO'} = '(SI|NO);SI;U';
    $hash_defaultvars{'usr'}{'PRONTUS_SSO_MASTER'} = '(SI|NO);SI;U';
    $hash_defaultvars{'usr'}{'PRONTUS_SSO_MASTER_ID'} = '^[\w\_\-]+$;;U';

    # -tax.cfg
    $hash_defaultvars{'tax'}{'TAXONOMIA_NIVELES'} = '[0-3];0;U';
    $hash_defaultvars{'tax'}{'NUM_RELAC_DEFAULT'} = '^\d+$;5;U';
    $hash_defaultvars{'tax'}{'TAXPORT_ARTXPAG'} = '^\d+$;20;U';
    $hash_defaultvars{'tax'}{'TAXPORT_MAXARTICS'} = '^\d+$;500;U';
    $hash_defaultvars{'tax'}{'TAXPORT_MAX_WORKERS'} = '^\d+$;4;U';
    $hash_defaultvars{'tax'}{'TAXPORT_ORDEN'} = '^(PUBLICACION|TITULAR|CREACION)\((ASC|DESC)\)$;PUBLICACION(DESC);U';
    $hash_defaultvars{'tax'}{'TAXPORT_TIPO_PAGINACION'} = '(0|1);0;U';
    $hash_defaultvars{'tax'}{'TAXPORT_PAGCORTA_MAXPAGS'} = '^\d+$;10;U';
    $hash_defaultvars{'tax'}{'TAXPORT_DINAMICAS'} = '(SI|NO);NO;U';

    # -tag.cfg
    $hash_defaultvars{'tag'}{'TAGPORT_ARTXPAG'} = '^\d+$;20;U';
    $hash_defaultvars{'tag'}{'TAGPORT_MAXARTICS'} = '^\d+$;500;U';
    $hash_defaultvars{'tag'}{'TAGPORT_ORDEN'} = '^(PUBLICACION|TITULAR|CREACION)\((ASC|DESC)\)$;PUBLICACION(DESC);U';

    # -list.cfg
    $hash_defaultvars{'list'}{'LIST_PROCESO_INTERNO'} = '(SI|NO);SI;U';
    $hash_defaultvars{'list'}{'LIST_PORT_PPROC'} = '(SI|NO);SI;U';
    $hash_defaultvars{'list'}{'LIST_MAXARTICS'} = '^\d+$;20;U';
    $hash_defaultvars{'list'}{'LIST_ORDEN'} = '^(PUBLICACION|TITULAR|CREACION)\((ASC|DESC)\)$;PUBLICACION(DESC);U';
    $hash_defaultvars{'list'}{'LIST_PLTS'} = ';;M';

    # -cloudflare.cfg
    $hash_defaultvars{'cloudflare'}{'CLOUDFLARE'} = '(SI|NO);NO;U';
    $hash_defaultvars{'cloudflare'}{'CLOUDFLARE_API_TOKEN'} = '\w+;;U';
    $hash_defaultvars{'cloudflare'}{'CLOUDFLARE_ZONE'} = ';;U';
    $hash_defaultvars{'cloudflare'}{'CLOUDFLARE_GLOBAL_PURGE'} = ';;U';

    # -cache.cfg
    $hash_defaultvars{'cache'}{'CACHE_SERVER_NAME'} = '\w+;;M';
    $hash_defaultvars{'cache'}{'CACHE_PURGE_SUBDOMAINS'} = '\w+;;M';
    $hash_defaultvars{'cache'}{'CACHE_GLOBAL_PURGE'} = ';;U';
    $hash_defaultvars{'cache'}{'CACHE_PURGE_TAXPORT'} = '(SI|NO);SI;U';
    $hash_defaultvars{'cache'}{'CACHE_PURGE_TAXPORT_MV'} = '(SI|NO);SI;U';
    $hash_defaultvars{'cache'}{'CACHE_PURGE_TAGPORT'} = '(SI|NO);SI;U';
    $hash_defaultvars{'cache'}{'CACHE_PURGE_TAGPORT_MV'} = '(SI|NO);SI;U';
    $hash_defaultvars{'cache'}{'CACHE_PURGE_MAPA'} = '(SI|NO);SI;U';
    $hash_defaultvars{'cache'}{'CACHE_PURGE_ART_RELAC'} = '(SI|NO);SI;U';
    $hash_defaultvars{'cache'}{'CACHE_PURGE_EXCLUDE_FID'} = '\w+;;M';

    # -dropbox.cfg
    $hash_defaultvars{'dropbox'}{'DROPBOX'} = '(SI|NO);NO;U';
    $hash_defaultvars{'dropbox'}{'DROPBOX_FILEXT_EXCLUDE'} = '\w+;;U';
    $hash_defaultvars{'dropbox'}{'DROPBOX_CUSTOM_DIR'} = '\w+;;M';
    $hash_defaultvars{'dropbox'}{'DROPBOX_APPNAME'} = '\w+;;U';
    $hash_defaultvars{'dropbox'}{'DROPBOX_CLIENT_ID'} = '\w+;;U';
    $hash_defaultvars{'dropbox'}{'DROPBOX_CLIENT_SECRET'} = '\w+;;U';
    $hash_defaultvars{'dropbox'}{'DROPBOX_AUTHORIZATION_CODE'} = '\w+;;U';
    $hash_defaultvars{'dropbox'}{'DROPBOX_REFRESH_TOKEN'} = '\w+;;U';

    # buscador_prontus.cfg
    $hash_defaultvars{'buscador'}{'URL_DIR'} = '[\w\|]+;;U';
    $hash_defaultvars{'buscador'}{'URL_SCOPE'} = '[\w\|]+;;U';
    $hash_defaultvars{'buscador'}{'PRONTUS_DIR'} = '[\w\|]+;;U';
    $hash_defaultvars{'buscador'}{'RAW_DIR'} = '[\w\|]+;;U';
    $hash_defaultvars{'buscador'}{'RAW_FILETYPES'} = '\w+;html htm shtml php asp;U';
    $hash_defaultvars{'buscador'}{'URL_FILETYPES'} = '\w+;html htm shtml php asp jsp;U';
    $hash_defaultvars{'buscador'}{'URL_MAXPAGS'} = '^\d+$;100;U';
    $hash_defaultvars{'buscador'}{'FIDS'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'RESUMEN'} = '^\d+$;200;U';
    $hash_defaultvars{'buscador'}{'MAXCARS'} = '^\d+$;100000;U';
    $hash_defaultvars{'buscador'}{'RATIO'} = '^\d+$;100;U';
    $hash_defaultvars{'buscador'}{'MINTEXT'} = '^\d+$;5;U';
    $hash_defaultvars{'buscador'}{'TITLEVAR'} = '\w+;_txt_titular;U';
    $hash_defaultvars{'buscador'}{'TEXTVARS'} = '\w+;_txt_bajada vtxt_cuerpo;U';
    $hash_defaultvars{'buscador'}{'RESPERPAG'} = '^\d+$;50;U';
    $hash_defaultvars{'buscador'}{'MAXPAGS'} = '^\d+$;20;U';
    $hash_defaultvars{'buscador'}{'SEARCH_TIPO_PAGINACION'} = '(0|1);0;U';
    $hash_defaultvars{'buscador'}{'SEARCH_PAGCORTA_MAXPAGS'} = '^\d+$;5;U';
    $hash_defaultvars{'buscador'}{'PRONTUS_VER'} = '^\d+$;10;U';
    $hash_defaultvars{'buscador'}{'SEARCH_MAXEXEC'} = '^\d+$;5;U';
    $hash_defaultvars{'buscador'}{'USEFRIENDLYURLS'} = '(1|0);0;U';
    $hash_defaultvars{'buscador'}{'META1'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'META2'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'META3'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'METADATA1'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'METADATA2'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'METADATA3'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'METADATA4'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'METADATA5'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'METADATA6'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'METADATA7'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'METADATA8'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'METADATA9'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'METADATA10'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'METADATA11'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'METADATA12'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'METADATA13'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'METADATA14'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'METADATA15'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'METADATA16'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'METADATA17'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'METADATA18'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'METADATA19'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'METADATA20'} = '\w+;;U';
    $hash_defaultvars{'buscador'}{'SEARCHTIPS_MAXRESULT'} = '\d+;5;U';
    $hash_defaultvars{'buscador'}{'SEARCHTIPS_MINLEN'} = '\d+;1;U';
    $hash_defaultvars{'buscador'}{'SEARCHTIPS_DURACION_CACHE'} = '\d+;300;U';
    $hash_defaultvars{'buscador'}{'SEARCHTIPS_MAXREQUESTXIP'} = '\d+;500;U';

    # -seo.cfg
    $hash_defaultvars{'seo'}{'SEO_API_HABILITADO'} = '(SI|NO);NO;U';
    $hash_defaultvars{'seo'}{'SEO_TWITTER_HANDLE'} = '[a-zA-Z0-9\-\_@]+;;U';
    $hash_defaultvars{'seo'}{'SEO_FB_ID'} = '[a-zA-Z0-9\-@]+;;U';
    $hash_defaultvars{'seo'}{'SEO_GLOBAL_ID'} = '\w+;;U';
    $hash_defaultvars{'seo'}{'SEO_API_KEY'} = '[a-zA-Z0-9\-]+;;U';
    $hash_defaultvars{'seo'}{'SEO_API_SERVER'} = 'https?://\w+;;U';
    $hash_defaultvars{'seo'}{'SEO_API_PORT'} = '\d+;;U';
    $hash_defaultvars{'seo'}{'SEO_API_VERSION'} = '[a-zA-Z0-9\-]+;;U';
    $hash_defaultvars{'seo'}{'SEO_NAME_TITULAR'} = '\w+;_txt_titular;U';
    $hash_defaultvars{'seo'}{'SEO_NAME_DESCRIPCION'} = '\w+;_txt_bajada;U';
    $hash_defaultvars{'seo'}{'SEO_NAME_SLUG'} = '\w+;_slug;U';
    $hash_defaultvars{'seo'}{'SEO_NAME_CUERPO'} = '\w+;VTXT_CUERPO;U';
    $hash_defaultvars{'seo'}{'SEO_MAX_CARACTERES_TITULAR'} = '^\d+$;60;U';
    $hash_defaultvars{'seo'}{'SEO_MIN_CARACTERES_TITULAR'} = '^\d+$;25;U';
    $hash_defaultvars{'seo'}{'SEO_MAX_PALABRAS_TITULAR'} = '^\d+$;10;U';
    $hash_defaultvars{'seo'}{'SEO_MIN_PALABRAS_TITULAR'} = '^\d+$;3;U';
    $hash_defaultvars{'seo'}{'SEO_MAX_CARACTERES_DESCRIPCION'} = '^\d+$;156;U';
    $hash_defaultvars{'seo'}{'SEO_MIN_CARACTERES_DESCRIPCION'} = '^\d+$;120;U';
    $hash_defaultvars{'seo'}{'SEO_MAX_PALABRAS_DESCRIPCION'} = '^\d+$;26;U';
    $hash_defaultvars{'seo'}{'SEO_MIN_PALABRAS_DESCRIPCION'} = '^\d+$;20;U';
    $hash_defaultvars{'seo'}{'SEO_MAX_CARACTERES_CUERPO'} = '^\d+$;30000;U';
    $hash_defaultvars{'seo'}{'SEO_MIN_CARACTERES_CUERPO'} = '^\d+$;1500;U';
    $hash_defaultvars{'seo'}{'SEO_MAX_PALABRAS_CUERPO'} = '^\d+$;5000;U';
    $hash_defaultvars{'seo'}{'SEO_MIN_PALABRAS_CUERPO'} = '^\d+$;250;U';
    $hash_defaultvars{'seo'}{'SEO_MAX_CARACTERES_SLUG'} = '^\d+$;90;U';
    $hash_defaultvars{'seo'}{'SEO_MIN_CARACTERES_SLUG'} = '^\d+$;4;U';

    # -elasticsearch.cfg
    $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_HABILITADO'} = '(SI|NO);NO;U';
    $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_HOST'} = '\w+;localhost;U';
    $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_HOST_PROTOCOL'} = '[http|https]+;http;U';
    $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_PORT'} = '\d+;9200;U';
    $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_BATCH_CHUNK'} = '^\d+$;50;U';
    $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_INDEX'} = '\w+;documentos_prontus;U';
    $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_FIDS'} = '\w+;;U';
    $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_MAXCARS'} = '^\d+$;100000;U';
    $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_MINTEXT'} = '^\d+$;3;U';
    $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_RATIO'} = '^\d+$;80;U';
    $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_TEXTVARS'} = '\w+;_TXT_bajada VTXT_CUERPO;U';
    $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_RESPERPAG'} = '^\d+$;50;U';
    $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_MAXPAGS'} = '^\d+$;20;U';
    $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_TIPO_PAGINACION'} = '(0|1);0;U';
    $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_PAGCORTA_MAXPAGS'} = '^\d+$;5;U';
    $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_MAXEXEC'} = '^\d+$;5;U';
    $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_METADATA_IMG'} = '\w+;;U';

    for (my $i = 1; $i <= 10; $i++) {
        # variables metadata usables en resultados
        $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_METADATA'.$i} = '\w+;;U';
    }

    for (my $i = 1; $i <= 5; $i++) {
        # variables metadata usables en queries
        $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_SEARCH_META'.$i} = '\w+;;U';
        $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_SEARCH_META'.$i.'_TIPO'} = '\w+;;U';

        # variables para promocionar resultados.
        $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_PROMOTED_TEXT'.$i} = '\w+;;U';
        $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_PROMOTED_TS'.$i} = '\w+;;U';
    }

    $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_SEARCHTIPS_MAXRESULT'} = '\d+;5;U';
    $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_SEARCHTIPS_MINLEN'} = '\d+;1;U';
    $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_SEARCHTIPS_DURACION_CACHE'} = '\d+;300;U';
    $hash_defaultvars{'elasticsearch'}{'ELASTICSEARCH_SEARCHTIPS_MAXREQUESTXIP'} = '\d+;500;U';

    # -sitemap.cfg
    $hash_defaultvars{'sitemap'}{'SITEMAP_ARTICULOS'} = '\w+;;M';
    $hash_defaultvars{'sitemap'}{'SITEMAP_ARTICULOS_NEWS'} = '\w+;;M';
    $hash_defaultvars{'sitemap'}{'SITEMAP_PORTADAS'} = '\w+;;M';
    $hash_defaultvars{'sitemap'}{'SITEMAP_NEWS_IMG_PORT'} = '\w+;;M';
    $hash_defaultvars{'sitemap'}{'SITEMAP_NEWS_IMG_ART'} = '\w+;;M';
    $hash_defaultvars{'sitemap'}{'SITEMAP_NEWS_CAPTION_PORT'} = '\w+;;M';
    $hash_defaultvars{'sitemap'}{'SITEMAP_NEWS_CAPTION_ART'} = '\w+;;M';
    $hash_defaultvars{'sitemap'}{'SITEMAP_NRO_MAX_NEWS'} = '\w+;;M';
    $hash_defaultvars{'sitemap'}{'SITEMAP_SITENAME'} = '\w+;;M';
    $hash_defaultvars{'sitemap'}{'SITEMAP_PAGS'} = '(SI|NO);NO;U';
    $hash_defaultvars{'sitemap'}{'SITEMAP_PAGS_SEPARAR'} = '(SI|NO);NO;U';
    $hash_defaultvars{'sitemap'}{'SITEMAP_NEWS'} = '(SI|NO);NO;U';

    # -xcoding.cfg
    $hash_defaultvars{'xcoding'}{'DIR_FFMPEG'} = '\w+;;U';
    $hash_defaultvars{'xcoding'}{'MAX_XCODING'} = '\d+;100;U';
    $hash_defaultvars{'xcoding'}{'USAR_LIB_FDK'} = '(SI|NO);NO;U';
    $hash_defaultvars{'xcoding'}{'LIMIT_BITRATE'} = '(SI|NO);NO;U';
    $hash_defaultvars{'xcoding'}{'GEN_HLS'} = '(SI|NO);NO;U';
    $hash_defaultvars{'xcoding'}{'MODO_PARALELO'} = '(SI|NO);NO;U';
    $hash_defaultvars{'xcoding'}{'MAX_VIDEO_BITRATE'} = '\d+;1200;U';
    $hash_defaultvars{'xcoding'}{'MAX_AUDIO_BITRATE'} = '\d+;128;U';
    $hash_defaultvars{'xcoding'}{'XCODE_MAX_PIXEL'} = '\d+;854;U';
    $hash_defaultvars{'xcoding'}{'RUTA_TEMPORAL_XCODING'} = '[\w\-]+;;U';
    $hash_defaultvars{'xcoding'}{'N_THREADS'} = '\d+;0;U';
    $hash_defaultvars{'xcoding'}{'XCODING_PPROC'} = '\w+;;U';
    $hash_defaultvars{'xcoding'}{'XCODE_MAX_PARALELO'} = '\d+;3;U';
    $hash_defaultvars{'xcoding'}{'PRECISION_HLS'} = '(SI|NO);NO;U';

    # configuracion transcodificador externo
    $hash_defaultvars{'xcoding'}{'USAR_XCODER_EXTERNO'} = '(SI|NO);NO;U';
    $hash_defaultvars{'xcoding'}{'XCODER_HOST'} = '\w+;;U';
    $hash_defaultvars{'xcoding'}{'XCODER_PORT'} = '\d+;;U';

    #configuración de OpenID Connect
    $hash_defaultvars{'oidc'}{'OIDC_HABILITADO'} = '(SI|NO);NO;U';
    $hash_defaultvars{'oidc'}{'OIDC_TITULAR'} = '\w+;;U';
    $hash_defaultvars{'oidc'}{'OIDC_ENDPOINT_URI'} = '\w+;;U';
    $hash_defaultvars{'oidc'}{'OIDC_APP_SECRET'} = '\w+;;U';
    $hash_defaultvars{'oidc'}{'OIDC_CLIENT_ID'} = '\w+;;U';

    #configuración redes sociales
    $hash_defaultvars{'redes'}{'FACEBOOK_POST'} = '(SI|NO);NO;U';
    $hash_defaultvars{'redes'}{'FB_APP_ID'} = '\w+;;U';
    $hash_defaultvars{'redes'}{'FB_PAGE_ID'} = '\w+;;U';
    $hash_defaultvars{'redes'}{'FB_APP_SECRET'} = '\w+;;U';
    $hash_defaultvars{'redes'}{'FB_ACCESS_TOKEN'} = '\w+;;U';
    $hash_defaultvars{'redes'}{'FB_PICTURE_WALL'} = '\w+;;U';

    $hash_defaultvars{'redes'}{'TWITTER_POST'} = '(SI|NO);NO;U';
    $hash_defaultvars{'redes'}{'TT_AUTH_TOKEN_SECRET'} = '\w+;;U';
    $hash_defaultvars{'redes'}{'TT_CONSUMER_KEY'} = '\w+;;U';
    $hash_defaultvars{'redes'}{'TT_CONSUMER_SECRET'} = '\w+;;U';
    $hash_defaultvars{'redes'}{'TT_ID'} = '\w+;;U';
    $hash_defaultvars{'redes'}{'TT_AUTH_TOKEN'} = '\w+;;U';
    $hash_defaultvars{'redes'}{'TT_BITLY_USER'} = '\w+;;U';
    $hash_defaultvars{'redes'}{'TT_BITLY_KEY'} = '\w+;;U';
    $hash_defaultvars{'redes'}{'TT_GOOGL_USER'} = '\w+;;U';
    $hash_defaultvars{'redes'}{'TT_GOOGL_KEY'} = '\w+;;U';
    $hash_defaultvars{'redes'}{'TT_PICTURE_WALL'} = '\w+;;U';

    $hash_defaultvars{'redes'}{'YOUTUBE_POST'} = '(SI|NO);NO;U';
    $hash_defaultvars{'redes'}{'YOUTUBE_APPNAME'} = '\w+;;U';
    $hash_defaultvars{'redes'}{'YOUTUBE_CLIENT_ID'} = '\w+;;U';
    $hash_defaultvars{'redes'}{'YOUTUBE_CLIENT_SECRET'} = '\w+;;U';
    $hash_defaultvars{'redes'}{'YOUTUBE_AUTHORIZATION_CODE'} = '\w+;;U';
    $hash_defaultvars{'redes'}{'YOUTUBE_REFRESH_TOKEN'} = '\w+;;U';
    $hash_defaultvars{'redes'}{'YOUTUBE_OAUTH_TOKEN'} = '\w+;;U';

    # prontus player
    $hash_defaultvars{'pplayer'}{'AD_ENABLE'} = '(SI|NO);NO;U';
    $hash_defaultvars{'pplayer'}{'AD_INFO_MSG'} = '\w+;;U';
    $hash_defaultvars{'pplayer'}{'AD_TAG'} = '\w+;;U';

    # Verificar tipo de CFG.
    $FORM{'_cfg'} = glib_cgi_05::param('_cfg');
    if ($FORM{'_cfg'} !~ /^(sitemap|art|port|var|bd|usr|tax|buscador|tag|list|dropbox|cloudflare|xcoding|cache|redes|pplayer|oidc|snp|elasticsearch|seo)$/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('cfg_invalid_type'));
    }

    if (!defined($hash_defaultvars{$FORM{'_cfg'}})) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_call'));
    }

    my $buffer = '';
    my %hash_vars = %{$hash_defaultvars{$FORM{'_cfg'}}};

    foreach my $var_valida (sort keys %hash_vars) {
        my @var_info = split(/;/, $hash_vars{$var_valida});
        my $input_value = glib_cgi_05::param($var_valida);

        # Consideraciones especiales para portadas.
        if ($var_valida eq 'PORT_PLTS') {
            # no puede guardarse la config con PORT_PLTS vacío.
            if ($input_value eq '') {
                glib_html_03::print_json_result(0, lib_lang::get_message('cfg_port_required'));
            }

            # no puede guardarse la config con MULTI_EDICION=SI y BASE_PORTS vacío.
            if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTI_EDICION'} eq 'SI' and glib_cgi_05::param('MULTI_EDICION') eq 'SI') {
                if ($var_valida eq 'BASE_PORTS' and ($input_value eq '' or $input_value eq '|')) {
                    glib_html_03::print_json_result(0, lib_lang::get_message('cfg_base_port_required'));
                }
            }
        }

        if ($input_value && $input_value ne '') {
            # eliminamos espacios al principio y final
            $input_value =~ s/^\s+|\s+$//g;
            # El input es una variable de configuracion valida.
            my $re = qr/$var_info[0]/;
            # Los valores del input vienen separados por |, son multiples.
            if ($var_info[2] eq 'M') {
                # Validar cada valor.
                my @input_value_array;
                if ($var_valida eq 'BASE_PORTS') {
                    # Este dato puede además venir separado por comas.
                    @input_value_array = sort split(/[,\|]/, $input_value);
                } else {
                    @input_value_array = sort split(/\|/, $input_value);
                }
                if ((scalar @input_value_array) > 0) {
                    foreach my $item (@input_value_array) {
                        if ($re ne '' && $item !~ /$re/) {
                            glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cfg_var_invalid_data', $var_valida));
                        } else {
                            if ($FORM{'_cfg'} eq 'art') {
                                &validarArt($var_valida, $item) ;
                            }
                            elsif ($FORM{'_cfg'} eq 'port') {
                                &validarPort($var_valida, $item) ;
                            }
                            elsif ($FORM{'_cfg'} eq 'var') {
                                &validarVar($var_valida, $item) ;
                            }

                            # arma buffer de cfg para guardado
                            # Consideracion especial para el buscador.... ya que los valores van sin ''.
                            if ($FORM{'_cfg'} eq 'buscador') {
                                $buffer = $buffer . "$var_valida = $item\n";
                            } else {
                                # Si la variable es multivista, no guardar vacia.
                                if ($var_valida eq 'MULTIVISTA') {
                                    if ($item ne '') {
                                        $buffer = $buffer . "$var_valida = '$item'\n";
                                    }
                                } else {
                                    # Seguir curso normal.
                                    $buffer = $buffer . "$var_valida = '$item'\n";
                                }
                            }
                        }
                    }
                } else {
                    # arma buffer de cfg para guardado
                    # No viene nada, tomar valor por defecto.
                    # Consideracion especial para el buscador.... ya que los valores van sin ''.
                    if ($FORM{'_cfg'} eq 'buscador') {
                        $buffer = $buffer . "$var_valida = $var_info[1]\n";
                    } else {
                        # Si la variable es multivista, no guardar vacia.
                        if ($var_valida eq 'MULTIVISTA') {
                            if ($var_info[1] ne '') {
                                $buffer = $buffer . "$var_valida = '$var_info[1]'\n";
                            }
                        } else {
                            # Seguir curso normal.
                            $buffer = $buffer . "$var_valida = '$var_info[1]'\n";
                        }
                    }
                }
            }
            # Es un solo valor.
            elsif ($var_info[2] eq 'U') {
                if ($re ne '' && $input_value !~ /$re/) {
                    glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cfg_var_invalid_data', $var_valida));
                } else {
                    if ($FORM{'_cfg'} eq 'art') {
                        &validarArt($var_valida, $input_value);
                    }
                    elsif ($FORM{'_cfg'} eq 'usr') {
                        &validarUsr($var_valida, $input_value);
                    }
                    elsif ($FORM{'_cfg'} eq 'port') {
                        &validarPort($var_valida, $input_value);
                    }
                    elsif ($FORM{'_cfg'} eq 'tax') {
                        &validarTax($var_valida, $input_value);
                    }
                    elsif ($FORM{'_cfg'} eq 'cloudflare') {
                        &validarCloudFlare($var_valida, $input_value);
                    }
                    elsif ($FORM{'_cfg'} eq 'xcoding') {
                        &validarXcoding($var_valida, $input_value);
                    }
                    elsif ($FORM{'_cfg'} eq 'var') {
                        &validarVar($var_valida, $input_value);
                        if ($var_valida eq 'UPLOADS_PERMITIDOS') {
                            # Quitar espacios.
                            $input_value =~ s/, /,/g;
                        }
                        elsif ($var_valida eq 'PUBLIC_SERVER_NAME') {
                            # Quitar eventual https?://
                            $input_value = lc($input_value);
                            $input_value =~ s|^https?://||;
                        }
                        elsif ($var_valida eq 'CPAN_SERVER_NAME') {
                            # Quitar eventual https?://
                            $input_value = lc($input_value);
                            $input_value =~ s|^https?://||;
                        }
                        elsif ($var_valida eq 'POST_PROCESO') {
                            # Quitar espacios.
                            $input_value = "ART-BORRAR($input_value)";
                        }
                    }

                    # arma buffer de cfg para guardado
                    # Consideracion especial para el buscador.... ya que los valores van sin ''.
                    if ($FORM{'_cfg'} eq 'buscador') {
                        # lib_stdlog::print_err("var_valida[$var_valida] -> input_value[$input_value]\n");
                        # consideracion especial para el buscador
                        if ($var_valida eq 'PRONTUS_DIR') {
                            my @arr = split(/\|/, $input_value);
                            my $counter = 1;
                            foreach my $dir (@arr) {
                                next unless($dir);
                                $buffer = $buffer . "PRONTUS_DIR_$counter = $dir\n";
                                $counter++;
                            }
                        } elsif($var_valida eq 'RAW_DIR') {
                            my @arr = split(/\|/, $input_value);
                            my $counter = 1;
                            foreach my $dir (@arr) {
                                next unless($dir);
                                $buffer = $buffer . "RAW_DIR_$counter = $dir\n";
                                $counter++;
                            }
                        } elsif($var_valida eq 'URL_DIR') {
                            my @arr = split /\|/, $input_value; #/
                            my $counter = 1;
                            foreach my $dir (@arr) {
                                next unless($dir);
                                $buffer = $buffer . "URL_DIR_$counter = $dir\n";
                                $counter++;
                            }
                        } elsif($var_valida eq 'URL_SCOPE') {
                            my @arr = split /\|/, $input_value; #/
                            my $counter = 1;
                            foreach my $dir (@arr) {
                                next unless($dir);
                                $buffer = $buffer . "URL_SCOPE_$counter = $dir\n";
                                $counter++;
                            }
                        } elsif($var_valida eq 'RAW_DIR') {
                            my @arr = split /\|/, $input_value; #/
                            my $counter = 1;
                            foreach my $dir (@arr) {
                                next unless($dir);
                                $buffer = $buffer . "RAW_DIR_$counter = $dir\n";
                                $counter++;
                            }
                        } else {
                            $buffer = $buffer . "$var_valida = $input_value\n";
                        }
                    } else {
                        # Si la variable es multivista, no guardar vacia.
                        if ($var_valida eq 'MULTIVISTA') {
                            if ($input_value ne '') {
                                $buffer = $buffer . "$var_valida = '$input_value'\n";
                            }
                        } else {
                            # Seguir curso normal.
                            $buffer = $buffer . "$var_valida = '$input_value'\n";
                        }
                    }
                }
            }
        } else {
            # arma buffer de cfg para guardado
            # El campo no viene, guardarlo con el valor por default.
            # lib_stdlog::print_err("$var_valida: [$var_info[1]]\n");
            # Consideracion especial para el buscador.... ya que los valores van sin ''.
            if ($FORM{'_cfg'} eq 'buscador') {
                &validarSearch($var_valida);
                $buffer = $buffer . "$var_valida = $var_info[1]\n";
            } else {
                # Esto no puede quedar vacio y no hay que poner el valor por defecto.
                if ($var_valida eq 'DIR_FFMPEG') {
                    glib_html_03::print_json_result(0, lib_lang::get_message('cfg_ffmpeg_invalid_path'));
                }
                # lib_stdlog::print_err("$var_valida = [$var_info[1]] [$input_value]\n");
                # Si la variable es multivista, no guardar vacia.
                elsif ($var_valida eq 'MULTIVISTA') {
                    if ($var_info[1] ne '') {
                        $buffer = $buffer . "$var_valida = '$var_info[1]'\n";
                    }
                } else {
                    # Seguir curso normal.
                    $buffer = $buffer . "$var_valida = '$var_info[1]'\n";
                }
            }

            &validarCloudFlare($var_valida, '') if ($FORM{'_cfg'} eq 'cloudflare');
        }
    }

    # Para el caso del cfg 'art', es necesario reordenar la lista, para dejar primero el fid por defecto. (radio)
    if ($FORM{'_cfg'} eq 'art') {
        my $fid_default = glib_cgi_05::param('form_plts_ini');
        my $first_fid = '';
        if ($buffer =~ /(FORM_PLTS = '$fid_default:.*?')[^\n]?/) {
            $first_fid = $1;
        }
        my @buff_split = split(/\n/, $buffer);
        my $new_buffer = "$first_fid\n";
        foreach my $buffer_line (@buff_split) {
            next if ($buffer_line =~ /^FORM_PLTS = '$fid_default:/);
            $new_buffer = $new_buffer . $buffer_line . "\n";
        }
        $buffer = $new_buffer;
    }

    # si el usuario está editando portadas y activa multiedición, paso cada portada en PORT_PLTS como BASE_PORT.
    elsif ($FORM{'_cfg'} eq 'port') {
        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTI_EDICION'} eq 'NO' and glib_cgi_05::param('MULTI_EDICION') eq 'SI') {
            my (@buff_split, $buffer_line, $new_buffer, $tmp_base_ports, $tmp_portada, $tmp_port_re);
            @buff_split = split(/\n/, $buffer);
            foreach my $buffer_line (@buff_split) {
                next if ($buffer_line =~ /^BASE_PORTS= ''/);
                if ($buffer_line =~ /^PORT_PLTS\s?=\s?'(.*?)\(.*$/) {
                    $tmp_port_re = $1;
                    $tmp_base_ports .= "BASE_PORTS = '$tmp_port_re'\n";
                }
                $new_buffer .= $buffer_line . "\n";
            }
            $buffer = $new_buffer . $tmp_base_ports;
        }
    }

    # Validaciones antes de guardar.
    if ($FORM{'_cfg'} eq 'art') {
        &validarArtEliminacion();
    }
    elsif ($FORM{'_cfg'} eq 'bd') {
        &probarConexionBD();
    }
    elsif ($FORM{'_cfg'} eq 'port') {
        &guardarPortUrlF5();
    }
    elsif ($FORM{'_cfg'} eq 'list') {
        &guardarListUrlF5();
    }
    elsif ($FORM{'_cfg'} eq 'snp') {
        &generarConfSnpApp();
    }

    # Guardar CFG.
    &guardarCFG($FORM{'_cfg'}, $buffer);

    # Se recarga la configuracion despues de guardar
    $prontus_varglb::CONFIG_LOADED{$prontus_varglb::PRONTUS_ID} = 0;

    $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    lib_prontus::generaJsonProntus();

    # Borra cache de no publicados
    lib_ports::borrar_json_artic_pubs();
    lib_utils::update_reload_time();
    lib_prontus::send_signal('reload_conf');

    glib_html_03::print_json_result(1, lib_lang::get_message('cfg_save_success'));
}

sub generarConfSnpApp {
    my $SNP_APP = glib_cgi_05::param('SNP_APP');
    my $SNP_APP_SERVER_KEY = glib_cgi_05::param('SNP_APP_SERVER_KEY');
    my $SNP_APP_CUSTOM_CSS = glib_cgi_05::param('SNP_APP_CUSTOM_CSS');

    my $SNP_APP_BOXMSG_BUTTON_SUBSCRIBE = glib_cgi_05::param('SNP_APP_BOXMSG_BUTTON_SUBSCRIBE');
    my $SNP_APP_BOXMSG_BUTTON_UNSUBSCRIBE = glib_cgi_05::param('SNP_APP_BOXMSG_BUTTON_UNSUBSCRIBE');
    my $SNP_APP_BOXMSG_SUBSCRIBE_INVITATION = glib_cgi_05::param('SNP_APP_BOXMSG_SUBSCRIBE_INVITATION');
    my $SNP_APP_BOXMSG_SUBSCRIBED = glib_cgi_05::param('SNP_APP_BOXMSG_SUBSCRIBED');
    my $SNP_APP_BOXMSG_NOTIFICATION_DENIED = glib_cgi_05::param('SNP_APP_BOXMSG_NOTIFICATION_DENIED');
    my $SNP_APP_BOXMSG_NOT_SUPPORTED = glib_cgi_05::param('SNP_APP_BOXMSG_NOT_SUPPORTED');

    my $SNP_APP_MODAL_SHOW = glib_cgi_05::param('SNP_APP_MODAL_SHOW');
    my $SNP_APP_MODAL_DELAY = glib_cgi_05::param('SNP_APP_MODAL_DELAY');
    my $SNP_APP_MODAL_ICON_IMG = glib_cgi_05::param('SNP_APP_MODAL_ICON_IMG');
    my $SNP_APP_MODAL_BODY_TEXT = glib_cgi_05::param('SNP_APP_MODAL_BODY_TEXT');
    my $SNP_APP_MODAL_BUTTON_ACCEPT = glib_cgi_05::param('SNP_APP_MODAL_BUTTON_ACCEPT');
    my $SNP_APP_MODAL_BUTTON_CANCEL = glib_cgi_05::param('SNP_APP_MODAL_BUTTON_CANCEL');

    if ($SNP_APP_MODAL_SHOW eq 'SI') {
        $SNP_APP_MODAL_SHOW = 'true';
    } else {
        $SNP_APP_MODAL_SHOW = 'false';
    }

    my $dst_js_dir = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}/js";
    my $plt_js = "$prontus_varglb::DIR_SERVER/prontus/cpan/plantillas/js/prontusPushConfig.js";
    my $API_SERVER_WRAPPER = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_PROTOCOLO_FRONTEND'}://";
    $API_SERVER_WRAPPER .= $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'};

    glib_fildir_03::check_dir($dst_js_dir);

    if ($SNP_APP eq 'SI') {
        my $buffer = glib_fildir_03::read_file($plt_js);

        $buffer =~ s/%%snp_app_custom_css%%/$SNP_APP_CUSTOM_CSS/g;
        $buffer =~ s/%%snp_app_server_key%%/$SNP_APP_SERVER_KEY/g;
        $buffer =~ s/%%_prontus_id%%/$prontus_varglb::PRONTUS_ID/g;
        $buffer =~ s/%%api_server_wrapper%%/$API_SERVER_WRAPPER/g;

        $buffer =~ s/%%snp_app_boxmsg_button_subscribe%%/$SNP_APP_BOXMSG_BUTTON_SUBSCRIBE/g;
        $buffer =~ s/%%snp_app_boxmsg_button_unsubscribe%%/$SNP_APP_BOXMSG_BUTTON_UNSUBSCRIBE/g;
        $buffer =~ s/%%snp_app_boxmsg_subscribe_invitation%%/$SNP_APP_BOXMSG_SUBSCRIBE_INVITATION/g;
        $buffer =~ s/%%snp_app_boxmsg_subscribed%%/$SNP_APP_BOXMSG_SUBSCRIBED/g;
        $buffer =~ s/%%snp_app_boxmsg_notification_denied%%/$SNP_APP_BOXMSG_NOTIFICATION_DENIED/g;
        $buffer =~ s/%%snp_app_boxmsg_not_supported%%/$SNP_APP_BOXMSG_NOT_SUPPORTED/g;

        $buffer =~ s/%%snp_app_modal_show%%/$SNP_APP_MODAL_SHOW/g;
        $buffer =~ s/%%snp_app_modal_delay%%/$SNP_APP_MODAL_DELAY/g;
        $buffer =~ s/%%snp_app_modal_icon_img%%/$SNP_APP_MODAL_ICON_IMG/g;
        $buffer =~ s/%%snp_app_modal_body_text%%/$SNP_APP_MODAL_BODY_TEXT/g;
        $buffer =~ s/%%snp_app_modal_button_accept%%/$SNP_APP_MODAL_BUTTON_ACCEPT/g;
        $buffer =~ s/%%snp_app_modal_button_cancel%%/$SNP_APP_MODAL_BUTTON_CANCEL/g;

        glib_fildir_03::write_file("$dst_js_dir/prontusPushNotification.js", $buffer);
    } else {
        unlink("$dst_js_dir/prontusPushNotification.js");
    }
}


sub guardarListUrlF5 {
    my @params = glib_cgi_05::param();
    my @urls_insertadas;

    foreach my $param (@params) {
        if ($param =~ /^urlf5_list_url(\d+)$/) {
            my $num = $1;
            my $list = glib_cgi_05::param("list_plt_$num");
            my $is_new = glib_cgi_05::param("new_urlf5_list_url$num");
            my $url = glib_cgi_05::param($param);
            my $file = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_LIST/$list";
            my $old_url = glib_cgi_05::param("urlf5_list_old_url$num");
            my $removed = glib_cgi_05::param("quitar_list$num");

            next if (!$url);

            # lib_stdlog::print_err("num[$num] list[$list] url[$url] file[$file] old_url[$old_url] removed[$removed]\n");

            if ($removed ne '' && $old_url ne '') {
                my $old_url_file = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_LIST/$removed";
                my ($res, $msg) = lib_friendly::deleteFriendly($old_url);
                my %options = (
                    'type'          => 'list',
                    'subtype'       => '',
                    'subtype_id'    => 0,
                    'url'           => $old_url,
                    'file'          => $old_url_file,
                    'prontus'       => $prontus_varglb::PRONTUS_ID
                );

                lib_urlf5::borrar_url($BD, \%options);
                next;
            }

            if ($url eq $old_url) {
                my ($res, $data, $msg) = lib_friendly::insertFriendly($url, $file, 200);
                if ($res != 1) {
                    glib_html_03::print_json_result(0, lib_friendly::get_message('cfg_error_friendly'). "[$url]". lib_friendly::get_message($msg));
                }
                next;
            }

            # Se guardó el CFG con la url vacia.
            if ($url eq '' && $old_url ne '' && $list ne '') {
                my ($res, $msg) = lib_friendly::deleteFriendly($old_url);
                my %options = (
                    'type'          => 'list',
                    'subtype'       => '',
                    'subtype_id'    => 0,
                    'url'           => $old_url,
                    'file'          => $file,
                    'prontus'       => $prontus_varglb::PRONTUS_ID
                );

                lib_urlf5::borrar_url($BD, \%options);
                next;
            }

            if ($url ne '' && $list ne '') {
                my ($res, $path, $msg) = lib_friendly::readFriendly($url);

                if ($res != 0) {
                    &urlF5Rollback(\@urls_insertadas);
                    glib_html_03::print_json_result(0,lib_friendly::get_message('urlf5_error_url_exists'). "[$url]");
                } else {
                    my $data;
                    ($res, $data, $msg) = lib_friendly::insertFriendly($url, $file, 200);

                    if ($res != 1) {
                        &urlF5Rollback(\@urls_insertadas);
                        glib_html_03::print_json_result(0, lib_friendly::get_message('cfg_error_friendly'). "[$url]". lib_friendly::get_message($msg));
                    } else {
                        push @urls_insertadas, $url;

                        my %options = (
                            'type'          => 'list',
                            'subtype'       => '',
                            'subtype_id'    => 0,
                            'file'          => $file,
                            'url'           => $url,
                            'prontus'       => $prontus_varglb::PRONTUS_ID
                        );

                        lib_urlf5::insert_url($BD, \%options);
                    }
                }

                if ($old_url ne '' && $url ne $old_url) {
                    # Borra la antigua.
                    ($res, $msg) = lib_friendly::deleteFriendly($old_url);
                    my %options = (
                        'type'          => 'port',
                        'subtype'       => '',
                        'subtype_id'    => 0,
                        'url'           => $old_url,
                        'file'          => $file,
                        'prontus'       => $prontus_varglb::PRONTUS_ID
                    );

                    lib_urlf5::borrar_url($BD, \%options);
                }
            }
        }
    }
    lib_prontus::send_signal('reset_url_cache');
}


sub guardarPortUrlF5 {
    my @params = glib_cgi_05::param();
    my @urls_insertadas;

    foreach my $param (sort @params) {
        if ($param =~ /^urlf5_port_url(\d+)$/) {
            my $num = $1;
            my $portada = glib_cgi_05::param("portada_$num");
            my $url = glib_cgi_05::param($param);
            my $file = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_EDIC/base/port/$portada";
            my $old_url = glib_cgi_05::param("urlf5_port_old_url$num");
            my $old_url_file = glib_cgi_05::param("urlf5_port_old_url_file$num");
            my $removed = glib_cgi_05::param("urlf5_port_remove$num");

            # Se elimino la portada de la configuación, se debe eliminar el friendly.
            if ($removed eq 's' && $old_url ne '') {
                # Se elimina la guardada en la base de datos no la que viene del form.
                my ($res, $msg) = lib_friendly::deleteFriendly($old_url);
                my %options = (
                    'type'          => 'port',
                    'subtype'       => 'port',
                    'subtype_id'    => 0,
                    'url'           => $old_url,
                    'file'          => $old_url_file,
                    'prontus'       => $prontus_varglb::PRONTUS_ID
                );

                lib_urlf5::borrar_url($BD, \%options);
                next;
            }

            # Se guardó el CFG con la url vacia. Se borro la url friendly que tenia la portada
            if ($url eq '' && $old_url ne '' && $file ne '') {
                my ($res, $msg) = lib_friendly::deleteFriendly($old_url);
                my %options = (
                    'type'          => 'port',
                    'subtype'       => 'port',
                    'subtype_id'    => 0,
                    'url'           => $old_url,
                    'file'          => $file,
                    'prontus'       => $prontus_varglb::PRONTUS_ID
                );

                lib_urlf5::borrar_url($BD, \%options);
                if ($old_url eq '/') {
                    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
                        $old_url = "/$mv";
                        my ($res, $msg) = lib_friendly::deleteFriendly($old_url);
                        # se borra de bd
                        $options{'url'} = "/$mv";
                        lib_urlf5::borrar_url($BD, \%options);
                    }
                }
                lib_prontus::updateSeoPort($file, $file);
                next;
            }

            if ($url ne '' && $file ne '') {
                my ($res, $msg) = lib_urlf5::guardar_url($BD, $url, $file, 'port', 'port', 0, $prontus_varglb::PRONTUS_ID);
                if ($url eq '/') {
                    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
                        my $mv_file = $file;
                        $mv_file =~ s|(.+?/port)(/.+)|$1-$mv$2|;
                        my ($res, $msg) = lib_urlf5::guardar_url($BD, "/$mv", $mv_file, 'redirect', '200', 0, $prontus_varglb::PRONTUS_ID);
                    }
                }
                if ($res) {
                    lib_prontus::updateSeoPort($file, $url);
                } else {
                    &urlF5Rollback(\@urls_insertadas);
                    glib_html_03::print_json_result(0,lib_friendly::get_message('urlf5_error_url_exists'). "[$url]");
                }
            } else {
                lib_prontus::updateSeoPort($file, $file);
            }
        }
    }
    lib_prontus::send_signal('reset_url_cache');
}

sub urlF5Rollback {
    my @list = @{$_[0]};
    my ($res, $msg);

    foreach my $url (@list) {
        ($res, $msg) = lib_friendly::deleteFriendly($url);
    }
}

sub guardarCFG {
    my ($cfg, $buffer) = @_;

    my $nomcfg = "$prontus_varglb::PRONTUS_ID.cfg";

    # Consideracion especial para el buscador.
    if ($cfg eq 'buscador') {
        $nomcfg = 'buscador_prontus.cfg';
    }

    # Guardar respaldo del archivo.
    my $dir_backup = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/_unused";
    glib_fildir_03::check_dir($dir_backup);

    # lib_stdlog::print_err("Copia: $prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/$nomcfg => $dir_backup/$nomcfg.bak\n");
    File::Copy::copy("$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/$nomcfg", "$dir_backup/$nomcfg.bak");

    # carga configuracion actual para mantener orden
    my $current_cfg = glib_fildir_03::read_file("$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/$nomcfg");
    my %CONFIG;
    while($current_cfg =~ /(\[([^\]]+)\].+\[\/\2\])/sg) {
        $CONFIG{$2} = $1;
    }

    # Arma buffer a guardar.
    my $mod_date = "[MODIFICADO EN GUI - " . glib_hrfec_03::get_dtime_pack4() . "]\n\n";
    $buffer =~ s/ +$//g;
    $buffer = "[$cfg.cfg]\n$mod_date$buffer\[/$cfg.cfg]";
    $CONFIG{"$cfg.cfg"} = $buffer;

    # arma archivo de configuracion final ordenado
    my $final_conf = '';
    foreach my $key (sort keys %CONFIG) {
        $final_conf .= $CONFIG{$key}. "\n";
    }

    # Escribir archivo.
    glib_fildir_03::write_file("$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/$nomcfg", $final_conf);
}

sub validarXcoding {
    my ($var, $item) = @_;

    # Validar existencia directorio de FFMPEG. (DIR_FFMPEG)
    if ($var eq 'DIR_FFMPEG') {
        if ($item =~ /[^\w\-\/\.]/s) {
            glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cfg_xcode_dir_requirements', $item, 'DIR_FFMPEG'));
        } elsif (!-d $item) {
            glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cfg_xcode_dir_not_exist', $item, 'DIR_FFMPEG'));
        }
    }

    if ($var eq 'MAX_VIDEO_BITRATE' && $item !~ /^[0-9]+$/) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cfg_not_numeric', $var));
    }

    if ($var eq 'MAX_AUDIO_BITRATE' && $item !~ /^[0-9]+$/) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cfg_not_numeric', $var));
    }

    if ($var eq 'XCODE_MAX_PIXEL' && $item !~ /^[0-9]+$/) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cfg_not_numeric', $var));
    }

    if ($var eq 'XCODE_MAX_PARALELO' && $item !~ /^[0-9]+$/) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cfg_not_numeric_not_zero', $var));
    }

    if ($var eq 'XCODE_MAX_PARALELO' && $item < 1) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cfg_not_numeric_not_zero', $var));
    }

    # Validar existencia directorio temporal de trabajo para transcodificar. (RUTA_TEMPORAL_XCODING)
    if ($var eq 'RUTA_TEMPORAL_XCODING') {
        if ($item =~ /[^\w\-\/\.]/s) {
            glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cfg_xcode_dir_requirements', $item, 'RUTA_TEMPORAL_XCODING'));
        } elsif (!-d $item) {
            glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cfg_xcode_dir_not_exist', $item, 'RUTA_TEMPORAL_XCODING'));
        }
    }
}

sub validarCloudFlare {
    my ($var, $item) = @_;

    if ($var eq 'CLOUDFLARE_EMAIL' && $item  ne '' && $item !~ /^[a-zA-Z\_\-\.0-9]+@[a-zA-Z\_\-0-9]+\.[0-9a-zA-Z\.\-\_]+$/) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cfg_invalid_email', $item));
    }
}

sub validarTax {
    my ($var, $item) = @_;

    if ($var eq 'TAXPORT_MAXARTICS') {
        if ($item > $prontus_varglb::TAXPORT_MAXARTICS_SECURITY) {
            glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cfg_invalid_email', $prontus_varglb::TAXPORT_MAXARTICS_SECURITY));
        }
    }
}

sub validarSearch { # solo vacios.
    my ($var) = @_;

    if ($var eq 'FIDS') {
        glib_html_03::print_json_result(0, lib_lang::get_message('cfg_error_min_fids'));
    }
}

sub validarVar {
    my ($var, $item) = @_;

    if ($var eq 'POST_PROCESO') {
        if (($item =~ /^\w/) || ($item =~ /^\.\.(\/|\\)\w/)) {
            # Verificar que exista archivo.
            if (!-f "$prontus_varglb::DIR_SERVER/$prontus_varglb::DIR_CGI_CPAN/$item") {
                glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cfg_error_pproc_not_found', "$prontus_varglb::DIR_SERVER/$prontus_varglb::DIR_CGI_CPAN/$item"));
            }
        } else {
            glib_html_03::print_json_result(0, lib_lang::get_message('cfg_error_dir'));
        }
    }

    # Validar existencia de script para cuota
    if ($var eq 'SCRIPT_QUOTA') {
        if (!-e $prontus_varglb::DIR_SERVER . $item) {
            glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cfg_error_script_quota_not_found', $item));
        }
    }

    # El formato debe ser wXh
    if ($var eq 'FOTO_MAX_PIXEL') {
        if ($item !~ /^\d+x\d+$/) {
            glib_html_03::print_json_result(0, lib_lang::get_message('cfg_invalid_foto_max_pixel'));
        }
    }

    # Si es la version 3 de friendly url se valida que el id de prontus no tenga underscore.
    if ($var eq 'FRIENDLY_URLS_ENABLE' && $item eq '3') {
        if ($prontus_varglb::PRONTUS_ID =~ /_/) {
            glib_html_03::print_json_result(0, lib_lang::get_message('cfg_friendly_3_invalid_prontus_name'));
        }
    }

    if ($var eq 'FRIENDLY_URLS_LARGO_TITULAR') {
        $item += 0; # forzamos conversion a numero
        my $max_chars = 150; # este es un límite dado por la db.
        if ($item > $max_chars) {
            glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cfg_friendly_max_title_length', $max_chars));
        }
    }
}


sub validarArt {
    my ($type, $item) = @_;

    # validar existencia de fids y plantillas.
    if ($type eq 'FORM_PLTS') {
        $item =~ /([^:]+):([^(]+)\((.*?)\)\((.*?)\)/;
        my ($fid, $nom, $plts, $plts_paralelas) = ($1, $2, $3, $4);

        my $dir_fid = $prontus_varglb::DIR_SERVER . '/' . $prontus_varglb::PRONTUS_ID . '/cpan/fid/';
        if (!-f $dir_fid . $fid . '.html') {
            glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cfg_fid_not_found', "$prontus_varglb::PRONTUS_ID/cpan/fid/$fid.html"));
        }
        # Validar que venga el nombre del FID.
        if ($nom eq '') {
            glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cfg_fid_required_name', $fid));
        } elsif ($nom =~ /\(|\)/) {
            glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cfg_fid_invalid_name', $nom));
        }
        # Validar que vengan alguna plantilla.
        if ($plts eq '') {
            glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cfg_fid_invalid_template', $fid));
        }
        my $dir_plantilla = $prontus_varglb::DIR_SERVER . '/' . $prontus_varglb::PRONTUS_ID . '/plantillas/artic/fecha/pags/';
        my @plantillas = split(/;/, $plts);
        foreach my $plt (@plantillas) {
            if (!-f $dir_plantilla . $plt) {
                glib_html_03::print_json_result(0, lib_lang::get_message('cfg_fid_template_not_found') ."[$fid][$nom][$prontus_varglb::PRONTUS_ID/plantillas/artic/fecha/pags/$plt]");
            }
        }
    }
}

sub validarArtEliminacion {
    # No se puede quitar un FID que tenga artículos asociados.

    my @quitar = glib_cgi_05::param('quitar[]');
    my $base;

    # Conectar a BD si es que no viene la conexion
    if (!ref($base)) {
        # lib_stdlog::print_err("connect a BD dentro\n");
        my $msg_err_bd;
        ($base, $msg_err_bd) = lib_bd::conectar_prontus_bd();
        if (!ref($base)) {
            glib_html_03::print_json_result(0, $msg_err_bd);
        }
    }

    my $msgerr = '';
    foreach my $fid (@quitar) {
        if ($fid ne '') {
            my $art_table = lib_utils::get_table('art');
            my $sql = "select count(*) as existe from $art_table where art_tipoficha = ? ";
            my $existe;
            my @params = ($fid);
            my $salida = glib_dbi_03::ejecutar_sql_param($base, $sql, \@params);
            $salida->bind_columns(undef, \($existe));
            $salida->fetch;
            $salida->finish;
            if ($existe gt 0) {
                $msgerr = $msgerr . lib_lang::get_interpolated_message('cfg_fid_in_use', $fid, $existe)."\n";
            }
        }
    }

    if ($msgerr ne '') {
        glib_html_03::print_json_result(0, $msgerr);
    }
}

sub probarConexionBD {
    # Probar conexion a la BD con los datos ingresados por el usuario.
    my $USER_BD = glib_cgi_05::param('USER_BD');
    my $NOM_BD = glib_cgi_05::param('NOM_BD');
    my $SERVER_BD = glib_cgi_05::param('SERVER_BD');
    my $PWD_BD = glib_cgi_05::param('PWD_BD');

    my $msg_ret = '';
    my $base = DBI->connect("DBI:mysql:$NOM_BD:$SERVER_BD", $USER_BD, $PWD_BD, {'PrintError'=>1})
      || warn "DBI Error Code: [$DBI::err][$DBI::errstr] ";

    if ($DBI::err) {
        $msg_ret = lib_lang::get_message('cfg_error_mysql_connect');
        $msg_ret .= "Cod[$DBI::err][$DBI::errstr]\n";
        glib_html_03::print_json_result(0, $msg_ret);
    }
}

sub validarPort {
    my ($var, $item) = @_;

    my $dir_portada = $prontus_varglb::DIR_SERVER . '/' . $prontus_varglb::PRONTUS_ID . '/plantillas/edic/nroedic/port/';
    my $dir_portada_site = $prontus_varglb::DIR_SERVER . '/' . $prontus_varglb::PRONTUS_ID . '/site/edic/base/port/';

    if ($var eq 'PORT_PLTS') {
        my ($item1, $item3) = ('', '');

        if ($item =~ /(.*?)\((.*?)\)\((.*?)\)/) {
            $item1 = $1;
            $item3 = $3;
        }

        if ($item1 ne '') {
            if ($item1 !~ /^[a-zA-Z0-9_]+\.[a-zA-Z0-9_]+$/) {
                glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cfg_invalid_port_name', $item1));
            }
            if (!-f $dir_portada . $item1) {
                glib_html_03::print_json_result(0, lib_lang::get_message('cfg_port_template_not_found'). "[$prontus_varglb::PRONTUS_ID/plantillas/edic/nroedic/$item1]");
            }
        }

        # validar portadas paralelas.
        if ($item3 ne '') {
            my @paralelas = split(/;/, $item3);
            foreach my $var (@paralelas) {
                if ($var !~ /^[a-zA-Z0-9_]+\.[a-zA-Z0-9_]+$/) {
                    glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cfg_port_par_invalid_name', $var));
                }
                if (!-f $dir_portada . $var) {
                    glib_html_03::print_json_result(0, lib_lang::get_message('cfg_port_par_template_not_found'). "[/$prontus_varglb::PRONTUS_ID/plantillas/edic/nroedic/port/$var]");
                }
            }
        }

    } elsif ($var eq 'PORT_INI_SELECTED') {
        if (!-f $dir_portada . $item) {
            glib_html_03::print_json_result(0, lib_lang::get_message('cfg_port_ini_not_found'). "[/$prontus_varglb::PRONTUS_ID/plantillas/edic/nroedic/port/$item]");
        }
    } elsif ($var eq 'BASE_PORTS') {
        foreach my $subitem (split(',', $item)) {
            if (!-f $dir_portada . $subitem) {
                glib_html_03::print_json_result(0, lib_lang::get_message('cfg_port_base_not_found'). "[/$prontus_varglb::PRONTUS_ID/plantillas/edic/nroedic/port/$subitem]");
            }
        }
    } elsif ($var eq 'PORT_HOME') {
        if (!-f $dir_portada_site . $item) {
            glib_html_03::print_json_result(0, lib_lang::get_message('cfg_port_home_not_found'). "[$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}/edic/base/port/$item]");
        } else {
            glib_fildir_03::check_dir("$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}/edic/base/home/");
            # Crear link simbólico hacia la portada.
            my $path_home_index = $prontus_varglb::DIR_SERVER . '/' . $prontus_varglb::PRONTUS_ID . '/site/edic/base/home/index.html';
            my $cmd = "ln -s $dir_portada_site$item $path_home_index";
            unlink $path_home_index if (-f $path_home_index || -l $path_home_index);
            system $cmd;

            my $mv_dir_portada_site = $dir_portada_site;
            chop $mv_dir_portada_site;
            foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
                # Crear link simbólico hacia la portada por cada multivista ---- Dar de BAJA este
                my $path_home_index = $prontus_varglb::DIR_SERVER . '/' . $prontus_varglb::PRONTUS_ID . '/site/edic/base/home/index_'.$mv.'.html';
                my $path_home_port = "$mv_dir_portada_site-$mv/$item";
                my $cmd = "ln -s $path_home_port $path_home_index";
                unlink $path_home_index if (-f $path_home_index || -l $path_home_index);
                system $cmd;

                # Crear link simbólico hacia la portada por cada multivista - Este es el  link que vale
                $path_home_index = $prontus_varglb::DIR_SERVER . '/' . $prontus_varglb::PRONTUS_ID . '/site/edic/base/home/index-'.$mv.'.html';
                $path_home_port = "$mv_dir_portada_site-$mv/$item";
                $cmd = "ln -s $path_home_port $path_home_index";
                unlink $path_home_index if (-f $path_home_index || -l $path_home_index);
                system $cmd;
            }
        }
    }
}


sub validarUsr {
    my ($var, $item) = @_;

    if ($var eq 'PRONTUS_SSO_MASTER_ID' && $item ne '') {
        if (lib_utils::valida_prontus($item)) {
            my $buffer_conf = glib_fildir_03::read_file("$prontus_varglb::DIR_SERVER/$item/cpan/$item.cfg");
            # verificamos que sea un prontus configurado como SSO master
            if (!($buffer_conf  =~ /PRONTUS_SSO\s*=\s*["|']SI["|']/ && $buffer_conf  =~ /PRONTUS_SSO_MASTER\s*=\s*["|']SI["|']/)) {
                glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('cfg_sso_invalid_master', $item));
            }
        } else {
            glib_html_03::print_json_result(0, lib_lang::get_message('cfg_sso_invalid_prontus'));
        }
    }
}
