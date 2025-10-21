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
# prontus_tax_admin.cgi
#
# ---------------------------------------------------------------
# UBICACION.
# -----------
# ---------------------------------------------------------------
# PROPOSITO.
# -----------
# Administrador de Taxonomías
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
# SECC
# ---------------------------------------------------------------


# -------------------------------BEGIN SCRIPT---------------
# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ------------------------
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
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_encodes;
use lib_helper;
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
# -------------

our $BD = undef;
our %FORM = ();

main: {
    lib_utils::setUp();
    glib_cgi_05::new();
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session(1);
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_simple_error'), $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('taxs')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'), lib_lang::get_message('global_access_restricted_message'));
    }

    $FORM{'_entidad'} = glib_cgi_05::param('_entidad');
    $FORM{'_entidad'} = 'seccion' if ($FORM{'_entidad'} eq '');

    $FORM{'_nueva'} = glib_cgi_05::param('_nueva');

    if ($FORM{'_entidad'} !~ /^(seccion|tema|subtema)$/) {
        lib_utils::print_pag_result(lib_lang::get_message('global_simple_error'), lib_lang::get_message('tax_invalid_entity_type'));
    }

    # Para "guardar y nuevo"
    $FORM{'_newitem'} = glib_cgi_05::param('_newitem');
    if ($FORM{'_newitem'} !~ /^[01]?$/) {
        lib_utils::print_pag_result(lib_lang::get_message('global_simple_error'), lib_lang::get_message('tax_admin_invalid_indicator'));
    }

    if ($FORM{'_entidad'} eq 'tema') {
        $FORM{'_secc_id'} = glib_cgi_05::param('_secc_id');
        if ($FORM{'_secc_id'} !~ /^[0-9]+$/) {
            lib_utils::print_pag_result(lib_lang::get_message('global_simple_error'), lib_lang::get_message('tax_invalid_seccion'));
        }
    }

    if ($FORM{'_entidad'} eq 'subtema') {
        $FORM{'_tema_id'} = glib_cgi_05::param('_tema_id');
        if ($FORM{'_tema_id'} !~ /^[0-9]+$/) {
            lib_utils::print_pag_result(lib_lang::get_message('global_simple_error'), lib_lang::get_message('tax_invalid_tema'));
        }
    }

    # Conectar a BD
    my $msg_err_bd;
    ($BD, $msg_err_bd) = lib_bd::conectar_prontus_bd();

    if (!ref($BD)) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_err_bd);
    }

    # Carga la plantilla
    my $nombre_plt = "core/prontus_tax_admin_$FORM{'_entidad'}.html";
    if ($FORM{'_entidad'} eq 'seccion' && $FORM{'_nueva'}) {
        $nombre_plt = "core/prontus_tax_admin_$FORM{'_entidad'}_nueva.html"
    }

    my $pagina = lib_utils::load_cpan_core_plt($nombre_plt);
    $pagina = lib_utils::set_coreplt_ppal($pagina);

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
        $pagina =~ s/<!--\/?F5-->//g;
        $pagina =~ s/<!--NOF5-->.+?<!--\/NOF5-->//sg;
    } else {
        $pagina =~ s/<!--\/?NOF5-->//g;
        $pagina =~ s/<!--F5-->.+?<!--\/F5-->//sg;
    }

    my $sql;
    my @params;

    if ($FORM{'_entidad'} eq 'seccion') {
        my $secc_table = lib_utils::get_table('secc');
        $sql = "select secc_id, secc_nom, secc_mostrar, secc_port, secc_orden, secc_nom4vistas from $secc_table order by secc_orden asc, secc_id asc";
    }

    if ($FORM{'_entidad'} eq 'tema') {
        push @params, $FORM{'_secc_id'};
        my $temas_table = lib_utils::get_table('temas');
        $sql = "select temas_id, temas_nom, temas_mostrar, temas_port, temas_orden, temas_nom4vistas from $temas_table where temas_idsecc = ? order by temas_orden asc, temas_id asc";
    }

    if ($FORM{'_entidad'} eq 'subtema') {
        push @params, $FORM{'_tema_id'};
        my $subtemas_table = lib_utils::get_table('subtemas');
        $sql = "select subtemas_id, subtemas_nom, subtemas_mostrar, subtemas_port, subtemas_orden, subtemas_nom4vistas from $subtemas_table where subtemas_idtemas = ? order by subtemas_orden asc, subtemas_id asc";
    }
    # lib_stdlog::print_err($sql."\n");

    $pagina =~ /<!--ITEM_LOOP-->(.*)<!--\/ITEM_LOOP-->/s;
    my $loop = $1;
    my $lista = &make_lista_tax($sql, \@params, $loop);

    $pagina =~ s/<!--ITEM_LOOP-->.*<!--\/ITEM_LOOP-->/$lista/sg;

    $pagina = lib_helper::parse_vistas($pagina);

    $pagina = lib_prontus::parse_multivistas($pagina, '', 'VISTA_LOOP_NEW');
    $pagina = lib_prontus::parse_multivistas($pagina, '', 'VISTA_LOOP_EDIT');

    $pagina =~ s/%%_secc_id%%/$FORM{'_secc_id'}/g;
    $pagina =~ s/%%_tema_id%%/$FORM{'_tema_id'}/g;
    $pagina =~ s/%%_newitem%%/$FORM{'_newitem'}/g;

    lib_utils::print_html($pagina);
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# ---------------------------------------------------------------
# Genera y retorna las filas de la tabla.
# Parámetros:
# 0: sentencia SQL parametrizada
# 1: array de parámetros
# 2: plantilla de loop para generar filas.
sub make_lista_tax {
    my $sentencia = $_[0];
    my @params = @{$_[1]};
    my $loop = $_[2];

    my ($id, $nom, $mostrar, $port, $orden, $num_subniveles, $nom4vistas);
    my $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sentencia, \@params, \($id, $nom, $mostrar, $port, $orden, $nom4vistas));
    my $filas = '';

    while ($salida->fetch) {
        $num_subniveles = 0;
        glib_str_03::correct_encode_utf8_string($nom);
        glib_str_03::correct_encode_utf8_string($nom4vistas);

        my $sql_count = '';

        if ($FORM{'_entidad'} eq 'seccion') {
            my $temas_table = lib_utils::get_table('temas');
            $sql_count = "select count(temas_id) from $temas_table where temas_idsecc = ?";
        }

        if ($FORM{'_entidad'} eq 'tema') {
            my $subtemas_table = lib_utils::get_table('subtemas');
            $sql_count = "select count(subtemas_id) from $subtemas_table where subtemas_idtemas = ?";
        }

        $num_subniveles = lib_prontus::existe_registro($sql_count, $BD, $id) if ($sql_count ne '');
        $nom = lib_encodes::escape_html($nom);
        $port = lib_encodes::escape_html($port) if ($port ne '');
        my $taxports;
        $taxports = &get_url_taxports($id, $FORM{'_entidad'}) if ($port eq '');
        $filas .= &generar_fila_tax($loop, $id, $nom, $mostrar, $port, $orden, $num_subniveles, $nom4vistas, $taxports);
    }

    $salida->finish;
    return $filas;
}

# /<prontus_dir>/site/tax/port/(all|<fid>)[-<vista>]/taxport_<s>_<t>_<st>_<nropag>.<ext>
sub get_url_taxports {
    my ($id, $entidad) = @_;

    my $pagina = lib_utils::load_cpan_core_plt("core/prontus_taxtag_urls.html");
    $pagina = lib_parser::parse_globals($pagina, '');
    $pagina = lib_utils::parser_language_function($pagina);

    my $loop = '';
    if ($pagina =~ /<!--URL-->(.*?)<!--\/URL-->/s) {
        $loop = $1;
    }

    my ($secc_id, $tem_id, $stem_id);
    my $sql;
    my @params = ($id);
    if ($entidad eq 'seccion') {
        ($secc_id, $tem_id, $stem_id) = ($id, '', '');
    } elsif ($entidad eq 'tema') {
        my $sql = "select SECC_ID,TEMAS_ID from SECC left join TEMAS on TEMAS_IDSECC=SECC_ID where TEMAS_ID = ?";
        my $salida = &glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($secc_id, $tem_id));
        $salida->fetch;
        $salida->finish;
        $stem_id = '';
    } elsif ($entidad eq 'subtema') {
        my $sql = "select SECC_ID,TEMAS_ID,SUBTEMAS_ID from SECC left join TEMAS on TEMAS_IDSECC=SECC_ID left join SUBTEMAS on SUBTEMAS_IDTEMAS=TEMAS_ID where SUBTEMAS_ID = ?";
        my $salida = &glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($secc_id, $tem_id, $stem_id));
        $salida->fetch;
        $salida->finish;
    }

    my %hash_fs_tax = &cache_dirs_tax();
    my $urls = '';
    foreach my $reldir (keys %hash_fs_tax) {
        my $nom_subdir;
        if ($reldir =~ /([^\/]+)$/) {
            $nom_subdir = $1;
        } else {
            next;
        }

        foreach my $arch (@{$hash_fs_tax{$reldir}}) {
            my $aux = $loop;
            my $plt_name = '';
            if ($arch =~ /([^_]+)_/) {
                $plt_name = $1;
            } else {
                next;
            }

            my $file = "$reldir/$arch";
            $file =~ s/#s#/$secc_id/;
            $file =~ s/#t#/$tem_id/;
            $file =~ s/#st#/$stem_id/;

            $file =~ s/#[st]+#//g;
            $aux =~ s/%%_href_src%%/$file/g;
            $aux =~ s/%%_label%%/$nom_subdir\/$plt_name/g;
            $urls .= $aux;
        }
    }

    $urls =~ s/<br\/>$//;

    if ($urls ne '') {
        $pagina =~ s/<!--URL-->.*?<!--\/URL-->/$urls/sg;
        $pagina =~ s/%%_entidad_id%%/$entidad$id/g;
        return $pagina;
    }

    return $urls;
}

# Genera y retorna cada fila.
sub generar_fila_tax {
    my ($loop_row, $id, $nom, $mostrar, $port, $orden, $num_subniveles, $nom4vistas, $taxports) = @_;

    $orden = '' if ($orden == 0);

    $loop_row =~ s/%%_id%%/$id/g;
    $loop_row =~ s/%%_nombre%%/$nom/g;

    if ($mostrar) {
        $mostrar = 'btn_ticket_green';
    } else {
        $mostrar = 'btn_ticket_red';
    }
    $loop_row =~ s/%%_mostrar%%/$mostrar/g;
    $loop_row =~ s/%%_port%%/$port/g;
    $loop_row =~ s/%%_taxports%%/$taxports/g;
    $loop_row =~ s/%%_pos%%/$orden/g;
    $loop_row =~ s/%%_num_subniveles%%/$num_subniveles/g;

    $loop_row = lib_prontus::parse_multivistas($loop_row, $nom4vistas, 'VISTA_LOOP_ROW'); # rotulos tax
    $loop_row = lib_prontus::parse_multivistas($loop_row, $nom4vistas, 'VISTA_EDIT_LOOP_ROW'); # rotulos tax

    return $loop_row;
}

sub cache_dirs_tax  {
    # /<prontus_dir>/plantillas/tax/port
    my $reldir_port_tpl = "$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}$prontus_varglb::DIR_TAXPORT";
    # /<prontus_dir>/site/tax/port
    my $reldir_port_site = $reldir_port_tpl;
    $reldir_port_site =~ s/plantillas/site/;

    my @lisdir = glib_fildir_03::lee_dir("$prontus_varglb::DIR_SERVER$reldir_port_tpl");
    @lisdir = grep !/^\./, @lisdir; # Elimina directorios . y ..

    my $urls;

    my @lisdir_files = glib_fildir_03::lee_dir("$prontus_varglb::DIR_SERVER$reldir_port_tpl/all");
    @lisdir_files = grep !/^\./, @lisdir_files;
    my @templates;
    foreach my $arch (@lisdir_files) {
        # archivo empieza con .
        next if (substr($arch, 0, 1) eq '.');
        # archivo tiene _ en el nombre, no es valido o es una salida especifica de tax
        next if ($arch =~ /_/);

        $arch =~ s/\./_#s#_#t#_#st#_1./;
        push(@templates, $arch);
    }

    my %hash_fs;
    foreach my $subdir (@lisdir) {
        next if (!-d "$prontus_varglb::DIR_SERVER$reldir_port_tpl/$subdir");
        @{$hash_fs{"$reldir_port_site/$subdir"}} = @templates;
    }

    return %hash_fs;
}
