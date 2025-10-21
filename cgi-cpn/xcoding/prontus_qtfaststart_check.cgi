#!/usr/bin/perl

# -----------------------COMENTARIO GLOBAL-----------------------
# ---------------------------------------------------------------
# PROPOSITO
# ---------
# Chequear archivos mp4 para que esten listos para ser vistos via web.
# ---------------------------------------------------------------
# LLAMADAS A ARCHIVOS EXTERNOS.
# ------------------------------
# Llama a qtfaststart.pl para que haga el ajuste.
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Como cgi, usando metodo GET o POST. Los parametros son:
# video  - Path relativo al video a transcodificar.
#
# Retorna 'OK' o 'NOK;
#
# Ejemplo:
#
# /cgi-cpn/xcoding/prontus_qtfaststart_check.cgi?video=/prontus_proto/site/artic/20100531/mmedia/multimedia_video120100531182139.mp4
#
# ---------------------------------------------------------------
# PLANTILLAS HTML UTILIZADAS.
# ------------------------
#  No usa plantillas.
#
# Basado en qtfaststart.pl portado a perl por CVI
# ---------------------------------------------------------------
#    Quicktime/MP4 Fast Start
#    ------------------------
#    Enable streaming and pseudo-streaming of Quicktime and MP4 files by
#    moving metadata and offset information to the front of the file.
#
#    This program is based on qt-faststart.c from the ffmpeg project, which is
#    released into the public domain, as well as ISO 14496-12:2005 (the official
#    spec for MP4), which can be obtained from the ISO or found online.
#
#    The goals of this project are to run anywhere without compilation (in
#    particular, many Windows and Mac OS X users have trouble getting
#    qt-faststart.c compiled), to run about as fast as the C version, to be more
#    user friendly, and to use less actual lines of code doing so.
#
#    Features
#    --------
#
#        * Works everywhere Python can be installed
#        * Handles both 32-bit (stco) and 64-bit (co64) atoms
#        * Handles any file where the mdat atom is before the moov atom
#        * Preserves the order of other atoms
#        * Replace the original file (if given no output file)
#
#    Usage
#    -----
#    Execute:
#        qtfaststart.pl 'the_file'
#
#--------------------BEGIN SCRIPT--------------------
use strict;
use utf8;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibsProntus = $Bin;
    unshift(@INC,$pathLibsProntus);
    $pathLibsProntus =~ s/\/[^\/]+\/?$//;
    # Para dejar disponibles las librerias de prontus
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
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_profile;
use lib_prontus;
use lib_users;
use lib_utils;
use lib_xcoding;
use prontus_auth;
##/libs##

our @INDICES = ();
our $FILE = '';
our $VERSIONES = 0;
our $MODO_CLI = 0;

main: {
    lib_utils::setUp();
    lib_xcoding::init();
    # Rescatar parametros recibidos
    glib_cgi_05::new();
    my $video = glib_cgi_05::param('video');
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('prontus_id');

    if ($ENV{'SERVER_NAME'} eq '' ||  scalar @ARGV > 0) {
        $MODO_CLI = 1;
        $video = $ARGV[0];
        $prontus_varglb::PRONTUS_ID = $ARGV[1];
    }

    # Valida datos de entrada
    my $msg_err;
    $msg_err = lib_lang::get_interpolated_message("qtfaststart_invalid_video_param", $video) if ((!-f "$prontus_varglb::DIR_SERVER$video") || (!-s "$prontus_varglb::DIR_SERVER$video"));
    $msg_err = lib_lang::get_message("global_invalid_prontus_id") if (! lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID));

    glib_html_03::print_json_result(0, lib_lang::get_interpolated_message("global_simple_error_int", $msg_err)) if ($msg_err);

    # Path conf y load config de prontus
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    if ($video =~ /(\/site\/\w+\/\d+\/mmedia\/multimedia_video\w+\d{14}\.\w+)$/i) {
        $video = "/$prontus_varglb::PRONTUS_ID$1";
    } else {
        glib_html_03::print_json_result(0, lib_lang::get_message("qtfaststart_check_error_invalid_video_file"));
    }

    if (!$MODO_CLI) {
    # User check
        ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
            glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
        }

        if (!lib_profile::check_profile_access('art_publish')) {
            glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
        }
    }

    my $infile = $video;
    if ($infile !~ /\.mp4$/i) {
        glib_html_03::print_json_result(0, lib_lang::get_message("qtfaststart_check_error_invalid_video_format"));
    }
    $infile = $prontus_varglb::DIR_SERVER .'/'. $infile;
    $infile =~ s/\/\/+/\//g;

    if ($infile eq '' || !(-f $infile)) {
        glib_html_03::print_json_result(0, lib_lang::get_message('xcoding_missing_file'));
    }

    $FILE = $infile;

    &checkStatusVideo($infile);

    my ($ancho, $alto, $vcodec, $acodec, $vbitrate, $abitrate) = lib_xcoding::get_info_media($infile);
    # lib_stdlog::print_err("($ancho, $alto, $vcodec, $acodec, $vbitrate, $abitrate)\n");

    my %resp;
    $resp{'status'} = 1;
    $resp{'msg'} = 'RECODE';

    # si el audio no es aac se debe re-encodear
    if ($acodec !~ /aac/) {
        $resp{'reason'} = 'no aac';
        glib_html_03::print_json_result_hash(\%resp);
    }

    # si se debe limitar el bitrate
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'LIMIT_BITRATE'} eq 'SI') {
        # si el bitrate de audio es muy alto se debe re-encodear
        if ($vbitrate > $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MAX_VIDEO_BITRATE'} || $abitrate > $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MAX_AUDIO_BITRATE'}) {
            $resp{'reason'} = "bitrate v:$vbitrate a:$abitrate";
            glib_html_03::print_json_result_hash(\%resp);
        }
    }

    # si se genera hls
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'GEN_HLS'} eq 'SI') {
        $infile =~ /^(\/.*?\/mmedia\/multimedia_video\w+\d{14}\S?)\.\w+$/i;
        my $playlist_hls = "$1/playlist.m3u8";

        # si no existe la playlist hay que codificar y  generar el hls
        if (! -s $playlist_hls) {
            $resp{'reason'} = 'no hls';
            glib_html_03::print_json_result_hash(\%resp);
        }
    }

    my $result = &checkMp4($infile);
    if ($result) {
        lib_stdlog::print_err(lib_lang::get_interpolated_message("qtfaststart_check_no_correction_needed", $infile));
        &updateMetadataThumbs($infile);

        # Revisar si existen formatos adicionales por transcodificar.
        $infile =~ /^(\/.*?\/mmedia\/)(multimedia_video\w+)(\d{14})\.(\w+)$/i;
        my $path = $1;
        my $marca = $2;
        my $ts = $3;
        my $ext = $4;
        my %formatos = lib_xcoding::get_formatos($marca);
        my $pendiente_xcoding = 0;
        foreach my $key (keys(%formatos)) {
            $VERSIONES = 1;
            $key =~ s/\./$ts/sg;
            $key = lc $key;
            my $file = "$path$key.$ext";
            if (!-f $file) {
                lib_stdlog::print_err(lib_lang::get_interpolated_message("qtfaststart_check_file_not_exists", $file));
                $pendiente_xcoding++;
            } else {
                # Si existe, ver si necesita corrección.
                my $check_result = &checkMp4($file);
                if ($check_result) {
                    lib_stdlog::print_err(lib_lang::get_interpolated_message("qtfaststart_check_no_correction_needed", $file));
                } else {
                    lib_stdlog::print_err(lib_lang::get_interpolated_message("qtfaststart_check_correction_needed", $file));
                    &startFix($file);
                }
            }
        }
        if ($pendiente_xcoding > 0) {
            glib_html_03::print_json_result(1, 'XCODE');
        } else {
            glib_html_03::print_json_result(1, 'OK');
        }

    } else {
        lib_stdlog::print_err(lib_lang::get_interpolated_message("qtfaststart_check_correction_needed", $infile));;
        &startFix($infile);
    }
}

# -------------------------------------------------------------------#
# debemos generar la metadata si pesa menos de 30 bytes(o no existe) o si no existe el poster
sub updateMetadataThumbs {
    my $infile = $_[0];
    my $path_json = $infile;
    $path_json =~ s/\.\w+$/\.json/g;
    my $path_poster = $path_json;
    $path_poster =~ s/\.\w+$/\.jpg/g;
    $path_poster =~ s/mmedia/thumbs/g;
    if (-s $path_json < 30 && -f $path_poster) {
        # si el json es muy chico y el poster está, regeneramos metadata
        lib_xcoding::genera_info_media($infile);
    } elsif (! -f $path_poster) {
        # si el poster no está, lo generamos
        lib_stdlog::print_err(lib_lang::get_interpolated_message("qtfaststart_check_generate_thumbs", $infile));
        my $pathnice = lib_utils::get_path_nice();
        $pathnice = "$pathnice -n19 " if ($pathnice);
        system("$pathnice /usr/bin/perl $prontus_varglb::DIR_SERVER/$prontus_varglb::DIR_CGI_CPAN/xcoding/prontus_genera_thumbnailsvideo.pl $infile 1 1>/dev/null 2>&1 &");
    }
}
# -------------------------------------------------------------------#
# Inicia qtfaststart.pl.
sub startFix {
    my ($origen) = @_;
    # Verifica que no haya otro proceso identico en ejecucion.
    my $cmd = "ps auxww |grep 'qtfaststart.pl $origen'|grep -v grep";
    my $res = `$cmd`;
    lib_stdlog::print_err(lib_lang::get_interpolated_message("qtfaststart_check_execution_test", $res, $origen));
    if ($res ne '') {
        glib_html_03::print_json_result(1, "Busy");
    }

    my $pathnice = lib_utils::get_path_nice();
    $pathnice = "$pathnice -n19 " if ($pathnice);
    $cmd = "$pathnice /usr/bin/perl $prontus_varglb::DIR_SERVER/$prontus_varglb::DIR_CGI_CPAN/xcoding/qtfaststart.pl $origen 2>>$lib_stdlog::PATH_LOG 1>>$lib_stdlog::PATH_LOG";

    lib_stdlog::print_err(lib_lang::get_interpolated_message("qtfaststart_check_executing", $cmd));
    $res = `$cmd &`;
    glib_html_03::print_json_result(1, "FIX");
}

# -------------------------------------------------------------------#
# Verifica si se esta corrigiendo el archivo mp4
sub checkStatusVideo {
    my ($origen) = @_;

    # Verifica si el transcoding esta en ejecucion.
    my $res = qx/ps auxww |grep 'prontus_videodoxcode.pl $origen'|grep -v grep/;

    if ($res ne '') {
        lib_stdlog::print_err(lib_lang::get_message("qtfaststart_check_xcoding_running"));
        glib_html_03::print_json_result(1, "Xcoding");
    }

    $res = qx/ps auxww |grep 'qtfaststart.pl $origen'|grep -v grep/;
    #lib_stdlog::print_err("Execution test = [$res][ps auxww |grep 'qtfaststart.pl $origen'|grep -v grep]\n");
    if ($res ne '') {
        lib_stdlog::print_err(lib_lang::get_message("qtfaststart_check_qtfaststart_running"));
        glib_html_03::print_json_result(1, "Busy");
    }

    # Ve si el destino esta en el XML
    if ($origen =~ /(.+)\/(.*?)\/\d{8}\/mmedia\/(multimedia_video\w+)(\d{8})(\d{6})\.(\w+)$/) {
        my $path = $1 . $prontus_varglb::DIR_ARTIC . '/'. $4 .'/xml/'. $4 . $5 . '.xml';
        my $marca = $3;
        my $filename = "$3$4$5";
        my $extension = $6;
        #~ lib_stdlog::print_err("[$path][$filename][$extension]\n");
        my $buffer = glib_fildir_03::read_file($path);
        if ($buffer =~ /<$marca>$filename\.mp4<\/$marca>/s) {
            return;
        }
    }
    glib_html_03::print_json_result(0, lib_lang::get_message("qtfaststart_check_mp4_not_in_xml"));
}

# ------------------------------------------------
#    Read an atom and return a tuple of (size, type) where size is the size
#    in bytes (including the 8 bytes already read) and type is a "fourcc"
#    like "ftyp" or "moov".
sub read_atom {
    my ($datastream) = @_;
    read($datastream, my $data, 8);
    return unpack("N a4", $data);
}

# ------------------------------------------------
#    Return an index of top level atoms, their absolute byte-position in the
#    file and their size in a list:
#
#    %index = {"ftyp" => [0, 24],"moov" => [25, 2658], "free" => [2683, 8],...}
#
#    The tuple elements will be in the order that they appear in the file.
sub get_index {
    my ($datastream, $toplevel) = @_;
    my %index;
    my $last_pos = 0;
    while(!eof($datastream)) {
        $last_pos = tell($datastream);
        my $skip = 8;
        my ($atom_size, $atom_type) = &read_atom($datastream);
        if($atom_size == 1){
            read($datastream, my $data, 8);
            $atom_size = unpack("Q>", $data);
            $skip = 16;
        }
        my $atom_pos = tell($datastream) - $skip;
        if($toplevel) {
            $index{$atom_type} =  1;
            push(@INDICES, [$atom_type, $atom_pos, $atom_size]);
        }

        if($atom_size == 0){
            last;
        }
        if (!(-s $FILE)) {
            lib_stdlog::print_err(lib_lang::get_interpolated_message("qtfaststart_file_deleted_on_exec", $FILE));
            glib_html_03::print_json_result(0, lib_lang::get_message('xcoding_missing_file'));
        }
        seek $datastream, ($atom_pos + $atom_size), 0;
        if ($last_pos == tell($datastream)){
            lib_stdlog::print_err(lib_lang::get_message("qtfaststart_check_cursor_stopped"));
            last;
        }
    }

    # Make sure the atoms we need exist
    if($toplevel && ( !($index{"moov"}) || !($index{"mdat"}))) {
        lib_stdlog::print_err(lib_lang::get_message("qtfaststart_missing_atoms"));
        if ($VERSIONES) {
            lib_stdlog::print_err(lib_lang::get_message("qtfaststart_check_version_failed"));
            # si estamos revisando las versiones y no tienen los atoms necesarios, hay que codificarlas
            glib_html_03::print_json_result(1, 'XCODE');
        } else {
            glib_html_03::print_json_result(0, lib_lang::get_message("qtfaststart_check_missing_atoms_in_video"));
        }
    }
}

# ------------------------------------------------
#    Convert a Quicktime/MP4 file for streaming by moving the metadata to
#    the front of the file. This method writes a new file.
sub checkMp4 {
    my ($infilename) = @_;

    # Open the inputfile in binary mode
    my $datastream;
    open($datastream, "<", $infilename) or die(lib_lang::get_interpolated_message("qtfaststart_could_not_open_file", $infilename));
    binmode $datastream;

    # Get the top level atom index
    eval { &get_index($datastream, 1) };
    if ($@) {
        lib_stdlog::print_err(lib_lang::get_interpolated_message("qtfaststart_error_indexing", $@));
        return 1;
    }

    my @indices = @INDICES;
    my $mdat_pos = 999999999;
    my $free_size = 0;

    my ($moov_pos, $moov_size);
    # Make sure moov occurs AFTER mdat, otherwise no need to run!
    foreach my $atom (@indices) {
        my $pos = @{$atom}[1];
        my $size = @{$atom}[2];
        # The atoms are guaranteed to exist from get_index above!
        if (@{$atom}[0] eq "moov") {
            $moov_pos = $pos;
            $moov_size = $size;
        } elsif (@{$atom}[0] eq "mdat") {
            $mdat_pos = $pos;
        }
    }

    if( $moov_pos < $mdat_pos) {
        # moov appears to be in the proper place, don't shift by moov size
        # No free atoms and moov is correct, we are done!
        warn (lib_lang::get_message("qtfaststart_file_already_setup"));
        return 1;
    } else {
        return 0;
    }
}
