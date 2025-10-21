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
# prontus_tags_admin.cgi
#
# ---------------------------------------------------------------
# UBICACION.
# -----------
# ---------------------------------------------------------------
# PROPOSITO.
# -----------
# Administrador de Tags.
#
# ---------------------------------------------------------------
# LLAMADAS A SCRIPTS.
# ------------------------------
#
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
#
# ---------------------------------------------------------------
# ARCHIVOS DE ENTRADA.
# ------------------------
# Plantillas:
#
# ---------------------------------------------------------------
# ARCHIVOS DE SALIDA.
# ------------------------
# Paginas web: No registra. El resultado se imprime directamente hacia el browser.
#
# ---------------------------------------------------------------
# Tablas.
# -------------------
# TAGS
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
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_encodes;
use lib_lang;
use lib_parser;
use lib_profile;
use lib_prontus;
use lib_tags;
use lib_users;
use lib_utils;
use prontus_auth;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# -------------
our $BD = undef;
our %HASH_FS_TAG = ();

main: {
    lib_utils::setUp();
    glib_cgi_05::new();
    my $tags_max_display = lib_tags::get_max_tags_search_result();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    my %FORM;
    $FORM{'search'} = glib_cgi_05::param('search');
    $FORM{'search'} = glib_str_03::trim(lib_prontus::despulga_item_tag($FORM{'search'}));

    $FORM{'page'} = glib_cgi_05::param('page');
    $FORM{'page'} = 0 if (!defined($FORM{'page'}) || $FORM{'page'} eq '');
    $FORM{'page'}--;
    $FORM{'page'} = '0' if ($FORM{'page'}<=0);

    my $desde_nroreg = $FORM{'page'} * $tags_max_display;

    # Control de usuarios obligatorio
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(1);
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'),$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('tags')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'), lib_lang::get_message('global_access_restricted_message'));
    }

    # Conectar a BD
    my $msg_err_bd;
    ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();
    if (!ref($BD)) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_err_bd);
    }

    # carga plantilla
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_tags_admin.html");
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
        $pagina =~ s/<!--\/?F5-->//g;
        $pagina =~ s/<!--NOF5-->.+?<!--\/NOF5-->//sg;
    } else {
        $pagina =~ s/<!--\/?NOF5-->//g;
        $pagina =~ s/<!--F5-->.+?<!--\/F5-->//sg;
    }

    %HASH_FS_TAG = &cache_dirs_tag();

    my $tags_table = lib_utils::get_table('tags');
    my $tagsart_table = lib_utils::get_table('tagsart');
    my $sql = "select tags_id, tags_tag, count(tagsart_idart), tags_mostrar, tags_port, tags_nom4vistas from $tags_table";
    $sql .= " left join $tagsart_table on tags_id = tagsart_idtags %%filtro%% group by tags_id order by tags_tag asc limit $desde_nroreg, $tags_max_display";

    my @params;
    my $sql_count;
    if ($FORM{'search'} ne '') {
        push @params, "\%$FORM{'search'}\%";
        push @params, "(.*)\t(.*" . $FORM{'search'} . ".*)";
        my $filtro = 'where tags_tag like ? ';
        $filtro .= " or tags_nom4vistas regexp ? ";

        $sql =~ s/%%filtro%%/$filtro/;
        $sql_count = "select count(*) from $tags_table $filtro";
        $pagina =~ s/<!--SEARCH_MODE-->(.*?)<!--\/SEARCH_MODE-->/$1/sg;
    } else {
        $sql =~ s/%%filtro%%//;
        $sql_count = "select count(*) from $tags_table";
        $pagina =~ s/<!--SEARCH_MODE-->.*?<!--\/SEARCH_MODE-->//sg;
    }

    $pagina =~ /<!--ITEM_LOOP-->(.*)<!--\/ITEM_LOOP-->/s;
    my $loop = $1;

    my ($lista, $nro_filas) = &make_list_tags($sql, \@params, $loop);
    $pagina =~ s/<!--ITEM_LOOP-->.*<!--\/ITEM_LOOP-->/$lista/sg;

    $pagina =~ s/%%input_search%%/$FORM{'search'}/g;

    my $mv_count = (scalar keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}});
    if ($mv_count == 0) {
        $pagina =~ s/<!--MULTIVISTA-->.*<!--\/MULTIVISTA-->//sg;
    } else {
        $pagina =~ s/<!--MULTIVISTA-->(.*)<!--\/MULTIVISTA-->/$1/sg;
    }

    my $count_tags;
    my $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql_count, \@params, \($count_tags));
    $salida->fetch;
    $salida->finish;

    my $link_base = "prontus_tags_admin.cgi?_prontus_id=$prontus_varglb::PRONTUS_ID&amp;search=$FORM{'search'}";

    my $paginacion = &generate_pagination_links($FORM{'page'} + 1, $tags_max_display, $count_tags, $link_base, $desde_nroreg, $nro_filas);
    $pagina =~ s/%%links_paginacion%%/$paginacion/g;

    $pagina = lib_prontus::parse_multivistas($pagina, '', 'VISTA_LOOP_NAV');
    $pagina = lib_prontus::parse_multivistas($pagina, '', 'VISTA_LOOP_NEW');
    $pagina = lib_prontus::parse_multivistas($pagina, '', 'VISTA_LOOP_HIDDEN1');
    $pagina = lib_prontus::parse_multivistas($pagina, '', 'VISTA_LOOP_HIDDEN2');

    lib_utils::print_html($pagina);
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# ---------------------------------------------------------------

# Genera y retorna las filas de la tabla.
sub make_list_tags {
    my $sql = $_[0];
    my @params = @{$_[1]};
    my $loop = $_[2];

    my ($tags_id, $tags_tag, $tags_tot, $tags_mostrar, $tags_port, $nom4vistas);
    my $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($tags_id, $tags_tag, $tags_tot, $tags_mostrar, $tags_port, $nom4vistas));
    my $filas = '';
    my $count = 0;
    while ($salida->fetch){
        glib_str_03::correct_encode_utf8_string($tags_tag);
        glib_str_03::correct_encode_utf8_string($nom4vistas);
        $tags_tag = lib_encodes::escape_html($tags_tag);
        my $tagports = &get_url_tagports($tags_id);
        # lib_stdlog::print_err("[$tagports]\n");
        $filas .= &generar_fila_tag($loop, $tags_id, $tags_tag, $tags_tot, $tags_mostrar, $tags_port, $nom4vistas, $tagports);
        $count++;
    }

    $salida->finish;

    return ($filas, $count);
}

# Genera y retorna cada fila de la lista de tags
sub generar_fila_tag {
    my ($loop_row, $tags_id, $tags_tag, $tags_tot, $tags_mostrar, $tags_port, $nom4vistas, $tagports) = @_;

    $tags_mostrar = 0 unless($tags_mostrar eq '1');

    $loop_row =~ s/%%_tags_id%%/$tags_id/g;
    $loop_row =~ s/%%_tags_tag%%/$tags_tag/g;
    $loop_row =~ s/%%_tags_tot%%/$tags_tot/g;
    $loop_row =~ s/%%_tags_mostrar%%/$tags_mostrar/g;
    $loop_row =~ s/%%_tags_port%%/$tags_port/g;

    if ($tags_mostrar) {
        $loop_row =~ s/%%_mostrar%%//g;
        $loop_row =~ s/%%\/_mostrar%%//g;
        $loop_row =~ s/%%_no_mostrar%%.*?%%\/_no_mostrar%%//sg;
    } else {
        $loop_row =~ s/%%_no_mostrar%%//g;
        $loop_row =~ s/%%\/_no_mostrar%%//g;
        $loop_row =~ s/%%_mostrar%%.*?%%\/_mostrar%%//sg;
    }

    $loop_row =~ s/%%_tagports%%/$tagports/g;

    $loop_row = lib_prontus::parse_multivistas($loop_row, $nom4vistas, 'VISTA_LOOP_ROW');
    $loop_row = lib_prontus::parse_multivistas($loop_row, $nom4vistas, 'VISTA_LOOP_EDIT');

    return $loop_row;
}

sub generate_pagination_links {
    my $nav_max_side_links = 5;
    my ($page, $pageSize, $totalRecords, $lnk_base, $desde_nroreg, $nro_filas) = @_;

    if ($desde_nroreg >= $totalRecords) {
        return "<strong>".lib_lang::get_message('tags_admin_results')."</strong> ".lib_lang::get_message('tags_admin_no_results');
    }

  my $hasta_nroreg = $nro_filas;
    if ($hasta_nroreg == $pageSize) {
        $hasta_nroreg = $desde_nroreg + $pageSize;
    } else {
        $hasta_nroreg = $totalRecords;
    }

    if ($desde_nroreg eq 0) {
        $desde_nroreg++;
    }

    my $maxPages = int($totalRecords  / $pageSize);
    $maxPages++ if (($maxPages * $pageSize) < $totalRecords);

    # el link actual
    my $links = $page;
    my $leftmin = $page;
    my $rightmax = $page;

    # avanza uno a uno lado a lado hasta el máximo
    my $i;

    for ($i=1; $i<=$nav_max_side_links; $i++) {
        if (($page - $i) > 0) {
            $links = "<a href=\"$lnk_base&amp;page=" .
                  ($page - $i) . "\"><strong>" . ($page - $i) . "</strong></a>&nbsp;" .
                  '|&nbsp;' . $links;
            $leftmin = $page - $i;
        }

        if ( ($page + $i) <= $maxPages) {
            $links = $links . '&nbsp;|' .
                  "&nbsp;<a href=\"$lnk_base&amp;page=" .
                  ($page + $i) . "\"><strong>" . ($page + $i) . "</strong></a>";
            $rightmax = $page + $i;
        }
    }

    # ellipsis en los extremos, si fuera

    $links = ' &hellip; ' . $links if ($leftmin > 1);
    $links .= ' &hellip; ' if ($rightmax < $maxPages);

    # la anterior y la siguiente, si aplican
    if ($page > 1) {
        $links = "<a href=\"$lnk_base&amp;page=" .
              ($page - 1) . "\" class=\"hovgray radius15 noborder txtnextgray2 pad-top-bot4 pad-lef-rig7 int-nextgray2 nextgray2 \"><span aria-hidden=\"true\" class=\"fa fa-chevron-left\"></span></a>&nbsp;&nbsp;" .
              $links;
    }

    if ($page < $maxPages) {
        $links = $links .
             "&nbsp;&nbsp;<a href=\"$lnk_base&amp;page=" .
             ($page + 1) . "\"  class=\"hovgray radius15 noborder txtnextgray2 pad-top-bot4 pad-lef-rig7 int-nextgray2 nextgray2 \"><span aria-hidden=\"true\" class=\"fa fa-chevron-right\"></span></a>";
    }

    $links = "<strong>".lib_lang::get_message('tags_admin_results')."</strong> ".lib_lang::get_interpolated_message('tags_admin_from_to', $desde_nroreg, $hasta_nroreg, $totalRecords)." | <strong>".lib_lang::get_message('tags_admin_pages')."</strong>: $links";

    return $links;
}

sub cache_dirs_tag  {
    my $reldir_port_dst = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}/tag/port"; # /<prontus_dir>/site/tax/port

    glib_fildir_03::check_dir("$prontus_varglb::DIR_SERVER$reldir_port_dst");
    my @lisdir = glib_fildir_03::lee_dir("$prontus_varglb::DIR_SERVER$reldir_port_dst");
    @lisdir = grep !/^\./, @lisdir; # Elimina directorios . y ..

    my $urls;
    my %hash_fs;

    foreach my $subdir (@lisdir) {
        next if (!-d "$prontus_varglb::DIR_SERVER$reldir_port_dst/$subdir");

        my @lisdir_files = glib_fildir_03::lee_dir("$prontus_varglb::DIR_SERVER$reldir_port_dst/$subdir");
        $hash_fs{"$reldir_port_dst/$subdir"} = ();
        foreach my $arch (@lisdir_files) {
            next if (substr($arch, 0 , 1) eq '.');
            push(@{$hash_fs{"$reldir_port_dst/$subdir"}},$arch) if ($arch =~ /([^\/]+)_[0-9]+\_1\.\w+$/);
        }
    }
    return %hash_fs;
}

sub get_url_tagports {
    my $id = $_[0];
    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_taxtag_urls.html");
    $pagina = lib_parser::parse_globals($pagina, '');
    $pagina = lib_utils::parser_language_function($pagina);

    my $loop = '';
    if ($pagina =~ /<!--URL-->(.+?)<!--\/URL-->/s) {
        $loop = $1;
    }
    my $urls = '';
    foreach my $reldir (keys %HASH_FS_TAG) {
        my $nom_subdir;
        if ($reldir =~ /([^\/]+)$/) {
            $nom_subdir = $1;
        } else {
            next;
        }
        foreach my $arch (@{$HASH_FS_TAG{$reldir}}) {
            my $aux = $loop;
            if ($arch =~ /([^\/]+)_$id\_1\.\w+$/) {
                $aux =~ s/%%_href_src%%/$reldir\/$arch/;
                $aux =~ s/%%_label%%/$nom_subdir\/$1/;
                $urls .= $aux;
            }
        }
    }

    $urls =~ s/<br\/>$//;
    return $urls;
}
