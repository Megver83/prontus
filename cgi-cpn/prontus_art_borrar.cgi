#!/usr/bin/perl

# ---------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# ---------------------------------------------------------------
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

use Artic;
use DBI;
use Digest::MD5;
use File::Copy;
use HTML::Entities;
use JSON;
use POSIX;
use Session;
use Time::Local;
use URI::Escape;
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
use lib_helper;
use lib_lang;
use lib_parser;
use lib_ports;
use lib_profile;
use lib_prontus;
use lib_tags;
use lib_tax;
use lib_urlf5;
use lib_users;
use lib_utils;
use lib_waitlock;
use prontus_auth;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# -------------

main: {
    lib_utils::setUp();
    # Rescatar parametros recibidos
    glib_cgi_05::new();

    my %FORM = ();
    $FORM{'_prontus_id'} = glib_cgi_05::param('_prontus_id');
    my $msg_load = lib_utils::load_config_by_id($FORM{'_prontus_id'});
    if ($msg_load ne '') {
        glib_html_03::print_json_result(0, $msg_load);
    }

    # user check
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        glib_html_03::print_json_result(0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }
    if (!lib_profile::check_profile_access('art_publish')) {
        glib_html_03::print_json_result(0, lib_lang::get_message('global_access_restricted_message'));
    }

    $FORM{'_ts'} = glib_cgi_05::param('_ts');
    $FORM{'_multiple'} = glib_cgi_05::param('_multiple');

    my ($base, $msg_err_bd) = lib_bd::conectar_prontus_bd();

    if (!ref($base)) {
        glib_html_03::print_json_result(0, $msg_err_bd);
    }

    if (!$FORM{'_multiple'}) {
        if ($FORM{'_ts'} !~ /^\d{14}$/) {
            glib_html_03::print_json_result(0, lib_lang::get_message('global_invalid_article'));
        } else {
            my $ports_ref = &artic_in_ports($FORM{'_ts'});
            if ($ports_ref !~ /^\s*$/) {
                glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('artic_error_delete_published_port', $ports_ref));

            } else {
                if (!&art_existe($FORM{'_ts'}, $base)) {
                    glib_html_03::print_json_result(0, lib_lang::get_message('artic_not_exist'));
                }
                my $artic_obj = Artic->new(
                    'prontus_id'         => $prontus_varglb::PRONTUS_ID,
                    'public_server_name' => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
                    'cpan_server_name'   => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
                    'no_check_dirs'      => 1,
                    'ts'                 => $FORM{'_ts'})
                    || glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR));

                my %campos_xml = $artic_obj->get_xml_content();
                lib_prontus::call_dropbox_backup("art;".$FORM{'_ts'}.";".$campos_xml{'_seccion1'}.";".$campos_xml{'_tema1'}.";" . $campos_xml{'_subtema1'});

                my $resp = $artic_obj->borra_artic($base);

                if ($resp) {
                    lib_utils::write_log(lib_lang::get_message('artic_error_delete'), lib_lang::get_message('artic_label'), $FORM{'_ts'});
                    glib_html_03::print_json_result(0, $resp);
                } else {
                    lib_utils::write_log(lib_lang::get_message('global_label_delete'), lib_lang::get_message('artic_label'), "$campos_xml{'_fid'}:$FORM{'_ts'}");
                    lib_stdlog::print_err("Delete [$FORM{'_ts'}][$campos_xml{'_fid'}]\n");
                }

                if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'S3_HABILITAR'} eq 'SI') {
                    lib_prontus::call_s3_delete($FORM{'_ts'});
                }
                lib_prontus::call_sitemap(substr($FORM{'_ts'}, 0, 6));

                &exec_postproceso_artborrar($FORM{'_ts'});
                &exec_deindexar_elasticsearch($FORM{'_ts'});
            }

            lib_prontus::end_tasks();

            glib_html_03::print_json_result(1, '');
        }
    } else {
        # Eliminacion masiva de artículos.
        my @campos = glib_cgi_05::param();
        my @publicados;
        my @noexisten;
        my %eliminados;

        my %anio_mes;
        my %TASKS;
        foreach my $campo (@campos) {
            if ($campo =~ /^borrar_/i) {
                my $ts = glib_cgi_05::param($campo);
                my $ports_ref = &artic_in_ports($ts);

                if ($ports_ref !~ /^\s*$/) {
                    push @publicados, $ts;
                } else {
                    # No publicado.
                    if (!&art_existe($ts, $base)) {
                        push @noexisten, $ts;
                    } else {
                        my $artic_obj = Artic->new('prontus_id'         => $prontus_varglb::PRONTUS_ID,
                                                   'public_server_name' => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
                                                   'cpan_server_name'   => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
                                                   'ts'                 => $ts,
                                                   'no_check_dirs'      => 1)
                          || glib_html_03::print_json_result(0, lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR));

                        my %campos_xml = $artic_obj->get_xml_content();
                        lib_prontus::call_dropbox_backup("art;$ts;".$campos_xml{'_seccion1'}.";".$campos_xml{'_tema1'}.";" . $campos_xml{'_subtema1'});

                        my $resp = $artic_obj->borra_artic($base, 1, \%TASKS);

                        if ($resp) {
                            lib_utils::write_log(lib_lang::get_message('artic_error_delete'), lib_lang::get_message('artic_label'), $ts);
                            glib_html_03::print_json_result(0, $resp);
                        } else {
                            lib_utils::write_log(lib_lang::get_message('global_label_delete'), lib_lang::get_message('artic_label'), "$campos_xml{'_fid'}:$ts");
                            $eliminados{$ts} = 1;

                            lib_stdlog::print_err("Delete [$ts][$campos_xml{'_fid'}]\n");
                        }

                        &exec_postproceso_artborrar($ts);
                        &exec_deindexar_elasticsearch($ts);

                        if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'S3_HABILITAR'} eq 'SI') {
                            lib_prontus::call_s3_delete($ts);
                        }

                        $anio_mes{substr($ts, 0, 6)} = 1;
                    }
                }
            }
        }

        foreach my $key (keys %anio_mes) {
            lib_prontus::call_sitemap($key);
        }

        foreach my $key (keys %TASKS) {
            lib_stdlog::print_err("[" . glib_hrfec_03::get_dtime_pack4() . "] exec [$TASKS{$key}]\n");
            system $TASKS{$key};
        }

        lib_prontus::end_tasks();

        my $resp;
        $resp->{'status'} = 1;
        $resp->{'msg'} = "";
        $resp->{'publicados'} = \@publicados;
        $resp->{'noexisten'} = \@noexisten;
        $resp->{'eliminados'} = \%eliminados;

        glib_html_03::print_json_result_hash($resp);
    }
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# -------------

sub art_existe {
    my ($ts, $base) = @_;

    my $art_table = lib_utils::get_table('art');
    my $sql = "select art_id from $art_table where art_id = ?";

    return lib_prontus::existe_registro($sql, $base, $ts);
}

# Obtiene las portadas en donde se encuentra publicado un artículo
sub artic_in_ports {
    my $ts = shift;
    my $referencias = '';
    my %hash_artic_pubs = lib_ports::load_artic_pubs();
    my $hash = \%hash_artic_pubs;

    if ($hash->{$ts}) {
        foreach my $edic (keys %{$hash->{$ts}}) {
            foreach my $port (keys %{$hash->{$ts}->{$edic}}) {
                $referencias .= "- $referencias$edic/$port\n";
            }
        }
        lib_stdlog::print_err("El artículo [$ts] no se puede eliminar\n");
    }
    $referencias = $referencias . "\n";

    return $referencias;
}

# --------------------------------------------------------------------#
sub exec_postproceso_artborrar {
    my $ts = $_[0];
    my $post_proceso = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'POST_PROCESO'}{'ART-BORRAR'};

    my $rutaScript = "$prontus_varglb::DIR_SERVER/$prontus_varglb::DIR_CGI_CPAN";
    # para que sea un script valido debe ubicarse en el mismo dir. de cgi del prontus o a lo mas un nivel hacia arriba.
    # quita ../ o ..\, no se permiten directorios relativos
    $post_proceso =~ s/(\.\.(\/|\\))//g;
    $post_proceso =~ s/[#;&<>|~]+//g;
    if ($post_proceso =~ /^\w/) {
        my $cmd = "$rutaScript/$post_proceso $ts $prontus_varglb::PRONTUS_ID $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'}";
        lib_stdlog::print_err("[" . glib_hrfec_03::get_dtime_pack4() . "]$cmd\n");
        system $cmd;
    }
}

# Elimina el documento del índice elasticsearch si está configurada la funcionalidad.
sub exec_deindexar_elasticsearch {
    my $ts = $_[0];
    my $rutaScript = "$prontus_varglb::DIR_SERVER/$prontus_varglb::DIR_CGI_CPAN/es/prontus_indexar_elasticsearch.pl";
    if (! -f $rutaScript) {
        return '';
    }

    my $cmd = "$rutaScript $prontus_varglb::PRONTUS_ID cli $ts DELETE";
    lib_stdlog::print_err("[" . glib_hrfec_03::get_dtime_pack4() . "] $cmd\n");
    system $cmd;
}
