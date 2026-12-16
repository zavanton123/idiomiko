package com.idiomiko.web

import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.InternalComposeApi
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.text.UnresolvedSymbolsRegistry
import androidx.compose.ui.text.platform.WebUnresolvedSymbolsRegistry
import androidx.compose.ui.window.ComposeViewport
import com.idiomiko.App
import com.idiomiko.core.domain.settings.SettingsRepository
import com.idiomiko.core.ui.theme.AppThemes
import com.idiomiko.core.ui.theme.MissingGlyphRetry
import com.idiomiko.di.initKoin
import org.koin.mp.KoinPlatform

@OptIn(ExperimentalComposeUiApi::class)
fun main() {
    initKoin()
    val settingsRepository = KoinPlatform.getKoin().get<SettingsRepository>()
    ComposeViewport(viewportContainerId = "composeTarget") {
        App()
        RetryMissingGlyphs()
        LaunchedEffect(Unit) {
            // The page's loader stays until the app's first frame is on screen, so nothing blank shows in between.
            withFrameNanos {}
            withFrameNanos {}
            hidePageLoader()
        }
        val settings by settingsRepository.settings.collectAsState()
        LaunchedEffect(settings.themeId) {
            val theme = AppThemes.byId(settings.themeId)
            saveLoaderColors(theme.pageBackground.hex(), theme.pageText.hex())
        }
    }
}

/** Joins [MissingGlyphRetry] to the list Compose keeps of the characters without a font. */
@OptIn(InternalComposeApi::class)
@Composable
private fun RetryMissingGlyphs() {
    val scope = rememberCoroutineScope()
    DisposableEffect(scope) {
        val retry = MissingGlyphRetry(scope) { WebUnresolvedSymbolsRegistry.onNewFontInstalled() }
        // The registry holds its listeners weakly; onDispose keeps this one alive.
        val listener = object : UnresolvedSymbolsRegistry.Listener {
            override fun onUnresolvedCodepoints(codepoints: Set<Int>) = retry.onMissing(codepoints)
            override fun onNewFontInstalled() = retry.onFontInstalled()
        }
        WebUnresolvedSymbolsRegistry.addListener(listener)
        onDispose { WebUnresolvedSymbolsRegistry.removeListener(listener) }
    }
}

private fun Color.hex(): String = "#" + (toArgb() and 0xFFFFFF).toString(16).padStart(6, '0')

/** Fades out index.html's loader and removes it; the page's script policy allows no inline script, so this does it. */
private fun hidePageLoader(): Unit = js("""{
    const loader = document.getElementById('loader');
    if (loader) { loader.classList.add('done'); setTimeout(() => loader.remove(), 300); }
}""")

/** Remembers the theme's colours for loader.js, which paints the next visit's loader in them. */
private fun saveLoaderColors(background: String, text: String): Unit = js("""{
    try { localStorage.setItem('idiomiko.loader', JSON.stringify({ background: background, text: text })); } catch (e) {}
}""")
