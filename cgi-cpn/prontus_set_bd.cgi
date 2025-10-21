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
# Listar las tablas y estado de la base de datos del Prontus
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
use lib_setbd;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# -------------
our $MODO_CLI = 0;

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();
    my %FORM;
    $FORM{'prontus_id'} = glib_cgi_05::param('_prontus_id');
    $FORM{'action'} = glib_cgi_05::param('action');

    if ($ENV{'SERVER_NAME'} eq '' ||  scalar @ARGV > 0) {
        $MODO_CLI = 1;
        $FORM{'prontus_id'} = $ARGV[0];
        $FORM{'action'} = $ARGV[1];
    }

    # Carga var. globales con los datos del arch. conf.
    my $msg_load = lib_utils::load_config_by_id($FORM{'prontus_id'});
    if ($msg_load ne '') {
        if ($MODO_CLI) {
            print $msg_load, "\n";
            exit;
        } else {
            lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
        }
    }

    if (!$MODO_CLI) {
        # Control de usuarios obligatorio chequeando la cookie contra el dbm.
        ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();

        if (!lib_profile::check_profile_access('maintenance')) {
            lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
        }
    }

    # Conectar a BD
    my $msg_err_bd;
    my $base;
    ($base, $msg_err_bd) = lib_bd::conectar_prontus_bd();

    my $result;
    if ( lc($FORM{'action'}) eq 'crear') {
        if (! ref($base)) {
            if ($MODO_CLI) {
                print $msg_err_bd, "\n";
            } else {
                lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_err_bd);
            }
        }
        $result = &crear_tablas($base);
    }
    elsif ( lc($FORM{'action'}) eq 'listar') {
        if (! ref($base)) {
            if ($MODO_CLI) {
                print $msg_err_bd, "\n";
            } else {
                lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_err_bd);
            }
        }
        $result = &listar_tablas($base);
    }
    else {
        if ($MODO_CLI) {
            print lib_lang::get_message('set_bd_invalid_req'), "\n";
        } else {
            lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message('set_bd_invalid_req'));
        }
    }

    if (!$MODO_CLI) {
        lib_utils::print_html($result);
    } else {
        print $result;
    }
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# ---------------------------------------------------------------
sub crear_tablas {
    my ($base) = $_[0];
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_bd_crear.html");

    if (!$MODO_CLI) {
        $pagina = lib_utils::set_coreplt_ppal($pagina);
    } else {
        $pagina = lib_lang::get_message("set_bd_creating_tables");
    }

    $pagina =~ s/%%nom_bd%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'NOM_BD'}/g;

    my ($msg_ret, $hay_err);
    my ($looptot, $looptmp);

    $pagina =~ /%%loop_tablas%%(.*?)%%\/loop_tablas%%/s;
    $looptmp = $1;

    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_secc($base);
    $looptot .= &add2result(lib_lang::get_message($msg_ret), $hay_err, $looptmp);

    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_temas($base);
    $looptot .= &add2result(lib_lang::get_message($msg_ret), $hay_err, $looptmp);

    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_subtemas($base);
    $looptot .= &add2result(lib_lang::get_message($msg_ret), $hay_err, $looptmp);

    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_tags($base);
    $looptot .= &add2result(lib_lang::get_message($msg_ret), $hay_err, $looptmp);

    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_tagsart($base);
    $looptot .= &add2result(lib_lang::get_message($msg_ret), $hay_err, $looptmp);

    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_asset($base);
    $looptot .= &add2result(lib_lang::get_message($msg_ret), $hay_err, $looptmp);

    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_art($base);
    $looptot .= &add2result(lib_lang::get_message($msg_ret), $hay_err, $looptmp);

    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_art_publicar($base);
    $looptot .= &add2result(lib_lang::get_message($msg_ret), $hay_err, $looptmp);

    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_art_despublicar($base);
    $looptot .= &add2result(lib_lang::get_message($msg_ret), $hay_err, $looptmp);

    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_urlf5($base, $prontus_varglb::URL_MAX_LENGTH);
    $looptot .= &add2result(lib_lang::get_message($msg_ret), $hay_err, $looptmp);

    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_multitag_s($base);
    $looptot .= &add2result(lib_lang::get_message($msg_ret), $hay_err, $looptmp);

    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_multitag_t($base);
    $looptot .= &add2result(lib_lang::get_message($msg_ret), $hay_err, $looptmp);

    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_multitag_st($base);
    $looptot .= &add2result(lib_lang::get_message($msg_ret), $hay_err, $looptmp);

    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_multitag_art_s($base);
    $looptot .= &add2result(lib_lang::get_message($msg_ret), $hay_err, $looptmp);

    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_multitag_art_t($base);
    $looptot .= &add2result(lib_lang::get_message($msg_ret), $hay_err, $looptmp);

    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_multitag_art_st($base);
    $looptot .= &add2result(lib_lang::get_message($msg_ret), $hay_err, $looptmp);

    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_users($base);
    $looptot .= &add2result(lib_lang::get_message($msg_ret), $hay_err, $looptmp);

    my $users_table = lib_utils::get_table('users');
    my $sql = "select count(*) from $users_table";
    my $count_users = 0;
    my $salida = glib_dbi_03::ejecutar_sql_bind($base, $sql, \($count_users));
    $salida->fetch;
    $salida->finish;

    # tabla vacia hay que cargar los datos
    if ($count_users < 1) {
        # insertar usuario admin
        # todo: usar lenguaje definido en el wizard.
        $sql = "insert into $users_table (users_id, users_nom, users_usr, users_psw, users_profile_id, users_email, users_lang, users_exp_days, users_fec_exp, users_renew_psw, users_2fa, users_oidc, users_deleted) VALUES(1, 'Administrador', 'admin', '', 1, '', 'es', 0, 0, 0, 0, 0, 0)";
        my $res = $base->do($sql);
        if (!$res) {
            return (lib_lang::get_interpolated_message("global_bd_error_updating", 'USERS', $sql, $!), '');
        }
    }

    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_perfiles($base);
    $looptot .= &add2result(lib_lang::get_message($msg_ret), $hay_err, $looptmp);

    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_old_psw($base);
    $looptot .= &add2result(lib_lang::get_message($msg_ret), $hay_err, $looptmp);

    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_oidc($base);
    $looptot .= &add2result(lib_lang::get_message($msg_ret), $hay_err, $looptmp);

    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_port_users($base);
    $looptot .= &add2result(lib_lang::get_message($msg_ret), $hay_err, $looptmp);

    ($msg_ret, $hay_err) = lib_setbd::crear_tabla_art_users($base);
    $looptot .= &add2result(lib_lang::get_message($msg_ret), $hay_err, $looptmp);

    ($msg_ret, $hay_err) = &lib_setbd::crear_tabla_prontus_users($base);
    $looptot .= &add2result(lib_lang::get_message($msg_ret), $hay_err, $looptmp);

    $pagina =~ s/%%loop_tablas%%(.*?)%%\/loop_tablas%%/$looptot/s;

    return $pagina;
}

# ---------------------------------------------------------------
sub add2result {
    my $msg = $_[0];
    my $hay_err = $_[1];
    my $template = $_[2];

    $template =~ s/%%mensaje%%/$msg/g;
    if ($hay_err) {
        $template =~ s/%%outcome%%/warning/g;
    } else {
        $template =~ s/%%outcome%%/success/g;
    }

    return $template;
}

# ---------------------------------------------------------------
sub listar_tablas {
    my ($base) = $_[0];

    my ($sql, $res);
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_admin_bd_result.html");

    if (!$MODO_CLI) {
        $pagina = lib_utils::set_coreplt_ppal($pagina);
    } else {
        $pagina = lib_lang::get_message('set_bd_tables_list');
    }

    # MYSQL
    my $nom;
    $sql = "show tables";

    my $charset = &get_charset($base, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'NOM_BD'});
    $charset = " ($charset)" if($charset);

    # Se parsean variables
    $pagina =~ s/%%nom_bd%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'NOM_BD'}/g;
    $pagina =~ s/%%charset%%/$charset/g;

    $res = glib_dbi_03::ejecutar_sql_bind($base, $sql, \($nom));
    $pagina =~ /%%loop_tablas%%(.*?)%%\/loop_tablas%%/sg;
    my $loop = $1;
    my ($looptot, $looptmp);

    while ($res->fetch) {
        my $count;

        $count = &get_count($base, $nom);

        $looptmp = $loop;
        $looptmp =~ s/%%tabla%%/$nom/g;

        if ($count ne '') {
            my $msg = lib_lang::get_interpolated_message('set_bd_records_count', $count);
            $looptmp =~ s/%%count_result%%/$msg/g;
        } else {
            my $msg = lib_lang::get_message('set_bd_records_no');
            $looptmp =~ s/%%count_result%%/%msg/g;
        }
        $looptot .= $looptmp;
    }

    $pagina =~ s/%%loop_tablas%%(.*?)%%\/loop_tablas%%/$looptot/s;
    $res->finish;
    return $pagina;
}
# ---------------------------------------------------------------
sub get_count {
    my ($base) = $_[0];
    my ($tabla) = $_[1];
    my ($sql, $salida, $nom);

    $sql = "SELECT count(*) from $tabla";
    $salida = glib_dbi_03::ejecutar_sql_bind($base, $sql, \($nom));
    $salida->fetch;
    $salida->finish;
    $nom = '0' if (!$nom);

    return $nom;
}

# ---------------------------------------------------------------
sub get_charset {
    my ($base) = $_[0];
    my ($nombd) = $_[1];
    my ($sql, $salida, $charset);

    $sql = "SELECT default_character_set_name FROM information_schema.schemata WHERE schema_name='$nombd';";
    $salida = glib_dbi_03::ejecutar_sql_bind($base, $sql, \($charset));
    $salida->fetch;
    $salida->finish;

    return $charset;
}
