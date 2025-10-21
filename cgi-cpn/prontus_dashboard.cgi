#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ---------------------------------------------------------------

use utf8;
use strict;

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
use lib_quota;
use lib_tax;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(1);

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    my ($base, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (!ref($base)) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_err_bd);
    }

    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_dashboard.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    my $graph_cols = "col-xs-24 col-lg-6 col-md-8 col-sm-12";
    my $last_10_arts_cols = "col-xs-24";
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'S3_HABILITAR'} eq 'SI') {
        $graph_cols = "col-xs-24 col-lg-8 col-md-12 col-sm-12";
    }

    # uso general de disco y s3
    my ($msg, $usado, $quota_asig, $usado_porc, $nousado_porc) = lib_quota::calcula_unix();
    my $class_level = 'success';
    $usado_porc =~ /^(\d+)/;
    my $used = $1;
    if ($used > 50 && $used <= 80) {
        $class_level = 'warning';
    } elsif($used > 80) {
        $class_level = 'danger';
    }
    if ($msg ne '') {
        $pagina =~ s/%%_quota_msg%%/$msg/g;
        $pagina =~ s/<!--QUOTA_DATA-->.*<!--\/QUOTA_DATA-->//sg;
    } else {
        my $usado_format      = lib_prontus::format_bin_bytes($usado, 2);
        my $quota_asig_format = lib_prontus::format_bin_bytes($quota_asig, 2);
        $pagina =~ s/<!--QUOTA_MSG-->.*<!--\/QUOTA_MSG-->//sg;
        $pagina =~ s/%%_usado_format%%/$usado_format/g;
        $pagina =~ s/%%_quota_asig_format%%/$quota_asig_format/g;

        $pagina =~ s/%%_usado_porc%%/$usado_porc/g;
        $pagina =~ s/%%_class_level%%/$class_level/g;
    }

    my $art_table = lib_utils::get_table('art');
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'S3_HABILITAR'} eq 'SI') {
        my $sql = "select sum(art_s3_size) from $art_table";
        # tamaño viene en bytes desde BD
        my $s3_size;
        my $salida = glib_dbi_03::ejecutar_sql_bind($base, $sql, \($s3_size));
        $salida->fetch;
        $salida->finish;

        $class_level = 'success';
        my $quota_asig_s3 = $s3_size/1024;
        $used = 100;
        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'S3_BUCKET_SIZE'} > 0) {
            # tamaño viene en MiB, el proceso se hace en KiB
            $quota_asig_s3 = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'S3_BUCKET_SIZE'} * 1024;
            $used = ($s3_size/1024) / $quota_asig_s3*100;
            if ($used > 50 && $used <= 80) {
                $class_level = 'warning';
            } elsif($used > 80) {
                $class_level = 'danger';
            }
            $used = sprintf("%.1f", $used);
        }

        my $usado_format      = lib_prontus::format_bin_bytes($s3_size / 1024, 2);
        my $quota_asig_format_s3 = lib_prontus::format_bin_bytes($quota_asig_s3, 2);
        $pagina =~ s/%%_usado_format_s3%%/$usado_format/g;
        $pagina =~ s/%%_quota_asig_format_s3%%/$quota_asig_format_s3/g;
        $pagina =~ s/%%_usado_porc_s3%%/$used%/g;
        $pagina =~ s/%%_class_level_s3%%/$class_level/g;
    } else {
        $pagina =~ s|<!--10_SIZE_S3-->.*<!--/10_SIZE_S3-->||sg;
    }

    my ($media_size, $asset_size, $imag_size, $s3_media_size, $s3_asset_size) = &get_sizes();
    my $other_size = $usado - ($media_size + $asset_size + $imag_size);

    $pagina =~ s/%%media_size%%/$media_size/g;
    $pagina =~ s/%%asset_size%%/$asset_size/g;
    $pagina =~ s/%%imag_size%%/$imag_size/g;
    $pagina =~ s/%%other_size%%/$other_size/g;
    $pagina =~ s/%%s3_media_size%%/$s3_media_size/g;
    $pagina =~ s/%%s3_asset_size%%/$s3_asset_size/g;

    $pagina =~ s/%%graph_cols%%/$graph_cols/sg;
    $pagina =~ s/%%last_10_arts_cols%%/$last_10_arts_cols/sg;

    $pagina =~ m|<!--10_RECENT-->(.+)<!--/10_RECENT-->|s;
    my $loop = $1;
    $loop = &get_last_10_articles($loop, 0);
    $pagina =~ s|<!--10_RECENT-->.+<!--/10_RECENT-->|$loop|s;

    $pagina =~ m|<!--10_SIZE-->(.+)<!--/10_SIZE-->|s;
    $loop = $1;
    $loop = &get_last_10_articles($loop, 1);
    $pagina =~ s|<!--10_SIZE-->.+<!--/10_SIZE-->|$loop|s;

    $pagina =~ m|<!--10_SIZE_S3-->(.+)<!--/10_SIZE_S3-->|s;
    $loop = $1;
    $loop = &get_last_10_articles($loop, 2);
    $pagina =~ s|<!--10_SIZE_S3-->.+<!--/10_SIZE_S3-->|$loop|s;

    $pagina =~ m|<!--TYPE_LOOP-->(.+?)<!--/TYPE_LOOP-->|s;
    $loop = $1;

    my $sql = "select art_tipoficha,count(*) as art_count from $art_table group by art_tipoficha";
    my $salida = glib_dbi_03::ejecutar_sql($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID}, $sql);
    my $aux = '';
    while (my $row = $salida->fetchrow_hashref) {
        next if (!$row->{'art_tipoficha'});
        glib_str_03::correct_encode_utf8($row);
        $aux .= $loop;
        my $fid = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$row->{'art_tipoficha'}}{'label'};
        $aux =~ s/%%art_fid%%/$fid/g;
        $aux =~ s/%%art_count%%/$row->{'art_count'}/g;
    }
    $salida->finish;
    $pagina =~ s|<!--TYPE_LOOP-->.+?<!--/TYPE_LOOP-->|$aux|s;

    $pagina =~ m|<!--AUTHOR_LOOP-->(.+?)<!--/AUTHOR_LOOP-->|s;
    $loop = $1;
    my $users_table = lib_utils::get_table('users', $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PRONTUS_SSO_MANAGER_ID'});
    $sql = "select users_id, users_nom,users_usr, count(*) as art_count from $art_table left join $users_table on $art_table.art_idusr = $users_table.users_id group by users_usr";
    $salida = glib_dbi_03::ejecutar_sql($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID}, $sql);
    $aux = '';
    while (my $row = $salida->fetchrow_hashref) {
        next if (!$row->{'users_usr'});
        glib_str_03::correct_encode_utf8($row);
        $aux .= $loop;
        my $name = ($row->{'users_nom'})? $row->{'users_nom'}: $row->{'users_usr'};
        $aux =~ s/%%art_author%%/$name/g;
        $aux =~ s/%%art_count%%/$row->{'art_count'}/g;
    }
    $salida->finish;
    $pagina =~ s|<!--AUTHOR_LOOP-->.+?<!--/AUTHOR_LOOP-->|$aux|s;

    # select art_autor,art_idusr,count(*) as art_count from $art_table group by art_idusr;
    my $time = time;
    $time = $time - ($time%86400) - 31 *86400;
    my $ts = glib_hrfec_03::time2ts($time);
    $pagina =~ m|<!--AUTHOR_LOOP_30-->(.+?)<!--/AUTHOR_LOOP_30-->|s;
    $loop = $1;
    $sql = "select users_id, users_nom,users_usr, count(*) as art_count from $art_table left join $users_table on $art_table.art_idusr = $users_table.users_id where $art_table.art_id > ? group by users_usr";
    my @params = ($ts);
    $salida = glib_dbi_03::ejecutar_sql_param($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID}, $sql, \@params);
    $aux = '';

    while (my $row = $salida->fetchrow_hashref) {
        next if (!$row->{'users_usr'});
        glib_str_03::correct_encode_utf8($row);
        $aux .= $loop;
        my $name = ($row->{'users_nom'})? $row->{'users_nom'}: $row->{'users_usr'};
        $aux =~ s/%%art_author%%/$name/g;
        $aux =~ s/%%art_count%%/$row->{'art_count'}/g;
    }
    $salida->finish;
    $pagina =~ s|<!--AUTHOR_LOOP_30-->.+?<!--/AUTHOR_LOOP_30-->|$aux|s;

    my $asset_table = lib_utils::get_table('asset');
    $sql = "select asset_type, count(*) as asset_count from $asset_table group by asset_type";
    $salida = glib_dbi_03::ejecutar_sql($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID}, $sql);
    while (my $row = $salida->fetchrow_hashref) {
        next if (!$row->{'asset_type'});
        glib_str_03::correct_encode_utf8($row);
        $pagina =~ s|%%count_$row->{'asset_type'}%%|$row->{'asset_count'}|eg;
    }
    $salida->finish;

    # total de articulos;
    $sql = "select count(*) as total_count from $art_table";
    $salida = glib_dbi_03::ejecutar_sql($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID}, $sql);
    my $row = $salida->fetchrow_hashref;
    $pagina =~ s|%%art_total_count%%|$row->{'total_count'}|g;
    $salida->finish;

    # total de tags
    my $tags_table = lib_utils::get_table('tags');
    $sql = "select count(*) as total_count from $tags_table";
    $salida = glib_dbi_03::ejecutar_sql($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID}, $sql);
    $row = $salida->fetchrow_hashref;
    $pagina =~ s|%%tag_total_count%%|$row->{'total_count'}|g;
    $salida->finish;

    # total de categorias
    my $secc_table = lib_utils::get_table('secc');
    my $temas_table = lib_utils::get_table('temas');
    my $subtemas_table = lib_utils::get_table('subtemas');
    $sql = "select sum(total) as total_count from (select count(*) as total from $secc_table union all select count(*) as total from $temas_table union all select count(*) as total from $subtemas_table) as `union`;";
    $salida = glib_dbi_03::ejecutar_sql($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID}, $sql);
    $row = $salida->fetchrow_hashref;
    $pagina =~ s|%%tax_total_count%%|$row->{'total_count'}|g;
    $salida->finish;

    # reemplaza contadores no utilizados
    $pagina =~ s|%%[^%]*count[^%]*%%|0|g;
    # borra marcas no reemplazadas
    $pagina =~ s|%%[^%]*%%||sg;

    lib_utils::print_html($pagina);
}


sub get_sizes {
    my $art_table = lib_utils::get_table('art');
    my $sql = "select sum(art_media_size) as media_size, sum(art_asset_size) as asset_size, sum(art_imag_size) as imag_size";
    $sql .= ", sum(art_s3_media_size) as s3_media_size, sum(art_s3_asset_size) as s3_asset_size";
    $sql .= " from $art_table";
    my ($media_size, $asset_size, $imag_size, $s3_media_size, $s3_asset_size);
    my $salida = glib_dbi_03::ejecutar_sql_bind($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID}, $sql, \($media_size, $asset_size, $imag_size, $s3_media_size, $s3_asset_size));

    $salida->fetch;
    $salida->finish;

    return ($media_size, $asset_size, $imag_size, $s3_media_size, $s3_asset_size);
}


sub get_last_10_articles {
    my ($pagina, $mode) = @_;

    my $art_table = lib_utils::get_table('art');
    my $urlf5_table = lib_utils::get_table('urlf5');
    my $sql = "select art_id, art_dirfecha, art_extension, art_titu, urlf5_url, art_idsecc1, art_idtemas1,";
    $sql .= " art_idsubtemas1, art_tipoficha, art_total_size, art_fechap, art_horap, art_disk_size, art_s3_size";
    $sql .= " from $art_table left join $urlf5_table on art_id = urlf5_subtypeid ";

    if ($mode == 0) {
        $sql .= "order by art_fechap desc, art_horap desc limit 10";
    } elsif ($mode == 1) {
        $sql .= "order by art_total_size desc, art_fechap desc, art_horap desc limit 10";
    } elsif ($mode == 2) {
        $sql .= "where art_s3_size != 0 order by art_s3_size desc, art_fechap desc, art_horap desc limit 10";
    }

    my ($art_id, $art_dirfecha, $art_extension, $art_titu, $art_idsecc1, $art_idtemas1, $art_idsubtemas1, $art_tipoficha, $art_total_size, $art_fechap, $art_horap, $urlf5_url, $art_disk_size, $art_s3_size);
    my $salida = glib_dbi_03::ejecutar_sql_bind($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID}, $sql, \($art_id, $art_dirfecha, $art_extension, $art_titu, $urlf5_url, $art_idsecc1, $art_idtemas1, $art_idsubtemas1, $art_tipoficha, $art_total_size, $art_fechap, $art_horap, $art_disk_size, $art_s3_size));

    $pagina =~ /<!--ITEM_LOOP-->(.*)<!--\/ITEM_LOOP-->/s;
    my $loop = $1;
    my $lista = "";

    # quitamos el protocolo de la URL si lo trae
    my $public_server_name = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'};
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USAR_PUBLIC_SERVER_NAME_VER_ARTIC'} eq 'SI') {
        $public_server_name = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_PROTOCOLO_FRONTEND'} . "://".$public_server_name;
    }

    my %tabla_secc     = lib_tax::carga_hash_seccion($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID});
    my %tabla_temas    = lib_tax::carga_hash_temas($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID});
    my %tabla_subtemas = lib_tax::carga_hash_subtemas($prontus_varglb::BD_CONN{$prontus_varglb::PRONTUS_ID});

    while ($salida->fetch) {
        my $tmp = $loop;
        my $fid = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FORM_PLTS'}{$art_tipoficha}{'label'};
        my $seccion1 = $tabla_secc{$art_idsecc1}{'nombre'};

        if ($art_horap) {
            $art_horap = substr($art_horap, 0, 2) . ':' . substr($art_horap, 2, 4);
        } else {
            $art_horap = '00:00';
        }

        my $fechahorap = glib_hrfec_03::des_normaliza_fecha($art_fechap) . ' ' . $art_horap;

        $seccion1 = "Sin sección" if (!$seccion1);

        my $artic_url = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'} . $prontus_varglb::DIR_ARTIC . '/' . $art_dirfecha . $prontus_varglb::DIR_PAG . '/' . $art_id . '.' . $art_extension;

        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
            # Arma friendly url
            my %artic_data = (
                'fid' => $art_tipoficha,
                'url' => $urlf5_url,
                'ts' => $art_id,
                'prontus_id'  => $prontus_varglb::PRONTUS_ID,
                'mv' => '',
                'ext' => $art_extension
            );
            $artic_url = lib_prontus::parse_filef('%%_fileurl%%', \%artic_data);
        }

        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USAR_PUBLIC_SERVER_NAME_VER_ARTIC'} eq 'SI') {
            $artic_url = $public_server_name . $artic_url;
        }

        my $edit_url = "/$prontus_varglb::DIR_CGI_CPAN/prontus_art_ficha.cgi?_ts=$art_id&amp;_prontus_id=$prontus_varglb::PRONTUS_ID";

        $tmp =~ s/%%art_titu%%/$art_titu/g;
        $tmp =~ s/%%art_tipoficha%%/$fid/g;
        $tmp =~ s/%%seccion1%%/$seccion1/g;
        $tmp =~ s/%%fechahorap%%/$fechahorap/g;
        $tmp =~ s/%%artic_url%%/$artic_url/g;
        $tmp =~ s/%%edit_url%%/$edit_url/g;
        $tmp =~ s/%%art_total_size%%/lib_prontus::format_bin_bytes($art_total_size)/eg;
        $tmp =~ s/%%s3_size%%/lib_prontus::format_bin_bytes($art_s3_size)/eg;
        $tmp =~ s/%%disk_size%%/lib_prontus::format_bin_bytes($art_disk_size)/eg;

        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ABRIR_FIDS_NEW_TAB'} eq 'SI') {
            $tmp =~ s/%%_target%%/_blank/;
        } else {
            $tmp =~ s/%%_target%%/_self/;
        }

        $lista .= $tmp;
    }

    $pagina =~ s/<!--ITEM_LOOP-->.*<!--\/ITEM_LOOP-->/$lista/sg;

    $salida->finish;

    return $pagina;
}
