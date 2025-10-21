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
use lib_prontus;
use lib_thumb;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

our %FORM = ();

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();
    $FORM{'_foto'}       = glib_cgi_05::param('_foto');
    $FORM{'_width'}      = glib_cgi_05::param('_width');
    $FORM{'_height'}     = glib_cgi_05::param('_height');
    $FORM{'_fotofija'}   = glib_cgi_05::param('_fotofija');
    $FORM{'_ts'}         = glib_cgi_05::param('_ts');
    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');

    my $msg_load = lib_utils::load_config_by_id($FORM{'_prontus_id'});

    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_interpolated_message('global_simple_error_int', $msg_load));
    }

    # user check
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}, '', 1, 1, 'nolink');
    }


    if (!lib_profile::check_profile_access('art_publish')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message('global_access_restricted_message'), '', 1, 1, 'nolink');
    }

    my $img_type = lib_thumb::get_imag_extension($FORM{'relfoto'});

    if (!lib_prontus::can_edit_img($img_type)) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message("editor_imag_error_image_not_editable"), '', 1, 1, 'nolink');
    }

    my $pagina = lib_utils::load_cpan_core_plt("editor_imag/prontus_editor_imag.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    # Se parsean variables
    $pagina =~ s/%%_foto%%/$FORM{'_foto'}/g;
    $pagina =~ s/%%_wfoto%%/$FORM{'_width'}/g;
    $pagina =~ s/%%_hfoto%%/$FORM{'_height'}/g;
    $pagina =~ s/%%_fotofija%%/$FORM{'_fotofija'}/g;
    $pagina =~ s/%%_ts%%/$FORM{'_ts'}/g;

    $pagina = &parsea_fotos_artic($FORM{'_ts'}, $pagina);

    lib_utils::print_html($pagina);
}

sub parsea_fotos_artic {
    my $ts = $_[0];
    my $pagina = $_[1];
    $ts =~ /^(\d{8})\d{6}$/;
    my $dir_fecha = $1;
    my $rel_path = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_ARTIC . "/$dir_fecha";
    my $path_xml = "$prontus_varglb::DIR_SERVER$rel_path/xml/$ts.xml";
    my $xml_data = lib_prontus::get_xml_data($path_xml);
    my ($loop, $filas);

    $pagina =~ /<!--LOOP_GALERIA-->(.*?)<!--\/LOOP_GALERIA-->/s;
    $loop = $1;

    while ($xml_data =~ /<(\w+?)>(.*?)<\/\1>/sg) {
        my $nom_campo = $1;
        my $valor_campo = $2;

        next unless($nom_campo =~ /^(foto_\w+)/i);

        my $wfoto;
        my $hfoto;
        my $foto;

        if ($valor_campo =~ /<(_w$nom_campo)>(.+?)<\/\1>/i) {
            $wfoto = $2;
        }

        if ($valor_campo =~ /<(_h$nom_campo)>(.+?)<\/\1>/i) {
            $hfoto = $2;
        }

        if ($valor_campo =~ /<(_nom$nom_campo)>(.+?)<\/\1>/i) {
            $foto = $2;
        }

        next if (!$foto && !$wfoto && !$hfoto);

        my $foto_relpath = $rel_path . $prontus_varglb::DIR_IMAG . "/" . $foto;

        # lib_stdlog::print_err("nom_campo[$nom_campo] wfoto[$wfoto] hfoto[$hfoto] foto[$foto] foto_relpath[$foto_relpath]\n");

        my $tmp = $loop;

        $tmp =~ s/%%_galeria_foto%%/$foto_relpath/g;
        $tmp =~ s/%%_galeria_fotow%%/$wfoto/g;
        $tmp =~ s/%%_galeria_fotoh%%/$hfoto/g;
        $tmp =~ s/%%_galeria_fotonom%%/$nom_campo/g;

        if ($FORM{'_foto'} eq $foto_relpath) {
            $tmp =~ s/%%_galeria_foto_active%%/active/g;
        } else {
            $tmp =~ s/%%_galeria_foto_active%%//g;
        }

        $filas .= $tmp;
    }

    $pagina =~ s/<!--LOOP_GALERIA-->(.*?)<!--\/LOOP_GALERIA-->/$filas/sg;

    return $pagina;
}
