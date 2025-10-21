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
# SCRIPT.
# -----------
# prontus_tags_resumen.cgi
#
# ---------------------------------------------------------------
# UBICACION.
# -----------
# /prontus/.
#
# ---------------------------------------------------------------
# PROPOSITO.
# -----------
# Mantencion Tags. Crea, actualiza y/o elimina.
#
#
# ---------------------------------------------------------------
# ARCHIVOS DE SALIDA.
# ------------------------
# Paginas web: No registra.
#
# ---------------------------------------------------------------
# Tablas.
# -------------------
# SECC - TEMAS - SUBTEMAS.
# ---------------------------------------------------------------

# -------------------------------BEGIN SCRIPT---------------
# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ------------------------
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
use glib_hrfec_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_lang;
use lib_parser;
use lib_profile;
use lib_prontus;
use lib_tax;
use lib_urlf5;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# -------------

our %FORM = ();
our $BD = undef;
our $MAX_ARTIC_RESUMEN = 10;
our $MSG_NO_ARTIC;

main: {
    lib_utils::setUp();
    $MSG_NO_ARTIC= lib_lang::get_message('tags_resumen_no_related_article');

    # Rescatar parametros recibidos.
    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    # Control de usuarios obligatorio
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();

    # user no valido
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'),$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}, 1);
    }

    if (!lib_profile::check_profile_access('tags')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'), lib_lang::get_message('global_access_restricted_message'));
    }

    # Carga la plantilla
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_tags_resumen.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    $FORM{'_id'}= glib_cgi_05::param('_id');
    if (!$FORM{'_id'} || ($FORM{'_id'} ne '' && $FORM{'_id'} !~ /^[0-9]+$/)) {
        &parse_error(lib_lang::get_message('tags_invalid_id'), $pagina);
    }

    # Conectar a BD
    my $msg_err_bd;
    ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (! ref($BD)) {
        &parse_error($msg_err_bd, $pagina);
    }

    my ($msg, $nom, $count) = &valida_tag();
    &parse_error($msg, $pagina) if ($msg);

    $pagina =~ /<!--LOOP-->(.*?)<!--\/LOOP-->/sg;
    my $loop = $1;

    if ($count) {
        $loop = &make_lista_tags($loop);
        $pagina =~ s/<!--LOOP-->.*?<!--\/LOOP-->/$loop/sg;
    } else {
        $pagina =~ s/<!--MSG-->.*?<!--\/MSG-->/$MSG_NO_ARTIC/sg;
    }

    # Se parsean los campos globales
    $pagina =~ s/%%_max_artics%%/$MAX_ARTIC_RESUMEN/g;
    $pagina =~ s/%%_tags_id%%/$FORM{'_id'}/g;
    $pagina =~ s/%%_tags_tag%%/$nom/g;
    $pagina =~ s/%%_tags_total%%/$count/g;

    my $open_fid_new_tab = 'open_normally';
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ABRIR_FIDS_NEW_TAB'} eq 'SI') {
        $open_fid_new_tab = 'open_new_tab';
    }

    $pagina =~ s/%%_class_open_fid%%/$open_fid_new_tab/g;

    # Ya que no hubo error, se limpian las marcas
    $pagina =~ s/%%.*?%%//sg;
    $pagina =~ s/<!--ERROR-->.*?<!--\/ERROR-->//sg;
    $pagina =~ s/<!--CONTENT-->(.*?)<!--\/CONTENT-->/$1/sg;

    lib_utils::print_html($pagina);
}

# Verifica que el nombre exista en la tabla.
sub valida_tag {
    my $id = $FORM{'_id'};
    my @params = ($id);

    my $tags_table = lib_utils::get_table('tags');
    my $sql = "select tags_tag from $tags_table where tags_id = ?";

    my ($name, $count);
    my $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($name));
    $salida->fetch;
    $salida->finish;

    unless ($name) {
        return (lib_lang::get_interpolated_message('tags_resumen_id_not_found', $id), '', 0);
    }

    # Se cuentan los articulos de este Tag
    my $tagsart_table = lib_utils::get_table('tagsart');
    $sql = "select count(tagsart_idtags) from $tagsart_table where tagsart_idtags = ?";
    $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($count));
    $salida->fetch;
    $salida->finish;

    return ('', $name, $count);
}

sub make_lista_tags {
    my $loop = $_[0];

    my $art_table = lib_utils::get_table('art');
    my $tagsart_table = lib_utils::get_table('tagsart');

    my @params = ($FORM{'_id'});
    my $sql = "select tagsart_idtags, tagsart_idart, art_titu, art_extension, art_tipoficha, art_alta, art_fechaphorap,";
    $sql .= " art_fechaehorae, art_soloportadas, art_idsecc1, art_idtemas1, art_idsubtemas1 from $tagsart_table";
    $sql .= " left join $art_table on tagsart_idart = art_id";
    $sql .= " where tagsart_idtags = ? order by art_fechaphorap desc limit " . $MAX_ARTIC_RESUMEN;

    my ($tags_id, $tags_ts, $tags_tit, $tags_ext, $tags_tipoficha, $tags_alta, $tags_fechahorap, $tags_fechahorae, $tags_soloportadas, $tags_idseccion1, $tags_idtema1, $tags_idsubtema1);
    my $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($tags_id, $tags_ts, $tags_tit, $tags_ext, $tags_tipoficha, $tags_alta, $tags_fechahorap, $tags_fechahorae, $tags_soloportadas, $tags_idseccion1, $tags_idtema1, $tags_idsubtema1));

    my %TABLA_SECC = lib_tax::carga_hash_seccion($BD);
    my %TABLA_TEMAS = lib_tax::carga_hash_temas($BD);
    my %TABLA_SUBTEMAS = lib_tax::carga_hash_subtemas($BD);

    my $loop_tot = '';
    while ($salida->fetch){
        glib_str_03::correct_encode_utf8_string($tags_tit);

        my $loop_tmp = $loop;

        my $nom_seccion1 = $TABLA_SECC{$tags_idseccion1}{'nombre'} || '';
        my $nom_tema1 = $TABLA_TEMAS{$tags_idtema1}{'nombre'} || '';
        my $nom_subtema1 = $TABLA_SUBTEMAS{$tags_idsubtema1}{'nombre'} || '';

        $loop_tmp =~ s/%%_tag_id%%/$tags_id/g;
        $loop_tmp =~ s/%%_tag_ts%%/$tags_ts/g;
        $loop_tmp =~ s/%%_tag_titu%%/$tags_tit/g;

        my ($fechap, $horap);
        if ($tags_fechahorap =~ /(\d\d\d\d)(\d\d)(\d\d)(\d\d)(\d\d)/) {
            $fechap = "$3/$2/$1";
            $horap = "$4:$5";
        }

        $loop_tmp =~ s/%%_tag_fechap%%/$fechap/g;
        $loop_tmp =~ s/%%_tag_horap%%/$horap/g;

        my $file = $tags_ts . '.' . $tags_ext;
        $loop_tmp =~ s/%%_tag_fid%%/$tags_tipoficha/g;

        if (!&chequea_status($tags_alta, $tags_fechahorap, $tags_fechahorae, $tags_soloportadas)) {
            $loop_tmp =~ s/%%class_disabled%%/ class="li-disabled"/g;
            $loop_tmp =~ s/%%_mostrar%%/btn_ticket_red/g;
        } else {
            $loop_tmp =~ s/%%class_disabled%%//g;
            $loop_tmp =~ s/%%_mostrar%%/btn_ticket_green/g;
        }

        $tags_ts =~ /^(\d{8})\d{6}$/;
        my $fechac = $1;
        my $link = '/'.$prontus_varglb::PRONTUS_ID.'/site/artic/'.$fechac.'/pags/'.$tags_ts.'.'.$tags_ext;

        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
            # Arma friendly url para hacer el purge
            # el slug se deja custom ya que la url correcta viene de la db
            my %artic_data = (
                'fid' => $tags_tipoficha,
                'url' => '',
                'ts' => $tags_ts,
                'prontus_id'  => $prontus_varglb::PRONTUS_ID,
                'mv' => '',
                'ext' => $tags_ext
            );

            $artic_data{'url'} = lib_urlf5::get_url_artic($BD, $tags_ts);

            $link = lib_prontus::parse_filef('%%_fileurl%%', \%artic_data);

        }
        # lib_stdlog::print_err("friendly [$link]\n");
        $loop_tmp =~ s/%%_tag_link%%/$link/g;
        $loop_tot .= $loop_tmp;
    }

    return $loop_tot;
}

sub chequea_status {
    my ($tags_alta, $tags_fechahorap, $tags_fechahorae, $tags_soloportadas) = @_;

    # se chequea el alta
    if ($tags_alta ne '1') {
        return 0;
    }

    my $dthr_system = substr(glib_hrfec_03::get_dtime_pack4(), 0, 12);

    # se chequea la fecha de publicacion
    if ($tags_fechahorap > $dthr_system) {
        return 0;
    }

    # Se chequea la expiracion, siempre que haya control_fecha y no tenga el despublicar sólo de portadas
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CONTROL_FECHA'} eq 'SI') {
        if ($tags_soloportadas ne '1' && $tags_fechahorae < $dthr_system) {
            return 0;
        }
    }

    return 1;
}

sub parse_error {
    my ($msg, $pagina) = ($_[0], $_[1]);

    $pagina =~ s/<!--content-->.*?<!--\/content-->//gs;
    $pagina =~ s/<!--error-->(.*?)<!--\/error-->/$1/gs;

    $pagina =~ s/%%_msg%%/$msg/gs;

    lib_utils::print_html($pagina);
}
