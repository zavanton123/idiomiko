// Paints the page's loader in the theme the app last ran with (Main.kt saves its colours), before the page is first drawn.
try {
    var colors = JSON.parse(localStorage.getItem('idiomiko.loader') || 'null');
    if (colors) {
        document.documentElement.style.setProperty('--loader-background', colors.background);
        document.documentElement.style.setProperty('--loader-text', colors.text);
    }
} catch (e) {}
