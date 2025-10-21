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
# Editar un archivo pasado por parametro con path completo absoluto, cargando su contenido en un objeto textarea de la plantilla utilizada.
# ---------------------------------------------------------------
# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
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
use Encode;
use File::Copy;
use Image::ExifTool;
use JSON;
use Session;
use URI::Escape;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_edit;
use lib_fid;
use lib_lang;
use lib_parser;
use lib_profile;
use lib_prontus;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# ------

main:{
    lib_utils::setUp();
    glib_cgi_05::new();
    my %FORM = ();
    # plantillas utilizadas
    my $TMPL_EDIT_TEXT = "prontus_edit/prontus_edit_file_text.html";
    my $TMPL_EDIT_IMG  = "prontus_edit/prontus_edit_file_img.html";
    my $TMPL_EDIT_BIN  = "prontus_edit/prontus_edit_file_bin.html";
    my $TMPL_EDIT_EMPTY = "prontus_edit/prontus_edit_file_empty.html";
    my $TMPL_EDIT_ERROR = "prontus_edit/prontus_edit_file_error.html";

    $FORM{'prontus_id'} = glib_cgi_05::param('_prontus_id');

    # cargamos plantilla de error
    my $pagina = lib_utils::load_cpan_core_plt($TMPL_EDIT_ERROR);
    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($FORM{'prontus_id'});
    if ($msg_load ne '') {
        $pagina =~ s/%%msg%%/$msg_load/g;
        lib_utils::print_html($pagina);
    }

    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        $pagina =~ s/%%msg%%/$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}/g;
        lib_utils::print_html($pagina);
    }


    if (!lib_profile::check_profile_access('editor')) {
        my $msg = lib_lang::get_message('global_access_restricted_message');
        $pagina =~ s/%%msg%%/$msg/g;
        lib_utils::print_html($pagina);
    }

    $FORM{'path_file'} = glib_cgi_05::param('_path_file');

    # Validaciones generales
    if ( (!(-f "$prontus_varglb::DIR_SERVER$FORM{'path_file'}")) && ($FORM{'path_file'} ne '') ) {
        my $invalid = lib_lang::get_message('edit_file_file_invalid');
        $pagina =~ s/%%msg%%/$invalid/g;
        lib_utils::print_html($pagina);
    }

    if($FORM{'path_file'} ne '') {
        my $curr_dir = "$prontus_varglb::DIR_SERVER$FORM{'path_file'}";
        $curr_dir =~ s/^(.*?)\/[^\/]+$/$1/;
        my $msgdir = lib_edit::valida_dirs($curr_dir, $FORM{'path_file'});
        if ($msgdir) {
            $pagina =~ s/%%msg%%/$msgdir/g;
            lib_utils::print_html($pagina);
        }
    }

    # Se obtiene el nombre del archivo
    my $nom_archivo_editado;
    if($FORM{'path_file'} eq '') {
        $nom_archivo_editado = lib_lang::get_message('edit_file_no_file');

    } elsif ($FORM{'path_file'} =~ /(.*?)\/([\w\-\.() ]+)$/) {
        $nom_archivo_editado = $2;
    } else {
        lib_stdlog::print_err(lib_lang::get_interpolated_message('edit_file_error_filename_extraction', $FORM{'path_file'})."\n");
        my $message=lib_lang::get_message('edit_file_error_filename_extraction_public');
        $pagina =~ s/%%msg%%/$message/g;
        lib_utils::print_html($pagina);
    }

    # Se elige la plantilla a utilizar
    my $path_tmpl = '';
    if ($FORM{'path_file'} eq '') {
        $path_tmpl = $TMPL_EDIT_EMPTY;
    }
    # valida que es editable
    elsif (lib_prontus::check_extension($FORM{'path_file'}, $lib_edit::EDIT_PERMITIDOS)) {
        $path_tmpl = $TMPL_EDIT_TEXT;
    }
    # verifica si es imagen
    elsif (lib_prontus::check_extension($FORM{'path_file'}, $lib_edit::IMAG_PERMITIDOS)) {
        $path_tmpl = $TMPL_EDIT_IMG;
    } else {
        $path_tmpl = $TMPL_EDIT_BIN;
    }

    $pagina = lib_utils::load_cpan_core_plt($path_tmpl);
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    # Se parsean varias variables globales
    $FORM{'path_file'} =~ s/^$prontus_varglb::DIR_SERVER//;
    $pagina =~ s/%%path_file%%/$FORM{'path_file'}/isg;
    $pagina =~ s/%%path_file_label%%/$nom_archivo_editado/isg;

    if ($FORM{'path_file'} ne '') {
        if (lib_prontus::check_extension($FORM{'path_file'}, $lib_edit::EDIT_PERMITIDOS)) {

            # Leer archivo que se va a editar y se hacen escapeos
            my $text_file = glib_fildir_03::read_file_bin("$prontus_varglb::DIR_SERVER$FORM{'path_file'}");
            # convertimos a utf8 para eliminar caracteres invalidos
            my $characters = Encode::decode('UTF-8', $text_file, Encode::FB_DEFAULT);
            $text_file     = Encode::encode('UTF-8', $characters, Encode::FB_DEFAULT);
            # convierte a caracters internos de perl
            utf8::decode($text_file);
            $text_file =~ s/&/&amp;/sg;
            $text_file =~ s/</&lt;/sg;
            $text_file =~ s/>/&gt;/sg;

            # ajusta formato para presentarlo bien en la caja de edicion
            $text_file = lib_parser::ajusta_crlf($text_file);

            # Se cargan los snippets
            $pagina = lib_edit::carga_snippets($pagina);

            # Si es una plantilla de articulo, carga marcas del FID asociado a ella
            if ($FORM{'path_file'} !~ /\/plantillas\//) {
                $pagina =~ s/<!--COMBOS_MARCAS-->.*?<!--\/COMBOS_MARCAS-->//sg;
            } else {
                my $nom_plt_artic = $nom_archivo_editado;
                $nom_plt_artic = '' if ($FORM{'path_file'} !~ /\/plantillas\/artic\/fecha\/pags\//);
                # lib_stdlog::print_err("nom_plt_artic[$nom_plt_artic] path_file[$FORM{'path_file'}]\n");
                $pagina = &parsea_marcas_fid($pagina, $nom_plt_artic);
            };

            # borra marcas que no apliquen al contexto
            if ($FORM{'path_file'} !~ /\/plantillas\/edic\/nroedic\//) {
                $pagina =~ s/<!--MARCAS_PORT-->.*?<!--\/MARCAS_PORT-->//sg;
            };

            # Finalmente se limpia todo
            $pagina =~ s/<!--\/?\w+?-->//g;

            # Reemplazar marca por el contenido del archivo a editar.
            # Esto al final para no interferir con el contenido.
            $pagina =~ s/%%text_file%%/$text_file/is;

        } else {
            my ($size, $lastmod, $wimg, $himg, $dim) = lib_edit::get_datos_archivo("$prontus_varglb::DIR_SERVER$FORM{'path_file'}");

            $pagina =~ s/%%_file_nom%%/$nom_archivo_editado/sg;
            $pagina =~ s/%%_img_dim%%/$dim/;
            $pagina =~ s/%%_file_siz%%/$size/;
            $pagina =~ s/%%_file_mod%%/$lastmod/;

            $pagina =~ s/%%path_file%%/$FORM{'path_file'}/sg;
            $pagina =~ s/%%_wimagen%%/$wimg/;
            $pagina =~ s/%%_himagen%%/$himg/;
        }
    }
    lib_utils::print_html($pagina);
};

# ---------------------------------------------------------------
# SUB-RUTINAS.
# -------------
# FORM_PLTS = 'fid_rotulo.html:Rotulo(rotulo.php)'
sub parsea_marcas_fid {
    my $pagina = $_[0];
    my ($nom_plantilla) = $_[1];
    my $marcas_usr_options;

    # Determinar tpls. validos.
    foreach my $fid (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}}) { # fid = fid_general
        my $nom_fid = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$fid}{'label'};

        my (@plantillas, %plantillas_fid);
        if (defined($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$fid}{'plt'})) {
            @plantillas = @{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$fid}{'plt'}}; # un array de nombres de plantillas.
            %plantillas_fid = map { $_ => 1 } @plantillas; # pasamos el array de plantillas a hashes para buscar fácilmente.
        }
        if (exists($plantillas_fid{$nom_plantilla}) || (!$nom_plantilla)) {
            # Cargar plantilla del FID
            my $buffer_fid = glib_fildir_03::read_file_bin("$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/fid/$fid.html");
            # se lee bin y posteriormente hace utf8::decode, para aumentar la velocidad de procesamiento de las regexp

            $buffer_fid =~ s/%%menu%%.+?%%\/menu%%//sg;
            $buffer_fid =~ s/<head>.+?<\/head>//isg;

            $buffer_fid =~ s/%25%25/%%/g;
            $buffer_fid = lib_fid::parsea_paneles($buffer_fid);
            $buffer_fid = lib_fid::add_macros_fid($buffer_fid, '');
            $buffer_fid =~ s/%25%25/%%/g;

            # procesamos marca loop_artic
            $buffer_fid = lib_parser::procesa_loop_artic($buffer_fid, '##');

            utf8::decode($buffer_fid);
            $buffer_fid = lib_utils::set_coreplt_ppal($buffer_fid);

            $buffer_fid =~ s/<script>.+?<\/script>//isg;
            $buffer_fid =~ s/<form id="frmCambiarClave" method="POST">.+?<\/form>//isg;
            $buffer_fid =~ s/<form class="form-inline" id="form-buscar-relacionados">.+?<\/form>//sg;

            my @marcas;
            # _txt
            while ($buffer_fid =~ /%%(_txt_\w+?)%%/g) {
                push(@marcas, $1);
            }

            # txt
            while ($buffer_fid =~ /%%(txt_\w+?)%%/g) {
                push(@marcas, $1);
            }

            # vtxt
            while ($buffer_fid =~ /%%(vtxt_\w+?)%%/g) {
                push(@marcas, $1);
            }

            # inputs de texto simple
            while ($buffer_fid =~ /(<input[^>]+>)/sg) {
                my $input = $1;
                if ($input =~ /value\s*=\s*["']%%(\w+?)%%["']/) {
                    next if ($input =~ /fotofija_prontus_galeria/i);
                    push(@marcas, $1);
                }
            }

            # rdo
            while ($buffer_fid =~ /%%(rdo_\w+?)%%/g) {
                push(@marcas, $1);
            }

            # chk
            while ($buffer_fid =~ /%%(chk_\w+?)%%/g) {
                push(@marcas, $1);
            }

            # cmb
            while ($buffer_fid =~ /%%(cmb_\w+?)%%/g) {
                push(@marcas, $1);
            }

            # fotofija
            while ($buffer_fid =~ /%%(fotofija_(\w+))(\(?|%%)/g) {
                my $foto = $1;
                next if ($foto =~ /fotofija_prontus_galeria/i);
                push(@marcas, "$foto");
                push(@marcas, "$foto.width");
                push(@marcas, "$foto.height");
            }

            # <input type="hidden" id="_galeria_prontus_conf"  name="_galeria_prontus_conf" value="1:fotofija_galeria@@_low|2:fotofija_galeria@@_high|3:fotofija_galeria@@_extra">
            if ($buffer_fid =~ /name="_galeria_prontus_conf" value="([^"]+)">/ ) {
                my @galeria_fotos = split(/\|/, $1);
                foreach my $foto (@galeria_fotos) {
                    my $fotofija = (split(/:/, $foto))[1];
                    push(@marcas, $fotofija);
                }
                push(@marcas, "txt_galeria_credito_foto@@");
                push(@marcas, "txt_galeria_descripcion_foto@@");
            }

            # asocfile
            while ($buffer_fid =~ /%%(asocfile_(\w+?))%%/g) {
                push(@marcas, $1);
                push(@marcas, "$1.ext");
                push(@marcas, "$1.size");
            }

                # multimedia
            while ($buffer_fid =~ /%%(multimedia_\w+?)\(([^\)]+)? *\)%%/g) {
                my $campo = $1;
                push(@marcas, $campo);
                if ($campo =~ /multimedia_video/i) {
                    push(@marcas, "$campo.duration");
                    push(@marcas, "$campo.hls");
                    push(@marcas, "$campo.qualities.1.file");
                    push(@marcas, "$campo.acodec");
                    push(@marcas, "$campo.duration_hms");
                    push(@marcas, "$campo.fps");
                    push(@marcas, "$campo.screenshot");
                    push(@marcas, "$campo.vbitrate");
                    push(@marcas, "$campo.width");
                    push(@marcas, "$campo.thumbnails");
                    push(@marcas, "$campo.poster");
                    push(@marcas, "$campo.height");
                    push(@marcas, "$campo.vcodec");
                    push(@marcas, "$campo.abitrate");
                    push(@marcas, "$campo.custom_imag");
                    push(@marcas, "$campo.ext");
                    push(@marcas, "$campo.size");
                } elsif ($campo =~ /multimedia_audio/i) {
                    push(@marcas, "$campo.duration");
                    push(@marcas, "$campo.duration_hms");
                    push(@marcas, "$campo.abitrate");
                    push(@marcas, "$campo.rate");
                    push(@marcas, "$campo.acodec");
                    push(@marcas, "$campo.ext");
                    push(@marcas, "$campo.size");
                }
            }

            if (scalar @marcas) {
                $marcas_usr_options .= "<optgroup label=\"&raquo; $nom_fid\">\n";
                foreach my $marca (@marcas) {
                    next if (substr($marca, 0, 1) eq '_');
                    $marca = lc $marca;
                    $marcas_usr_options .= "<option value=\"$marca\">$marca</option>\n";
                }
            }
        }
    }

    if ($nom_plantilla && !$marcas_usr_options) {
        $marcas_usr_options = "<option>".lib_lang::get_message('edit_file_error_template_fid')."</option>\n";
    }

    $pagina =~ s/%%marcas_usr_options%%/$marcas_usr_options/i;
    return $pagina;
}
