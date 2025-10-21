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
# prontus_tax_borrar.cgi
#
# ---------------------------------------------------------------
# UBICACION.
# -----------
# /prontus/.
#
# ---------------------------------------------------------------
# PROPOSITO.
# -----------
# Mantencion Secciones. Crea, actualiza y/o elimina.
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
#
# ---------------------------------------------------------------
# ARCHIVOS DE SALIDA.
# ------------------------
#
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
use Digest::MD5;
use File::Copy;
use JSON;
use Session;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_html_03;
use glib_str_03;
use lib_bd;
use lib_cookies;
use lib_encodes;
use lib_friendly;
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

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos.
    glib_cgi_05::new();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');

    # valida el identificador de prontus
    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_prontus_id'));
    }

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # Control de usuarios obligatorio
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }


    if (!lib_profile::check_profile_access('taxs')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    $FORM{'_entidad'} = glib_cgi_05::param('_entidad');
    $FORM{'_entidad'} = 'seccion' if ($FORM{'_entidad'} eq '');
    if ($FORM{'_entidad'} !~ /^(seccion|tema|subtema)$/) {
        glib_html_03::print_json_result(0, lib_lang::get_message('tax_invalid_entity_type'));
    }

    $FORM{'_id'}= glib_cgi_05::param('_id');
    if (($FORM{'_id'} !~ /^[0-9]+$/) || (!$FORM{'_id'})) {
        glib_html_03::print_json_result(0, lib_lang::get_message('tax_invalid_id'));
    }

    # Conectar a BD
    my $msg;
    ($BD, $msg) = lib_bd::conectar_prontus_bd();
    if (!ref($BD)) {
        glib_html_03::print_json_result(0, $msg);
    }

    $msg = &do_delete_tax();
    glib_html_03::print_json_result(0, $msg) if ($msg);

    lib_tax::make_mapa('', $BD);

    foreach my $mv (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}}) {
        lib_tax::make_mapa($mv, $BD);
    }

    lib_tax::generar_json($BD);

    glib_html_03::print_json_result(1, '');
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# ---------------------------------------------------------------
sub do_delete_tax {
    if (&check_tax_in_use($FORM{'_id'})) {
        return lib_lang::get_message('tax_borrar_item_in_use');
    }

    my ($sql, $salida);
    my @temas;
    my @subtemas;

    my $secc_table = lib_utils::get_table('secc');
    my $subtemas_table = lib_utils::get_table('subtemas');
    my $temas_table = lib_utils::get_table('temas');

    my $error_deleting = lib_lang::get_message('tax_borrar_error_deleting');
    # Eliminar seccion y todos sus temas/subtemas
    if ($FORM{'_entidad'} eq 'seccion') {
        # Selecciona todos los temas de la seccion a eliminar.
        my @params = ($FORM{'id'});

        $sql = "select temas_id from $temas_table where temas_idsecc = ?";

        my $id_tema;
        my $id_subtema;

        $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($id_tema));
        while ($salida->fetch) {
            # Recolecta los id de los temas de la seccion.
            push @temas, $id_tema;

            @params = ($id_tema);

            $sql = "select subtemas_id from $subtemas_table where subtemas_idtemas = ? ";
            my $salida2 = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($id_subtema));

            while ($salida2->fetch) {
                # Recolecta los id de los subtemas del tema. (nota: los id de los subtemas no se repiten entre temas, pueden ir todos
                # dentro de un mismo arreglo)
                push @subtemas, $id_subtema;
            }

            $salida2->finish;

            # Elimina subtema.
            $sql = " delete from $subtemas_table where subtemas_idtemas = ? ";
            glib_dbi_03::ejecutar_sql_param($BD, $sql, \@params);
            return lib_prontus::handle_internal_error($BD->errstr, $error_deleting) if ($BD->errstr);
        }

        $salida->finish;

        # Elimina Temas.
        @params = ($FORM{'_id'});
        $sql = " delete from $temas_table where temas_idsecc = ? ";
        glib_dbi_03::ejecutar_sql_param($BD, $sql, \@params);
        return lib_prontus::handle_internal_error($BD->errstr, $error_deleting) if ($BD->errstr);

        # Elimina Secc.
        $sql = " delete from $secc_table where secc_id = ? ";
        glib_dbi_03::ejecutar_sql_param($BD, $sql, \@params);
        return lib_prontus::handle_internal_error($BD->errstr, $error_deleting) if ($BD->errstr);
    }

    # Eliminar tema y todos sus subtemas
    if ($FORM{'_entidad'} eq 'tema') {
        my @params = ($FORM{'_id'});
        my $id_subtema;

        $sql = "select subtemas_id from $subtemas_table where subtemas_idtemas = ? ";
        my $salida2 = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($id_subtema));

        while ($salida2->fetch) {
            # Recolecta los id de los subtemas del tema. (nota: los id de los subtemas no se repiten entre temas, pueden ir todos
            # dentro de un mismo arreglo)
            push @subtemas, $id_subtema;
        }

        # Elimina subtemas.
        $sql = " delete from $subtemas_table where subtemas_idtemas = ? ";
        glib_dbi_03::ejecutar_sql_param($BD, $sql, \@params);
        return lib_prontus::handle_internal_error($BD->errstr, $error_deleting) if ($BD->errstr);

        # Elimina tema
        $sql = " delete from $temas_table where temas_id = ? ";
        glib_dbi_03::ejecutar_sql_param($BD, $sql, \@params);
        return lib_prontus::handle_internal_error($BD->errstr, $error_deleting) if ($BD->errstr);
    }

    # Eliminar subtema
    if ($FORM{'_entidad'} eq 'subtema') {
        my @params = ($FORM{'_id'});
        # Elimina subtema
        $sql = " delete from $subtemas_table where subtemas_id = ? ";
        glib_dbi_03::ejecutar_sql_param($BD, $sql, \@params);
        return lib_prontus::handle_internal_error($BD->errstr, $error_deleting) if ($BD->errstr);
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'FRIENDLY_URLS_ENABLE'} eq '5') {
        &delete_urlf5_tax(\@temas, \@subtemas);
    }

    return '';
}

sub delete_urlf5_tax {
    my @temas = @{$_[0]};
    my @subtemas = @{$_[1]};

    my @vistas = (keys %{$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'MULTIVISTA'}});
    lib_friendly::init($prontus_varglb::DIR_SERVER, $prontus_varglb::DIR_FRIENDLY5, \@vistas);

    lib_stdlog::print_err("entity [$FORM{'_entidad'}] id [$FORM{'_id'}]\n");

    if ($FORM{'_entidad'} eq 'seccion') {
        # Borra seccion, temas y subtemas.
        my %options = (
            'type'          => 'tax',
            'subtype'       => $FORM{'_entidad'},
            'subtype_id'    => $FORM{'_id'}, # viene el id de la seccion.
        );
        my $urlf5list_ref = lib_urlf5::get_url_list($BD, \%options);
        my %urlf5list = %{$urlf5list_ref};

        # Borra todas las url de la entidad.
        foreach my $file (keys %urlf5list) {
            my $url = $urlf5list{$file};
            my ($res, $msg) = lib_friendly::deleteFriendly($url);
            my %options = (
                'type'          => 'tax',
                'subtype'       => $FORM{'_entidad'},
                'subtype_id'    => $FORM{'_id'},
                'url'           => $url,
                'file'          => $file,
                'prontus'       => $prontus_varglb::PRONTUS_ID
            );

            lib_urlf5::borrar_url($BD, \%options);

            lib_stdlog::print_err("delete_urlf5_tax: entity[seccion] id [$FORM{'_id'}] url [$url] res [$res] msg [".lib_friendly::get_message($msg)."]\n");
        }

        # Borra friendly de los temas.
        foreach my $tema_id (@temas) {
            %options = (
                'type'          => 'tax',
                'subtype'       => 'tema',
                'subtype_id'    => $tema_id # es el id del tema de la seccion.
            );
            $urlf5list_ref = lib_urlf5::get_url_list($BD, \%options);
            %urlf5list = %{$urlf5list_ref};

            # Borra todas las url de la entidad.
            foreach my $file (keys %urlf5list) {
                my $url = $urlf5list{$file};
                my ($res, $msg) = lib_friendly::deleteFriendly($url);
                my %options = (
                    'type'          => 'tax',
                    'subtype'       => 'tema',
                    'subtype_id'    => $tema_id,
                    'url'           => $url,
                    'file'          => $file,
                    'prontus'       => $prontus_varglb::PRONTUS_ID
                );

                lib_urlf5::borrar_url($BD, \%options);

                lib_stdlog::print_err("delete_urlf5_tax: entity[tema] id [$tema_id] url [$url] res [$res] msg [".lib_friendly::get_message($msg)."]\n");
            }
        }

        # Borra friendly de los subtemas.
        foreach my $subtema_id (@subtemas) {
            %options = (
                'type'          => 'tax',
                'subtype'       => 'subtema',
                'subtype_id'    => $subtema_id # es el id del subtema del tema de la seccion.
            );
            $urlf5list_ref = lib_urlf5::get_url_list($BD, \%options);
            %urlf5list = %{$urlf5list_ref};

            # Borra todas las url de la entidad.
            foreach my $file (keys %urlf5list) {
                my $url = $urlf5list{$file};
                my ($res, $msg) = lib_friendly::deleteFriendly($url);
                my %options = (
                    'type'          => 'tax',
                    'subtype'       => 'subtema',
                    'subtype_id'    => $subtema_id,
                    'url'           => $url,
                    'file'          => $file,
                    'prontus'       => $prontus_varglb::PRONTUS_ID
                );

                lib_urlf5::borrar_url($BD, \%options);

                lib_stdlog::print_err("delete_urlf5_tax: entidad [subtema] id [$subtema_id] url [$url] res [$res] msg [".lib_friendly::get_message($msg)."]\n");
            }
        }

    } elsif ($FORM{'_entidad'} eq 'tema') {
        # Borra tema y subtemas.
        my %options = (
            'type'          => 'tax',
            'subtype'       => $FORM{'_entidad'},
            'subtype_id'    => $FORM{'_id'} # viene el id del tema.
        );
        my $urlf5list_ref = lib_urlf5::get_url_list($BD, \%options);
        my %urlf5list = %{$urlf5list_ref};

        # Borra todas las url de la entidad.
        foreach my $file (keys %urlf5list) {
            my $url = $urlf5list{$file};
            my ($res, $msg) = lib_friendly::deleteFriendly($url);
            my %options = (
                'type'          => 'tax',
                'subtype'       => $FORM{'_entidad'},
                'subtype_id'    => $FORM{'_id'},
                'url'           => $url,
                'file'          => $file,
                'prontus'       => $prontus_varglb::PRONTUS_ID
            );

            lib_urlf5::borrar_url($BD, \%options);

            lib_stdlog::print_err("delete_urlf5_tax: entity[seccion] id [$FORM{'_id'}] url [$url] res [$res] msg [".lib_friendly::get_message($msg)."]\n");
        }

        # Borra friendly de los subtemas.
        foreach my $subtema_id (@subtemas) {
            %options = (
                'type'          => 'tax',
                'subtype'       => 'subtema',
                'subtype_id'    => $subtema_id # es el id del subtema del tema de la seccion.
            );
            $urlf5list_ref = lib_urlf5::get_url_list($BD, \%options);
            %urlf5list = %{$urlf5list_ref};

            # Borra todas las url de la entidad.
            foreach my $file (keys %urlf5list) {
                my $url = $urlf5list{$file};
                my ($res, $msg) = lib_friendly::deleteFriendly($url);
                my %options = (
                    'type'          => 'tax',
                    'subtype'       => 'subtema',
                    'subtype_id'    => $subtema_id,
                    'url'           => $url,
                    'file'          => $file,
                    'prontus'       => $prontus_varglb::PRONTUS_ID
                );

                lib_urlf5::borrar_url($BD, \%options);

                lib_stdlog::print_err("delete_urlf5_tax: entity [subtema] id [$subtema_id] url [$url] res [$res] msg [".lib_friendly::get_message($msg)."]\n");
            }
        }
    } elsif ($FORM{'_entidad'} eq 'subtema') {
        # Borra subtema.
        my %options = (
            'type'          => 'tax',
            'subtype'       => $FORM{'_entidad'},
            'subtype_id'    => $FORM{'_id'} # viene el id del subtema.
        );
        my $urlf5list_ref = lib_urlf5::get_url_list($BD, \%options);
        my %urlf5list = %{$urlf5list_ref};

        # Borra todas las url de la entidad.
        foreach my $file (keys %urlf5list) {
            my $url = $urlf5list{$file};
            my ($res, $msg) = lib_friendly::deleteFriendly($url);
            my %options = (
                'type'          => 'tax',
                'subtype'       => $FORM{'_entidad'},
                'subtype_id'    => $FORM{'_id'},
                'url'           => $url,
                'file'          => $file,
                'prontus'       => $prontus_varglb::PRONTUS_ID
            );

            lib_urlf5::borrar_url($BD, \%options);

            lib_stdlog::print_err("delete_urlf5_tax: entity [seccion] id [$FORM{'_id'}] url [$url] res [$res] msg [".lib_friendly::get_message($msg)."]\n");
        }
    }
}

sub check_tax_in_use {
    # Verifica que el registro actual no este referenciado en alguna de las tablas principales correspondientes.
    my $id = $_[0];
    my ($sql, $salida, $id_ref);

    my $art_table = lib_utils::get_table('art');
    my @params = ($id, $id, $id);
    if ($FORM{'_entidad'} eq 'seccion') {
        $sql = "select art_id from $art_table where art_idsecc1 = ? or art_idsecc2 = ? or art_idsecc3 = ?";
    } elsif ($FORM{'_entidad'} eq 'tema') {
        $sql = "select art_id from $art_table where art_idtemas1 = ? or art_idtemas2 = ? or art_idtemas3 = ?";
    } elsif ($FORM{'_entidad'} eq 'subtema') {
        $sql = "select art_id from $art_table where art_idsubtemas1 = ? or art_idsubtemas2 = ? or art_idsubtemas3 = ?";
    }

    # lib_stdlog::print_err("sql SECC NOREF[$sql]\n\n");
    $salida = glib_dbi_03::ejecutar_sql_bind_param($BD, $sql, \@params, \($id_ref));
    $salida->fetch;

    if ($salida->rows <= 0) {
        # No referenciada.
        return 0;
    }

    # Referenciada.
    return 1;
}
