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
# parsea:
# Hola [admin] ([Administrador]), estás trabajando en [prontus_toolbox].
# Espacio disponible: xxx...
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
use Update;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_parser;
use lib_profile;
use lib_prontus;
use lib_quota;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');
    # valida el identificador de prontus
    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message('global_invalid_id'));
    }
    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_html('<script type="text/javascript" >self.location.href="/cgi-cpn/prontus_index.cgi?_prontus_id='.$prontus_varglb::PRONTUS_ID.'";</script>');
    }

    my $buffer = lib_utils::load_cpan_core_plt("core/prontus_head_info.html");
    $buffer = lib_utils::set_coreplt_ppal($buffer);

    my ($msg, $usado, $quota_asig, $usado_porc, $nousado_porc) = lib_quota::calcula_unix();
    # ($msg, $usado, $quota_asig, $usado_porc, $nousado_porc) = ('', 111, 222, '40%', '60%');# testing
    my $class_level = 'success';
    $usado_porc =~ /^(\d+)/;
    my $used = $1;
    if($used > 50 && $used <= 80) {
        $class_level = 'warning';
    } elsif($used > 80) {
        $class_level = 'danger';
    }
    if ($msg ne '') {
        $buffer =~ s/%%_quota_msg%%/$msg/g;
        $buffer =~ s/<!--QUOTA_DATA-->(.*)<!--\/QUOTA_DATA-->//sg;
    } else {
        $buffer =~ s/<!--QUOTA_MSG-->(.*)<!--\/QUOTA_MSG-->//sg;
        my $usado_format      = lib_prontus::format_bin_bytes($usado, 1);
        my $quota_asig_format = lib_prontus::format_bin_bytes($quota_asig, 1);
        $buffer =~ s/%%_usado_format%%/$usado_format/g;
        $buffer =~ s/%%_quota_asig_format%%/$quota_asig_format/g;

        $buffer =~ s/%%_usado_porc%%/$usado_porc/g;
        $buffer =~ s/%%_class_level%%/$class_level/g;
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'S3_HABILITAR'} eq 'SI') {
        my ($bd, $msg_err_bd) = lib_bd::conectar_prontus_bd();
        if (!ref($bd)) {
            lib_stdlog::print_err($msg_err_bd , "\n");
            $buffer =~ s|<!--S3-BLOCK-->.+?<!--/S3-BLOCK-->||sg;
            $buffer =~ s|%%s3%%.+?%%/s3%%||sg;
        } else {
            my $art_table = lib_utils::get_table('art');
            my $sql = "select sum(art_s3_size) from $art_table";
            # tamaño viene en bytes desde BD
            my $s3_size;
            my $salida = glib_dbi_03::ejecutar_sql_bind($bd, $sql, \($s3_size));
            $salida->fetch;
            $salida->finish;

            $class_level = 'success';
            $quota_asig = $s3_size;
            $used = 100;
            if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'S3_BUCKET_SIZE'} > 0) {
                # tamaño viene en MiB, el proceso se hace en bytes
                $quota_asig = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'S3_BUCKET_SIZE'} *1048576;
                $used = $s3_size / $quota_asig*100;
                if ($used > 50 && $used <= 80) {
                    $class_level = 'warning';
                } elsif($used > 80) {
                    $class_level = 'danger';
                }
                $used = sprintf("%.1f", $used);
            }

            my $usado_format      = lib_prontus::format_bin_bytes($s3_size, 1);
            my $quota_asig_format = lib_prontus::format_bin_bytes($quota_asig, 1);
            $buffer =~ s/%%_usado_format_s3%%/$usado_format/g;
            $buffer =~ s/%%_quota_asig_format_s3%%/$quota_asig_format/g;
            $buffer =~ s/%%_usado_porc_s3%%/$used%/g;
            $buffer =~ s/%%_class_level_s3%%/$class_level/g;
        }
    }

    # se parsea datos de SEO
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SEO_API_HABILITADO'} ne 'SI') {
        $buffer =~ s/<!--ANALYTICS-BLOCK-->.*?<!--\/ANALYTICS-BLOCK-->//sig;
        $buffer =~ s/<!--SEARCH_CONSOLE-BLOCK-->.*?<!--\/SEARCH_CONSOLE-BLOCK-->//sg;
        $buffer =~ s|%%seo%%.+?%%/seo%%||sg;
    } else {
        $buffer =~ s/<!--\/?ANALYTICS-BLOCK-->//sg;
        $buffer =~ s/<!--\/?SEARCH_CONSOLE-BLOCK-->//sg;
        $buffer =~ s|%%/?seo%%||sg;
    }

    # Revisa el file de actualizaciones disponibles.
    my $status_upd;

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'} eq '1') {
        # Creacion del objeto Update (todas los params son obligatorios).
        my $upd_obj = Update->new(
                        'prontus_id'        => $prontus_varglb::PRONTUS_ID,
                        'version_prontus'   => $prontus_varglb::VERSION_PRONTUS,
                        'actualizaciones'   => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ACTUALIZACIONES'},
                        'document_root'     => $prontus_varglb::DIR_SERVER,
                        'just_status'       => '1')
                        || lib_utils::print_pag_result(lib_lang::get_message('global_error_label'),lib_lang::get_interpolated_message('global_error_update_obj', $Update::ERR), 1);

        $status_upd = $upd_obj->get_status_update();
    } else {
        $status_upd = 'no_user';
        $buffer =~ s/<!--ONLY_ADMIN-->.*?<!--\/ONLY_ADMIN-->//sg;
    }

    my $user_id = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'};
    # se parsea single sign on
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO'} eq 'SI') {
        $buffer =~ s/<!--NO-SSO-->.*?<!--\/NO-SSO-->//sg;
        if ($buffer =~ /##item##(.*?)##\/item##/sg) {
            my $item = $1;
            my @prontus_list = lib_prontus::get_prontus_sso_dirs();
            my $options = '';
            foreach my $prontus (@prontus_list) {
                next if ($user_id != 1 && !defined($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_USERS'}{$user_id}{$prontus}));
                $options .= $item;
                $options =~ s/##prontus##/$prontus/g;
                if ($prontus eq $prontus_varglb::PRONTUS_ID) {
                    $options =~ s/##selected##/selected/sg;
                } else {
                    $options =~ s/##selected##//sg;
                }
            }
            $buffer =~ s/##item##.*?##\/item##/$options/g;
        }
    } else {
        $buffer =~ s/<!--SSO-->.*?<!--\/SSO-->//sg;
        $buffer =~ s/<!--\/?NO-SSO-->//sg;
    }

    # hay update
    if ($status_upd =~ /\d+\.\d+\.\d+/) {
        $buffer =~ s/<!--\/?UPDATE-->\n//sg;
    }
    # no hay updates
    if ($status_upd eq 'no_updates') {
        $buffer =~ s/<!--\/?NO_UPDATE-->\n//sg;
    }
    # updates desactivados
    if ($status_upd eq 'disabled') {
        $buffer =~ s/<!--\/?UPDATE_LOCK-->\n//sg;
    }
    # no se pudo obtener informacion
    if ($status_upd eq 'notfound') {
        $buffer =~ s/<!--\/?UPDATE_NOINFO-->\n//sg;
    }

    $buffer =~ s/<!--NO_UPDATE-->.*?<!--\/NO_UPDATE-->\n//sg;
    $buffer =~ s/<!--UPDATE_LOCK-->.*?<!--\/UPDATE_LOCK-->\n//sg;
    $buffer =~ s/<!--UPDATE_NOINFO-->.*?<!--\/UPDATE_NOINFO-->\n//sg;
    $buffer =~ s/<!--UPDATE-->.*?<!--\/UPDATE-->\n//sg;

    $buffer =~ s/%%_status_upd%%/$status_upd/g;
    $buffer =~ s/<!--.*?-->\n//sg;
    $buffer =~ s/%%.+?%%//sg;

    lib_utils::print_html($buffer);
}
