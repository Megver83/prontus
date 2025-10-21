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
# Chequear / conectar un usuario al sistema.

# ---------------------------------------------------------------
# DECLARACIONES GLOBALES.
# ------------------------
use strict;
use utf8;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibsProntus = $Bin;
    unshift(@INC, $pathLibsProntus);
    $pathLibsProntus = "$Bin/multitag";
    unshift(@INC, $pathLibsProntus);
}

##libs##
use lib_stdlog;
lib_stdlog::set_stdlog($0, 51200);
use prontus_varglb;
prontus_varglb::init();

use Crypt::Eksblowfish::Bcrypt;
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
use HTTP::Request;
use IO::All;
use JSON;
use LWP::UserAgent;
use Session;
use Update;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_mail;
use lib_multiediting;
use lib_multitag;
use lib_oidc;
use lib_parser;
use lib_prontus;
use lib_tags;
use lib_tax;
use lib_users;
use lib_utils;
use lib_waitlock;
use prontus_auth;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# -------------

our %FORM = ();
our $MAX_RETRIES_LOGIN = 10;

main: {
    lib_utils::setUp();

    # Rescatar parametros recibidos
    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');
    my $language = glib_cgi_05::param('_lang');
    lib_lang::load_translation_table($language);

    if (-f "$prontus_varglb::DIR_SERVER/prontus/cpan/data/_login.block") {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_locked'));
    }

    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_prontus_id'));
    }

    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, lib_lang::get_message($msg_load));
    }

    my $msgCheck = lib_prontus::check_dirs();
    if ($msgCheck ne '') {
        glib_html_03::print_json_result(0, lib_lang::get_message($msgCheck));
    }

    $FORM{'_usr'} = glib_cgi_05::param('_usr');
    $FORM{'_psw'} = glib_cgi_05::param('_psw');
    # para flujo de single sign-on con openid connect.
    $FORM{'_sso'} = glib_cgi_05::param('_sso');
    $FORM{'_usr'} =~ s/[^a-z\_\-\.0-9@]//;

    $FORM{'_2fa_code'} = glib_cgi_05::param('_2fa_code');
    $FORM{'_2fa_code'} =~ s/[^0-9]//;
    $FORM{'_2fa_token'} = glib_cgi_05::param('_2fa_token');
    $FORM{'_2fa_token'} =~ s/[^a-zA-Z0-9]//;

    # la request normal viene por POST desde prontus_index.cgi
    # la request single sign on viene por GET con un parámetro específico.
    if ($ENV{'REQUEST_METHOD'} ne 'POST' && !defined $FORM{'_sso'}) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_request'));
    }

    # Dir de user lock
    my $dir_userlock = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_DBM'}/user_lock";
    if (!(glib_fildir_03::check_dir($dir_userlock))) {
        glib_html_03::print_json_result(0, lib_lang::get_message('login_error_dir_userlock'));
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_HABILITADO'} eq 'SI' && glib_cgi_05::param('_sso') eq 'openid_connect') {
        # buscamos la cookie de sesión OIDC y obtenemos el username.
        my %session_cookies = lib_cookies::get_cookies;
        my $oidc_session_token = $session_cookies{"prontus_oidc_session_$prontus_varglb::PRONTUS_ID"};
        if (!defined $oidc_session_token) {
            glib_html_03::print_json_result(0, lib_lang::get_message('login_error_oidc_session'));
        }
        my ($result_code, $user_usr) = lib_oidc::existe_oidc_token($oidc_session_token);
        if ($result_code == 1) {
            $FORM{'_usr'} = $user_usr;
            $FORM{'_psw'} = $oidc_session_token;
        }
    }

    if (($FORM{'_usr'} eq '') or ($FORM{'_psw'} eq '')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('login_error_user_password'));
    }

    my $file_userlock = lc "$dir_userlock/$FORM{'_usr'}.txt";

    # Chequea archivo de bloqueo de User actual y lo elimina si es mas antiguo q 1/2 hora, de acuerdo a la fecha de modif. del archivo.
    &reset_user_lockfile($file_userlock);

    # Si el user esta dentro de los bloqueados.
    # Se sabe porque el archivo <user>.txt tiene el contador interno >= 4
    if (&user_bloqueado($file_userlock)) {
        glib_html_03::print_json_result(0, lib_lang::get_message('login_error_max_retries'));
    }

    # cargamos los datos del usuario a validar
    my ($res, $err_msg) = lib_users::load_user_data($FORM{'_usr'});
    if (!$res) {
        lib_stdlog::print_err(lib_lang::get_interpolated_message('login_error_user_data', $err_msg)."\n");
        glib_html_03::print_json_result(0, lib_lang::get_message('login_error_user_password'));
    }

    # si:
    #   está habilitada la funcionalidad de Single Sign-on con OpenID Connect,
    #   viene el parámetro _sso por POST, y
    #   existe la sesión para este usuario
    # lo logueamos.
    # Si está habilitado el login con OpenID Connect, y el usuario tiene el check que
    # fuerza ese tipo de login, no debe poder ingresar simplemente con usuario y clave.
    my $login_result;
    my $user_id = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USR_ID_REL'}{$FORM{'_usr'}};
    if (&es_login_oidc($FORM{'_sso'})) {
        $login_result = prontus_auth::check_valid_oidc_login($FORM{'_usr'});
    } elsif($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_HABILITADO'} ne 'SI' ||
            ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_HABILITADO'} eq 'SI' &&
            $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$user_id}{'USERS_OIDC'} ne '1')) { # si openid connect está habilitado, deben tener el check desmarcado para poder usar el login normal.
        $login_result = prontus_auth::check_valid_login($FORM{'_usr'}, $FORM{'_psw'});
    } else {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('login_error_oidc_required', $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_TITULAR'}));
    }

    # La contraseña ha expirado.
    if ($login_result == 3) {
        # usuario puede renovar su contraseña
        # Variable USERS persistente ? no es parte de config.
        if ($prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$prontus_auth::USERS_USR_ID}{'USERS_RENEW_PSW'} ) {
            my $buffer_expiredchangepass = &get_expiredchangepass(); # hacer location a cgi
            glib_html_03::print_json_result(2, $buffer_expiredchangepass);
        }
        # usuario no puede renovar su contraseña
        else {
            glib_html_03::print_json_result(0, lib_lang::get_message('login_error_expired_user_password'));
        }
    }

    # valida que el usuario tenga acceso al prontus que intenta acceder
    if ($prontus_auth::USERS_PERFIL != 1 &&
        !defined($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_USERS'}{$prontus_auth::USERS_USR_ID}{$prontus_varglb::PRONTUS_ID})) {
        glib_html_03::print_json_result(0, lib_lang::get_message('login_error_user_password'));
    }

    if ($login_result >= 1) {
        # login valido
        my $user4log = $FORM{'_usr'};
        my $login_type = lib_lang::get_message('login_basic');
        $login_type = lib_lang::get_message('login_oidc') if es_login_oidc($FORM{'_sso'});
        $login_type = lib_lang::get_message('login_saml') if es_login_saml($FORM{'_sso'});
        lib_utils::write_log($login_type, $user4log, '');
        &release_user($file_userlock);

        # reset de clave para el admin
        # USR_ID_REL entrega el id usando el login del usuario
        if ((($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USR_ID_REL'}{$FORM{'_usr'}} eq '1')
            && ($FORM{'_psw'} eq 'prontus')) || ($FORM{'_psw'} =~ /\w\w\wprontus\w\w\w/)) {
            # Termina sesion en caso de que haya
            my $sess_obj = Session->new(
                            'prontus_id'    => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO_MANAGER_ID'},
                            'document_root' => $prontus_varglb::DIR_SERVER)
              || glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('global_error_session_obj', $Session::ERR));
            # libera recursos de sesion existente para info de concurrencia
            if ($sess_obj->{id_session} ne '' && $sess_obj->{username} ne '') {
                my @prontus_id;

                if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO'} eq 'SI') {
                    @prontus_id = lib_prontus::get_prontus_sso_dirs();
                } else {
                    @prontus_id = ($prontus_varglb::PRONTUS_ID);
                }

                foreach my $prontus (@prontus_id) {
                    &lib_multiediting::free_concurrency( $prontus_varglb::DIR_SERVER,
                                                          $prontus,
                                                          'port',
                                                          $sess_obj->{username},
                                                          $sess_obj->{id_session});

                    &lib_multiediting::free_concurrency( $prontus_varglb::DIR_SERVER,
                                                          $prontus,
                                                          'art',
                                                          $sess_obj->{username},
                                                          $sess_obj->{id_session});

                    &lib_multiediting::free_lock( $prontus_varglb::DIR_SERVER,
                                                  $prontus,
                                                  'art',
                                                  $sess_obj->{username},
                                                  $sess_obj->{id_session});

                    &lib_multiediting::free_lock( $prontus_varglb::DIR_SERVER,
                                                  $prontus,
                                                  'port',
                                                  $sess_obj->{username},
                                                  $sess_obj->{id_session});

                    # Garbage de archivos mas antiguos
                    &lib_multiediting::garbage_collector($prontus_varglb::DIR_SERVER, $prontus, 'art');
                    &lib_multiediting::garbage_collector($prontus_varglb::DIR_SERVER, $prontus, 'port');
                }
            }
            $sess_obj->end_session();

            # Garbage de sesiones antiguas
            $sess_obj->garbage_sessionid();

            my $buffer_changepass = &get_changepass();    # hacer location a cgi
            glib_html_03::print_json_result(2, $buffer_changepass);
        } else {
            # login Ok

            # el usuario tiene 2FA activado
            if ($prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$prontus_auth::USERS_USR_ID}{'USERS_2FA'}
                && ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_HABILITADO'} ne 'SI'
                ||
                $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_HABILITADO'} eq 'SI'
                && $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$user_id}{'USERS_OIDC'} ne '1')) {
                my $dir_data = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_DBM'}/users/2fa";
                my $token_file = "";
                my $age;

                if (!glib_fildir_03::check_dir($dir_data)) {
                    lib_stdlog::print_err(lib_lang::get_interpolated_message('login_error_2fa_dir', $dir_data)."\n");
                    glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('login_user_error_2fa_dir', "/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_DBM'}/users/2fa"));
                } else {
                    # chequeamos la antiguedad del token antes de lanzar el garbage
                    if ($FORM{'_2fa_token'} ne '') {
                        $token_file = "$dir_data/$FORM{'_2fa_token'}";
                        $age = -M $token_file;
                    }
                    # lanzamos garbage en segundo plano
                    my $ruta_script = "$prontus_varglb::DIR_SERVER/$prontus_varglb::DIR_CGI_CPAN/prontus_garbage_collector.pl";
                    my $cmd    = "$ruta_script $dir_data 1>/dev/null 2>/dev/null &";
                    # lib_stdlog::print_err("cmd[$cmd]\n");
                    system($cmd);
                }
                # si viene el token se verifica el código
                if ($FORM{'_2fa_token'} ne '' && defined($age) && $age < 0.020833333) { #30 minutos maximo de antiguedad 1800/86400 => 1/48 = 0,020833333
                    # codigo de verificacion vacio
                    if ($FORM{'_2fa_code'} eq '') {
                        glib_html_03::print_json_result(0, lib_lang::get_message('login_error_invalid_2fa_code'));
                    }

                    # codigo de verificacion no es vacio, validamos
                    my $buffer = glib_fildir_03::read_file("$dir_data/$FORM{'_2fa_token'}");
                    my @data_token = split (/\|/, $buffer);
                    if (Digest::SHA::sha1_base64($FORM{'_2fa_code'}) ne $data_token[0] || $prontus_auth::USERS_USR_ID ne $data_token[1]) {
                        glib_html_03::print_json_result(0, lib_lang::get_message('login_error_invalid_2fa_code'));
                    } else {
                        # el codigo se validó asi que lo borramos
                        unlink("$dir_data/$FORM{'_2fa_token'}");
                    }
                } else {
                    # si no viene codigo hay que generar uno
                    my $token = Digest::MD5::md5_hex(glib_str_03::random_string(16));
                    my $code = int(rand(800001))+100000;

                    glib_fildir_03::write_file("$dir_data/$token", Digest::SHA::sha1_base64($code)."|$prontus_auth::USERS_USR_ID");
                    # se envia correo
                    my $res = &enviar_correo($prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$prontus_auth::USERS_USR_ID}{'USERS_NOM'}, $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$prontus_auth::USERS_USR_ID}{'USERS_EMAIL'}, $code);
                    if ($res eq 'N') {
                        glib_html_03::print_json_result(0, lib_lang::get_message('login_error_sending_2fa_code'));
                    }

                    my ($casilla, $dominio) = split(/@/, $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$prontus_auth::USERS_USR_ID}{'USERS_EMAIL'});

                    my $msg = lib_lang::get_interpolated_message('login_error_sending_2fa_code', $casilla);
                    if ($FORM{'_2fa_token'} ne '' && (!defined($age) || $age > 0.020833333)) {
                        $msg = lib_lang::get_interpolated_message('login_error_expired_2fa_code', $casilla);
                    }
                    glib_html_03::print_json_result_hash({'status'=> 3, 'msg' => $msg, 'token' => $token});
                }
            }

            # crea obj session
            my $sess_obj = Session->new(
                            'prontus_id'    => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO_MANAGER_ID'},
                            'document_root' => $prontus_varglb::DIR_SERVER)
              || glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('global_error_session_obj', $Session::ERR));

            # libera recursos de sesion existente para info de concurrencia
            if ($sess_obj->{id_session} ne '' && $sess_obj->{username} ne '') {
                my @prontus_id;
                if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO'} eq 'SI') {
                    @prontus_id = lib_prontus::get_prontus_sso_dirs();
                } else {
                    @prontus_id = ($prontus_varglb::PRONTUS_ID);
                }

                foreach my $prontus (@prontus_id) {
                    &lib_multiediting::free_concurrency($prontus_varglb::DIR_SERVER,
                                                        $prontus,
                                                        'port',
                                                        $sess_obj->{username},
                                                        $sess_obj->{id_session});

                    &lib_multiediting::free_concurrency($prontus_varglb::DIR_SERVER,
                                                        $prontus,
                                                        'art',
                                                        $sess_obj->{username},
                                                        $sess_obj->{id_session});

                    &lib_multiediting::free_lock($prontus_varglb::DIR_SERVER,
                                                 $prontus,
                                                 'art',
                                                 $sess_obj->{username},
                                                 $sess_obj->{id_session});

                    &lib_multiediting::free_lock($prontus_varglb::DIR_SERVER,
                                                 $prontus,
                                                 'port',
                                                 $sess_obj->{username},
                                                 $sess_obj->{id_session});

                    # Garbage de archivos mas antiguos
                    &lib_multiediting::garbage_collector($prontus_varglb::DIR_SERVER, $prontus, 'art');
                    &lib_multiediting::garbage_collector($prontus_varglb::DIR_SERVER, $prontus, 'port');
                 }

            }

            # Descarga archivo descriptor de update
            my $upd_obj = Update->new('prontus_id'      => $prontus_varglb::PRONTUS_ID,
                                      'version_prontus' => $prontus_varglb::VERSION_PRONTUS,
                                      'document_root'   => $prontus_varglb::DIR_SERVER,
                                      'just_status'     => '1'
                                     )
              || glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('global_error_update_obj', $Update::ERR));

            $upd_obj->descarga_upd_descriptor();

            # Realiza garbage de articulos preview.
            lib_utils::garbage_preview();

            glib_fildir_03::garbage_collection("$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/procs/seo/");

            &update_last_login($prontus_auth::USERS_USR_ID);

            # Revisa la existencia de los archivos de taxonomías y tags, y los crea si no los encuentra
            # estos archivos se leeran desde el cpan web
            my ($bd, $msg_err_bd) = lib_bd::conectar_prontus_bd();
            if (!ref($bd)) {
                glib_html_03::print_json_result(0, $msg_err_bd);
            }
            my $path = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}$prontus_varglb::DIR_DATA4FIDS/tags.json";
            if (! -s $path) {
                lib_tags::generar_json($bd);
            }
            $path = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}$prontus_varglb::DIR_DATA4FIDS/taxs.json";
            if (! -s $path) {
                lib_tax::generar_json($bd);
            }
            $path = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}$prontus_varglb::DIR_DATA4FIDS/multitag_fid.json";
            if (! -s $path) {
                lib_multitag::generar_json_fid($bd);
            }

            # si es un login openid connect, redirigimos a la página de art_list.
            if (&es_login_oidc($FORM{'_sso'})) {
                my $admin_cgi = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_PROTOCOLO_CPAN'}://$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'}/cgi-cpn/prontus_art_list.cgi?_prontus_id=$prontus_varglb::PRONTUS_ID";
                print "Status: 303 See Other\r\n";
                print "Location: $admin_cgi\r\n";
                # nueva sesion, usamos set_cookie.
                $sess_obj->set_new_session($prontus_auth::USERS_USR, prontus_auth::get_hash_for_session($prontus_auth::USERS_PSW), 1);
            } else {
                # se envian primero los headers de content type, ya que el header de cookie debe ir al final en apache
                # esto no se hace si es un login openid connect, en ese caso hay una redirección.
                # nueva sesion
                $sess_obj->set_new_session($prontus_auth::USERS_USR, prontus_auth::get_hash_for_session($prontus_auth::USERS_PSW));
                glib_html_03::print_json_result(1, lib_lang::get_message('login_success'), 1, 0);
            }
        }
    } else {
        my $referer = $ENV{'HTTP_REFERER'};
        $referer = "Referer[$referer]" if ($referer);
        lib_utils::write_log('FailLogin', "$FORM{'_usr'}", $referer);
        if (&user_existente()) {
            # incrementa el contador de intentos fallidos al interior del archivo <user>.txt, si no existia lo crea.
            &capture_user($file_userlock);
        }
        glib_html_03::print_json_result(0, lib_lang::get_message('login_error_user_password'));
    }
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# ---------------------------------------------------------------
sub user_bloqueado {
# Detecta si el user esta dentro de los bloqueados para abortar ejecucion.
# Se sabe porque el archivo <user>.txt tiene el contador interno >= N
    my $file_userlock = $_[0];
    my $retries       = glib_fildir_03::read_file($file_userlock);
    if ($retries >= $MAX_RETRIES_LOGIN) {
        return 1;
    } else {
        return 0;
    }
}

# Incrementa el contador de intentos fallidos al interior del archivo <user>.txt,
# si no existia lo crea.
sub capture_user {
    my $file_userlock = $_[0];
    my $retries       = glib_fildir_03::read_file($file_userlock);
    $retries++;
    glib_fildir_03::write_file($file_userlock, $retries);
}

# Borra archivo <user>.txt
sub release_user {
    my $file_userlock = $_[0];
    unlink $file_userlock;
}

# Chequea archivo de bloqueo de User actual y lo elimina
# si es mas antiguos q 1/2 hora, de acuerdo a la fecha de modif. del archivo.
sub reset_user_lockfile {
    my $file_userlock = $_[0];

    if (-f $file_userlock) {
        # Obtener estadisticas del arch.
        my ($dev, $ino, $mode, $nlink, $uid, $gid, $rdev, $size, $atime, $mtime, $ctime, $blksize, $blocks) = stat $file_userlock;

        # Si los seg. de antiguedad de la pagina son mayores que 1800 (30 min)
        if ((time - $mtime) > 1800) {
            unlink $file_userlock;
        }
    }
}

sub get_changepass {
    my $buf = lib_utils::load_cpan_core_plt("core/prontus_changepass.html");
    $buf = lib_parser::parse_globals($buf, '');
    $buf = lib_utils::parser_language_function($buf);

    $buf =~ s/%%_prontus_user_pass%%/$FORM{'_psw'}/g;
    $buf =~ s/%%_prontus_user_name%%/$FORM{'_usr'}/g;
    $buf =~ s/%%_prontus_user_email%%/$prontus_auth::USERS_EMAIL/g;

    return $buf;
}

sub get_expiredchangepass {
    my $buf = lib_utils::load_cpan_core_plt("core/prontus_change_expired_pass.html");
    $buf = lib_parser::parse_globals($buf, '');
    $buf = lib_utils::parser_language_function($buf);

    $buf =~ s/%%_prontus_user_pass%%/$FORM{'_psw'}/g;
    $buf =~ s/%%_prontus_user_name%%/$FORM{'_usr'}/g;
    $buf =~ s/%%_prontus_user_email%%/$prontus_auth::USERS_EMAIL/g;

    return $buf;
}

sub user_existente {
    if (defined($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USR_ID_REL'}{$FORM{'_usr'}}) && $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USR_ID_REL'}{$FORM{'_usr'}} > 0) {
        return 1;
    }
    return 0;
}

sub update_last_login {
    my $user_id = shift;
    my ($res, $msg) = lib_users::update_last_login($user_id);
    if ($res == 0) {
        lib_stdlog::print_err(lib_lang::get_interpolated_message("login_error_updating", $msg));
        return $res;
    }
    return 1;
}

sub enviar_correo {
    my ($user, $email, $code) = @_;

    my $protocolo = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_PROTOCOLO_CPAN'};

    my $asunto = lib_lang::get_interpolated_message('login_send_mail_subject', "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'}/$prontus_varglb::PRONTUS_ID");
    my $cuerpo = lib_lang::get_interpolated_message('login_send_mail_body1', $user);
    $cuerpo .= lib_lang::get_interpolated_message('login_send_mail_body2', "$protocolo://$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'}/$prontus_varglb::PRONTUS_ID/cpan", $code);

    my $from = 'prontus@' . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_MAIL_DOMAIN'};
    my $replyto_name = 'Prontus CMS';
    my $replyto_email =  'area_prontus@altavoz.net';

    return lib_mail::enviar_mail($email, $from, $replyto_name, $replyto_email, $asunto, '', $cuerpo, '', '', '', $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_SMTP'});
}

# Retorna true si está habilitado el login con openid connect y si viene el parámetro sso correcto.
# Esta sub no valida que el intento de login sea correcto.
# Parámetros:
#   param_sso: string, debe ser "openid_connect".
# Retorna:
#   bool
sub es_login_oidc {
    my $param_sso = shift;
    return $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'OIDC_HABILITADO'} eq 'SI' && $param_sso eq 'openid_connect';
}

# Retorna true si está habilitado el login con SAML y si viene el parámetro sso correcto.
# Esta sub no valida que el intento de login sea correcto.
# Parámetros:
#   param_sso: string, debe ser "saml".
# Retorna:
#   bool
sub es_login_saml {
    my $param_sso = shift;
    return $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SAML_HABILITADO'} eq 'SI' && $param_sso eq 'saml';
}
