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
# Enviar pass al user.
# ---------------------------------------------------------------

# ---------------------------------------------------------------
# DECLARACIONES GLOBALES.
# ------------------------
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
use Digest::MD5;
use Digest::SHA;
use Email::MIME;
use Email::Sender::Simple;
use Email::Sender::Transport::SMTP;
use Email::Simple;
use Encode;
use File::Copy;
use File::LibMagic;
use IO::All;
use JSON;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_captcha2;
use lib_lang;
use lib_mail;
use lib_users;
use lib_utils;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# -------------

our $USERS_USR = '';
our $USERS_EMAIL = '';

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();
    my %FORM;
    $FORM{'_usr'} = glib_cgi_05::param('_usr');
    $FORM{'_usr'} =~ s/[^a-z\_\-\.0-9@]//g;
    $FORM{'_code'} = glib_cgi_05::param('_code');
    $FORM{'_code'} =~ s/[^\w]//g;

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # leemos el idioma, si existe, y cargamos en memoria la tabla de traducciones.
    my $language = glib_cgi_05::param('_lang');
    $language = '' if ($language !~ /^[a-z]{2}$/); # la string de idioma debe contener solamente dos letras.
    $language = lib_lang::get_language($language); # validamos que el lenguaje efectivamente exista.
    lib_lang::load_translation_table($language);

    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_prontus_id'));
    }
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0,  lib_lang::get_message($msg_load));
    }

    # cargamos los datos del usuario a validar
    my ($res, $err_msg) = lib_users::load_user_data($FORM{'_usr'});
    if (!$res) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('global_error_user_data', $err_msg));
    }

    my $user_valido = &is_user_valido($FORM{'_usr'});
    my $captcha_valido = &is_captcha_valido($FORM{'_code'});
    if ( ($user_valido) && ($captcha_valido) ) {
        if (!$USERS_EMAIL) {
            glib_html_03::print_json_result(1, lib_lang::get_message('recordarpass_error_no_email'));
        }

        &enviar_confirmacion($USERS_USR, $USERS_EMAIL, $language);
        my ($casilla, $dominio) = split(/@/, $USERS_EMAIL);
        glib_html_03::print_json_result(1, lib_lang::get_interpolated_message('recordarpass_email_sent', $casilla));
    }
    else {
        glib_html_03::print_json_result(0,  lib_lang::get_message('recordarpass_error_user_code'));
    }
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# -------------
sub is_user_valido {
    my $usr = $_[0];

    if (defined($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USR_ID_REL'}{$usr}) && $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USR_ID_REL'}{$usr} > 0) {
        my $user_id = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USR_ID_REL'}{$usr};

        if (defined($prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$user_id}{'USERS_DELETED'}) &&
            $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$user_id}{'USERS_DELETED'} > 0) {
            return 0;
        }

        $USERS_EMAIL = $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$user_id}{'USERS_EMAIL'};
        $USERS_USR   = $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$user_id}{'USERS_USR'};
        return 1;
    }
    return 0;
}

sub is_captcha_valido {
    my $captcha_input = $_[0];
    # Usando la nueva lib_captcha se manejan ambos formatos
    my $captcha_type = 'cpan'; # custom
    my $captcha_img = glib_cgi_05::param('_captcha_img');
    my $captcha_code = glib_cgi_05::param('_captcha_code');

    my $msg_err_captcha = lib_captcha2::valida_captcha($captcha_input, $captcha_code, $captcha_type, $captcha_img);
    if ($msg_err_captcha ne '') {
        if ($lib_captcha::ERRCODE == 2) {
            lib_stdlog::print_err("Captcha ERRCODE[$lib_captcha::ERRCODE][" . lib_lang::get_interpolated_message("captcha_msg_$lib_captcha::ERRCODE", $lib_captcha::folder_captcha_files, $lib_captcha::MAX_FILES) ."]\n");
        } else {
            lib_stdlog::print_err("Captcha ERRCODE[$lib_captcha::ERRCODE][" . lib_lang::get_message("captcha_msg_$lib_captcha::ERRCODE") ."]\n");
        }
        # codigo 6: no hay gd, no se valida y se deja pasar
        return 1 if ($lib_captcha::ERRCODE == 6);
        return 0;
    };
    return 1;
}

# ---------------------------------------------------------------
sub enviar_confirmacion {
    my $user = $_[0];
    my $email = $_[1];
    my $language = $_[2];
    my ($asunto, $cuerpo, $token);

    my $dirproc = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID$prontus_varglb::DIR_CPAN_DATA/recordarpass";
    glib_fildir_03::check_dir($dirproc);
    my $filepath = "$dirproc/$user.cfg";

    $token = Digest::MD5::md5_hex(glib_str_03::random_string(10));

    glib_fildir_03::write_file($filepath, Digest::SHA::sha1_base64($token));

    my $protocolo = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_PROTOCOLO_CPAN'};

    my $urltoken = "$protocolo://$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'}/$prontus_varglb::DIR_CGI_CPAN/prontus_olvidopass.cgi?_prontus_id=$prontus_varglb::PRONTUS_ID&_token=$token&_usr=$user&_lang=$language";
    # "$protocolo://$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'}/$prontus_varglb::PRONTUS_ID/cpan"
    # lib_stdlog::print_err($urltoken); # para pruebas si no está configurado el mailserver.

    my $url_cpan = "$protocolo://$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'}/$prontus_varglb::PRONTUS_ID/cpan";
    $asunto = lib_lang::get_interpolated_message('recordarpass_confirmation_subject', $url_cpan);
    $cuerpo = lib_lang::get_interpolated_message('recordarpass_confirmation_body1', $user);
    $cuerpo .= lib_lang::get_interpolated_message('recordarpass_confirmation_body2',$url_cpan, $url_cpan, $urltoken, $urltoken);

    my $from = 'prontus@' . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_MAIL_DOMAIN'};
    my $replyto_name = 'Prontus CMS';
    my $replyto_email = 'area_prontus@altavoz.net';
    my $attach = '';
    my $url = '';
    my $dir_attach = '';
    my $smtp = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_SMTP'};

    lib_mail::enviar_mail($email, $from, $replyto_name, $replyto_email, $asunto, '', $cuerpo, $attach, $url, $dir_attach, $smtp);
}
