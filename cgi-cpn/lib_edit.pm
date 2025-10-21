#!/usr/bin/perl

# --------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# --------------------------------------------------------------

# Funciones utilizadas por el editor de archivos Prontus
package lib_edit;
use strict;
use utf8;

# Variables globales del modulo
our $EDIT_PERMITIDOS = 'xsl,xml,htm,html,css,sass,csv,cfg,txt,php,asp,jsp,js,json';
our $IMAG_PERMITIDOS = 'jpg,jpeg,jpe,gif,png,bmp';

#---------------------------------------------------------------#
# SUB-RUTINAS.
# ---------------------------------------------------------------
sub valida_dirs {
# $curr_dir: Debe ser ruta absoluta incluyendo el document root
# $path_file: Debe ser sólo la ruta del archivo (desde la raiz del server)
    my ($curr_dir, $path_file) = @_;

    my $dir_prontus_full = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID";
    if ($curr_dir !~ /^$prontus_varglb::DIR_SERVER/) {
        $curr_dir = "$prontus_varglb::DIR_SERVER$curr_dir";
    }

    if ($path_file && ($path_file !~ /^$prontus_varglb::DIR_SERVER/)) {
        $path_file = "$prontus_varglb::DIR_SERVER$path_file";
    }

    if (($curr_dir =~ /\.\./) || (! -d $curr_dir)) {
        lib_stdlog::print_err("[1] curr_dir: $curr_dir\n");
        return lib_lang::get_message('global_invalid_dir');
    }
    #lib_stdlog::print_err("valida_dirs: $curr_dir\n");

    if ($curr_dir !~ /^\//) {
        lib_stdlog::print_err("[2] curr_dir: $curr_dir\n");
        return lib_lang::get_message('global_invalid_dir');
    }

    if ($curr_dir =~ /\/cpan\/data/ || $curr_dir =~ /\/(prontus\/cpan|prontus\/front|cgi|wizard)/) {
        lib_stdlog::print_err("[3] curr_dir: $curr_dir\n");
        return lib_lang::get_message('global_invalid_dir');
    }

    if ($path_file =~ /\/cpan\/data/ || $path_file =~ /\/(prontus\/cpan|prontus\/front|cgi|wizard)/) {
        lib_stdlog::print_err("[2] path_file: $path_file\n");
        return lib_lang::get_message('global_invalid_file');
    }

    return '';
}
# ---------------------------------------------------------------
sub get_datos_archivo {
    my $file = $_[0];
    my ($size, $lastmod, $wimg, $himg, $msg, $dim);

    my ($dev,$ino,$mode,$nlink,$uid,$gid,$rdev,$sizeb, $atime,$mtime,$ctime,$blksize,$blocks) = stat($file);
    $size = glib_str_03::bytes2kb($sizeb);
    $lastmod = ucfirst(glib_hrfec_03::get_date_time(0,1,1,1,1,0,$mtime));

    # verifica que sea imagen
    if(lib_prontus::check_extension($file, $lib_edit::IMAG_PERMITIDOS)) {
        if($file =~ /\.bmp$/i) {
            ($msg, $wimg, $himg) = lib_prontus::ancho_alto_bmp($file);
        } else {
            ($msg, $wimg, $himg) = lib_prontus::dev_tam_img($file);
        }
        if($msg || $wimg == 0 || $himg == 0) {
            lib_stdlog::print_err(lib_lang::get_interpolated_message('edit_error_get_resolution', $msg), "\n");
            $dim = lib_lang::get_message('edit_unknown_resolution');
            $wimg = 'width="100"';
            $himg = '';
        } else {
            $dim = "$wimg x $himg px";
            if($wimg > 100) {
                $wimg = 'width="100"';
                $himg = '';
            } else {
                $wimg = 'width="'.$wimg.'"';
                $himg = '';
            }
        }
    } else {
        $dim = lib_lang::get_message('edit_unknown_resolution');
        $wimg = '';
        $himg = '';
    }
    return ($size, $lastmod, $wimg, $himg, $dim);
}
# ---------------------------------------------------------------
sub carga_snippets {
    my $pagina = $_[0];

    # Carga snippets
    my $snippDir = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/plantillas/snippets";
    glib_fildir_03::check_dir($snippDir);
    my @lisdir = glib_fildir_03::lee_dir($snippDir);
    @lisdir = grep !/^\./, @lisdir; # Elimina directorios . y ..
    my %snippets_vars;
    my %snippetsNom;
    my %cont;
    foreach my $fileSnipp (@lisdir) {
        if (-f "$snippDir/$fileSnipp") {
            # encode single quotes as "\x27" and double quotes as "\x22",
            my $code = glib_fildir_03::read_file("$snippDir/$fileSnipp");
            $code = lib_parser::ajusta_crlf($code);
            # evita que el codigo cargado interfiera al ponerlo dentro de comillas simples y asignarlo
            # a una variable JS.
            $code =~ s/\n/\n/g;
            $code =~ s/'/\x27/g;
            $code =~ s/"/\x22/g;
            $code =~ s/</\x3c/g;
            $code =~ s/>/\x3e/g;
            $fileSnipp =~ s/\..*$//;
            $fileSnipp =~ s/[^\w]/_/g; # sanitiza
            # evita que al sacar la extension se repitan los snippets por llamarse igual y tener
            # distinta extension: solo considera el primero
            if (exists $snippetsNom{$fileSnipp}) {
                $cont{$fileSnipp}++; # contadores individuales para c/archivo
                $fileSnipp .= $cont{$fileSnipp};
            };
            $snippetsNom{$fileSnipp} = 1;

            $snippets_vars{$fileSnipp} = $code;
        };
    };
    # Si por casualidad en text_file viniera la cadena %%snippets_vars%% no se reemplazara, ya que se
    # reemplaza solo la primera ocurrencia y esa sera siempre la que esta al comienzo en la seccion javascript
    my $snippets_json = JSON::encode_json(\%snippets_vars);
    $pagina =~ s/%%snippets_vars%%/$snippets_json/;

    my $snippets_options;
    foreach my $snippetNom (keys %snippetsNom) {
        $snippets_options .= "<option value=\"$snippetNom\">$snippetNom</option>\n";
    };
    $snippets_options .= "<option value=\"\" style=\"color:red;\">Sin Snippets</option>\n" if (!$snippets_options);
    $pagina =~ s/%%snippets_options%%/$snippets_options/;

    return $pagina;
}

# ---------------------------------------------------------------
sub clearname {
    my ($name) = @_;
    $name =~ s/[^a-zA-Z0-9_\-\.\(\)]//g;
    return $name;
}

# ---------------------------------------------------------------
sub check_name {
    my ($name) = @_;
    return 0 unless($name ne '');
    return 0 if($name =~ /[^a-zA-Z0-9_\-\.\(\)]/);
    return 1;
}

# ---------------------------------------------------------------
sub is_empty_dir {
    my ($dir2remove) = @_;
    if(! -d $dir2remove) {
        return 0;
    }

    my @content = glib_fildir_03::lee_dir($dir2remove);
    my $flag = 1;
    foreach my $item (@content) {
        next if($item eq '..' || $item eq '.');
        $flag = 0;
        last;
    }
    return $flag;
}

1;
