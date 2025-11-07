(function (window) {
    var defaultConfig = {
        contentId: 'prontusAudioPlayer1',  // Id del Div que contiene el player.
        player: {
            imageFolder: '/prontus/cpan/prontusAudioPlayer/imag/', //ruta de la carpeta con las imagenes de prontusAudioPlayer
            autoPlay: false,    //habilita la reproducción automática
            volume: 100,    //volumen inicial del player
            seek: 10,   //tiempo en segundo para los saltos relativos
        },
    };
    window.prontusAudioPlayerDefaultConfig = defaultConfig;
})(window);
