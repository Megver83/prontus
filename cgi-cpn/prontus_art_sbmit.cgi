#!/usr/bin/perl
use cPanelUserConfig;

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
# PROPOSITO .
# -----------
# Procesar 'submit' de la pagina de ingreso/modif. de Articulo.
# Botones procesados :
# 1) Previsualizar : Genera una página intermedia llamada preview.html tal como si fuera
# la pagina definitiva. Esta queda ubicada en el mismo dir. de la pagina final pero como tiene
# el nombre especial 'preview' no es considerada como página del sitio.
# 2) Guardar : Genera la pagina definitiva en base a los datos del formulario y el template seleccionado.
# En cualquiera de los casos, la página es presentada al usuario en una nueva ventana del navegador.
# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------
use strict;
use utf8;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibsProntus = $Bin;
    unshift(@INC,$pathLibsProntus);
    $pathLibsProntus = "$Bin/xcoding";
    unshift(@INC, $pathLibsProntus);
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
use GD::Image;
use HTML::Entities;
use Image::ExifTool;
use JSON;
use MIME::Base64;
use POSIX;
use Session;
use Time::Local;
use URI::Escape;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_str_03;
use lib_artic;
use lib_bd;
use lib_cookies;
use lib_encodes;
use lib_friendly;
use lib_helper;
use lib_lang;
use lib_mam;
use lib_parser;
use lib_ports;
use lib_profile;
use lib_prontus;
use lib_quota;
use lib_tags;
use lib_tax;
use lib_thumb;
use lib_upload;
use lib_urlf5;
use lib_users;
use lib_utils;
use lib_waitlock;
use lib_xcoding;
use mime_types;
use prontus_auth;
##/libs##

# ---------------------------------------------------------------
# MAIN.
# -------------
our %FORM;

main: {
    lib_utils::setUp();
    lib_xcoding::init();

    # Rescatar parametros recibidos
    glib_cgi_05::new();

    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_prontus_id');
    # valida el identificador de prontus
    if ($prontus_varglb::PRONTUS_ID eq '' || !lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message('global_invalid_prontus_id'));
    }

    # Carga variables de configuracion.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_load);
    }

    # reset hash de articulos
    %lib_prontus::ARTICS =();

    $FORM{'_accion'} = glib_cgi_05::param('_accion');
    $FORM{'_fid'} =  glib_cgi_05::param('_fid'); # Tipo de ficha
    $FORM{'_ts'} =  glib_cgi_05::param('_ts'); # ts del articulo a editar, vacio en nuevo
    $FORM{'_mv'} = glib_cgi_05::param('_mv');
    $FORM{'_alta'} = glib_cgi_05::param('_alta');
    $FORM{'_indexar'} = glib_cgi_05::param('_indexar');
    $FORM{'_indexar'} = 0 if (!$FORM{'_indexar'});
    $FORM{'_priorizar'} = glib_cgi_05::param('_priorizar');
    $FORM{'_priorizar'} = 0 if (!$FORM{'_priorizar'});

    # Para public. directa
    $FORM{'_edic'} = glib_cgi_05::param('_edic');
    $FORM{'_port'} = glib_cgi_05::param('_port');
    $FORM{'_area'} = glib_cgi_05::param('_area');

    $FORM{'_upload_new_art'} = glib_cgi_05::param('_upload_new_art');
    $FORM{'_upload_new_art_fotofija'} = glib_cgi_05::param('_upload_new_art_fotofija');
    $FORM{'_upload_new_art_fotofija_galeria'} = glib_cgi_05::param('_upload_new_art_fotofija_galeria');

    # Control de usuarios obligatorio chequeando la cookie contra el dbm.
    ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'}, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'}) = lib_users::check_user_session();
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'),$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_PERFIL'});
    }

    if (!lib_profile::check_profile_access('art_publish')) {
        lib_utils::print_pag_result(lib_lang::get_message('global_access_restricted_title'), lib_lang::get_message('global_access_restricted_message'));
    }

    if ($FORM{'_fid'} eq '') {
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message('artic_sbmit_no_fid'));
    }

    # chequea si usuario tiene acceso a este tipo de fid
    if (!lib_profile::check_profile_access('art_view_all')) {
        my %art_tipos = lib_helper::get_valid_art_types();
        if (!defined($art_tipos{$FORM{'_fid'}})) {
            lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_interpolated_message('artic_access_denied', $FORM{'_fid'}));
        }
    }

    my $ts = glib_cgi_05::param('_ts');

    # procesamos marcas multimedia para logear cambios en archivos subidos o borrados
    my %marcas_multimedia_art = ();
    my @lista_campos = glib_cgi_05::param();
    foreach my $campo (@lista_campos) {
        if ($campo =~ /(multimedia_(\w+)\d+)/) {
            my $marca_media = $1;
            # type va en upper para reutilizar en el log
            my $type = uc($2);
            $marcas_multimedia_art{$marca_media} = 1 if ($type eq 'VIDEO' or $type eq 'AUDIO');
            if ($campo =~ /^multimedia_\w+/) {
                my $medio_subido = glib_cgi_05::param($campo);
                if ($medio_subido ne '') {
                    lib_utils::write_log(lib_lang::get_message('global_upload_file_label') . " $type", lib_lang::get_message('artic_label'), "TS[$ts] [$campo] $type"."TEMP[$medio_subido]", $prontus_varglb::USERS_USR);
                }
            } elsif ($campo =~ /^_borr_(multimedia_\w+\d+)/) {
                my $borrar_medio = glib_cgi_05::param($campo);
                if ($borrar_medio eq 'S') {
                    lib_utils::write_log(lib_lang::get_message('global_label_delete'). " $type", lib_lang::get_message('artic_label'), "TS[$ts] [$marca_media] $type [". glib_cgi_05::param('_hidd_'.$marca_media)."]", $prontus_varglb::USERS_USR);
                }
            }
        }
    }

    # Validar quota
    my $msg_err_quota = lib_quota::check_quota_suficiente();
    lib_utils::print_pag_result(lib_lang::get_message('global_error_label'),$msg_err_quota, 0) if ($msg_err_quota);

    lib_tags::clear_tags_hash();

    # Crear objeto Artic
    &crear_objeto_artic(\@lista_campos);

    # Previsualizar
    if ($FORM{'_accion'} eq 'preview') {
        &do_preview($ts);
        exit;
    }

    # Salvar el articulo en base a los datos del objeto Artic
    my $is_new = 0;
    $is_new = 1 if ($FORM{'_ts'} eq '');

    # Se comprueba si el articulo debe ser guardado
    my %campos_xml_old = ();
    if (!$is_new) {
        %campos_xml_old = $lib_artic::ARTIC_OBJ->get_xml_content();
    }

    my $regenerar_procesos = 1;
    if ($FORM{'_alta'} eq '' && ($campos_xml_old{'_alta'} eq '' || $is_new)) {
        $regenerar_procesos = 0;
    }

    # Si el artículo no es visible, tampoco regeneramos.
    if (!lib_helper::can_have_view($FORM{'_fid'})) {
        $regenerar_procesos = 0;
    }

    # Se revisa si se deben regenerar todas las taxport o solo una página
    my %ts_list;
    ($ts_list{'1'}, $ts_list{'2'}, $ts_list{'3'}) = &check_taxport2process(\%campos_xml_old, $is_new);

    # guarda el articulo y archivos asociados
    my $msg_err_save = lib_artic::save_artic_with_object($is_new);
    lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $msg_err_save, 0, 1, 1) if ($msg_err_save);

    # cargamos la ruta de nice
    my $pathnice = lib_utils::get_path_nice();
    $pathnice = "$pathnice -n19 " if ($pathnice);

    my $update_xml = 0;
    # Imagenes subidas en articulo nuevo. Agregarlas al XML.
    if ($FORM{'_upload_new_art'} ne '') {
        $lib_artic::ARTIC_OBJ->{xml_data} = glib_fildir_03::read_file($lib_artic::ARTIC_OBJ->{fullpath_xml});

        # lib_stdlog::print_err("upload new art\n $FORM{'_upload_new_art'}\n");
        my @upload_new_art = split(',', $FORM{'_upload_new_art'}); # Listado de fotos viene desde el form.

        # Asignar fotos a los campos de fotofija seleccionados por el usuario.
        my @upload_new_art_fotofija;
        if ($FORM{'_upload_new_art_fotofija'} ne '') {

            # lib_stdlog::print_err("Asignar a fotosfijas: $FORM{'_upload_new_art_fotofija'}\n");
            @upload_new_art_fotofija = split (/\|/, $FORM{'_upload_new_art_fotofija'});
        }

        my %galeria_formatos;
        # @upload_new_art tiene que tener la misma cantidad de elementos que @upload_new_art_fotofija
        # lib_stdlog::print_err("_upload_new_art_fotofija_galeria: $FORM{'_upload_new_art_fotofija_galeria'}\n");

        for (my $x = 0; $x < scalar @upload_new_art; $x++) { # Se recorren las fotos que se agregaran al articulo.
            # lib_stdlog::print_err("foto[$upload_new_art[$x]]\n");
            my ($relpath, $foto_nom_orig) = split(';', $upload_new_art[$x]);
            my $nomfoto = $lib_artic::ARTIC_OBJ->_add_foto_filesystem($relpath, $foto_nom_orig);

            # Generar nuevas fotos a partir de la foto original y los campos de fotofija
            if (defined $upload_new_art_fotofija[$x]) {
                my @info_fotofija = split(',', $upload_new_art_fotofija[$x]);
                my $id = 1;

                foreach my $item (@info_fotofija) {
                    my ($nom_campo_fotofija, $maxw, $maxh, $fit) = split('@', $item);
                    my ($msg, $fotofijaw, $fotofijah, $fotofijanom, $fotofijarel) = $lib_artic::ARTIC_OBJ->_genera_fotofija($nomfoto, $nom_campo_fotofija, $maxw, $maxh, $fit);

                    $fotofijanom = $nomfoto if ($fotofijanom eq '');

                    if (exists $galeria_formatos{$id}) {
                        push @{$galeria_formatos{$id}}, $fotofijanom;
                    } else {
                        $galeria_formatos{$id} = [$fotofijanom];
                    }

                    $id++;
                }
            }
        }

        my @galeria_prontus_str;
        foreach my $k (sort keys %galeria_formatos) {
            my @arr = @{$galeria_formatos{$k}};
            push @galeria_prontus_str, (join '|', @arr);
        }

        # Si esta activa la opcion de agregar las fotos a la galeria de fotos, se genera string y se guarda en el xml.
        if ($FORM{'_upload_new_art_fotofija_galeria'} eq '1') {
            $lib_artic::ARTIC_OBJ->{xml_data} = lib_prontus::replace_in_xml($lib_artic::ARTIC_OBJ->{xml_data}, '_galeria_prontus_str', (join '@@', @galeria_prontus_str), 0);
        }

        $update_xml = 1;
    }

    # Actualiza el campo _galeria_prontus_str con las fotos que corresponden.
    # Esto soluciona el problema de arrastrar fotos hacia la galeria desde la biblioteca multimedia.
    if ($lib_artic::ARTIC_OBJ->{xml_content}->{'_galeria_prontus_conf'} ne '' && $FORM{'_upload_new_art'} eq '') {
        my @sizes = split(/\|/, $lib_artic::ARTIC_OBJ->{xml_content}->{'_galeria_prontus_conf'});
        my @galeria_prontus_arr;

        foreach my $size (@sizes) {
            # lib_stdlog::print_err("size[$size]\n");
            my ($num, $name) = split(/\:/, $size);

            $name =~ s/@@/\.\+/s;
            my $re = "^$name";
            my @fotos;
            my %values;

            foreach my $campo (keys %{$lib_artic::ARTIC_OBJ->{xml_content}}) {
                if ($campo =~ /$re/) {
                    my $fotorel = $lib_artic::ARTIC_OBJ->{xml_content}->{$campo};
                    $fotorel =~ /(.*\/)*(.+)/;

                    $values{$campo} = $2;
                }
            }

            foreach my $val (sort{_sort_por_numero_en_string($a, $b)} (keys %values)) {
                # lib_stdlog::print_err("$val => $values{$val}\n");
                push  @fotos, $values{$val};
            }

            push @galeria_prontus_arr, join ('|', @fotos);
        }

        my $galeria_prontus_str = join('@@', @galeria_prontus_arr);
        $galeria_prontus_str = '' if ($galeria_prontus_str eq '@@');

        # lib_stdlog::print_err("galeria_prontus_str[$galeria_prontus_str]\n");

        if ($galeria_prontus_str) {
            $lib_artic::ARTIC_OBJ->{xml_data} = lib_prontus::replace_in_xml($lib_artic::ARTIC_OBJ->{xml_data}, '_galeria_prontus_str', $galeria_prontus_str, 0);
            $update_xml = 1;
        }
    }

    # Conectar a BD, la conexion ya esta hecha, obtenemos el handler
    my ($bd, $msg_err_bd) = lib_bd::conectar_prontus_bd();

    if ($update_xml) {
        if (!defined($lib_artic::ARTIC_OBJ->{campos}->{'_s3_size'}) or $lib_artic::ARTIC_OBJ->{campos}->{'_s3_size'} eq '') {
            $lib_artic::ARTIC_OBJ->{campos}->{'_s3_size'} = 0;
        }
        my ($disk_size, $imag_size, $asset_size, $media_size) = $lib_artic::ARTIC_OBJ->get_disk_size();
        my $total_size = $lib_artic::ARTIC_OBJ->{campos}->{'_s3_size'} + $disk_size;
        $lib_artic::ARTIC_OBJ->update_art_size($total_size, $disk_size, $imag_size, $asset_size, $media_size);

        # se guarda xml.
        $lib_artic::ARTIC_OBJ->_flush_xml();
        $lib_artic::ARTIC_OBJ->art_update_bd($bd);
    }

    # guarda redirect de url antigua si corresponde
    my $redirect_url = glib_cgi_05::param('_redirect_url') || '';
    my $last_url = glib_cgi_05::param('_last_url') || '';
    my $new_url = glib_cgi_05::param('_url') || '';
    if (!$is_new && $redirect_url eq 'true' && $last_url ne '' && $new_url ne '') {
        my $stamp = glib_hrfec_03::get_dtime_pack4();
        my ($result, $msg) = lib_urlf5::guardar_url($bd, $last_url, $new_url, 'redirect', 301, $stamp, $prontus_varglb::PRONTUS_ID);
    }

    # Garbage.
    lib_upload::clean_zip_folder();

    # Agregar el articulo a portada. Se hace despues de procesar las fotos para que se puedan usar en la portada
    if ($FORM{'_edic'} && $FORM{'_port'} && $FORM{'_area'}) {
        # lib_stdlog::print_err("PUB IN $FORM{'_edic'} Y $FORM{'_port'} Y $FORM{'_area'}\n");
        # Publicar articulo
        my $dir_port = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_SITE'}/edic/$FORM{'_edic'}/port";
        my $nom_port = $FORM{'_port'};

        # VoBo depende del perfil, si no tiene permisos lo deja sin V°B°
        my $vb = '1';
        $vb = 0 if (!lib_profile::check_profile_access('ports_art_vobo'));

        # Si tiene permisos pero no tiene asignada la portada, tb. lo deja sin VoBo
        if (lib_profile::check_profile_access('ports_art_vobo')) {
            if (! lib_utils::port_asoc($nom_port)) {
                $vb = 0;
            }
        }

        lib_artic::publica_art_in_port("$dir_port/$nom_port", $FORM{'_edic'}, $nom_port, $prontus_varglb::PRONTUS_ID, $lib_artic::ARTIC_OBJ->{'ts'}, $lib_artic::ARTIC_OBJ->{campos}->{'_fid'}, $FORM{'_area'}, $vb);
    }

    # Hace location al mismo o a nuevo
    my $next_ts = $lib_artic::ARTIC_OBJ->{'ts'};
    # Guardar y nuevo
    if ($FORM{'_accion'} =~ /save_new/) {
        $next_ts = '';
    }

    # si hay que publicar a youtube creamos json de status para indicar que el proceso esta iniciado.
    my $youtube_check = glib_cgi_05::param('updateToYoutube');
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_APPNAME'} &&
        $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_CLIENT_ID'} &&
        $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_CLIENT_SECRET'} &&
        $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_OAUTH_TOKEN'} &&
        $youtube_check eq 'si') {
        my $dir_fecha = $lib_artic::ARTIC_OBJ->{'fechac'};
        my $youtube_json = '{"video_id":null, "video_state":"pending"}';
        my $ruta_json_yt = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/data/youtube_post/files/". substr($dir_fecha, 0 , 6);
        glib_fildir_03::check_dir($ruta_json_yt);
        glib_fildir_03::write_file("$ruta_json_yt/resp$ts.json", $youtube_json);
    }

    print "Status: 303 See Other\n";
    print "Location: /$prontus_varglb::DIR_CGI_CPAN/prontus_art_ficha.cgi?_ts=$next_ts&_prontus_id=$prontus_varglb::PRONTUS_ID\n\n";

    # solo para nginx
    if (defined($ENV{'SERVER_SOFTWARE'}) && $ENV{'SERVER_SOFTWARE'} =~ /nginx/ && !$prontus_varglb::FCGI_MODE) {
        close STDOUT;
        # espera unos segundos antes de lanzar los postprocesos para permitir al usuario recargar la ficha o cambiar de pagina mas rapido
        sleep 4;
    }

    ## desde aca empieza ejecucion de proceso de regeneracion en segundo plano ##
    my $rutaScript = "$prontus_varglb::DIR_SERVER/$prontus_varglb::DIR_CGI_CPAN";

    # Xcoding
    my @multimedia_video = keys %marcas_multimedia_art;
    if (scalar @multimedia_video > 0) {
        &call_xcoding($rutaScript, $lib_artic::ARTIC_OBJ->{campos}->{'_fid'}, join(',', @multimedia_video), $lib_artic::ARTIC_OBJ->{ts}, $pathnice);
    }

    # DAM
    lib_prontus::call_dam2save($lib_artic::ARTIC_OBJ->{fullpath_xml});

    # Dropbox.
    lib_prontus::call_dropbox_backup("art;".$lib_artic::ARTIC_OBJ->{ts} .";". $lib_artic::ARTIC_OBJ->{campos}->{'_seccion1'}.";". $lib_artic::ARTIC_OBJ->{campos}->{'_tema1'}.";".$lib_artic::ARTIC_OBJ->{campos}->{'_subtema1'});

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'ELASTICSEARCH_HABILITADO'} eq 'SI') {
        my $de_indexar = 0;
        if (! $FORM{'_indexar'} || ! $FORM{'alta'}) {
            $de_indexar = 1;
        }
        my $dthhmm_system = substr(glib_hrfec_03::get_dtime_pack4(), 0, 12);
        my $fechae = glib_cgi_05::param('_FECHAE');
        my $horae = glib_cgi_05::param('_HORAE');
        if ("$fechae$horae" lt $dthhmm_system) {
            $de_indexar = 1;
        }
        &procesar_elasticsearch($ts, $de_indexar);
    }

    # se indica el fid a procesar, la cgi que genera las taxports determina si hay una vista
    # propia de este fid que generar
    my $filtro_fid = $lib_artic::ARTIC_OBJ->{campos}->{'_fid'};

    #lib_stdlog::print_err("filtro_fid[$filtro_fid]\n");
    if($regenerar_procesos && !($lib_artic::ARTIC_OBJ->{campos}->{'_seccion1'} || $lib_artic::ARTIC_OBJ->{campos}->{'_seccion2'} || $lib_artic::ARTIC_OBJ->{campos}->{'_seccion3'})) {
        my $param_especif_taxport = $lib_artic::ARTIC_OBJ->{campos}->{'_fid'} . '///';
        lib_prontus::call_list_regen($param_especif_taxport);
    }

    for (my $i = 1; $i < 4; $i++) {
        # Tripleta 1
        # lib_stdlog::print_err("Tripleta $i\n");
        if ($regenerar_procesos && $lib_artic::ARTIC_OBJ->{campos}->{'_seccion'.$i}) {
            my $xml_id_seccion = $campos_xml_old{'_seccion'.$i};
            my $xml_id_tema = $campos_xml_old{'_tema'.$i};
            my $xml_id_subtema = $campos_xml_old{'_subtema'.$i};

            my $id_seccion = $lib_artic::ARTIC_OBJ->{campos}->{'_seccion'.$i};
            my $id_tema = $lib_artic::ARTIC_OBJ->{campos}->{'_tema'.$i};
            my $id_subtema =  $lib_artic::ARTIC_OBJ->{campos}->{'_subtema'.$i};

            # La sección que viene por POST es distinta a la que está guardada en el XML.
            if ($xml_id_seccion ne $id_seccion && $id_seccion ne '') {
                # Se actualiza tax/list para la seccion que viene por POST
                my $param_especif_taxport = $filtro_fid. '/' . $id_seccion. '/' . $id_tema. '/' . $id_subtema;
                lib_prontus::call_taxports_regen($param_especif_taxport, $ts_list{$i});

                $param_especif_taxport = $lib_artic::ARTIC_OBJ->{campos}->{'_fid'}. '/' . $id_seccion. '/' . $id_tema. '/' . $id_subtema;
                lib_prontus::call_list_regen($param_especif_taxport);

                # Se actualiza tax/list para la seccion que estaba en el XML (antigua).
                if ($xml_id_seccion ne '') {
                    my $param_especif_taxport = $filtro_fid. '/' . $xml_id_seccion. '/' . $xml_id_tema. '/' . $xml_id_subtema;
                    lib_prontus::call_taxports_regen($param_especif_taxport, $ts_list{$i});

                    $param_especif_taxport = $lib_artic::ARTIC_OBJ->{campos}->{'_fid'}. '/' . $xml_id_seccion. '/' . $xml_id_tema. '/' . $xml_id_subtema;
                    lib_prontus::call_list_regen($param_especif_taxport);
                }
            } elsif ($xml_id_seccion eq $id_seccion) { # lo que viene es igual a lo que está, se actualiza tax/list.
                my $param_especif_taxport = $filtro_fid. '/' . $id_seccion. '/' . $id_tema. '/' . $id_subtema;
                lib_prontus::call_taxports_regen($param_especif_taxport, $ts_list{$i});

                $param_especif_taxport = $lib_artic::ARTIC_OBJ->{campos}->{'_fid'}. '/' . $id_seccion. '/' . $id_tema. '/' . $id_subtema;
                lib_prontus::call_list_regen($param_especif_taxport);
            }

            # El tema que viene por POST es distinto al que está guardado en el XML.
            if ($xml_id_tema ne $id_tema && $id_tema ne '' && $xml_id_tema ne '') {
                my $param_especif_taxport = $filtro_fid. '/' . $xml_id_seccion. '/' . $xml_id_tema. '/' . $xml_id_subtema;
                lib_prontus::call_taxports_regen($param_especif_taxport, $ts_list{$i});

                $param_especif_taxport = $lib_artic::ARTIC_OBJ->{campos}->{'_fid'}. '/' . $xml_id_seccion. '/' . $xml_id_tema. '/' . $xml_id_subtema;
                lib_prontus::call_list_regen($param_especif_taxport);
            }

            if ($xml_id_subtema ne $id_subtema && $xml_id_subtema ne '' && $id_subtema ne '') { # si cambia la seccion, generar la nueva y la anterior.
                my $param_especif_taxport = $filtro_fid. '/' . $xml_id_seccion. '/' . $xml_id_tema. '/' . $xml_id_subtema;
                lib_prontus::call_taxports_regen($param_especif_taxport, $ts_list{$i});

                $param_especif_taxport = $lib_artic::ARTIC_OBJ->{campos}->{'_fid'}. '/' . $xml_id_seccion. '/' . $xml_id_tema. '/' . $xml_id_subtema;
                lib_prontus::call_list_regen($param_especif_taxport);
            }
        } else {
            my $xml_id_seccion = $campos_xml_old{'_seccion'.$i};
            my $xml_id_tema = $campos_xml_old{'_tema'.$i};
            my $xml_id_subtema = $campos_xml_old{'_subtema'.$i};
            # No viene la sección por POST
            if ($xml_id_seccion ne '') {
                # Se actualiza la seccion, tema, subtema antiguos.
                my $param_especif_taxport = $filtro_fid. '/' . $xml_id_seccion. '/' . $xml_id_tema. '/' . $xml_id_subtema;
                lib_prontus::call_taxports_regen($param_especif_taxport, $ts_list{$i});

                $param_especif_taxport = $lib_artic::ARTIC_OBJ->{campos}->{'_fid'}. '/' . $xml_id_seccion. '/' . $xml_id_tema. '/' . $xml_id_subtema;
                lib_prontus::call_list_regen($param_especif_taxport);
            }
        }
    }

    # Regenerar tagonomicas
    if ($regenerar_procesos && ($lib_artic::ARTIC_OBJ->{campos}->{'_tags'} || $campos_xml_old{'_tags'})) {
        my %tags_id;
        if ($campos_xml_old{'_tags'}) {
            foreach my $tag_id (split(/,/, $campos_xml_old{'_tags'})) {
                $tags_id{$tag_id} = 1;
            }
        }
        if ($lib_artic::ARTIC_OBJ->{campos}->{'_tags'}) {
            foreach my $tag_id (split(/,/, $lib_artic::ARTIC_OBJ->{campos}->{'_tags'})) {
                $tags_id{$tag_id} = 1;
            }
        }
        my $tags_id = join('/', keys %tags_id);
        my $param_especif_tagonomicas = $tags_id;
        $param_especif_tagonomicas .= " $filtro_fid" if ($filtro_fid);
        lib_prontus::call_tagonomicas_regen($param_especif_tagonomicas);
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_APPNAME'} && $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_CLIENT_ID'}
        && $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_CLIENT_SECRET'}
        && $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'YOUTUBE_OAUTH_TOKEN'}
        && $youtube_check eq 'si') {
        &youtube_posting($lib_artic::ARTIC_OBJ->{fullpath_xml}, $rutaScript);
    }

    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'S3_HABILITAR'} eq 'SI') {
        lib_prontus::call_s3_delete($lib_artic::ARTIC_OBJ->{ts});
    }

    lib_prontus::call_sitemap($lib_artic::ARTIC_OBJ->{ts}, $rutaScript);

    lib_prontus::end_tasks();
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# ---------------------------------------------------------------
sub call_xcoding {
    my ($rutaScript, $fid, $marcas_video, $ts, $pathnice) = @_;

    my $cmd = "$pathnice perl $rutaScript/xcoding/prontus_procesar_videos.pl $prontus_varglb::PRONTUS_ID $ts $marcas_video >/dev/null 2>&1 &";
    lib_stdlog::print_err("[" . glib_hrfec_03::get_dtime_pack4() . "]$cmd\n");
    system $cmd;
}

# Crea objeto Artic, para lo cual es basico cargar el hash de datos
# a partir de los datos enviados.
sub crear_objeto_artic {
    my @campos = @{$_[0]};
    my %hash_datos;
    foreach my $nom_campo (sort {$a cmp $b} @campos) {
        my $nom_lc = lc $nom_campo;
        @{$hash_datos{$nom_lc}} = glib_cgi_05::param($nom_campo);
        if (length $hash_datos{$nom_lc} == 1 ) {
            $hash_datos{$nom_lc} = $hash_datos{$nom_lc}[0];
        } else {
            $hash_datos{$nom_lc} = join('|', @{$hash_datos{$nom_lc}});
        }

        if ((substr($nom_lc, 0, 9) eq 'asocfile_') && ($hash_datos{$nom_lc} ne '')) {
            # revisar como se esta pasando el real path del archivo
            $hash_datos{'_real_path'}{$nom_lc} = glib_cgi_05::real_paths($nom_campo);
        }
    }

    my $ts = '';
    my $propietario = $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'USERS_ID'};
    # articulo existente, se conserva el creador original
    if ($FORM{'_ts'} ne '') {
        $ts = $FORM{'_ts'};
        $propietario = glib_cgi_05::param("_users_id"); # conservar creador del artic
    }

    my $autor = glib_cgi_05::param("_autor"); # conservar autor del artic
    if ($autor eq '') {
        my ($res, $err_msg) = lib_users::load_user_data($propietario, 1);
        # si la carga falla no terminamos la cgi para que el usuario no pierda su trabajo
        if (!$res) {
            lib_stdlog::print_err(lib_lang::get_interpolated_message('global_error_user_data', $err_msg) , "\n");
        } else {
            $autor = $prontus_varglb::USER_DATA{$prontus_varglb::PRONTUS_ID}{$propietario}{'USERS_NOM'};
        }
    }

    # indexar solo puede valer 1 o 0, si no viene desde el fid
    # significa que se desmarco el check y debe valer 0
    if (!defined($hash_datos{'_indexar'})) {
        $hash_datos{'_indexar'} = 0;
    }

    # agrega item extra para guardar el user
    $hash_datos{'_users_id'} = $propietario;
    $hash_datos{'_autor'} = $autor;

    # Para la nueva forma de controlar los tags
    my $tags = glib_cgi_05::param('_tags');
    my $tags4fid = glib_cgi_05::param('_tags4fid');
    $tags =~ s/[^0-9,]//g;
    $tags =~ s/,{2,}/,/g;
    $tags =~ s/^,|,$//s;
    $hash_datos{'_tags'} = $tags;
    # lib_stdlog::print_err("tags[$tags]\n");

    # Para guardar los nombres de los tags tambien
    my $tagnames = '';
    my @tagscomp = split(/,/, $tags4fid);
    foreach my $idandname (@tagscomp) {
        if($idandname =~ /^\d+\|(.+?)$/) {
            $tagnames = $tagnames.$1.',';
        }
    }
    $tagnames =~ s/,$//;
    $hash_datos{'_tagnames'} = $tagnames;

    # Pasarle el objeto a la lib_artic
    $lib_artic::ARTIC_OBJ = Artic->new(
                    'prontus_id'            => $prontus_varglb::PRONTUS_ID,
                    'public_server_name'    => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
                    'cpan_server_name'      => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
                    'ts'                    => $ts,
                    'campos'                => \%hash_datos)
                    || lib_utils::print_pag_result(lib_lang::get_interpolated_message('global_error_artic_init', $Artic::ERR));
}

# Realiza preview del articulo
sub do_preview {
    my ($ts) = @_;
    my $dst_pags = $lib_artic::ARTIC_OBJ->{dst_pags};
    my $multivista4preview = $FORM{'_mv'};

    $lib_artic::ARTIC_OBJ->set_preview_artic($ts);

    # Location al preview
    my $dst_location = $lib_artic::ARTIC_OBJ->get_fullpath_artic($lib_artic::ARTIC_OBJ->{campos}->{'_plt'}, $multivista4preview);

    # borramos el preview si existe
    if (-s $dst_location) {
        unlink $dst_location;
    }

    $lib_prontus::ARTICS{$prontus_varglb::PRONTUS_ID}{$lib_artic::ARTIC_OBJ->{ts}} = $lib_artic::ARTIC_OBJ;

    # Generar xml
    $lib_artic::ARTIC_OBJ->generar_xml_artic()
            || lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $Artic::ERR, 1);

    $lib_artic::ARTIC_OBJ->generar_vista_art($multivista4preview)
            || lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), $Artic::ERR, 1);

    if (-s $dst_location) {
        $dst_location = lib_utils::remove_front_string($dst_location, $prontus_varglb::DIR_SERVER);
        print "Status: 303 See Other\n";
        print 'Location: ..' . $dst_location . "\n\n";
    } else {
        lib_stdlog::print_err(lib_lang::get_message('artic_sbmit_error_preview') . "[$dst_location]\n");
        lib_utils::print_pag_result(lib_lang::get_message('global_error_label'), lib_lang::get_message('artic_sbmit_error_preview'));
    }
}

# Se chequea que los cambios en este articulo ameriten regenerar todas las taxport.
# Los posibles cambios que generan esto son:
#   - Cambio en el Alta
#   - Cambios en la taxonomia
#   - Cambios en las Fechas u Horas de Publicación / Expiración
# Si el orden es por fecha de Creación, el $all es siempre <ts>
# si el orden es por Titular,
sub check_taxport2process {
    my %campos_old  = %{$_[0]};
    my $is_new      = $_[1];
    my ($ts1, $ts2, $ts3) = ('', '', '', '');
    my $ts = $FORM{'_ts'};

    # En este caso no hacemos nada, porque no se regenerarán las taxport
    return ('', '', '') if ($is_new && $FORM{'_alta'} eq '');

    # tampoco regenera taxports si no genera vista.
    return ('', '', '') if (!lib_helper::can_have_view($FORM{'_fid'}));

    # En este caso no hacemos nada, porque no se regenerarán las taxport
    if ($FORM{'_alta'} eq '' && $campos_old{'_alta'} eq '') {
        lib_stdlog::print_err("[taxport2process]" . lib_lang::get_message('artic_tax_no_alta')."\n");
        return ($ts, $ts, $ts);
    }

    # En este caso, regeneraremos todo, por la complejidad de saber si hubo cambio o no
    if ($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'TAXPORT_ORDEN_TIPO'} eq 'TITULAR') {
        lib_stdlog::print_err("[taxport2process]" . lib_lang::get_message('artic_tax_title_order')."\n");
        return ('', '', '');
    }

    # Primero chequeamos el alta: Si hubo cambio de alta se regenera todo
    if ($FORM{'_alta'} ne $campos_old{'_alta'}) {
        lib_stdlog::print_err("[taxport2process]" . lib_lang::get_message('artic_tax_change_alta')."\n");
        return ('', '', '');
    }

    # Segundo la fecha/hora de Publicacion.
    my $fechap = glib_cgi_05::param('_fechap');
    my $horap = glib_cgi_05::param('_horap');
    if ($campos_old{'_fechap'} ne $fechap || $campos_old{'_horap'} ne $horap) {
        lib_stdlog::print_err("[taxport2process]" . lib_lang::get_message('artic_tax_change_publish_date')."\n");
        return ('', '', '');
    }

    # Tercero la fecha/hora de Expiración
    my $fechae = glib_cgi_05::param('_fechae');
    my $horae = glib_cgi_05::param('_horae');
    if ($campos_old{'_fechae'} eq '99999999') {
        $campos_old{'_fechae'} = '';
        if($campos_old{'_horae'} eq '00:00') {
            $campos_old{'_horae'} = '';
        }
    }

    # Cuarto: Revisamos cambios en la expiración / publicación
    if ($campos_old{'_fechae'} ne $fechae || $campos_old{'_horae'} ne $horae) {
        lib_stdlog::print_err("[taxport2process]" . lib_lang::get_message('artic_tax_change_expire_date')."\n");
        lib_stdlog::print_err("[taxport2process] $campos_old{'_fechae'}, $fechae, $campos_old{'_horae'}, $horae\n");
        return ('', '', '');
    }

    my $soloportadas = glib_cgi_05::param('_soloportadas');
    my $dthhmm_system = substr(glib_hrfec_03::get_dtime_pack4(), 0, 12);
    if ($soloportadas ne $campos_old{'_soloportadas'} && "$fechae$horae" lt $dthhmm_system) {
        return ('', '', '');
    }

    # Seguimos con las taxonomias: Primera tripleta
    my $secc1 = glib_cgi_05::param('_seccion1');
    my $tema1 = glib_cgi_05::param('_tema1');
    my $stem1 = glib_cgi_05::param('_subtema1');
    $secc1 = '' if($secc1 eq '0');
    $tema1 = '' if($tema1 eq '0');
    $stem1 = '' if($stem1 eq '0');
    if ($campos_old{'_seccion1'} eq $secc1 && $campos_old{'_tema1'} eq $tema1 && $campos_old{'_subtema1'} eq $stem1) {
        $ts1 = $ts;
    }

    # Segunda tripleta
    my $secc2 = glib_cgi_05::param('_seccion2');
    my $tema2 = glib_cgi_05::param('_tema2');
    my $stem2 = glib_cgi_05::param('_subtema2');
    $secc2 = '' if($secc2 eq '0');
    $tema2 = '' if($tema2 eq '0');
    $stem2 = '' if($stem2 eq '0');
    if ($campos_old{'_seccion2'} eq $secc2 && $campos_old{'_tema2'} eq $tema2 && $campos_old{'_subtema2'} eq $stem2) {
        $ts2 = $ts;
    }

    # Tercera tripleta
    my $secc3 = glib_cgi_05::param('_seccion3');
    my $tema3 = glib_cgi_05::param('_tema3');
    my $stem3 = glib_cgi_05::param('_subtema3');
    $secc3 = '' if($secc3 eq '0');
    $tema3 = '' if($tema3 eq '0');
    $stem3 = '' if($stem3 eq '0');
    if ($campos_old{'_seccion3'} eq $secc3 && $campos_old{'_tema3'} eq $tema3 && $campos_old{'_subtema3'} eq $stem3) {
        $ts3 = $ts;
    }

    lib_stdlog::print_err("[taxport2process]" . lib_lang::get_message('artic_tax_no_regen_all')." [$ts1, $ts2, $ts3]\n");
    return ($ts1, $ts2, $ts3);
}

# usada para hacer sort de fotofija_galeria_(\d+)_*. el sort normal compara asciibeticamente, y necesitamos que considere correctamente los números.
sub _sort_por_numero_en_string {
    my ($a, $b) = @_;
    $a =~ /(\d+)/;
    my $numa = $1;
    $b =~ /(\d+)/;
    my $numb = $1;
    return $numa <=> $numb;
}

# Posting de video a youtube.
# Esta sub llama a una cgi intermedia porque hace bastante trabajo, a diferencia de la sub para twitter.
sub youtube_posting {
    my ($fullpath_xml, $ruta_script, $pathnice) = @_;

    my $friendly_url = $lib_artic::ARTIC_OBJ->get_friendly_url();

    my $cmd = "$pathnice $ruta_script/social_networks/youtube_posting.pl $fullpath_xml $friendly_url >/dev/null 2>&1 &";
    lib_stdlog::print_err("[" . glib_hrfec_03::get_dtime_pack4() . "]$cmd\n");
    system $cmd;
}

# indexa un artículo en elasticsearch.
# Parametros:
# - ts
# - remove: si se le pasa 1, elimina el artículo del índice (por ej. porque el artículo pierde el alta o desmarcan el check indexar en buscador)
sub procesar_elasticsearch {
    my ($ts, $remove, $pathnice) = @_;
    my $ruta_script = "$prontus_varglb::DIR_SERVER/$prontus_varglb::DIR_CGI_CPAN/es/prontus_indexar_elasticsearch.pl";
    if (! -f $ruta_script) {
        # no está configurado elasticsearch.
        exit;
    }
    my $cmd = "$pathnice $ruta_script $prontus_varglb::PRONTUS_ID cli $ts >/dev/null 2>&1 &";
    lib_stdlog::print_err("[" . glib_hrfec_03::get_dtime_pack4() . "]$cmd\n");
    system $cmd;
}
