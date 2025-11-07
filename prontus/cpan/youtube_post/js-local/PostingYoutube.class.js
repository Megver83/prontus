var PostingYoutube = {
    timeout_id : 0,
    ts: '',
    prontus_id: '',
    urlStatus: '/prontus/cpan/youtube_post/get_status.php',

    // -----------------------------------------------
    init: function(ts, prontus_id) {
        PostingYoutube.ts = ts;
        PostingYoutube.prontus_id = prontus_id;

        $('#CHK_publicaYoutube').bind('change', function() {
            if($(this).filter(':checked').is(':checked')) {
                if ($('#id_value_youtube').val() != '') {
                    showModalAlert({
                        title: ProntusL10n.get('postingyoutube_published'),
                        type: 'yellow',
                        msg: ProntusL10n.get('postingyoutube_confirm_published')
                    });
                }
            } else {
                // pass.
            }
        });

        PostingYoutube.getStatus();
    },

    // -----------------------------------------------
    getStatus: function() {
        if(PostingYoutube.ts === '') {
            return;
        }
        $.ajax({
            type: 'GET',
            url: PostingYoutube.urlStatus,
            data: {
                _ts: PostingYoutube.ts,
                _prontus_id: PostingYoutube.prontus_id
            },
            dataType: 'json',
            success: function(json) {
                var video_state = json.video_state;

                if (video_state) {
                    $('.datos-youtube').show();
                    if (video_state == 'pending') {
                        $('#youtube_upload_status').html(PostingYoutube.cambiaComillas('Pendiente'));
                    } else if (video_state != 'no upload') {
                        $('#youtube_upload_status').html(PostingYoutube.cambiaComillas(video_state));
                    }
                }

                var video_id = json.video_id;
                if (!video_id && video_state != 'pending') {
                    // console.log('[youtube] El archivo xml de estado no existe u ocurrió un error.');
                    $('#CHK_publicaYoutube').removeAttr('checked');
                    return;
                }

                if (video_state == 'pending') {
                    $('#datosYoutube, #checkaYoutube').hide();
                }

                if (video_id.length > 0) {
                    $('.datos-youtube').show();
                    $('#CHK_publicaYoutube').removeAttr('checked');

                    if (video_state == 'ready') {
                        $('#id_value_youtube_label').html('<a href="'+PostingYoutube.cambiaComillas(video_id)+'" target="_blank">'+PostingYoutube.cambiaComillas(video_id)+'</a>');
                        $('#id_value_youtube').val(PostingYoutube.cambiaComillas(video_id));
                        $('#youtube_upload_status').html(ProntusL10n.get('postingyoutube_process_finished'));
                        clearTimeout(PostingYoutube.timeout_id);
                        return;
                    } else if (video_state == 'uploading') {
                        video_state = ProntusL10n.get('postingyoutube_upload_video'); // embellecemos el texto mostrado.
                        $('#datosYoutube, #checkaYoutube').hide();
                        $('#id_value_youtube_label').html(PostingYoutube.cambiaComillas(video_id));
                    }

                    $('#youtube_upload_status').html(PostingYoutube.cambiaComillas(video_state));
                }

                PostingYoutube.timeout_id = setTimeout(PostingYoutube.getStatus, 5000);
            },
            error: function(jqXHR, textStatus, errorThrown) {
                clearTimeout(PostingYoutube.timeout_id);
            }
        });
    },

    // -----------------------------------------------
    cambiaComillas: function(texto) {
        texto = texto.replace(/"/ig,      "&ldquo;");
        texto = texto.replace(/&quot;/ig, "&ldquo;");
        texto = texto.replace(/'/ig,      "\xB4");
        texto = texto.replace(/&#39;/ig,  "\xB4");
        return texto;
    },

    // -----------------------------------------------
    validaCampos: function(idDiv) {
        var validator = new Validador('_mainFidForm','one','#FDF8C1');

        if($('#CHK_publicaYoutube').is(':checked')) {
            validator.addconstraint('youtube_titular','obligatorio','',ProntusL10n.get('postingyoutube_required_title'));
            validator.addconstraint('youtube_bajada','obligatorio','',ProntusL10n.get('postingyoutube_required_description'));
            validator.addconstraint('youtube_tags','obligatorio','',ProntusL10n.get('postingyoutube_required_tag'));
            validator.addconstraint('cmb_youtube_categoria','obligatorio','',ProntusL10n.get('postingyoutube_required_tax'));
        }
        if (validator.validar()) {
            return true;
        } else {
            showModalAlert({
                title: ProntusL10n.get('global_error_title'),
                type: 'red',
                msg: ProntusL10n.get('postingyoutube_validation_error')
            });
            return false;
        }
        return false;
    },

    // -----------------------------------------------
    copiaDatos: function(id_from, id_cpy) {
        $('#'+id_cpy).val( $('#'+id_from).val() );
    }
};
