var CambiarIdioma = {
    maxLength: 32,
    minLength: 8,
    idAdmin: 1,

    init: function() {
        UsrAdmin.bindCheckPasswordStrength();

        $('#cambiarIdioma').on('click', function() {
            CambiarIdioma.guardarChgLang();
        });

        // validaciones cambio de clave header
        $('#show_password_head').on('click', function (e) {
            e.preventDefault();
            var $element = $('#psw1_head');
            if ($element.attr('type') == 'text') {
                $element.attr('type', "password");
            } else {
                $element.attr('type', "text");
            }
        });
    },
    // -------------------------------------------------------------------------
    guardarChgLang: function () {

        var configAjax = {
            formSelector: '#frmCambiarIdioma',
            actionURL: '/' + Admin.dir_cgi_cpn + '/prontus_usr_chglang_sbmit.cgi'
        };

        var optsAjax = {
            success: function (json) {
                if (json.status == '1' && json.msg === '') {
                    window.location.reload();
                } else if (json.status == '1' && json.msg !== '') {
                    showModalAlert({
                        title: ProntusL10n.get('global_result_title'),
                        type: 'green',
                        msg: json.msg
                    });
                    window.location.reload();
                } else if (json.status == '0') {
                    showModalAlert({
                        title: ProntusL10n.get('global_server_error'),
                        type: 'red',
                        msg: json.msg
                    });
                }
            } // success
        };

        SubmitForm.submitGenericAjax(configAjax, optsAjax);
    }
};
$(document).ready(function () {
    CambiarIdioma.init();
});
