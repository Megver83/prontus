var Login = {
    dir_cgi_cpan: '',
    prontus_id: '',
    two_fa_enabled: false,
    updating: false,

    // -------------------------------------------------------------------------
    init: function() {
        Login.dir_cgi_cpan = Admin.dir_cgi_cpn;
        Login.prontus_id = document.getElementById('_prontus_id').value

        $('#_usr').on('blur', function () {
            Login.validaUsr();
        });
        $('#_psw').on('blur', function () {
            Login.validaPwd();
        });

        $('#FrmLogin').submit(function() {
            Login.doLogin();
            return false;
        });
        $('#login-forgotten').on('click', function() {
            document.location = '/' + Login.dir_cgi_cpan + '/prontus_olvidopass.cgi?_prontus_id=' + window.document.FrmLogin._prontus_id.value+'&_lang='+FrmLogin._lang.value;
            return false;
        });
        if (Login.updating) {
            $('#modal-loading .modal-title').html('Actualizando Prontus');
            $('#modal-loading-mensaje').html(ProntusL10n.get('login_post_update_tasks', '0'));
            $('#modal-loading').modal({backdrop: 'static', keyboard: false});
            Login.checkUpdateStatus();
        } else {
            Login.getSSOList();
        }
    },
    // -------------------------------------------------------------------------
    doLogin: function() {
        if (!Login.validaUsr()) {
            return false;
        }
        if (!Login.validaPwd()) {
            return false;
        }

        if (Login.two_fa_enabled && !Login.validaCode()) {
            return false;
        }

        var configAjax = {
            formSelector: '#FrmLogin',
            actionURL: '/' + Login.dir_cgi_cpan + '/prontus_login.cgi',
            method: 'post'
        };

        var optsAjax = {
            success:   function(json, statusText) {
                if(json === null) {
                    return;
                }
                if (json.status=='2') {    // buffer html
                    $('body').html(json.msg);
                    $('.boton-ingresar').show();
                    Login.hideLoadingModal();
                } else if (json.status=='1') {
                    Login.goToProntus();
                } else if (json.status=='3') {
                    Login.hideLoadingModal();
                    Login.two_fa_enabled = true;

                    $('.boton-ingresar').show();
                    $('#prontus-2fa').show();
                    $('#_2fa_code').removeAttr("disabled");
                    $('#_2fa_token').removeAttr("disabled");
                    document.getElementById('_2fa_token').value = json.token;

                    $('#login-alert span.msg').html(unescape(json.msg));
                    $('#login-alert').show();

                    $('#_2fa_code').focus();
                    $('#_2fa_code').on('blur', function () {
                        Login.validaCode();
                    });
                } else  {
                    $('#login-alert span.msg').html(unescape(json.msg));
                    $('#login-alert').show();
                    $('.boton-ingresar').show();
                    Login.hideLoadingModal();
                }
            }, // success
            complete: function(XMLHttpRequest, textStatus) {
                if (textStatus != 'success') {
                    $('.boton-ingresar').show();
                    Login.hideLoadingModal();
                }
            },
            error: function(XMLHttpRequest, textStatus, errorThrown) {
                SubmitForm.handleError(configAjax.actionURL, XMLHttpRequest, textStatus, errorThrown);
            }
        }
        $('.boton-ingresar').hide();
        Login.showLoadingModal();
        SubmitForm.submitGenericAjax(configAjax, optsAjax);
    },
    // -------------------------------------------------------------------------
    validaCode: function () {
        if ($('#_2fa_code').val() == '') {
            $('#_2fa_code').focus();
            return false;
        }
        return true;
    },
    // -------------------------------------------------------------------------
    validaUsr: function () {
        if ($('#_usr').val() == '') {
            let input_user_msg = ProntusL10n.get('login_input_user');
            $('#login-alert').show();
            $('#login-alert span.msg').html(input_user_msg);
            $('#login-alert span.sr-only').html(input_user_msg);
            return false;
        }
        return true;
    },
    // -------------------------------------------------------------------------
    validaPwd: function () {
        if ($('#_psw').val() == '') {
            let input_pw_msg = ProntusL10n.get('login_input_password');
            $('#login-alert').show();
            $('#login-alert span.msg').html(input_pw_msg);
            $('#login-alert span.sr-only').html();
            return false;
        }
        return true;
    },
    // -------------------------------------------------------------------------
    checkSession: function () {
        $.ajax({
            type: "GET",
            url: '/' + Login.dir_cgi_cpan + '/prontus_check_session.cgi',
            data: "_prontus_id=" + window.document.FrmLogin._prontus_id.value,
            success: function (data) {
                if (data.status == '1') {
                    if (data.session == '1') {
                        Login.goToProntus();
                    } else {
                        $('#checkSession').hide();
                        $('#loginbox').show();
                    }
                } else {
                    $('#login-alert').show();
                    $('#login-alert span.msg').html(data.msg);
                    $('#login-alert span.sr-only').html(data.msg);
                    $('#loginbox').show();
                    $('#checkSession').hide();
                    showModalAlert({
                        title: ProntusL10n.get('admin_error'),
                        type: 'red',
                        msg: data.msg + "<br><br>"+ProntusL10n.get('login_prontus_error_warning')
                    });
                }
            }
        });
    },
    // -------------------------------------------------------------------------
    getSSOList: function () {
        $.ajax({
            type: "GET",
            url: '/' + Login.dir_cgi_cpan + '/prontus_sso_get_list.cgi',
            data: "_prontus_id=" + window.document.FrmLogin._prontus_id.value,
            success: function (data) {
                Admin.counterError = 0;
                if (data.status) {
                    var combo = document.getElementById('prontus-sso-select');
                    for (var i in data.prontus_list) {
                        combo.appendChild(new Option(data.prontus_list[i],data.prontus_list[i], data.prontus_list[i] == Login.prontus_id, data.prontus_list[i] == Login.prontus_id));
                    }
                    $('#prontus-sso-select').on('blur', Login.updateProntusID);
                    $('#prontus-sso').show();
                } else {
                    $('#prontus-sso').remove();
                }
            },
            error: function() {
                Admin.counterError++;
                if (Admin.counterError >= Admin.maxErrorCounter) {
                    SubmitForm.handleError(status_url, XMLHttpRequest, textStatus, errorThrown);
                    $('#modal-loading').modal('hide');
                } else {
                    setTimeout(Login.getSSOList, 2000);
                }
            },
            complete: function() {
                Login.checkSession();
            }
        });
    },
    // -------------------------------------------------------------------------
    updateProntusID: function() {
        var prontus = document.getElementById('prontus-sso-select').value;
        Login.prontus_id = prontus;
        document.getElementById('_prontus_id').value = prontus;
    },
    // -------------------------------------------------------------------------
    goToProntus: function() {
        window.location.href = '/' + Login.dir_cgi_cpan + '/prontus_port_admin.cgi' + "?_prontus_id=" + document.getElementById('_prontus_id').value;
    },
    showLoadingModal: function() {
        $('#modal-loading .modal-title').html(ProntusL10n.get('login_to_prontus'));
        $('#modal-loading-mensaje').html(ProntusL10n.get('login_please_wait'));
        $('#modal-loading').modal({backdrop: 'static', keyboard: false});
    },
    hideLoadingModal: function() {
        $('#modal-loading').modal('hide');
    },
    checkUpdateStatus: function() {
        var status_url = '/prontus/cpan/data/prontus_updated.json';
        $.ajax({
            url: status_url,
            dataType: 'json',
            cache: false,
            error: function(XMLHttpRequest, textStatus, errorThrown) {
                Admin.counterError++;
                if (Admin.counterError >= Admin.maxErrorCounter) {
                    SubmitForm.handleError(status_url, XMLHttpRequest, textStatus, errorThrown);
                    $('#modal-loading').modal('hide');
                } else {
                    setTimeout(Login.checkUpdateStatus, 1000);
                }
            },
            success: function(data, textStatus) {
                Admin.counterError = 0;
                if (data.status == 1) {
                    if (data.progress < 100) {
                        $('#modal-loading-mensaje').html(ProntusL10n.get('login_post_update_tasks', data.progress));
                        setTimeout(Login.checkUpdateStatus, 1000);
                    } else {
                        Login.hideLoadingModal();
                        setTimeout(Login.getSSOList, 2000);
                    }
                } else if (data.status == 0) {
                    Login.hideLoadingModal();
                    Login.getSSOList();
                    showModalAlert({
                        title: ProntusL10n.get('login_error_updating'),
                        type: 'red',
                        msg: data.msg + "<br><br>" + ProntusL10n.get('login_prontus_error_warning')
                    });
                } else {
                    setTimeout(Login.checkUpdateStatus, 1000);
                }
            }
        });

    }
};

$(document).ready(function () {
    Login.init();
});
