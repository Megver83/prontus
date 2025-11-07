var EventosCache = {
    init: function() {
        $('.agregar_cache_server').click(function () {
            Cfgedit.agregarServidorCache();
            return false;
        });
        $('.agregar_subdomain').click(function () {
            Cfgedit.agregarSubdomain();
            return false;
        });
    }
};
$(document).ready(function () {
    EventosCache.init();
});
