var ChangeExpiredPass = {
    // -------------------------------------------------------------------------
    enviar: function() {
        if (!ComunesPass.validaPwd(ChangeExpiredPass)) {
            return false;
        }
        var configAjax = {
            formSelector: '#FrmChangePass',
            actionURL: '/' + Admin.dir_cgi_cpn + '/prontus_changepass.cgi'
        };
        var optsAjax = {
            success:   function(json, statusText) {
                if (json === null) {
                    return;
                }
                if (json.status == '1') {
                    if (typeof json.msg != 'undefined' && json.msg != '') {
                        showModalAlert({
                            title: 'Éxito',
                            type: 'green',
                            msg: unescape(json.msg)
                        });
                    }
                    window.location.href = '/' + Admin.dir_cgi_cpn + '/prontus_index.cgi?_prontus_id=' + $("[name='_prontus_id']").val();
                } else  {
                    showModalAlert({
                        title: ProntusL10n.get('global_error_title'),
                        type: 'red',
                        msg: unescape(json.msg)
                    });
                }
            }, // success
            error: function(XMLHttpRequest, textStatus, errorThrown) {
                SubmitForm.handleError(configAjax.actionURL, XMLHttpRequest, textStatus, errorThrown);
            }
        };

        SubmitForm.submitGenericAjax(configAjax, optsAjax);
    },
    mostrarAlerta: function(msg, success) {
        if (success) {
            $('#box-alert').removeClass('alert-danger').addClass('alert-success');
        }
        $('#box-alert span.msg').html(msg);
        $('#box-alert span.sr-only').html(msg);
        $('#box-alert').show();
    }
};
