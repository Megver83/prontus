#!/usr/bin/perl

# --------------------------------------------------------------
# Prontus CMS
# http://www.prontus.cl
# by Altavoz.net
#
# licensed under LGPL license.
# http://www.prontus.cl/license.html
# --------------------------------------------------------------
# -------------------------------COMENTARIO GLOBAL---------------
# ---------------------------------------------------------------
# PROPOSITO .
# -----------
# Publicar un artículo desde fuera del administrador Prontus.
# El artículo puede quedar despublicado o bien publicado
# en alguna portada con algun area/orden, con y sin VoBo, todo
# lo anterior dependiendo de los parametros q vengan en el FID y en el archivo cd cfg.
# Implementa control de procesos iguales.
# ---------------------------------------------------------------
# INVOCACIONES ACEPTADAS.
# ------------------------
# Desde cualquier form, vienen los campos como en cualquier fid prontus
# ademas:
# _NP = nombre del publicador, ejemplo "prontus_noticias", se asume q esta en la raiz del sitio
# _IDF = identificador alfanumerico del formulario (ej: "subetuscont")
# _CAPTCHA = captcha a validar
# _MODE = modo en el que correrá la cgi (por ahora sólo acepta modo 'batch'
#
# El resto de los param especiales necesarios se sacan del cfg:
# <nomprontus>-posting.cfg y se agrupan por cada IDF
# ---------


# ---------------------------------------------------------------
# PLANTILLAS HTML UTILIZADAS.
# ------------------------

# -------------------------------BEGIN SCRIPT--------------------
# ---------------------------------------------------------------
# DIRECTIVAS DE COMPILACION.
# ---------------------------

use strict;
use utf8;

BEGIN {
    use FindBin qw($Bin);
    my $pathLibs = $Bin;
    unshift(@INC, $pathLibs);

    my $path_cpn = $Bin;
    $path_cpn =~ s/\/[^\/]+$/\/cgi\-cpn/;
    unshift(@INC,$path_cpn);

    $pathLibs = "$path_cpn/xcoding";
    unshift(@INC, $pathLibs);
}

##libs##
use lib_stdlog;
lib_stdlog::set_stdlog($0, 51200);
use prontus_varglb;
prontus_varglb::init();

use Artic;
use DBI;
use Digest::MD5;
use Digest::SHA;
use Email::Sender::Simple;
use Email::Sender::Transport::SMTP;
use Email::Simple;
use Encode;
use File::Copy;
use GD::Image;
use HTML::Entities;
use Image::ExifTool;
use JSON;
use LWP::UserAgent;
use MIME::Base64;
use POSIX;
use Time::Local;
use URI::Escape;
use glib_cgi_05;
use glib_dbi_03;
use glib_fildir_03;
use glib_hrfec_03;
use glib_str_03;
use lib_artic;
use lib_bd;
use lib_captcha2;
use lib_encodes;
use lib_friendly;
use lib_helper;
use lib_ipcheck;
use lib_lang;
use lib_mail;
use lib_mam;
use lib_maxrunning;
use lib_parser;
use lib_ports;
use lib_prontus;
use lib_quota;
use lib_tags;
use lib_tax;
use lib_thumb;
use lib_urlf5;
use lib_utils;
use lib_waitlock;
use lib_xcoding;
use mime_types;
##/libs##

our %CONFIG_POSTING = ();
our %FORM = ();
# /pags-vvv Directorio de las paginas generadas.
our $CACHE_DIR = 'site/cache/posting';
our $ANSWERS_DIR = '';
our $RECAPTCHA_RESPONSE = "";
our $USER_IP = '';

main: {
    lib_utils::setUp();

    # Rescatar parametros recibidos, se asumen todos en mayusculas
    glib_cgi_05::new();

    # Soporta un maximo de n copias corriendo.
    # Nombre del prontus
    $prontus_varglb::PRONTUS_ID = glib_cgi_05::param('_NP');
    if (!lib_utils::valida_prontus($prontus_varglb::PRONTUS_ID)) {
        &posting_error(lib_lang::get_message('art_posting_error_init'));
    }
    # Carga variables de configuracion de prontus.
    my $msg_load = lib_utils::load_config_by_id($prontus_varglb::PRONTUS_ID);
    if ($msg_load ne '' ) {
        &posting_error(lib_lang::get_message('art_posting_error_init'));
    }

    if (lib_maxrunning::maxExcedido(4)) {
        &posting_error(lib_lang::get_message('global_error_server_busy'));
    }

    # valida
    if ($ENV{'REQUEST_METHOD'} ne 'POST') {
        &posting_error(lib_lang::get_message('global_invalid_request'));
    }


    # Id del form de posting
    $FORM{'_IDF'} = glib_cgi_05::param('_IDF');
    $FORM{'_IDF'} =~ s/[^0-9a-zA-Z\-\_]//sg;
    if (!$FORM{'_IDF'}) {
        &posting_error(lib_lang::get_message('global_invalid_data'));
    }

    # Validacion y gestion de ip bloqueada
    $USER_IP = $ENV{'REMOTE_ADDR'};
    if (lib_prontus::cache_active() && defined($ENV{'HTTP_X_FORWARDED_FOR'})) {
        $USER_IP = $ENV{'HTTP_X_FORWARDED_FOR'};
    }

    my $maxrequest_por_ip = 30;
    my $bloqueoip_interval = 60;
    my $bloquear_ip = lib_ipcheck::check_bloqueo_ip($prontus_varglb::DIR_IP_CONTROL, $USER_IP, $maxrequest_por_ip, $bloqueoip_interval);
    if ($bloquear_ip) {
        &posting_error(lib_lang::get_message('global_forbidden_action'));
    }

    # Cargar var de conf de posting
    if (!&load_config_posting()) {
        &posting_error(lib_lang::get_message('art_posting_error_init'));
    }

    lib_xcoding::init();

    # Define directorio de las respuestas y la identificacion de esta.
    $ANSWERS_DIR = "/$prontus_varglb::PRONTUS_ID/$CACHE_DIR";

    # Validar size total de los datos submitidos
    &validar_content_length();

    # Asigna valores por defecto a vars de cfg de posting.
    &load_default_posting_params();

    if (glib_fildir_03::check_dir("$prontus_varglb::DIR_SERVER$ANSWERS_DIR") == 0) {
        &posting_error(lib_lang::get_message('art_posting_error_answers_dir', $ANSWERS_DIR));
    }

    # Limpia el directorio de archivos temporales.
    glib_fildir_03::garbage_collection("$prontus_varglb::DIR_SERVER$ANSWERS_DIR");

    # Validacion captcha
    if (!glib_cgi_05::param('g-recaptcha-response')) {
        lib_stdlog::print_err(lib_lang::get_message('art_posting_no_recaptcha_response')."\n");
        # Usando la nueva lib_captcha se manejan ambos formatos
        my $captcha_input = glib_cgi_05::param('_CAPTCHA');
        my $captcha_type = 'posting'; # custom
        my $captcha_img = glib_cgi_05::param('_captcha_img');
        my $captcha_code = glib_cgi_05::param('_captcha_code');
        $captcha_input = glib_cgi_05::param('_captcha_text') unless($captcha_input);

        my $msg_err_captcha = lib_captcha2::valida_captcha($captcha_input, $captcha_code, $captcha_type, $captcha_img);
        if ($msg_err_captcha ne '') {
            &make_resp_and_exit($msg_err_captcha, 1);
        }
    } else {
        # lib_stdlog::print_err("recibimos g-recaptcha-response\n");
        # Se valida re-captcha para continuar
        $RECAPTCHA_RESPONSE = glib_cgi_05::param('g-recaptcha-response');

        my %form = (
            secret => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'RECAPTCHA_SECRET_CODE'},
            response => $RECAPTCHA_RESPONSE
        );

        my $strjson = lib_prontus::post_http($prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'RECAPTCHA_API_URL'}, \%form);
        if ($strjson eq 'error') {
            &make_resp_and_exit(lib_lang::get_message('global_simple_error_retry'), 1);
        }

        if ($strjson && substr($strjson, 0, 1) eq '{' && substr($strjson, -1) eq '}') {
            utf8::encode($strjson);

            my $hashtemp = eval { JSON::decode_json($strjson) };
            if ($@) {
                lib_stdlog::print_err(lib_lang::get_interpolated_message('global_json_decode_error', $@, $strjson)."\n");
                &make_resp_and_exit(lib_lang::get_message('art_posting_public_error_validating_grecaptcha'), 1);
            } elsif (defined $hashtemp->{'success'}) {
                if (!$hashtemp->{'success'}) {
                    my $message = '';
                    if (ref($hashtemp->{'error-codes'}) eq 'ARRAY') {
                        $message = join(', ', @{$hashtemp->{'error-codes'}});
                    } else {
                        lib_stdlog::print_err(lib_lang::get_interpolated_message('art_posting_wrong_error_codes', ref($hashtemp->{'error-codes'}))."\n");
                    }
                    #lib_stdlog::print_err(lib_lang::get_interpolated_message('art_posting_error_validating_grecaptcha', $message)."\n");
                    &make_resp_and_exit(lib_lang::get_message('global_public_error_validating_grecaptcha'), 1);
                }  else {
                    #lib_stdlog::print_err("success true\n");
                    if (defined $hashtemp->{'score'}) { # recaptcha v3, debo validar score y action.
                        #lib_stdlog::print_err("score true: $hashtemp->{'score'}\n");
                        my $form_action = glib_cgi_05::param('g-recaptcha-action');
                        if ($hashtemp->{'score'} < $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'RECAPTCHA_V3_SCORE'}) {
                            #lib_stdlog::print_err("Invocación a Prontus Form validando recaptcha v3 con score [$hashtemp->{'score'}], menor a [$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'RECAPTCHA_V3_SCORE'}]\n");
                            &make_resp_and_exit(lib_lang::get_message('art_posting_failed_validation'), 1);
                        }
                        if ($form_action ne $hashtemp->{'action'}) {
                            #lib_stdlog::print_err("Invocación a Prontus Form validando recaptcha v3 con action [$form_action], no coincide con la devuelta por google: [$hashtemp->{'action'}]\n");
                            &make_resp_and_exit(lib_lang::get_message('art_posting_error_validation'), 1);
                        }
                        # si llegamos acá la validación con recaptcha v3 fue exitosa.
                    }
                    # "else" en este caso es recaptcha v2 y la respuesta fue éxito, no hacemos nada más.
                    # lib_stdlog::print_err("Success usando recaptcha v2: [$strjson]\n");
                }
            }
        }
    }

    lib_tags::clear_tags_hash();

    # Crear objeto Artic
    $lib_artic::ARTIC_OBJ = &crear_objeto_artic_posting();

    my $estado_articulo = $lib_artic::ARTIC_OBJ->{campos}->{'_alta'} ? 'SI' : 'NO';

    # Guardamos el articulo creado
    my $msg_err_save = lib_artic::save_artic_with_object(1);
    if ($msg_err_save) {
        if ($lib_artic::ARTIC_OBJ->{saved}) {
            write_log_and_mail(lib_lang::get_message('art_posting_alta').": $estado_articulo", $lib_artic::ARTIC_OBJ->{ts}, $Artic::ERR);
            #lib_stdlog::print_err('Articulo ID: '.$lib_artic::ARTIC_OBJ->{ts}. ', '.$Artic::ERR);
        } else {
            lib_stdlog::print_err($msg_err_save);
        }
        &make_resp_and_exit(lib_lang::get_message('art_posting_error_posting'), 1);
    }

    write_log_and_mail(lib_lang::get_message('art_posting_alta'). ": $estado_articulo", $lib_artic::ARTIC_OBJ->{ts});

    my $rutaScript = "$prontus_varglb::DIR_SERVER/$prontus_varglb::DIR_CGI_CPAN";

    # Solo se ejecutan estos procesos si el articulo tiene alta.
    &call_procs($rutaScript) if (&get_cfg_data('_alta'));

    # Agregar el articulo a portada
    if ((&get_cfg_data('_port')) && (&get_cfg_data('_area'))) {
        my $orden = &get_cfg_data('_orden') || 1;
        # Publicar articulo nuevo.
        my $dir_port = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/site/edic/base/port";
        my $nom_port = &get_cfg_data('_port');
        my $ts = $lib_artic::ARTIC_OBJ->{ts};

        my $vb = 0;
        $vb =  1  if ($CONFIG_POSTING{'_vb'} ne 'N');

        lib_artic::publica_art_in_port("$dir_port/$nom_port", 'base', $nom_port, $prontus_varglb::PRONTUS_ID, $ts, $lib_artic::ARTIC_OBJ->{campos}->{'_fid'}, &get_cfg_data('_area'), $orden, $vb);
    }

    lib_prontus::end_tasks();

    # muestra mensaje de exito y termina
    &make_resp_and_exit(&get_cfg_data('_msg_ok'));
}

# ---------------------------------------------------------------
# SUB-RUTINAS.
# ---------------------------------------------------------------
# Crea objeto Artic, para lo cual es basico cargar el hash de datos a partir
# de los datos submitidos.
sub crear_objeto_artic_posting {
    my @exts = ();
    if (defined($CONFIG_POSTING{'_file_types'})) {
        @exts = split(/,/, $CONFIG_POSTING{'_file_types'});
        # es posible que solo sea una extension
        if (scalar @exts < 1) {
            push(@exts, $CONFIG_POSTING{'_file_types'});
        }
    }

    my @campos = &get_cfg_data(); # No toma los datos directamente recibidos, sino los adaptados
    # y complementados con la conf de posting.
    my %hash_datos;
    foreach my $nom_campo (sort {$a cmp $b} @campos) {
        # Al obj artic se le pasan los campos en minusculas
        my $nom_lc = lc $nom_campo;
        $hash_datos{$nom_lc} = &get_cfg_data($nom_campo);
        # si es un asocfile validamos el tipo
        if ((substr($nom_lc, 0, 9) eq 'asocfile_') && ($hash_datos{$nom_lc} ne '')) {
            # verifica extension valida
            my $filename = glib_cgi_05::real_paths($nom_campo);
            if (scalar @exts) {
                my $type = `file -b --mime-type $hash_datos{$nom_lc}`;
                $type =~ s/\s//g;
                $filename =~ /\.(\w+)$/;
                my $ext = lc $1;
                my $is_valid = 0;
                foreach my $valid_ext (@exts) {
                    $is_valid = 1 if ($valid_ext eq $ext);
                }

                # archivo invalido o tipo mime no coincide con la extension del archivo
                if (!$is_valid || $type ne mime_types::ext_2_type($ext)) {
                    &make_resp_and_exit(lib_lang::get_message('art_posting_invalid_content'), 1);
                }
            }
            $hash_datos{'_real_path'}{$nom_lc} = $filename;
        }
    }

    my $artic_obj = Artic->new(
        'prontus_id'        => $prontus_varglb::PRONTUS_ID,
        'public_server_name'=> $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'},
        'cpan_server_name'  => $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'CPAN_SERVER_NAME'},
        'ts'                => '', # si no va, asigna uno nuevo
        'campos'            => \%hash_datos
    )|| &make_resp_and_exit(lib_lang::get_message('art_posting_error_posting'), 1);

    return $artic_obj;
}

# Validar tamaño de los datos subidos
sub validar_content_length {
    my $posting_limit_mb = int(glib_fildir_03::read_file("$prontus_varglb::DIR_SERVER/$prontus_varglb::DIR_CGI_PUBLIC/posting_limit.cfg"));
    if ($posting_limit_mb == 0) {
        $posting_limit_mb = 20; # MB
    }

    if ($ENV{'CONTENT_LENGTH'} > (1048576 * $posting_limit_mb)) {
        &make_resp_and_exit(lib_lang::get_interpolated_message("art_posting_error_max_posting", $posting_limit_mb), 1);
    }
}

# Carga config de posting.
sub load_config_posting {

    # Ejemplo de cfg.
    # [subetuscont]
    # _users_id = '1', id de usr a nombre del cual se publica el artic, si no viene, se asume admin
    # _fid = 'fid_general', usr a nombre del cual se publica el artic, si no viene, se asume admin
    # _plt = 'general.html', usr a nombre del cual se publica el artic, si no viene, se asume admin
    # _alta = '1'
    #
    # _seccion1 = '8';
    # _tema1 = '';
    # _subtema1 = '';
    #
    # _nom_seccion1 = 'deportes';
    # _nom_tema1 = '';
    # _nom_subtema1 = '';

    # las sgtes. marcas son reservadas:
    # _error_plantilla = 'error.html'
    # _msg_plantilla = 'msg.html' /<prontus_id>/plantillas/extra/posting/pags/
    # _msg_marca = '%%msg%%'
    # _msg_ok = 'gracias por enviar tus contenidos'

    # _portada = 'inicio.html' si no viene, el articulo no se publica en la portada
    # _area = '1' si no viene, el articulo no se publica en la portada
    # _orden = '2' si no viene, se asume 1
    # _vb = 's' si no viene, se asume n
    # [/subetuscont]

    my $path_cfg = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/cpan/$prontus_varglb::PRONTUS_ID-posting.cfg";
    my $buffer = glib_fildir_03::read_file($path_cfg);

    return 0 if (!$buffer);

    my $idf = $FORM{'_IDF'}; # id del form de posting
    if ($buffer =~ /\[$idf\](.*?)\[\/$idf\]/s) {
        my $data = $1;
        while ($data =~ /\s*([\w\-]+) *= *["|'](.*?)["|']/sg) {
            my ($clave, $valor) = ($1, $2);
            $CONFIG_POSTING{lc $clave} = $valor;
        }
    }else {
        return 0;
    }
    return 1;
}

# Genera una plantilla conun mensaje de error.
# parámetros:
# 0: str, el mensaje a mostrar
# 1: bool, 1 si es un error, 0 si es un mensaje normal.
# no retorna, redirige a la página generada y sale.
sub make_resp_and_exit {

    # Genera respuesta.
    my $msg = $_[0];
    my $error = $_[1];

    my $plt = '';
    my $plterror = &get_cfg_data('_error_plantilla');
    if($error && $plterror) {
        $plt = $plterror;
    } else {
        $plt = &get_cfg_data('_msg_plantilla');
    }
    my $path_plt = "$prontus_varglb::DIR_SERVER/$prontus_varglb::PRONTUS_ID/plantillas/extra/posting/pags/" . $plt;
    $path_plt =~ s/\.+[\/\\]+//g;

    my $buffer = '';

    if (-f $path_plt) {
        $buffer = glib_fildir_03::read_file($path_plt);
    }

    if ($buffer) {
        my $marca = &get_cfg_data('_msg_marca');
        $buffer =~ s/$marca/$msg/g;
    } else {
        $buffer = $msg;
    }

    my $answerid = $prontus_varglb::PRONTUS_ID . time . $$; # rand(1000000000);
    my $extension = lib_utils::get_file_extension($path_plt);

    # Escribe el archivo de respuesta.
    my $archivo = "$ANSWERS_DIR/$answerid\.$extension";

    glib_fildir_03::write_file("$prontus_varglb::DIR_SERVER$archivo", $buffer);

    # Redirige al visitante hacia la pagina de respuesta.
    print "Status: 303 See Other\n";
    print "Location: $archivo\n\n";
    exit;
}

sub get_cfg_data {
    # Obtiene dato del hash del cfg de posting y si no existe,
    # entonces lo saca de los submitidos.
    my $key = $_[0];
    if ($key) {
        my $lower_key = lc $key;
        if (defined($CONFIG_POSTING{$lower_key})) {
            return $CONFIG_POSTING{$lower_key};
        }else {
            return '' if ($lower_key eq '_alta'); # NO PERMITE QUE VENGA EL _ALTA POR PARAMETRO.
            return '' if ($lower_key eq '_vb'); # NO PERMITE QUE VENGA EL _VB POR PARAMETRO.
            return '' if ($lower_key eq '_regen_list'); # NO PERMITE QUE VENGA POR PARAMETRO.
            return '' if ($lower_key eq '_regen_taxport'); # NO PERMITE QUE VENGA POR PARAMETRO.
            return '' if ($lower_key eq '_regen_tagport'); # NO PERMITE QUE VENGA POR PARAMETRO.
            return '' if ($lower_key eq '_email_admin'); # NO PERMITE QUE VENGA POR PARAMETRO.
            return glib_cgi_05::param($key);
        }
    } else {
        my @campos = glib_cgi_05::param();
        foreach my $k (keys %CONFIG_POSTING) {
            push @campos, $k if (!exists $glib_cgi_05::FORM{$k});
        }
        return @campos;
    }
}

sub load_default_posting_params {
    $CONFIG_POSTING{'_users_id'} = '1' if (!&get_cfg_data('_users_id'));

    if (!&get_cfg_data('_fid')) {
        &posting_error(lib_lang::get_message('art_posting_config_missing_fid'));
    }

    if (!&get_cfg_data('_plt')) {
        &posting_error(lib_lang::get_message('art_posting_config_missing_plt'));
    }

    $CONFIG_POSTING{'_msg_marca'} = '%%MSG%%' if (!&get_cfg_data('_msg_marca'));

    $CONFIG_POSTING{'_msg_ok'} = lib_lang::get_message('art_posting_msg_ok') if (!&get_cfg_data('_msg_ok'));

    $CONFIG_POSTING{'_orden'} = '1' if (!&get_cfg_data('_orden'));

    $CONFIG_POSTING{'_vb'} = 'N' if (!&get_cfg_data('_vb'));

    $CONFIG_POSTING{'_seccion1'} = '' if (!&get_cfg_data('_seccion1'));
    $CONFIG_POSTING{'_tema1'} = '' if (!&get_cfg_data('_tema1'));
    $CONFIG_POSTING{'_subtema1'} = '' if (!&get_cfg_data('_subtema1'));

    $CONFIG_POSTING{'_regen_list'} = 'N' if (!&get_cfg_data('_regen_list'));
    $CONFIG_POSTING{'_regen_taxport'} = 'N' if (!&get_cfg_data('_regen_taxport'));
    $CONFIG_POSTING{'_regen_tagport'} = 'N' if (!&get_cfg_data('_regen_tagport'));
}

sub call_procs {
    my $rutaScript = $_[0];
    my $fid = &get_cfg_data('_fid');
    my $tags_id = &get_cfg_data('_tags');
    my $filtro_fid = '';

    # Verifica que exista filtro para FID
    my $dir_filtro_fid = $prontus_varglb::DIR_SERVER . $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_TEMPLATES'}. $prontus_varglb::DIR_TAXPORT . '/' . $fid;

    if (-e $dir_filtro_fid) {
        $filtro_fid = $fid;
    }

    my $seccion1 = &get_cfg_data('_seccion1');
    my $tema1 = &get_cfg_data('_tema1');
    my $subtema1 = &get_cfg_data('_subtema1');

    my $seccion2 = &get_cfg_data('_seccion2');
    my $tema2 = &get_cfg_data('_tema2');
    my $subtema2 = &get_cfg_data('_subtema2');

    my $seccion3 = &get_cfg_data('_seccion3');
    my $tema3 = &get_cfg_data('_tema3');
    my $subtema3 = &get_cfg_data('_subtema3');

    # valores numericos
    $seccion1 =~ s/[^0-9]+//g if (defined($seccion1));
    $tema1 =~ s/[^0-9]+//g if (defined($tema1));
    $subtema1 =~ s/[^0-9]+//g if (defined($subtema1));

    $seccion2 =~ s/[^0-9]+//g if (defined($seccion2));
    $tema2 =~ s/[^0-9]+//g if (defined($tema2));
    $subtema2 =~ s/[^0-9]+//g if (defined($subtema2));

    $seccion3 =~ s/[^0-9]+//g if (defined($seccion3));
    $tema3 =~ s/[^0-9]+//g if (defined($tema3));
    $subtema3 =~ s/[^0-9]+//g if (defined($subtema3));

    if ($seccion1) {
        my $param_especif_taxport = '/' . $seccion1. '/' . $tema1. '/' . $subtema1;

        lib_prontus::call_taxports_regen("$filtro_fid$param_especif_taxport") if ($CONFIG_POSTING{'_regen_taxport'} eq 'S');
        lib_prontus::call_list_regen("$fid$param_especif_taxport") if ($CONFIG_POSTING{'_regen_list'} eq 'S');
    }

    if ($seccion2) {
        my $param_especif_taxport = '/' . $seccion2. '/' . $tema2. '/' . $subtema2;

        lib_prontus::call_taxports_regen("$filtro_fid$param_especif_taxport") if ($CONFIG_POSTING{'_regen_taxport'} eq 'S');
        lib_prontus::call_list_regen("$fid$param_especif_taxport") if ($CONFIG_POSTING{'_regen_list'} eq 'S');
    }

    if ($seccion3) {
        my $param_especif_taxport = '/' . $seccion3. '/' . $tema3. '/' . $subtema3;

        lib_prontus::call_taxports_regen("$filtro_fid$param_especif_taxport") if ($CONFIG_POSTING{'_regen_taxport'} eq 'S');
        lib_prontus::call_list_regen("$fid$param_especif_taxport") if ($CONFIG_POSTING{'_regen_list'} eq 'S');
    }

    if (!($seccion1 || $seccion3 || $seccion3)) {
        my $param_especif_taxport = $fid . '///';
        lib_prontus::call_list_regen($param_especif_taxport) if ($CONFIG_POSTING{'_regen_list'} eq 'S');
    }

    # Regenerar tagonomicas
    if ($tags_id && $CONFIG_POSTING{'_regen_tagport'} eq 'S') {
        $tags_id =~ s|\,|/|g;
        my $param_especif_tagonomicas = $tags_id;
        $param_especif_tagonomicas .= " $filtro_fid" if ($filtro_fid);
        lib_prontus::call_tagonomicas_regen($param_especif_tagonomicas);
    }
}

sub write_log_and_mail {
    my ($alta, $ts, $error) = @_;
    my ($linea, $fecha, $hora, $buf, $nom_file, $usr);

    my $dir_log = "$prontus_varglb::DIR_SERVER$prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'DIR_CPAN'}/posting/log";

    if (glib_fildir_03::check_dir($dir_log)) {
        # <nombre del publicador>_aaaammdd.log
        $fecha    = glib_hrfec_03::get_date_pack4();
        $nom_file = $FORM{'_IDF'} . '_' . $fecha . '.csv';

        # dd/mm/aaaa hh:mm:ss - <ip> - <accion> - <user> - <ente afectado> - <path>
        $fecha = glib_hrfec_03::des_normaliza_fecha($fecha);
        $hora = glib_hrfec_03::get_date_time('', '', '', '', 1, '', time);

        if ($error) {
            $error =~ s/[\n\r]+/ /g;
        }

        $linea = "$fecha;$hora;$USER_IP;$ts;$alta;".$lib_artic::ARTIC_OBJ->{xml_content}->{_txt_titular} .";$error\n";
        glib_fildir_03::append_file($dir_log . '/' . $nom_file, $linea);
    }

    my $body = lib_lang::get_message('global_msg_log_header')."\n\n";
    $body .= sprintf('%-15s',lib_lang::get_message('global_title_form')) . " = $FORM{'_IDF'}\n";
    $body .= sprintf('%-15s',lib_lang::get_message('global_title_title')) . " = $lib_artic::ARTIC_OBJ->{xml_content}->{_txt_titular}\n";

    my @exts = ();
    if (defined($CONFIG_POSTING{'_file_types'})) {
        my @exts = split(/,/,$CONFIG_POSTING{'_file_types'});
    }

    my @campos = &get_cfg_data(); # No toma los datos directamente submitidos, sino los adaptados
    foreach my $key (sort {$a cmp $b} @campos) {
        next if ((substr($key, 0, 1) eq '_') || ($key =~ /g-recaptcha-response/));
        my $data;
        if (lc(substr($key, 0, 9)) eq 'asocfile_') {
            # verifica extension valida
            $data = glib_cgi_05::real_paths($key);
        } else {
            $data = glib_str_03::trim(glib_cgi_05::param($key)); # Elimina espacios
        }
        $body .= sprintf('%-15s',$key) . " = $data\n";
    }

    my $email_admin = &get_cfg_data('_email_admin');
    if ($email_admin) {
        $fecha = glib_hrfec_03::fecha_human();
        $hora = glib_hrfec_03::hora_human();

        $body .=  "\n$alta\nID: $ts\n$error\n";
        $body .= "\r\n".lib_lang::get_interpolated_message("art_posting_msg_received", $fecha, $hora, $USER_IP)."\n";
        $body .= "\n".lib_lang::get_message('art_posting_msg_thanks')."\r\n\r\n";
        my $subject = lib_lang::get_interpolated_message('art_posting_server_data', $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'PUBLIC_SERVER_NAME'}, $prontus_varglb::PRONTUS_ID);

        my $resp = lib_mail::mail_text('noreply@prontus.cl', $email_admin, 'noreply@prontus.cl', $subject, $body, 0, $prontus_varglb::CONFIG{$prontus_varglb::PRONTUS_ID}{'SERVER_SMTP'});
    }
}

sub posting_error {
    my $msg = $_[0];
    lib_stdlog::print_err($msg , "\n");
    lib_utils::print_html(lib_lang::get_message("global_simple_error_retry_later"));
}
