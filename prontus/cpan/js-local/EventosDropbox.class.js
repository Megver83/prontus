var EventosDropbox = {
    init: function() {
        $('.add_dropbox').click(function () {
            Cfgedit.agregarDropboxCustomdir();
            return false;
        });
        $('.mostrar_secret').click(function () {
            var span = $(this).children('span');
            var input = $(this).siblings('input');

            if ($(span).hasClass('glyphicon-eye-open')) {
                $(span).removeClass('glyphicon-eye-open').addClass('glyphicon-eye-close');
                $(input).prop('type', 'text');
            } else {
                $(span).removeClass('glyphicon-eye-close').addClass('glyphicon-eye-open');
                $(input).prop('type', 'password');
            }

            return false;
        });

        $('#obtener_dropbox_authorization_code').click(function(e) {
            EventosDropbox.obtener_authorization_code(this);
            return false;
        });

        $('#obtener_dropbox_refresh_token').click(function(e) {
            EventosDropbox.obtener_refresh_token(this);
            return false;
        });

    },
    obtener_authorization_code: function(element) {
        $.get($(element).data('url'), function(data) {
            showModalAlert({
                title: ProntusL10n.get('admin_dropbox_authorize_app'),
                type: 'blue',
                msg: data
            });
        });
    },
    // intenta obtener el refresh_token para la app dropbox
    obtener_refresh_token: function(element) {
        var url = $(element).data('url');
        var auth_code = $('#DROPBOX_AUTHORIZATION_CODE').val();
        $.getJSON(url, {auth_code: auth_code}, function(data) {
            if (data.status == 0) {
                showModalAlert({
                    title: ProntusL10n.get('global_error_title'),
                    type: 'red',
                    msg: data.msg || ProntusL10n.get('admin_dropbox_unable_get_token')
                });
            } else {
                var results = data.msg.match(/refresh_token:(.+)$/);
                var refresh_token = '';
                if (results) {
                    refresh_token = results[1];
                } else {
                    showModalAlert({
                        title: ProntusL10n.get('global_error_title'),
                        type: 'red',
                        msg: ProntusL10n.get('admin_dropbox_unable_get_token')
                    });
                }
                showModalAlert({
                    title: 'Éxito',
                    type: 'green',
                    msg: ProntusL10n.get('admin_dropbox_token_success')
                });
                $('#DROPBOX_REFRESH_TOKEN').val(refresh_token);
            }
        });
        return false;
    }
};

$(document).ready(function () {
    EventosDropbox.init();
});
