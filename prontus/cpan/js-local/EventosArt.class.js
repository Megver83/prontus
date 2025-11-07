var EventosArt = {
    init: function() {
        $('.sel_multiples_plantillas').each(function() {
            $(this).multiselect(Admin.multiselect_lang);
        });

        $('.fids_contenido').click(function() {
            $('#ACTIVAR_FIDS_SIN_VISTA_SI').prop('checked', 'checked');
        });

        $('.quitar_fid').click(function () {
            var num = $(this).data('num-fid')
            Cfgedit.quitarFid(this, num);
        });
    }
};
$(document).ready(function () {
    EventosArt.init();
});
