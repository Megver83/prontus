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
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_conf_snp.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    # Se parsean las vars de configuracion.
    $pagina = &parseaVarsSnp($pagina);

    lib_utils::print_html($pagina);
}

sub parseaVarsSnp {
    my $pagina = $_[0];

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_APP'} eq 'SI') {
        $pagina =~ s/%%snp_app_si%%/ checked="checked"/g;
        $pagina =~ s/%%snp_app_no%%//g;
    } else {
        $pagina =~ s/%%snp_app_si%%//g;
        $pagina =~ s/%%snp_app_no%%/ checked="checked"/g;
    }

    $pagina =~ s/%%snp_app_server_key%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_APP_SERVER_KEY'}/g;
    $pagina =~ s/%%snp_api_server%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_API_SERVER'}/g;
    $pagina =~ s/%%snp_api_key%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_API_KEY'}/g;
    $pagina =~ s/%%snp_api_app_id%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_API_APP_ID'}/g;
    $pagina =~ s/%%snp_api_client_id%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_API_CLIENT_ID'}/g;
    $pagina =~ s/%%snp_app_custom_css%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_APP_CUSTOM_CSS'}/g;
    $pagina =~ s/%%snp_app_analytics_utm%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_APP_ANALYTICS_UTM'}/g;

    # Caja de suscripcion (div)
    $pagina =~ s/%%snp_app_boxmsg_button_subscribe%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_APP_BOXMSG_BUTTON_SUBSCRIBE'}/g;
    $pagina =~ s/%%snp_app_boxmsg_button_unsubscribe%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_APP_BOXMSG_BUTTON_UNSUBSCRIBE'}/g;
    $pagina =~ s/%%snp_app_boxmsg_subscribe_invitation%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_APP_BOXMSG_SUBSCRIBE_INVITATION'}/g;
    $pagina =~ s/%%snp_app_boxmsg_subscribed%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_APP_BOXMSG_SUBSCRIBED'}/g;
    $pagina =~ s/%%snp_app_boxmsg_notification_denied%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_APP_BOXMSG_NOTIFICATION_DENIED'}/g;
    $pagina =~ s/%%snp_app_boxmsg_not_supported%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_APP_BOXMSG_NOT_SUPPORTED'}/g;

    # Modal
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_APP_MODAL_SHOW'} eq 'SI') {
        $pagina =~ s/%%snp_app_modal_show_si%%/ checked="checked"/g;
        $pagina =~ s/%%snp_app_modal_show_no%%//g;
    } else {
        $pagina =~ s/%%snp_app_modal_show_si%%//g;
        $pagina =~ s/%%snp_app_modal_show_no%%/ checked="checked"/g;
    }

    $pagina =~ s/%%snp_app_modal_delay%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_APP_MODAL_DELAY'}/g;
    $pagina =~ s/%%snp_app_modal_icon_img%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_APP_MODAL_ICON_IMG'}/g;
    $pagina =~ s/%%snp_app_modal_body_text%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_APP_MODAL_BODY_TEXT'}/g;
    $pagina =~ s/%%snp_app_modal_button_accept%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_APP_MODAL_BUTTON_ACCEPT'}/g;
    $pagina =~ s/%%snp_app_modal_button_cancel%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SNP_APP_MODAL_BUTTON_CANCEL'}/g;

    return $pagina;
}
