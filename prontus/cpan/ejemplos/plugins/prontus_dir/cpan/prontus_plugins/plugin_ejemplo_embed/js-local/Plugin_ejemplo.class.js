var Plugin_ejemplo = {
    init: function() {
        $('#test-title').addClass('test');
    }
};

$(document).ready(function() {
    Plugin_ejemplo.init();
});