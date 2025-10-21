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
# Presentar las opciones de configuración
# ---------------------------------------------------------------

# -------------------------------BEGIN SCRIPT---------------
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
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_conf_var.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    # Se parsean las vars de configuracion.
    $pagina = &parseaVarsVar($pagina);

    lib_utils::print_html($pagina);
}

sub parseaVarsVar {
    my $pagina = $_[0];

    my ($loop, $buffer, $temp);

    my $cont = 1;

    my %PORTS_TO_ORDER;
    foreach my $key (sort {$a cmp $b} keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}}) {
        my $name = $key;
        $name =  $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$key}{'label'} if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PORT_PLTS'}{$key}{'label'} ne '');
        next if ($key =~ /^\./);
        $name =~ s/^\s+//;
        $name =~ s/\s+$//;
        if ($name =~ /(.*?)\.(.*?)$/) {
            $name =~ s/\.$2//g;
        }

        $PORTS_TO_ORDER{$key} = $name;
    }

    # -var.cfg
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CONTROL_FECHA'} eq 'SI') {
        $pagina =~ s/%%control_fecha_si%%/ checked="checked"/g;
        $pagina =~ s/%%control_fecha_no%%//g;
    } else {
        $pagina =~ s/%%control_fecha_si%%//g;
        $pagina =~ s/%%control_fecha_no%%/ checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ACTUALIZACIONES'} eq 'SI') {
        $pagina =~ s/%%actualizaciones_si%%/ checked="checked"/g;
        $pagina =~ s/%%actualizaciones_no%%//g;
    } else {
        $pagina =~ s/%%actualizaciones_si%%//g;
        $pagina =~ s/%%actualizaciones_no%%/ checked="checked"/g;
    }

    $pagina =~ s/%%friendly_urls_largo_titular%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_LARGO_TITULAR'}/g;
    $pagina =~ s/%%friendly_v5_url_prefix%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URL_PREFIX'}/g;
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_V4_INCLUDE_PRONTUS_ID'} eq 'SI') {
        $pagina =~ s/%%friendly_v4_include_prontus_id_si%%/ checked="checked"/g;
        $pagina =~ s/%%friendly_v4_include_prontus_id_no%%//g;
    } else {
        $pagina =~ s/%%friendly_v4_include_prontus_id_si%%//g;
        $pagina =~ s/%%friendly_v4_include_prontus_id_no%%/ checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_INCLUDE_VIEW_NAME'} eq 'SI') {
        $pagina =~ s/%%friendly_include_view_name_si%%/ checked="checked"/g;
        $pagina =~ s/%%friendly_include_view_name_no%%//g;
    } else {
        $pagina =~ s/%%friendly_include_view_name_si%%//g;
        $pagina =~ s/%%friendly_include_view_name_no%%/ checked="checked"/g;
    }

    # urls para multitags
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'INCLUIR_PRONTUS_ID_URL'} eq 'SI') {
        $pagina =~ s/%%incluir_prontus_id_url_si%%/ checked="checked"/g;
        $pagina =~ s/%%incluir_prontus_id_url_no%%//g;
    } else {
        $pagina =~ s/%%incluir_prontus_id_url_si%%//g;
        $pagina =~ s/%%incluir_prontus_id_url_no%%/ checked="checked"/g;
    }

    # variables para configurar recaptcha google
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CAPTCHA_OBLIGATORIO'} eq 'SI') {
        $pagina =~ s/%%captcha_obligatorio_si%%/ checked="checked"/g;
        $pagina =~ s/%%captcha_obligatorio_no%%//g;
    } else {
        $pagina =~ s/%%captcha_obligatorio_si%%//g;
        $pagina =~ s/%%captcha_obligatorio_no%%/ checked="checked"/g;
    }

    $pagina =~ s/%%recaptcha_api_url%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'RECAPTCHA_API_URL'}/g;
    $pagina =~ s/%%recaptcha_secret_code%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'RECAPTCHA_SECRET_CODE'}/g;
    $pagina =~ s/%%recaptcha_sitekey%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'RECAPTCHA_SITEKEY'}/g;
    $pagina =~ s/%%recaptcha_v3_score%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'RECAPTCHA_V3_SCORE'}/g;

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'BLOQUEO_EDICION'} eq '0' || $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'BLOQUEO_EDICION'} eq '') {
        $pagina =~ s/%%bloqueo_edicion_v0%%/ checked="checked"/g;
        $pagina =~ s/%%bloqueo_edicion_v1%%//g;
        $pagina =~ s/%%bloqueo_edicion_v2%%//g;
    } elsif ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'BLOQUEO_EDICION'} eq '1') {
        $pagina =~ s/%%bloqueo_edicion_v0%%//g;
        $pagina =~ s/%%bloqueo_edicion_v1%%/ checked="checked"/g;
        $pagina =~ s/%%bloqueo_edicion_v2%%//g;
    } elsif ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'BLOQUEO_EDICION'} eq '2') {
        $pagina =~ s/%%bloqueo_edicion_v0%%//g;
        $pagina =~ s/%%bloqueo_edicion_v1%%//g;
        $pagina =~ s/%%bloqueo_edicion_v2%%/ checked="checked"/g;
    }

    my $friendlyVer = '%%friendly_urls_v' . lc($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'}) . '%%';

    $pagina =~ s/$friendlyVer/ checked="checked"/g;
    $pagina =~ s/%%friendly_urls_vn%%//g;
    $pagina =~ s/%%friendly_urls_v5%%//g;

    my $buffer_friendly = '';
    $pagina =~ /<!--LOOP_FRIENDLY_EXCLUDE_FID-->(.*?)<!--\/LOOP_FRIENDLY_EXCLUDE_FID-->/s;
    my $loop_friendly = $1;

    foreach my $fid (sort keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}}) {
        my $temp_friendly = $loop_friendly;
        $temp = $loop;

        $temp =~ s/%%archivofid%%/$fid/g;
        $temp =~ s/%%nombrefid%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$fid}{'label'}/g;
        $temp =~ s/%%num%%/$cont/g;

        $temp_friendly =~ s/%%archivofid%%/$fid/g;
        $temp_friendly =~ s/%%nombrefid%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$fid}{'label'}/g;
        $temp_friendly =~ s/%%num%%/$cont/g;

        if (defined($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_EXCLUDE_FID'}{$fid})) {
            $temp_friendly =~ s/%%checked%%/ checked="checked"/g;
        } else {
            $temp_friendly =~ s/%%checked%%//g;
        }

        $buffer = $buffer . $temp;
        $buffer_friendly = $buffer_friendly . $temp_friendly;
        $cont++;
    }

    $pagina =~ s/<!--LOOP_FRIENDLY_EXCLUDE_FID-->.*?<!--\/LOOP_FRIENDLY_EXCLUDE_FID-->/$buffer_friendly/sg;

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ARTIC_ACTUALIZA_PORTS'} eq 'SI') {
        $pagina =~ s/%%artic_actualiza_ports_si%%/ checked="checked"/g;
        $pagina =~ s/%%artic_actualiza_ports_no%%//g;
    } else {
        $pagina =~ s/%%artic_actualiza_ports_si%%//g;
        $pagina =~ s/%%artic_actualiza_ports_no%%/ checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ABRIR_FIDS_NEW_TAB'} eq 'SI') {
        $pagina =~ s/%%abrir_fids_new_tab_si%%/ checked="checked"/g;
        $pagina =~ s/%%abrir_fids_new_tab_no%%//g;
    } else {
        $pagina =~ s/%%abrir_fids_new_tab_si%%//g;
        $pagina =~ s/%%abrir_fids_new_tab_no%%/ checked="checked"/g;
    }

    $pagina =~ s/%%server_smtp%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_SMTP'}/g;
    $pagina =~ s/%%prontus_mail_domain%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_MAIL_DOMAIN'}/g;
    $pagina =~ s/%%public_server_name%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'}/g;
    $pagina =~ s/%%cpan_server_name%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'}/g;

    my $permitidos_vista = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'UPLOADS_PERMITIDOS'};
    $permitidos_vista =~ s/(,)/, /g;
    $pagina =~ s/%%uploads_permitidos%%/$permitidos_vista/g;

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORMATO_HTML_VTXT'} eq 'XHTML') {
        $pagina =~ s/%%formato_html_vtxt_x%%/ selected="selected"/g;
        $pagina =~ s/%%formato_html_vtxt_h%%//g;
    } else { #DTD = HTML, caso default.
        $pagina =~ s/%%formato_html_vtxt_x%%//g;
        $pagina =~ s/%%formato_html_vtxt_h%%/ selected="selected"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'VTXT_ENCODE_CHARS'} eq 'SI') {
        $pagina =~ s/%%vtxt_encode_chars_si%%/ checked="checked"/g;
        $pagina =~ s/%%vtxt_encode_chars_no%%//g;
    } else {
        $pagina =~ s/%%vtxt_encode_chars_si%%//g;
        $pagina =~ s/%%vtxt_encode_chars_no%%/ checked="checked"/g;
    }

	if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'VTXT_PRONTUS_CARDS'} eq 'SI') {
		$pagina =~ s/%%vtxt_prontus_cards_si%%/ checked="checked"/g;
		$pagina =~ s/%%vtxt_prontus_cards_no%%//g;
	} else {
		$pagina =~ s/%%vtxt_prontus_cards_si%%//g;
		$pagina =~ s/%%vtxt_prontus_cards_no%%/ checked="checked"/g;
	}

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ENABLE_SPELL_CHECKER'} eq 'SI') {
        $pagina =~ s/%%enable_spell_checker_si%%/ checked="checked"/g;
        $pagina =~ s/%%enable_spell_checker_no%%//g;
    } else {
        $pagina =~ s/%%enable_spell_checker_si%%//g;
        $pagina =~ s/%%enable_spell_checker_no%%/ checked="checked"/g;
    }

    # Por defecto esta varglb va habilitada, para regenerar taxports normalmente.
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'REGENERACION_TAX_TAG'} eq 'NO') {
        $pagina =~ s/%%regeneracion_tax_tag_si%%//g;
        $pagina =~ s/%%regeneracion_tax_tag_no%%/ checked="checked"/g;
    } else {
        $pagina =~ s/%%regeneracion_tax_tag_si%%/ checked="checked"/g;
        $pagina =~ s/%%regeneracion_tax_tag_no%%//g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_CSV_CHARSET'} eq 'iso-8859-1') {
        $pagina =~ s/%%form_csv_charset_1%%//g;
        $pagina =~ s/%%form_csv_charset_2%%/ selected="selected"/g;
    } else {
        $pagina =~ s/%%form_csv_charset_1%%/ selected="selected"/g;
        $pagina =~ s/%%form_csv_charset_2%%//g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_INCLUIR_ADJUNTO'} eq 'NO') {
        $pagina =~ s/%%form_incluir_adjunto_si%%//g;
        $pagina =~ s/%%form_incluir_adjunto_no%%/ checked="checked"/g;
    } else {
        $pagina =~ s/%%form_incluir_adjunto_si%%/ checked="checked"/g;
        $pagina =~ s/%%form_incluir_adjunto_no%%//g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_ACTIVO'} eq 'SI') {
        $pagina =~ s/%%seo_activo_si%%/ checked="checked"/g;
        $pagina =~ s/%%seo_activo_no%%//g;
    } else {
        $pagina =~ s/%%seo_activo_si%%//g;
        $pagina =~ s/%%seo_activo_no%%/ checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_MV'} eq 'SI') {
        $pagina =~ s/%%seo_mv_si%%/ checked="checked"/g;
        $pagina =~ s/%%seo_mv_no%%//g;
    } else {
        $pagina =~ s/%%seo_mv_si%%//g;
        $pagina =~ s/%%seo_mv_no%%/ checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'HABILITAR_PLUGINS'} eq 'SI') {
        $pagina =~ s/%%habilitar_plugins_si%%/ checked="checked"/g;
        $pagina =~ s/%%habilitar_plugins_no%%//g;
    } else {
        $pagina =~ s/%%habilitar_plugins_si%%//g;
        $pagina =~ s/%%habilitar_plugins_no%%/ checked="checked"/g;
    }

    $pagina =~ s/%%post_proceso%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'POST_PROCESO'}{'ART-BORRAR'}/g;

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'VTXT_RELPATH_LINK'} eq 'SI') {
        $pagina =~ s/%%vtxt_relpath_link_si%%/ checked="checked"/g;
        $pagina =~ s/%%vtxt_relpath_link_no%%//g;
    } else {
        $pagina =~ s/%%vtxt_relpath_link_si%%//g;
        $pagina =~ s/%%vtxt_relpath_link_no%%/ checked="checked"/g;
    }

    $pagina =~ s/%%script_quota%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SCRIPT_QUOTA'}/g;
    $pagina =~ s/%%player_embed_video%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PLAYER_EMBED_VIDEO'}/g;
    $pagina =~ s/%%player_embed_audio%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PLAYER_EMBED_AUDIO'}/g;
    $pagina =~ s/%%foto_max_pixel%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FOTO_MAX_PIXEL'}/g;
    $pagina =~ s/%%vtxt_image_size_limit%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'VTXT_IMAGE_SIZE_LIMIT'}/g;

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'REDUCIR_CALIDAD_JPEGS'} eq 'SI') {
        $pagina =~ s/%%reducir_calidad_jpegs_si%%/ checked="checked"/g;
        $pagina =~ s/%%reducir_calidad_jpegs_no%%//g;
    } else {
        $pagina =~ s/%%reducir_calidad_jpegs_si%%//g;
        $pagina =~ s/%%reducir_calidad_jpegs_no%%/ checked="checked"/g;
    }

    $pagina =~ s/%%nivel_optimizacion_jpg%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'NIVEL_OPTIMIZACION_JPG'}/g;

    $buffer = '';
    $pagina =~ /<!--LOOP_MULTIVISTA-->(.*?)<!--\/LOOP_MULTIVISTA-->/s;
    $loop = $1;
    $cont = 1;
    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        $temp = $loop;
        $temp =~ s/%%mv_valor%%/$mv/g;
        $temp =~ s/%%num%%/$cont/g;
        $buffer = $buffer . $temp;
        $cont++;
    }

    $pagina =~ s/<!--LOOP_MULTIVISTA-->.*?<!--\/LOOP_MULTIVISTA-->/$buffer/sg;

    # Para indicar si se usará HTTPS para el frontend
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_PROTOCOLO_FRONTEND'} eq 'https') {
        $pagina =~ s/%%server_protocolo_frontend_https%%/ checked="checked"/g;
        $pagina =~ s/%%server_protocolo_frontend_http%%//g;
    } else {
        $pagina =~ s/%%server_protocolo_frontend_https%%//g;
        $pagina =~ s/%%server_protocolo_frontend_http%%/ checked="checked"/g;
    }

    # Para indicar si se usará HTTPS para el cpan
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_PROTOCOLO_CPAN'} eq 'https') {
        $pagina =~ s/%%server_protocolo_cpan_https%%/ checked="checked"/g;
        $pagina =~ s/%%server_protocolo_cpan_http%%//g;
    } else {
        $pagina =~ s/%%server_protocolo_cpan_https%%//g;
        $pagina =~ s/%%server_protocolo_cpan_http%%/ checked="checked"/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USAR_PUBLIC_SERVER_NAME_VER_ARTIC'} eq 'SI') {
        $pagina =~ s/%%usar_public_server_name_ver_artic_si%%/ checked="checked"/g;
        $pagina =~ s/%%usar_public_server_name_ver_artic_no%%//g;
    } else {
        $pagina =~ s/%%usar_public_server_name_ver_artic_si%%//g;
        $pagina =~ s/%%usar_public_server_name_ver_artic_no%%/ checked="checked"/g;
    }

    # Configuraciones para Amazon S3
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'S3_HABILITAR'} eq 'SI') {
        $pagina =~ s/%%s3_habilitar_si%%/ checked="checked"/g;
        $pagina =~ s/%%s3_habilitar_no%%//g;
    } else {
        $pagina =~ s/%%s3_habilitar_si%%//g;
        $pagina =~ s/%%s3_habilitar_no%%/ checked="checked"/g;
    }
    $pagina =~ s/%%s3_endpoint%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'S3_ENDPOINT'}/g;
    $pagina =~ s/%%s3_access_key%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'S3_ACCESS_KEY'}/g;
    $pagina =~ s/%%s3_secret_key%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'S3_SECRET_KEY'}/g;
    $pagina =~ s/%%s3_bucket_name%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'S3_BUCKET_NAME'}/g;
    $pagina =~ s/%%s3_antiguedad_minima%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'S3_ANTIGUEDAD_MINIMA'}/g;
    $pagina =~ s/%%s3_bucket_size%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'S3_BUCKET_SIZE'}/g;

    # Servidor de actualizaciones.
    $pagina =~ s/%%update_server%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'UPDATE_SERVER'}/g;

    # Idiomas disponibles para localización
    my %languages = %{lib_lang::get_available_languages()};
    my $idiomas_tpl = "<option value='##key##' ##selected##>##nombre##</option>";
    my $options = '';
    # procesamos la lista de idiomas
    foreach my $lang_key (keys %languages) {
        $options .= $idiomas_tpl;
        $options =~ s/##key##/$lang_key/;
        $options =~ s/##nombre##/$languages{$lang_key}/;
        if ($lang_key eq $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DEFAULT_LANGUAGE'}) {
            $options =~ s/##selected##/selected='selected'/;
        } else {
            $options =~ s/##selected##//;
        }
    }
    $pagina =~ s/%%idiomas_options%%/$options/g;

    return $pagina;
}
