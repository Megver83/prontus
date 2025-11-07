var EventosPurge = {
    init: function() {
        $('#purge_cache_button').on('click', function() {
            Cfgedit.cloudFlarePurgeAll();
            return false;
        });

        $('#purge_files_button').on('click', function() {
            Cfgedit.cloudFlarePurgeFiles();
            return false;
        });
    }
};

$(document).ready(function () {
    EventosPurge.init();
});
