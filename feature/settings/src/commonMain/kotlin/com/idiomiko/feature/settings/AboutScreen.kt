package com.idiomiko.feature.settings

import com.idiomiko.core.ui.components.LocalPictures
import com.idiomiko.core.ui.components.LinkText
import com.idiomiko.core.domain.courses.PictureCredit
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.runtime.getValue
import androidx.compose.runtime.collectAsState
import androidx.compose.foundation.clickable
import com.idiomiko.core.ui.components.PageColumn
import com.idiomiko.core.ui.components.ScrollColumn
import com.idiomiko.core.ui.i18n.tr
import com.idiomiko.core.ui.components.ScreenTitle
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.rememberScrollState
import com.idiomiko.core.ui.components.AppTopBar
import com.idiomiko.core.ui.components.BRAND_NAME
import com.idiomiko.core.ui.components.versionLabel
import com.idiomiko.core.ui.components.LocalWindowWidth
import com.idiomiko.core.ui.components.NavSection
import com.idiomiko.core.ui.navigation.Route
import com.idiomiko.core.ui.theme.AppSpacing

@Composable
fun AboutScreen(onNavigate: (Route) -> Unit, onBack: () -> Unit = { onNavigate(Route.Settings) }) {
    // Reached from the account menu, it stands alone: no settings sidebar beside it, a way back on a phone.
    Scaffold(topBar = { AppTopBar(title = tr("About"), onNavigate = onNavigate, onBack = onBack.takeIf { LocalWindowWidth.current.isCompact }, section = NavSection.SETTINGS) }) { padding ->
        val content: @Composable () -> Unit = {
            ScreenTitle(tr("About"))
            Text(BRAND_NAME, style = MaterialTheme.typography.headlineSmall)
            versionLabel()?.let { Text(it, modifier = Modifier.testTag("about-version"), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant) }
            Text(tr("Learn languages by reading. Import texts, select words to look them up and track what you know."), style = MaterialTheme.typography.bodyLarge)
            PolicyLinks()
            Text(tr("Credits"), style = MaterialTheme.typography.titleMedium)
            CREDITS.forEach { Text(tr(it), style = MaterialTheme.typography.bodySmall) }
            PhotoCredits()
            Text(tr("Idiomiko is a trademark. The app's code is free software under the GNU GPL, which does not grant the use of the name or the logo."), Modifier.testTag("about-trademark"), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        if (LocalWindowWidth.current.isCompact) {
            ScrollColumn(Modifier.padding(padding).fillMaxSize(), contentModifier = Modifier.padding(AppSpacing.l), verticalArrangement = Arrangement.spacedBy(AppSpacing.m)) { content() }
        } else {
            PageColumn(padding) { Column(Modifier.widthIn(max = TEXT_WIDTH), verticalArrangement = Arrangement.spacedBy(AppSpacing.m)) { content() } }
        }
    }
}

private val TEXT_WIDTH = 720.dp

/** The privacy policy and the terms, on the website, which the stores ask to be reachable from the app. */
@Composable
private fun PolicyLinks() {
    val uris = LocalUriHandler.current
    Row(horizontalArrangement = Arrangement.spacedBy(AppSpacing.l)) {
        LinkText(tr("Privacy policy"), { runCatching { uris.openUri(PRIVACY_URL) } }, Modifier.testTag("about-privacy"))
        LinkText(tr("Terms of service"), { runCatching { uris.openUri(TERMS_URL) } }, Modifier.testTag("about-terms"))
    }
}

internal const val PRIVACY_URL = "https://idiomiko.com/privacy"
internal const val TERMS_URL = "https://idiomiko.com/terms"

/** Who took the courses' photos on this device, and under which licences; each opens its source. */
@Composable
private fun PhotoCredits() {
    val pictures = LocalPictures.current ?: return
    val version by pictures.version.collectAsState()
    val credits by produceState(emptyList<PictureCredit>(), version) { value = pictures.credits() }
    if (credits.isEmpty()) return
    var shown by remember { mutableStateOf(false) }
    val uris = LocalUriHandler.current
    Text(tr("Photos in the courses: each is by its author, under the licence named with it, from Openverse and Wikimedia Commons."), style = MaterialTheme.typography.bodySmall)
    LinkText(if (shown) tr("Hide the photos' credits") else tr("Show the photos' credits ({0})", credits.size), { shown = !shown }, Modifier.testTag("photo-credits"))
    if (shown) credits.forEach { credit ->
        Text(
            tr("{0} by {1}, {2}", credit.title, credit.author, credit.license),
            Modifier.clickable { runCatching { uris.openUri(credit.sourceUrl) } },
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

/** Where the app's dictionaries, sentences, lists and recordings come from, and under which licences. */
private val CREDITS = listOf(
    "Dictionaries: Wiktionary; JMdict, JMnedict and KANJIDIC2 by the EDRDG; CC-CEDICT by MDBG; lipu Linku; and Kanjium by Uros O. All licensed CC BY-SA 4.0.",
    "Sentences and recordings: Tatoeba (CC BY 2.0 FR), the Leipzig Corpora Collection (CC BY 4.0), and Lingua Libre and Wiktionary on Wikimedia Commons.",
    "Word frequencies: wordfreq by Robyn Speer and FrequencyWords by Hermit Dave (CC BY-SA 4.0), and the Leipzig Corpora Collection.",
    "Code and tools: Yomitan, 10ten Japanese Reader and Zhongwen (GPL); Kuromoji, OpenCC, Apache PDFBox, PDFBox-Android, JavaCPP and Tesseract (Apache 2.0); Leptonica (BSD); MeCab's IPADIC.",
)
