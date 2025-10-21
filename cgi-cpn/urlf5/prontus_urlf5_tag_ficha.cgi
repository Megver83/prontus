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


    my $error_title = lib_lang::get_message('global_error_label');

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} ne '5') {
        lib_utils::print_pag_result($error_title, lib_lang::get_message('global_function_unavailable'));
    }

    if (!lib_profile::check_profile_access('urlf5', 'tags')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'), lib_lang::get_message('global_access_restricted_message'));
    }

    # Conectar a BD
    my ($bd, $msg_err_bd) = lib_bd::conectar_prontus_bd();

    if (!ref($bd)) {
        lib_utils::print_pag_result($error_title, $msg_err_bd);
    }

    if ($FORM{'_id'} !~ /\d+/) {
        lib_utils::print_pag_result($error_title, lib_lang::get_message('urlf5_id_required'));
    }

    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_urlf5_tag_ficha.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);
    $pagina = &parse_tag_list($bd, $pagina);

    lib_utils::print_html($pagina);
}

sub parse_tag_list {
    my $bd = $_[0];
    my $pagina = $_[1];
    my @taxlist = &get_tag_list();
    my $loop;
    my $filas;
    my $count = 1;

    $pagina =~ /<!--LOOP-->(.*?)<!--\/LOOP-->/s;
    $loop = $1;

    my %options = (
        'type'          => 'tag',
        'subtype'       => 'tag',
        'subtype_id'    => $FORM{'_id'}
    );
    my $urlf5list_ref = lib_urlf5::get_url_list($bd, \%options);
    my %urlf5list = %{$urlf5list_ref};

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
        $tmp =~ s/%%_id%%/$FORM{'_id'}/sg;

        $filas .= $tmp;
        $count++;
    }

    $pagina =~ s/<!--LOOP-->.*?<!--\/LOOP-->/$filas/s;

    my $tags_table = lib_utils::get_table('tags');
    my $sql = "select tags_tag from $tags_table where tags_id = ?";
    my @params = ($FORM{'_id'});
    my $salida = glib_dbi_03::ejecutar_sql_param($bd, $sql, \@params);

    my $tag_nom;
    $salida->bind_columns(undef, \($tag_nom));
    $salida->fetch;
    $salida->finish;

    glib_str_03::correct_encode_utf8_string($tag_nom);

    $pagina =~ s/%%rotulo%%/Tag $tag_nom/sg;

    return $pagina;
}

sub get_tag_list {
    my $reldir_port_plt = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}/tag/port";
    my $reldir_port_dst = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}/tag/port";

    my @lisdir = glib_fildir_03::lee_dir("$prontus_varglb::DIR_SERVER$reldir_port_plt");
    @lisdir = grep !/^\./, @lisdir; # Elimina directorios . y ..

    my @list;
    foreach my $subdir (@lisdir) {
        next if (!-d "$prontus_varglb::DIR_SERVER$reldir_port_plt/$subdir");

        my @lisdir_files = glib_fildir_03::lee_dir("$prontus_varglb::DIR_SERVER$reldir_port_plt/$subdir");
        @lisdir_files = grep !/^\./, @lisdir_files;

        foreach my $arch (@lisdir_files) {
            next if (substr($arch, 0, 1) eq '_');
            next if (!-f "$prontus_varglb::DIR_SERVER$reldir_port_plt/$subdir/$arch");
            next if (!-s "$prontus_varglb::DIR_SERVER$reldir_port_plt/$subdir/$arch");
            next if ($subdir =~ /^(.*?)-(.*?)$/); # si es vista se ignora.

            $arch =~ /^(.*?)\.(\w+)$/;
            my $filename = $1;
            my $ext = $2;
            my $file = "$reldir_port_dst/$subdir/$filename\_$FORM{'_id'}\_1.$ext";

            push @list, $file;

            lib_stdlog::print_err("file[$file]\n");
        }
    }

    return @list;
}
