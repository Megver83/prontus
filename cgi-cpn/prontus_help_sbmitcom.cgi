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
# Enviar comentarios desde un formulario al área Prontus.
#
# -------------------------------BEGIN SCRIPT--------------------
# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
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
use Email::Sender::Simple;
use Email::Sender::Transport::SMTP;
use Email::Simple;
use Encode;
use File::Copy;
use JSON;
use Session;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_mail;
use lib_profile;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# ---------------------------------------------------------------
main: {
    lib_utils::setUp();
    glib_cgi_05::new();
    # Carga variables de configuracion.
    $prontus_varglb::PRONTUS_ID    = glib_cgi_05::param('_prontus_id');
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    my %FORM;
    $FORM{'nombre'}         = glib_cgi_05::param('nombre');
    $FORM{'email'}          = glib_cgi_05::param('email');
    $FORM{'tipomsg'}        = glib_cgi_05::param('tipomsg');
    $FORM{'mensaje'}        = glib_cgi_05::param('mensaje');
    $FORM{'asunto'}         = glib_cgi_05::param('asunto');
    $FORM{'empresa'}        = glib_cgi_05::param('empresa');
    $FORM{'cargo'}          = glib_cgi_05::param('cargo');
    $FORM{'telefono'}       = glib_cgi_05::param('telefono');
    $FORM{'disponibilidad'} = glib_cgi_05::param('disponibilidad');

    my $temp_adjunto_file = glib_cgi_05::param('adjunto');
    my $real_path_file    = glib_cgi_05::real_paths('adjunto');

    my ($nom_file_temp, $ext_file_temp) = &get_nomfile($temp_adjunto_file);
    my ($nom_file_destino, $ext_file_destino) = &get_nomfile($real_path_file);
    my $destino = $temp_adjunto_file;
    $destino =~ s/$nom_file_temp/$nom_file_destino/sg;

    if ($temp_adjunto_file ne '' && $destino ne '' && !File::Copy::move($temp_adjunto_file, $destino)) {
        $destino = $temp_adjunto_file;
    }

    if ($FORM{'nombre'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('help_sbmitcom_field_required', 'Nombre'));
    }

    if (length($FORM{'nombre'}) > 100 ) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('help_sbmitcom_field_charmax', 'Nombre', 100));
    }

    if ($FORM{'email'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('help_sbmitcom_field_required', 'Email'));
    }

    if ($FORM{'email'} !~ /^[_\.0-9a-zA-Z\-\+]+@([0-9a-zA-Z][0-9a-zA-Z\-]+\.)+[a-zA-Z]{2,6}$/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('help_sbmitcom_email_invalid'));
    }

    if ($FORM{'empresa'} ne '' && length($FORM{'empresa'}) > 100) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('help_sbmitcom_field_charmax', 'Empresa u Organización', 100));
    }

    if ($FORM{'cargo'} ne '' && length($FORM{'cargo'}) > 64) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('help_sbmitcom_field_charmax', 'Cargo', 64));
    }

    if ($FORM{'telefono'} ne '' && length($FORM{'telefono'}) > 20) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('help_sbmitcom_field_charmax', 'Teléfono', 20));
    }

    if ($FORM{'tipomsg'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('help_sbmitcom_field_required', 'Motivo de Contacto'));
    }

    if ($FORM{'asunto'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('help_sbmitcom_field_required', 'Asunto'));
    }

    if ($FORM{'asunto'} ne '' && $FORM{'asunto'} > 100) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('help_sbmitcom_field_charmax', 'Asunto', 100));
    }

    if ($FORM{'mensaje'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('help_sbmitcom_field_required', 'Texto'));
    }

    my ($str, $sub, $to, $from, $replyto);

    my $glosa_perfil = lib_utils::get_glosa_perfil($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    my $useragent = $ENV{'HTTP_USER_AGENT'};

    my %type_label = (
        'suggestion' => 'Sugerencia',
        'error_report' => 'Reporte de Error',
        'congratulation' => 'Felicitaciones',
        'observation' => 'Observaciones',
        'other' => 'Otro');
    my $type_msg = $type_label{$FORM{'tipomsg'}};
    # las strings que siguen no se localizan ya que son el email que se envía al área Prontus, y no tiene sentido traducirlas.
    $to = 'Area Prontus <area_prontus@altavoz.net>';
    $from = 'prontus@' . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_MAIL_DOMAIN'};
    $replyto = $FORM{'email'};

    $sub = "[prontus-contacto] $type_msg desde $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'}/$prontus_varglb::PRONTUS_ID";

    $str  = "**************************************************\n";
    $str .= "*************** Datos de Prontus ****************\n";
    $str .= "**************************************************\n\n";
    $str .= "Servidor        : $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'}\n";
    $str .= "Prontus ID      : $prontus_varglb::PRONTUS_ID\n";
    $str .= "Ver. Prontus    : $prontus_varglb::VERSION_PRONTUS\n";
    $str .= "Usuario         : $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_USR'}\n";
    $str .= "Perfil          : $glosa_perfil\n";
    $str .= "Useragent       : $useragent\n\n";
    $str .= "**************************************************\n";
    $str .= "**************** Datos del Mensaje ***************\n";
    $str .= "**************************************************\n\n";
    $str .= "Nombre          : $FORM{'nombre'}\n";
    $str .= "Email           : $FORM{'email'}\n";
    $str .= "Empresa         : $FORM{'empresa'}\n" if ($FORM{'empresa'} ne '');
    $str .= "Cargo           : $FORM{'cargo'}\n" if ($FORM{'cargo'} ne '');
    $str .= "Telefono        : $FORM{'telefono'}\n" if ($FORM{'telefono'} ne '');
    $str .= "Motivo          : $type_msg\n";
    $str .= "Disponibilidad  : $FORM{'disponibilidad'}\n";
    $str .= "Asunto          : $FORM{'asunto'}\n";
    $str .= "Texto           :\n\n$FORM{'mensaje'}\n";

    #lib_stdlog::print_err($str);
    lib_mail::mail_text($from, $to, $replyto, $sub, $str, 0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_SMTP'});
    glib_html_03::print_json_result(1, lib_lang::get_message("help_sbmitcom_sent"));

}

sub get_nomfile {
    my $real_path = shift;
    my $nomfile;
    my $ext;

    if ($real_path =~ /(\/|\\)?([^\/\\]+?)(\.\w+)$/) {
        $nomfile = lc $2;
        $ext = lc $3; # ext con punto
    }
    $ext = '.xxx' if ($ext eq '');

    $nomfile =~ tr/\xe1\xe9\xed\xf3\xfa\xc1\xc9\xcd\xd3\xda\xd1\xf1\x20\xfc\xdc/aeiouaeiounn_uu/;
    $nomfile =~ s/\W/_/sg;
    return ($nomfile,$ext);
}
