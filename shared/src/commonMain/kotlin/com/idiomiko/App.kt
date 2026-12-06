package com.idiomiko

import com.idiomiko.core.domain.books.BookCovers
import com.idiomiko.core.ui.components.LocalBookCovers
import com.idiomiko.core.domain.courses.PictureService
import com.idiomiko.core.ui.components.LocalPictures
import com.idiomiko.core.ui.components.appVersion
import com.idiomiko.core.domain.analytics.AppBuild
import com.idiomiko.core.domain.analytics.Analytics
import com.idiomiko.core.ui.navigation.LocalAnalytics
import kotlin.time.Duration.Companion.seconds
import com.idiomiko.core.domain.flashcards.PersonalScheduling
import kotlin.coroutines.cancellation.CancellationException
import kotlinx.coroutines.delay
import com.idiomiko.core.ui.components.LocalTitleBarInset
import com.idiomiko.core.ui.components.LocalLearnedScript
import com.idiomiko.core.domain.flashcards.FlashcardService
import com.idiomiko.core.ui.components.LocalFlashcardsDue
import com.idiomiko.core.ui.components.LocalVideosEnabled
import com.idiomiko.core.ui.media.videoSupported
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.idiomiko.bootstrap.AppBootstrapViewModel
import com.idiomiko.bootstrap.BootstrapState
import com.idiomiko.core.domain.settings.SettingsRepository
import com.idiomiko.core.domain.language.LanguageCodes
import com.idiomiko.core.domain.repository.LanguageRepository
import com.idiomiko.core.domain.service.ChineseScriptService
import com.idiomiko.core.domain.service.LearningLanguageService
import com.idiomiko.core.ui.components.LearningLanguageState
import com.idiomiko.core.ui.components.LocalLearningLanguage
import com.idiomiko.core.ui.components.LocalPreparing
import com.idiomiko.core.ui.components.TargetLanguageDialog
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.mutableIntStateOf
import com.idiomiko.feature.settings.AppUpdateBanner
import com.idiomiko.core.domain.service.LanguageAssets
import androidx.compose.runtime.setValue
import com.idiomiko.core.domain.frequency.VocabularyLevelService
import com.idiomiko.core.domain.frequency.WordFrequencyService
import com.idiomiko.feature.frequency.VocabularyLevelPrompt
import com.idiomiko.feature.languages.FirstRunLanguagesDialog
import kotlinx.coroutines.launch
import com.idiomiko.core.ui.i18n.UiLanguage
import com.idiomiko.core.ui.i18n.tr
import com.idiomiko.core.ui.components.ProvideWindowWidth
import com.idiomiko.core.ui.theme.AppThemes
import com.idiomiko.core.ui.theme.LocalThemePreview
import com.idiomiko.core.ui.theme.LocalOwnFonts
import com.idiomiko.core.domain.fonts.OwnFontRepository
import com.idiomiko.core.ui.theme.IdiomikoTheme
import com.idiomiko.navigation.AppNavHost
import org.koin.compose.KoinContext
import org.koin.compose.koinInject
import org.koin.compose.viewmodel.koinViewModel
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import com.idiomiko.core.ui.theme.AppSpacing
import com.idiomiko.core.domain.flashcards.SentenceTranslations
import com.idiomiko.feature.home.StartupSkeleton

/**
 * Gives every screen's top bar the choice of the language being learned, and picks a language
 * again whenever the chosen one is gone. While none is chosen (first start, a deleted language or
 * a reset database), the user has to choose one before going on. Choosing the first language, or
 * the native one, then asks for the languages meanings and the interface are shown in. Choosing another
 * language opens its courses ([onChosen]) and asks for its vocabulary level when it was never given
 * one; what the language needs is downloaded in the background meanwhile ([LanguageAssets]).
 */
@Composable
private fun ProvideLearningLanguage(currentId: Long, onChosen: () -> Unit, content: @Composable () -> Unit) {
    val languages by koinInject<LanguageRepository>().observeAll().collectAsStateWithLifecycle(emptyList())
    val learning = koinInject<LearningLanguageService>()
    val levels = koinInject<VocabularyLevelService>()
    val settings = koinInject<SettingsRepository>()
    val native by remember(settings) { settings.settings.map { it.nativeLanguage }.distinctUntilChanged() }.collectAsStateWithLifecycle(null)
    val frequency = koinInject<WordFrequencyService>()
    val knownWords by remember(frequency, currentId) { frequency.observeKnownWords(currentId) }.collectAsStateWithLifecycle(null)
    val mine by remember(learning) { learning.observeMine() }.collectAsStateWithLifecycle(emptyList())
    LaunchedEffect(learning) { learning.fillMine() }
    // Only the current language is counted live: each count holds its language's frequency list in
    // memory, which for every language at once runs a phone out of memory.
    LaunchedEffect(currentId, knownWords) { knownWords?.let { learning.rememberKnownWords(currentId, it) } }
    val wordCounts by remember(learning) { learning.observeKnownWordCounts() }.collectAsStateWithLifecycle(emptyMap())
    val scope = rememberCoroutineScope()
    val chineseScripts = koinInject<ChineseScriptService>()
    // The language just chosen, asked for its vocabulary level first.
    var askLevelFor by remember { mutableStateOf<Long?>(null) }
    // The first language, or the native one, just chosen: the meanings and interface languages are asked for before its level.
    var askLanguagesFor by remember { mutableStateOf<Long?>(null) }
    // What the language being learned needs is fetched in the background, at start and whenever another is chosen.
    val assets = koinInject<LanguageAssets>()
    LaunchedEffect(assets, currentId) { assets.ensure(currentId) }
    val preparing by assets.preparing.collectAsStateWithLifecycle()
    LaunchedEffect(currentId, languages) {
        if (languages.isNotEmpty() && languages.none { it.id == currentId }) learning.ensure(pickUnchosen = false)
    }
    // Meanings in the language being learned are asked for again, however they came to match: the
    // meanings language is synced from the account, the language being learned is this device's own.
    LaunchedEffect(currentId, native, languages) {
        val learned = languages.firstOrNull { it.id == currentId } ?: return@LaunchedEffect
        if (native != null && LanguageCodes.codeFor(learned.name) == native && askLanguagesFor == null) askLanguagesFor = currentId
    }
    val state = remember(languages, currentId, native, knownWords, mine, wordCounts) {
        suspend fun choose(id: Long) {
            // The first language, or the native one, asks for the meanings and interface languages again.
            val askLanguages = currentId == 0L || languages.firstOrNull { it.id == id }?.let(learning::isNative) == true
            if (!learning.select(id) || id == currentId) return
            onChosen()
            if (askLanguages) askLanguagesFor = id else if (levels.needsLevel(id)) askLevelFor = id
        }
        LearningLanguageState(
            languages.sortedBy { it.name }.map { it.id to it.name }, currentId, knownWords = knownWords,
            // Mandarin is offered in simplified and in traditional characters, one language with the same words.
            scripts = languages.filter { it.parserType == "mandarin" }.associate { it.id to it.chineseScript },
            onSelectScript = { id, script ->
                scope.launch {
                    val language = languages.firstOrNull { it.id == id } ?: return@launch
                    if (language.chineseScript != script) chineseScripts.setScript(id, script)
                    choose(id)
                }
            },
            mine = mine,
            wordCounts = wordCounts,
        ) { id -> scope.launch { choose(id) } }
    }
    val script = languages.firstOrNull { it.id == currentId }?.chineseScript
    CompositionLocalProvider(LocalLearningLanguage provides state, LocalLearnedScript provides script, LocalPreparing provides preparing) {
        content()
        if (currentId == 0L && languages.isNotEmpty()) TargetLanguageDialog(state)
        askLanguagesFor?.let { id ->
            FirstRunLanguagesDialog(onDone = {
                askLanguagesFor = null
                scope.launch { if (levels.needsLevel(id)) askLevelFor = id }
            })
        }
        VocabularyLevelPrompt(askLevelFor, onClosed = { askLevelFor = null })
    }
}

/**
 * @param titleBarInset height of a transparent native title bar the content extends under
 *   (macOS desktop); painted in the app bar colour so it matches the theme.
 */
@Composable
fun App(titleBarInset: Dp = 0.dp) {
    KoinContext {
        val settingsRepository = koinInject<SettingsRepository>()
        val settings by settingsRepository.settings.collectAsStateWithLifecycle()
        // Counts the languages chosen, so the navigation goes to Courses after each one.
        var openHome by remember { mutableIntStateOf(0) }
        // Set during composition, so the first frame is already in the chosen language.
        UiLanguage.set(settings.uiLanguage)
        // A theme looked at in the theme list shows over the chosen one, until the choice is made or the list closes.
        var previewThemeId by remember { mutableStateOf<String?>(null) }
        LaunchedEffect(settings.themeId) { previewThemeId = null }
        // The cards' sentences still without a translation get one, a sentence at a time, while the app runs.
        val sentenceTranslations = koinInject<SentenceTranslations>()
        LaunchedEffect(sentenceTranslations) { sentenceTranslations.fillMissing() }
        // Each language's scheduling is trained again on its answers once enough new ones have come in.
        val personalScheduling = koinInject<PersonalScheduling>()
        val languageRepository = koinInject<LanguageRepository>()
        LaunchedEffect(personalScheduling) {
            delay(PERSONAL_SCHEDULING_DELAY)
            runCatching { personalScheduling.optimizeWhereDue(languageRepository.getAll().map { it.id }) }
                .onFailure { if (it is CancellationException) throw it }
        }
        IdiomikoTheme(AppThemes.byId(previewThemeId ?: settings.themeId), learningLevels = settings.showLearningLevels) {
            // Text takes the background's content colour from here, as a Surface would provide it.
            Box(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
                CompositionLocalProvider(
                    LocalContentColor provides MaterialTheme.colorScheme.onBackground, LocalTitleBarInset provides titleBarInset,
                    LocalThemePreview provides { previewThemeId = it },
                    LocalOwnFonts provides koinInject<OwnFontRepository>(),
                    LocalPictures provides koinInject<PictureService>(),
                    LocalBookCovers provides koinInject<BookCovers>(),
                ) {
                Column {
                    if (titleBarInset > 0.dp) {
                        Box(Modifier.fillMaxWidth().height(titleBarInset).background(MaterialTheme.colorScheme.surfaceVariant))
                    }
                    ProvideWindowWidth {
                    val bootstrap = koinViewModel<AppBootstrapViewModel>()
                    val state by bootstrap.state.collectAsStateWithLifecycle()
                    when (val s = state) {
                        BootstrapState.Loading -> StartupSkeleton()
                        is BootstrapState.Failed -> Box(Modifier.fillMaxSize().padding(AppSpacing.xxl), contentAlignment = Alignment.Center) {
                            Text(tr("Could not start: {0}", s.message), color = MaterialTheme.colorScheme.error)
                        }
                        BootstrapState.Ready -> ProvideLearningLanguage(settings.currentLanguageId, onChosen = { openHome++ }) {
                            val flashcards = koinInject<FlashcardService>()
                            val due by remember(flashcards) { flashcards.observeDueCount() }.collectAsStateWithLifecycle(0)
                            // Some platforms tell the version to the screens only; the usage counts name it.
                            koinInject<AppBuild>().version = appVersion() ?: "dev"
                            CompositionLocalProvider(
                                LocalFlashcardsDue provides due,
                                LocalAnalytics provides koinInject<Analytics>(),
                                LocalVideosEnabled provides (videoSupported && settings.experimentalVideos),
                            ) {
                                Column {
                                    AppUpdateBanner()
                                    Box(Modifier.weight(1f)) { AppNavHost(openHome) }
                                }
                            }
                        }
                    }
                    }
                }
                }
            }
        }
    }
}

/** How long after the app opens its languages' scheduling is looked at, so training never slows the start. */
private val PERSONAL_SCHEDULING_DELAY = 30.seconds
