#!/usr/bin/perl

# ----------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ----------------------------------------------------------------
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
use POSIX;
use Session;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_parser;
use lib_ports;
use lib_profile;
use lib_prontus;
use lib_users;
use lib_utils;
use lib_waitlock;
use prontus_auth;
##/libs##

our %FORM = ();
our $RELDIR_EDICIONES = '';
our $RELDIR_CONT_EDIC = '';
our $RELDIR_CONT_SECC = '';
our $RELDIR_CONT_HPAGE = '';
our $RELDIR_TEMP_EDIC = '';
our $RELDIR_TEMP_SECC = '';
our $RELDIR_TEMP_HPAGE = '';
our %PORT_SEL_USER = ();

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();
    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');
    my $msg_load = lib_utils::load_config_by_id($FORM{'_prontus_id'});

    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Rescatar valores de campos fijos
    $FORM{'ED_NOM'} = glib_cgi_05::param('ED_NOM');# Campo hidden con el nombre de la edicion
    $FORM{'ED_VIGENTE'} = glib_cgi_05::param('ED_VIGENTE');  # Checkbox indicador de vigencia

    if ($FORM{'ED_VIGENTE'} eq '') {
        $FORM{'ED_VIGENTE'} = 'NO';
    }

    my @paramsKeys = glib_cgi_05::param();

    foreach my $key (@paramsKeys) {
        if ($key =~ /^selPorts/) {
            my $value = glib_cgi_05::param($key);
            $value =~ /(.*?)\.\w+$/; # solo el nombre del archivo, sin extension.
            $PORT_SEL_USER{$1} = 1;

            # lib_stdlog::print_err("PORT_SEL_USER[$1]\n");
        }
    }

    ($RELDIR_EDICIONES) = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_EDIC;
    ($RELDIR_CONT_EDIC) = $RELDIR_EDICIONES . "/%%ED_NOM%%";
    ($RELDIR_CONT_SECC) = $RELDIR_CONT_EDIC . $prontus_varglb::DIR_PORT;
    ($RELDIR_CONT_HPAGE) = $RELDIR_CONT_EDIC . $prontus_varglb::DIR_HPAGES;
    ($RELDIR_TEMP_EDIC) = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'} . $prontus_varglb::DIR_EDIC . $prontus_varglb::DIR_NROEDIC;
    ($RELDIR_TEMP_SECC) = $RELDIR_TEMP_EDIC . $prontus_varglb::DIR_PORT;
    ($RELDIR_TEMP_HPAGE) = $RELDIR_TEMP_EDIC . $prontus_varglb::DIR_HPAGES;

    # Valida conf. multi-ed
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTI_EDICION'} ne 'SI') {
        glib_html_03::print_json_result(0, lib_lang::get_message('edi_global_prontus_not_configured'));
    }

    # user check
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    if (!lib_profile::check_profile_access('edics')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    # Nueva edicion
    if ($FORM{'ED_NOM'} eq '') {
        # Fecha corta.
        $FORM{'ED_FECCORTA'} = glib_cgi_05::param('ED_FECCORTA'); # parametro obligatorio,
        # Generar nombre de edicion en base a fecha corta
        $FORM{'ED_NOM'} = &make_nom_edic();
        # Combo con ediciones anteriores, para escoger en base a cual se creará la nueva. Puede setar vacia
        $FORM{'Cmb_EDIC'} = glib_cgi_05::param('Cmb_EDIC');

        if ($FORM{'Cmb_EDIC'}) {
            my $padre_orig = $prontus_varglb::DIR_SERVER . $RELDIR_EDICIONES;
            my $padre_dest = $padre_orig;
            my $orig = $FORM{'Cmb_EDIC'};
            my $dest = $FORM{'ED_NOM'};
            glib_fildir_03::copy_tree($padre_orig, $orig, $padre_dest, $dest);

            lib_stdlog::print_err("origin[$orig] destination[$dest]\n");

            # elimina archivos de directorios <nom_edic>/port, <nom_edic>/port-<vista> y <nom_edic>/xml
            # que no correspondan a portadas definidas en el cfg.
            # Lo anterior es para no ir replicando basura.
            &limpia_dir_edic("$padre_dest/$dest/port");
            &limpia_dir_edic("$padre_dest/$dest/xml", "xml");

            foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
                &limpia_dir_edic("$padre_dest/$dest/port-$mv");
            }

        } else {
            # Crear directorios de la edicion desde cero.
            my $msgCheck = lib_prontus::check_dirs_edic($prontus_varglb::DIR_SERVER . $RELDIR_EDICIONES . "/$FORM{'ED_NOM'}");

            if ($msgCheck ne '') {
                glib_html_03::print_json_result(0, lib_lang::get_message('edi_global_error') . $msgCheck);
            }

            &parse_dirs_edic();
        }
    }

    # hasta aca es nuevo, lo demas rige para nuevo y modificar.
    &parse_dirs_edic();

    # Generar hp de la edicion
    &generar_homepage_edicion();

    # Escribir/actualizar homepage del sitio web
    &generar_homepage_sitio(); # 8.0

    lib_utils::write_log(lib_lang::get_message('global_save'), lib_lang::get_message('edi_global_edition'), $prontus_varglb::DIR_SERVER . $RELDIR_CONT_HPAGE . "/$prontus_varglb::INDEX_EDIC");

    lib_prontus::end_tasks();

    glib_html_03::print_json_result(1, lib_lang::get_message('edi_guardar_saved'));
}

sub parse_dirs_edic {
    $RELDIR_CONT_EDIC =~ s/%%ED_NOM%%/$FORM{'ED_NOM'}/;
    $RELDIR_CONT_SECC =~ s/%%ED_NOM%%/$FORM{'ED_NOM'}/;
    $RELDIR_CONT_HPAGE =~ s/%%ED_NOM%%/$FORM{'ED_NOM'}/;
}

sub limpia_dir_edic {
    my $dir = $_[0];
    my $is_xml_dir = $_[1];

    return if (!-d $dir);
    my @entries_dir = glib_fildir_03::lee_dir($dir);

    foreach my $entry (@entries_dir) {
        $entry =~ /(.*?)\.\w+$/;
        my $entry_check = $1;

        next if (!$entry_check);

        lib_stdlog::print_err("entry_check[$entry_check]\n");

        if (($entry !~ /^\./g) && (-f "$dir/$entry")) {
            if (!exists $PORT_SEL_USER{$entry_check}) {
                lib_stdlog::print_err("deleting: $dir/$entry\n");
                unlink "$dir/$entry";
            }
        }
    }
}

sub make_nom_edic {
    # Compone nombre de la edicion en base a fecha corta.
    my ($nom_edic, $dir, $entry);
    if ($FORM{'ED_FECCORTA'} =~ /(\d\d?)[\-\/](\d\d?)[\-\/](\d{4})/) {
        my ($aaaa, $mm, $dd) = ($3, $2, $1);
        $dd = '0' . $dd if (($dd < 10) and ((length $dd) < 2));
        $mm = '0' . $mm if (($mm < 10) and ((length $mm) < 2));

        my ($correl) = '1';
        $nom_edic = $aaaa . '_' . $mm . '_' . $dd . '_' . $correl;

        while (-d $prontus_varglb::DIR_SERVER . $RELDIR_EDICIONES . "/$nom_edic") {
            $correl++;

            $nom_edic = $aaaa . '_' . $mm . '_' . $dd . '_' . $correl;
        }

        return $nom_edic;
    } else {
        glib_html_03::print_json_result(0, lib_lang::get_message('edi_guardar_date_invalid'));
    }
}

sub generar_homepage_sitio {
    my $path_homesitio = $prontus_varglb::DIR_SERVER . "/$prontus_varglb::PRONTUS_ID/$prontus_varglb::INDEX_SITIO";

    # 2.1 cargar template de la pag.
    my $homesitio = glib_fildir_03::read_file($prontus_varglb::DIR_SERVER . "/$prontus_varglb::PRONTUS_ID/$prontus_varglb::TPL_INDEX_SITIO");
    $homesitio =~ s/%25%25/%%/sg;

    # Si se desea establecer como vigente.
    if ($FORM{'ED_VIGENTE'} eq 'SI') {
        my $url_homepage = $RELDIR_CONT_HPAGE . "/$prontus_varglb::INDEX_EDIC";

        $homesitio =~ s/%%path_homepage%%/$url_homepage/;

        # reemplazar variables globales
        $homesitio = lib_parser::parse_globals($homesitio, $FORM{'ED_NOM'});

        glib_fildir_03::write_file($path_homesitio, $homesitio);
        lib_prontus::purge_cache($path_homesitio);

        # Ademas escribe arch de texto con el nro de la ed. vigente
        glib_fildir_03::write_file("$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN_DATA'}/ed_vigente.txt", $FORM{'ED_NOM'});
    } else {
        # Si esta es la actualmente vigente borrar tag refresh de index.html.
        if (lib_ports::verifica_ed_vigente($FORM{'ED_NOM'}) eq 'SI') {
            $homesitio = '<html><head><title>'.lib_lang::get_message('edi_global_no_edition').'</title></head><body>'.lib_lang::get_message('edi_global_no_edition').'</body></html>';

            glib_fildir_03::write_file($path_homesitio, $homesitio);
            lib_prontus::purge_cache($path_homesitio);

            # Ademas escribe arch de texto con el nro de la ed. vigente
            glib_fildir_03::write_file("$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN_DATA'}/ed_vigente.txt", '');
        }
    }
}

sub generar_homepage_edicion {
    my ($tpl_hpage, $nro_campos);
    my ($atributos_edi, $hpage);

    # Cargar tpl de la homepage.
    $tpl_hpage = glib_fildir_03::read_file($prontus_varglb::DIR_SERVER . $RELDIR_TEMP_HPAGE . "/$prontus_varglb::INDEX_EDIC");

    $tpl_hpage =~ s/%25%25/%%/sg;

    # Generar texto conteniendo los pares <!--param=valor--> a incluir en el head de la homepage (atributos de la edicion)
    $atributos_edi = "";

    # Reemplazar la marca en el tpl correspondiente.
    $tpl_hpage =~ s/%%atributos_edi%%/$atributos_edi/;

    $hpage = $tpl_hpage;

    # Escribirla en disco.
    glib_fildir_03::write_file($prontus_varglb::DIR_SERVER . $RELDIR_CONT_HPAGE . "/$prontus_varglb::INDEX_EDIC", $hpage);
    lib_prontus::purge_cache($prontus_varglb::DIR_SERVER . $RELDIR_CONT_HPAGE . "/$prontus_varglb::INDEX_EDIC");
}

sub actualizar_secciones {
    # Actualiza las secciones de la edicion con la fechap.
    my ($nom_campo, $val_campo, $dir_secc, @entries, $text_secc, $path_secc, $marca_izq, $marca_der, $sustit);

    @entries = glib_fildir_03::lee_dir($prontus_varglb::DIR_SERVER . $RELDIR_CONT_SECC);

    foreach my $entry (@entries) {
        if ($entry !~ /^\./g) {
            $path_secc = "$dir_secc/$entry";
            if (-f $path_secc) {
                $text_secc = glib_fildir_03::read_file($path_secc);
                $text_secc =~ s/%25%25/%%/sg;
                $FORM{'ED_NOM'} =~ /^(\d\d\d\d)\_(\d\d)\_(\d\d)/;
                my $aaammdd = $1 . $2 . $3;

                my $fechaplong = glib_hrfec_03::expande_fecha($aaammdd);
                $text_secc =~ s/%%fechaplong%%/$fechaplong/g;

                my $fechapshrt = glib_hrfec_03::des_normaliza_fecha($aaammdd);
                $text_secc =~ s/%%fechapshrt%%/$fechapshrt/g;

                glib_fildir_03::write_file($path_secc, $text_secc);
            }
        }
    }
}
