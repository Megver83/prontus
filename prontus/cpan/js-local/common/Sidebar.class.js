var Sidebar = {
    init: function () {
        var menu_items = $('.menu-prontus a');
        var temp = window.location.href.split('?')[0].split('/');
        var current_cgi = temp[temp.length - 1 ];
        for (var i=0; i < menu_items.length; i++) {
            if (menu_items[i].href.split('#').length > 1) {
                continue;
            }
            temp = menu_items[i].href.split('?')[0].split('/');
            var link_cgi = temp[temp.length - 1 ];
            // console.log(menu_items);
            if (current_cgi != 'prontus_admin_plugins.cgi') {
                if (current_cgi === link_cgi) {
                    $(menu_items[i]).parent().addClass('active')
                    $(menu_items[i]).parents('.list-items').addClass('in');
                    $(menu_items[i]).parents('.list-items').prev('.menu-heading').find('a').removeClass('collapsed');
                }
            } else if (menu_items[i].href.split('?')[1] == window.location.href.split('?')[1]) {
                $(menu_items[i]).parent().addClass('active')
                $(menu_items[i]).parents('.list-items').addClass('in');
                $(menu_items[i]).parents('.list-items').prev('.menu-heading').find('a').removeClass('collapsed');
            }
        }
    }
}

$(document).ready(function () {
    Sidebar.init();
});
