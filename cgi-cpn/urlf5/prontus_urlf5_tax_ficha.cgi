#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ---------------------------------------------------------------
use strict;
use utf8;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibsProntus = $Bin;
    unshift(@INC,$pathLibsProntus);
    $pathLibsProntus =~ s/\/[^\/]+\/?$//;
    unshift(@INC,$pathLibsProntus); # Para dejar disponibles las librerias de prontus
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
use lib_urlf5;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

our %FORM;

main: {
    lib_utils::setUp();
    glib_cgi_05::new();

    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');
    $FORM{'_entidad'} = glib_cgi_05::param('_entidad');
    $FORM{'_id'} = glib_cgi_05::param('_id');

    my $error_label = lib_lang::get_message('global_error_label');
    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($FORM{'_prontus_id'});
    if ($msg_load ne '') {
        lib_utils::print_pag_result($error_label, $msg_load);
    }

    # Control de usuarios obligatorio, aca se realiza la conexion a bd
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result($error_label, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    $error_label = lib_lang::get_message('global_error_label');

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} ne '5') {
        lib_utils::print_pag_result($error_label, lib_lang::get_message('global_function_unavailable'));
    }

    if (!lib_profile::check_profile_access('urlf5', 'taxs')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'), lib_lang::get_message('global_access_restricted_message'));
    }

    # Conectar a BD
    my ($bd, $msg_err_bd) = lib_bd::conectar_prontus_bd();

    if (!ref($bd)) {
        lib_utils::print_pag_result($error_label, $msg_err_bd);
    }

    if ($FORM{'_entidad'} !~ /seccion|tema|subtema/) {
        lib_utils::print_pag_result($error_label, lib_lang::get_message('urlf5_tax_ficha_invalid_entity'));
    }

    if ($FORM{'_id'} !~ /\d+/) {
        lib_utils::print_pag_result($error_label, lib_lang::get_message('urlf5_id_required'));
    }

    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_urlf5_tax_ficha.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);
    $pagina = &parse_tax_list($bd, $pagina);

    lib_utils::print_html($pagina);
}

sub parse_tax_list {
    my $bd = $_[0];
    my $pagina = $_[1];
    my ($comb, $rotulo) = &get_tax_comb($bd);
    my @taxlist = &get_tax_list($comb);

    $pagina =~ /<!--LOOP-->(.*?)<!--\/LOOP-->/s;
    my $loop = $1;

    my %options = (
        'type'          => 'tax',
        'subtype'       => $FORM{'_entidad'},
        'subtype_id'    => $FORM{'_id'}
    );
    my $urlf5list_ref = lib_urlf5::get_url_list($bd, \%options);
    my %urlf5list = %{$urlf5list_ref};

    my $filas = '';
    my $count = 1;
    foreach my $file (@taxlist) {
        my $tmp = $loop;
        my $file_view = $file;
        my $url;

        $file_view =~ s/_1(\.\w+)$/_\&lt;nro_pag\&gt;$1/sg;

        if (exists $urlf5list{$file}) {
            $url = $urlf5list{$file};
        }

        $tmp =~ s/%%file%%/$file/sg;
        $tmp =~ s/%%count%%/$count/sg;
        $tmp =~ s/%%file_view%%/$file_view/sg;
        $tmp =~ s/%%url%%/$url/sg;
        $tmp =~ s/%%type%%/tax/sg;
        $tmp =~ s/%%subtype%%/$FORM{'_entidad'}/sg;
        $tmp =~ s/%%subtype_id%%/$FORM{'_id'}/sg;

        $filas .= $tmp;
        $count++;
    }

    $pagina =~ s/<!--LOOP-->.*?<!--\/LOOP-->/$filas/s;
    $pagina =~ s/%%rotulo%%/$rotulo/sg;

    return $pagina;
}

sub get_tax_list {
    my $comb = $_[0];
    my $reldir_port_plt = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}$prontus_varglb::DIR_TAXPORT";
    my $reldir_port_dst = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}$prontus_varglb::DIR_TAXPORT";

    my @lisdir = glib_fildir_03::lee_dir("$prontus_varglb::DIR_SERVER$reldir_port_plt");
    @lisdir = grep !/^\./, @lisdir; # Elimina directorios . y ..

    my %plts;
    foreach my $subdir (@lisdir) {
        next if (!-d "$prontus_varglb::DIR_SERVER$reldir_port_plt/$subdir");
        # lib_stdlog::print_err("subdir[$subdir]\n");
        next if ($subdir =~ /^(\w+)-(\w+?)$/); # si es vista se ignora.

        my @lisdir_files = glib_fildir_03::lee_dir("$prontus_varglb::DIR_SERVER$reldir_port_plt/$subdir");
        @lisdir_files = grep !/^\./, @lisdir_files;

        foreach my $arch (@lisdir_files) {
            next if (substr($arch, 0, 1) eq '_');
            next if (!-f "$prontus_varglb::DIR_SERVER$reldir_port_plt/$subdir/$arch");
            next if (!-s "$prontus_varglb::DIR_SERVER$reldir_port_plt/$subdir/$arch");
            next if ($arch !~ /^([a-zA-Z0-9]+)(_\d+){0,3}\.(\w+)$/);

            my $filename = $1;
            my $ext = $3;
            my $file = "$reldir_port_dst/$subdir/$filename\_$comb\_1.$ext";
            # lib_stdlog::print_err("file[$file]\n");

            $plts{$file} = 1;
        }
    }

    my @list = sort(keys %plts);
    return @list;
}

sub get_tax_comb {
    my $bd = $_[0];
    my ($comb, $rotulo);
    my ($sql, $salida, $secc_id, $tema_id, $subtema_id, $secc_nom, $tema_nom, $subtema_nom);
    my @params;

    my $secc_table = lib_utils::get_table('secc');
    my $temas_table = lib_utils::get_table('temas');
    my $subtemas_table = lib_utils::get_table('subtemas');
    if ($FORM{'_entidad'} eq 'seccion') {
        $sql = "select secc_id, secc_nom from $secc_table where secc_id = ?";

        @params = ($FORM{'_id'});

        $salida = glib_dbi_03::ejecutar_sql_param($bd, $sql, \@params);
        $salida->bind_columns(undef, \($secc_id, $secc_nom));
        $salida->fetch;
        $salida->finish;

        if($FORM{'_id'}) {
            $comb = "$FORM{'_id'}__";
        } else {
            $comb = "__";
        }


        glib_str_03::correct_encode_utf8_string($secc_nom);

        $rotulo = lib_lang::get_interpolated_message("urlf5_tax_ficha_rotulo_s", $secc_nom);
    } elsif ($FORM{'_entidad'} eq 'tema') {
        $sql = "select temas_idsecc, temas_nom from $temas_table where temas_id = ?";

        @params = ($FORM{'_id'});

        $salida = glib_dbi_03::ejecutar_sql_param($bd, $sql, \@params);
        $salida->bind_columns(undef, \($secc_id, $tema_nom));
        $salida->fetch;
        $salida->finish;

        $sql = "select secc_nom from $secc_table where secc_id = ?";

        @params = ($secc_id);

        $salida = glib_dbi_03::ejecutar_sql_param($bd, $sql, \@params);
        $salida->bind_columns(undef, \($secc_nom));
        $salida->fetch;
        $salida->finish;

        $comb = "$secc_id\_$FORM{'_id'}_";

        glib_str_03::correct_encode_utf8_string($secc_nom);
        glib_str_03::correct_encode_utf8_string($tema_nom);

        $rotulo = lib_lang::get_interpolated_message("urlf5_tax_ficha_rotulo_s_t", $secc_nom, $tema_nom);
    } elsif ($FORM{'_entidad'} eq 'subtema') {
        $sql = "select subtemas_idtemas, subtemas_nom from $subtemas_table where subtemas_id = ?";

        @params = ($FORM{'_id'});

        $salida = glib_dbi_03::ejecutar_sql_param($bd, $sql, \@params);
        $salida->bind_columns(undef, \($tema_id, $subtema_nom));
        $salida->fetch;
        $salida->finish;

        $sql = "select temas_idsecc, temas_nom from $temas_table where temas_id = ?";

        @params = ($tema_id);

        $salida = glib_dbi_03::ejecutar_sql_param($bd, $sql, \@params);
        $salida->bind_columns(undef, \($secc_id, $tema_nom));
        $salida->fetch;
        $salida->finish;

        $sql = "select secc_nom from $secc_table where secc_id = ?";

        @params = ($secc_id);

        $salida = glib_dbi_03::ejecutar_sql_param($bd, $sql, \@params);
        $salida->bind_columns(undef, \($secc_nom));
        $salida->fetch;
        $salida->finish;

        $comb = "$secc_id\_$tema_id\_$FORM{'_id'}";

        glib_str_03::correct_encode_utf8_string($secc_nom);
        glib_str_03::correct_encode_utf8_string($tema_nom);
        glib_str_03::correct_encode_utf8_string($subtema_nom);

        $rotulo = lib_lang::get_interpolated_message("urlf5_tax_ficha_rotulo_s_t_st", $secc_nom, $tema_nom, $subtema_nom);
    }

    return ($comb, $rotulo);
}
