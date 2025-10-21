#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ---------------------------------------------------------------
# PROPOSITO
# Esta cgi guarda un fid generado mediante el editor de fids y
# regenera la plantilla especificada en base
# a las marcas del FID contenidas en el JSON.
# ---------------------------------------------------------------
use strict;
use utf8;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibsProntus = $Bin;
    unshift(@INC, $pathLibsProntus);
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
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_fid;
use lib_lang;
use lib_profile;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();

    my %FORM = ();
    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');
    $FORM{'filename'} = glib_cgi_05::param('filename');
    $FORM{'json'} = glib_cgi_05::param('json');
    $FORM{'plt'} = glib_cgi_05::param('plt');

    my $msg_load = lib_utils::load_config_by_id($FORM{'_prontus_id'});

    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # user check
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    if (!lib_profile::check_profile_access('fid_editor')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_title'),lib_lang::get_message('global_access_restricted_message'));
    }

    if ($FORM{'filename'} !~ /^[a-zA-Z0-9_]+$/) {
        glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('fid_global_error_wrong_fid_name', $FORM{'filename'}));
    }

    if ($FORM{'json'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message('fid_global_error_empty_json'));
    }
    if ($FORM{'plt'} eq '') {
        glib_html_03::print_json_result(0, lib_lang::get_message('fid_guardar_plantilla_error_missing_template'));
    }
    lib_fid::save_fid_json($FORM{'filename'}, $FORM{'json'});
    &update_plantilla($FORM{'filename'});
    glib_html_03::print_json_result(1, '');

}

# Recrea una plantilla base editable en base al contenido del json de configuración.
# Una plantilla base es un documento HTML que muestra cada marca disponible y sus valores, incluyendo salidas.
# Si la plantilla no es editable, no se hace nada.
sub update_plantilla {
    my $filename = $_[0];
    my $dir_json = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/fid/editor";
    my $filepath_json = "$dir_json/$filename.json";
    lib_stdlog::print_err("filepath_json [$filepath_json]\n");

    my $path_origen = "$prontus_varglb::DIR_SERVER/prontus/cpan/plantillas/fid/macros_plantillas/plt_base.html";
    my $plantilla_base = glib_fildir_03::read_file($path_origen);

    my $json;
    $json = glib_fildir_03::read_file_bin($filepath_json);

    my $datos = JSON::decode_json($json);
    my $plantilla = $datos->{'plt'};
    my $paneles = $datos->{panels};
    $datos = $datos->{fields};

    my @marcas_reservadas = ('_txt_titular', '_fid', '_ts', '_alta', '_art', '_size_html', '_size_total', '_fechac', '_horac', '_fechacshrt', '_fechaclong', '_fechap', '_fechapshrt', '_fechaplong', '_horap_', '_fechae', '_fechaeshrt', '_fechaelong', '_horae', '_frontend_protocol', '_server_name', '_prontus_id', '_prontus_version', '_prontus_version_corta', '_file', '_fileurl', '_url_fixed_seccion1', '_url_fixed_tema1', '_url_fixed_subtema1', '_url_fixed_seccion2', '_url_fixed_tema2', '_url_fixed_subtema2', '_url_fixed_seccion3', '_url_fixed_tema3', '_url_fixed_subtema3', '_nom_edic', '_nom_seccion1', '_nom_tema1', '_nom_subtema1', '_nom_seccion2', '_nom_tema2', '_nom_subtema2', '_nom_seccion3', '_nom_tema3', '_nom_subtema3', '_seccion1', '_tema1', '_subtema1', '_seccion2', '_tema2', '_subtema2', '_seccion3', '_tema3', '_subtema3', '_tags', '_tagnames', '_tax');
    my %marcas_simples = ('input'=>1, 'textarea'=>1, 'bajada'=>1);
    my $marca_tpl;
    my $buffer;

    # procesamos marcas reservadas
    foreach my $marca_reservada (@marcas_reservadas) {
        $marca_tpl = glib_fildir_03::read_file("$prontus_varglb::DIR_SERVER/prontus/cpan/plantillas/fid/macros_plantillas/plt_reservada.html");
        $marca_tpl =~ s/__nombre_marca__/$marca_reservada/g;
        $buffer .= $marca_tpl;
    }
    $plantilla_base =~ s#%%loop_marcas_reservadas%%.*%%/loop_marcas_reservadas%%#$buffer#gs;

    # procesamos marcas simples
    $buffer = '';
    my $marca_tpl_simple = glib_fildir_03::read_file("$prontus_varglb::DIR_SERVER/prontus/cpan/plantillas/fid/macros_plantillas/plt_simple.html");

    foreach my $dato (@$datos) {
        #lib_stdlog::print_err(Dumper($dato));
        if ($marcas_simples{$dato->{'type'}}) {
            $marca_tpl = $marca_tpl_simple;
            if ($dato->{'type'} eq 'bajada') {
                $marca_tpl =~ s/__nombre_marca__/_txt_bajada/g;
            } elsif ($dato->{'type'} eq 'textarea') {
                $marca_tpl =~ s/__nombre_marca__/$dato->{'placeholder'}/g;
            } elsif ($dato->{'type'} eq 'input') {
                $marca_tpl =~ s/__nombre_marca__/$dato->{'placeholder'}/g;
            }
            $buffer .= $marca_tpl;
        }
    }
    $plantilla_base =~ s#%%loop_marcas_simples%%.*%%/loop_marcas_simples%%#$buffer#gs;

    # procesamos marcas vtxt
    my $marca_tpl_vtxt = glib_fildir_03::read_file("$prontus_varglb::DIR_SERVER/prontus/cpan/plantillas/fid/macros_plantillas/plt_vtxt.html");
    $buffer = '';
    foreach my $dato (@$datos) {
        if ($dato->{'type'} eq 'cuerpo') {
            $marca_tpl = $marca_tpl_vtxt;
            $marca_tpl =~ s/__nombre_marca__/$dato->{'placeholder'}/g;
            $buffer .= $marca_tpl;
        }
    }
    $plantilla_base =~ s#%%loop_marcas_vtxt%%.*%%/loop_marcas_vtxt%%#$buffer#gs;

    #procesamos marcas combobox
    my $marca_tpl_combobox = glib_fildir_03::read_file("$prontus_varglb::DIR_SERVER/prontus/cpan/plantillas/fid/macros_plantillas/plt_combobox.html");
    $buffer = '';
    foreach my $dato (@$datos) {
        if ($dato->{'type'} eq 'combobox') {
            $marca_tpl = $marca_tpl_combobox;
            $marca_tpl =~ s/__nombre__/$dato->{'name'}/g;
            $marca_tpl =~ s/__placeholder__/$dato->{'placeholder'}/g;
            my @options = @{$dato->{'options'}};
            my $str_options;

            foreach my $option (@options) {
                $str_options .= "<li>$option->{'value'}\" - $option->{'name'}</li>\n";
            }

            $marca_tpl =~ s/__options__/$str_options/sg;
            $buffer .= $marca_tpl;
        }
    }
    $plantilla_base =~ s#%%loop_marcas_combobox%%.*%%/loop_marcas_combobox%%#$buffer#gs;

    #procesamos marcas checkbox
    my $marca_tpl_checkbox = glib_fildir_03::read_file("$prontus_varglb::DIR_SERVER/prontus/cpan/plantillas/fid/macros_plantillas/plt_checkbox.html");
    $buffer = '';
    foreach my $dato (@$datos) {
        if ($dato->{'type'} eq 'checkbox') {
            $marca_tpl = $marca_tpl_checkbox;
            $marca_tpl =~ s/__nombre__/$dato->{'name'}/g;
            $marca_tpl =~ s/__placeholder__/$dato->{'placeholder'}/g;
            $marca_tpl =~ s/__value__/$dato->{'value'}/g;
            $buffer .= $marca_tpl;
        }
    }
    $plantilla_base =~ s#%%loop_marcas_checkbox%%.*%%/loop_marcas_checkbox%%#$buffer#gs;

    #procesamos marcas imagen
    my $marca_tpl_imagen = glib_fildir_03::read_file("$prontus_varglb::DIR_SERVER/prontus/cpan/plantillas/fid/macros_plantillas/plt_imagen.html");
    $buffer = '';
    foreach my $dato (@$datos) {
        if ($dato->{'type'} eq 'foto') {
            $marca_tpl = $marca_tpl_imagen;
            $marca_tpl =~ s/__nombre__/$dato->{'name'}/g;
            $marca_tpl =~ s/__placeholder__/$dato->{'placeholder'}/g;
            $buffer .= $marca_tpl;
        }
    }
    $plantilla_base =~ s#%%loop_marcas_imagen%%.*%%/loop_marcas_imagen%%#$buffer#gs;

    #procesamos marcas de adjuntos
    my $marca_tpl_adjunto = glib_fildir_03::read_file("$prontus_varglb::DIR_SERVER/prontus/cpan/plantillas/fid/macros_plantillas/plt_adjunto.html");
    $buffer = '';
    foreach my $dato (@$datos) {
        if ($dato->{'type'} eq 'adjunto') {
            $marca_tpl = $marca_tpl_adjunto;
            $marca_tpl =~ s/__nombre__/$dato->{'name'}/g;
            $marca_tpl =~ s/__placeholder__/$dato->{'placeholder'}/g;
            $buffer .= $marca_tpl;
        }
    }
    $plantilla_base =~ s#%%loop_marcas_adjunto%%.*%%/loop_marcas_adjunto%%#$buffer#gs;

    #procesamos marcas de multimedia
    my $marca_tpl_video = glib_fildir_03::read_file("$prontus_varglb::DIR_SERVER/prontus/cpan/plantillas/fid/macros_plantillas/plt_video.html");
    my $marca_tpl_audio = glib_fildir_03::read_file("$prontus_varglb::DIR_SERVER/prontus/cpan/plantillas/fid/macros_plantillas/plt_audio.html");
    $buffer = '';
    foreach my $dato (@$paneles) {
        if ($dato->{'type'} eq 'video'){
            $marca_tpl = $marca_tpl_video;
            $marca_tpl =~ s/__nombre__/multimedia_$dato->{'type'}$dato->{'videoId'}/g;
            $buffer .= $marca_tpl;
            lib_stdlog::print_err($buffer);
        } elsif ($dato->{'type'} eq 'audio') {
            $marca_tpl = $marca_tpl_audio;
            $marca_tpl =~ s/__nombre__/multimedia_$dato->{'type'}$dato->{'audioId'}/g;
            $buffer .= $marca_tpl;
        }
    }
    $plantilla_base =~ s#%%loop_marcas_multimedia%%.*%%/loop_marcas_multimedia%%#$buffer#gs;

    # escribimos a la plantilla.
    my $dir_plt = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/plantillas/artic/fecha/pags";
    my $filepath_plt = "$dir_plt/$plantilla";
    glib_fildir_03::write_file($filepath_plt, $plantilla_base);

    #actualizamos las plantillas de multivistas.
    foreach my $multivista (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        glib_fildir_03::check_dir("$dir_plt-$multivista");
        glib_fildir_03::write_file("$dir_plt-$multivista/$plantilla", $plantilla_base);
    }
}
