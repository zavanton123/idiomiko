package com.idiomiko.feature.reading

import androidx.compose.foundation.focusable
import androidx.compose.foundation.layout.Box
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.toAwtImage
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.input.key.key
import androidx.compose.ui.input.key.onKeyEvent
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsFocused
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.assertTextContains
import androidx.compose.ui.test.assertTextEquals
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.click
import androidx.compose.ui.test.getBoundsInRoot
import androidx.compose.ui.test.hasAnyAncestor
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.isRoot
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.width
import androidx.compose.ui.test.onAllNodesWithContentDescription
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onLast
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performKeyInput
import androidx.compose.ui.test.performMouseInput
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performSemanticsAction
import androidx.compose.ui.test.performTextClearance
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.pressKey
import androidx.compose.ui.text.TextLayoutResult
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.height
import com.idiomiko.core.data.db.DatabaseDriverFactory
import com.idiomiko.core.data.db.DatabaseProvider
import com.idiomiko.core.data.export.AnkiPackagerImpl
import com.idiomiko.core.data.network.KtorRecordingFetcher
import com.idiomiko.core.data.network.createHttpClient
import com.idiomiko.core.data.repository.BookRepositoryImpl
import com.idiomiko.core.data.repository.LanguageRepositoryImpl
import com.idiomiko.core.data.repository.TermRepositoryImpl
import com.idiomiko.core.data.repository.WordsReadRepositoryImpl
import com.idiomiko.core.data.settings.SettingsRepositoryImpl
import com.idiomiko.core.domain.courses.Course
import com.idiomiko.core.domain.courses.CourseLevel
import com.idiomiko.core.domain.courses.Lesson
import com.idiomiko.core.domain.courses.LessonQuestion
import com.idiomiko.core.domain.courses.LessonReading
import com.idiomiko.core.domain.dictionary.DictionaryEntry
import com.idiomiko.core.domain.dictionary.DictionaryId
import com.idiomiko.core.domain.dictionary.DictionaryPack
import com.idiomiko.core.domain.dictionary.DictionaryPackStore
import com.idiomiko.core.domain.dictionary.OfflineDictionary
import com.idiomiko.core.domain.export.AnkiAddResult
import com.idiomiko.core.domain.export.AnkiCollection
import com.idiomiko.core.domain.export.AnkiConnection
import com.idiomiko.core.domain.export.AnkiExportService
import com.idiomiko.core.domain.model.BookDraft
import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.model.ReadingStage
import com.idiomiko.core.domain.model.TermStatus
import com.idiomiko.core.domain.repository.DictionaryRepository
import com.idiomiko.core.domain.service.BookService
import com.idiomiko.core.domain.service.BookStatsService
import com.idiomiko.core.domain.service.DictionaryService
import com.idiomiko.core.domain.service.ExampleRecordings
import com.idiomiko.core.domain.service.ExampleSearchQuery
import com.idiomiko.core.domain.service.ExampleSearchResult
import com.idiomiko.core.domain.service.ExampleSentence
import com.idiomiko.core.domain.service.ExampleSentencesProvider
import com.idiomiko.core.domain.service.LocalSpeech
import com.idiomiko.core.domain.service.LocalSpeechEngine
import com.idiomiko.core.domain.service.LocalTranslation
import com.idiomiko.core.domain.service.MemorySpeechAudioCache
import com.idiomiko.core.domain.service.ReadingService
import com.idiomiko.core.domain.service.SentenceAudio
import com.idiomiko.core.domain.service.SentenceTranslation
import com.idiomiko.core.domain.service.SentenceTranslator
import com.idiomiko.core.domain.service.SpeechEngine
import com.idiomiko.core.domain.service.SpeechPackage
import com.idiomiko.core.domain.service.SpeechVoice
import com.idiomiko.core.domain.service.TermPopupBuilder
import com.idiomiko.core.domain.service.TermService
import com.idiomiko.core.domain.service.TermTranslationProvider
import com.idiomiko.core.domain.service.WordTranslationService
import com.idiomiko.core.domain.settings.SettingsRepository
import com.idiomiko.core.domain.settings.UserSettings
import com.idiomiko.core.ui.components.LocalWindowWidth
import com.idiomiko.core.ui.components.STATUS_BAR_TAG
import com.idiomiko.core.ui.components.WindowWidth
import com.idiomiko.core.ui.navigation.LocalFlashcardsDialog
import com.idiomiko.core.ui.navigation.LocalStageCheck
import com.idiomiko.core.ui.theme.AppSpacing
import com.idiomiko.feature.terms.examples.ExamplesSearchViewModel
import com.idiomiko.feature.terms.form.TermFormKey
import com.idiomiko.feature.terms.form.TermFormViewModel
import com.russhwolf.settings.MapSettings
import java.io.File
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import kotlinx.coroutines.withTimeout
import org.junit.After
import org.junit.Rule
import org.koin.core.context.startKoin
import org.koin.core.context.stopKoin
import org.koin.core.module.dsl.viewModel
import org.koin.dsl.module

class ReadingHoverTest {

    @get:Rule
    val rule = createComposeRule()

    private lateinit var settings: SettingsRepositoryImpl
    private lateinit var termRepository: TermRepositoryImpl
    private lateinit var termService: TermService
    private lateinit var provider: DatabaseProvider
    private var languageId = 0L

    /** The reader's prepared sentence audio, shared with the screen's speaker through Koin. */
    private lateinit var sentenceAudio: SentenceAudio
    private lateinit var languageRepository: LanguageRepositoryImpl
    private lateinit var examplesProvider: ExampleSentencesProvider

    /** What the term pane needs when a click opens it on the real screen. */
    private lateinit var termPane: org.koin.core.module.Module

    /** The practice setup dialog's view model, on this reader's book. */
    private lateinit var practicePane: org.koin.core.module.Module

    @After
    fun tearDown() {
        Dispatchers.resetMain()
        stopKoin()
    }

    /** [mainIsDefault] swaps the UI thread for a pool, for tests that never draw the screen. */
    private suspend fun reader(
        mainIsDefault: Boolean = true,
        speech: LocalSpeech = LocalSpeech(emptyList()),
        pages: Int = 1,
        translation: String? = null,
        lesson: LessonReading? = null,
        /** The term pane's example sentences; none by default. */
        examples: ExampleSentencesProvider? = null,
        /** The term pane's online translation suggestion for a word. */
        suggest: suspend (String) -> String? = { "<$it>" },
        /** How the book's paragraphs (one per [pages]) are cut into pages: one each by default. */
        wordsPerPage: Int = 5,
        language: Language = Language(name = "Portuguese"),
        paragraph: String = "O lobo dorme na floresta.",
        /** A running Anki the text's words can be sent to; without one the reader offers no Anki export. */
        anki: AnkiConnection? = null,
        /** The text of a course's lesson, opened from the summary of the one before. */
        openLesson: suspend (String, String) -> Long? = { _, _ -> null },
        /** The pages whose practice was finished; without it the quiz can be checked at once. */
        completions: com.idiomiko.core.domain.practice.PracticeCompletions? = null,
    ): ReadingViewModel {
        if (mainIsDefault) Dispatchers.setMain(Dispatchers.Default)
        val provider = DatabaseProvider(DatabaseDriverFactory(File.createTempFile("idiomiko-hover", ".db").also { it.delete() })).also { this.provider = it }
        val languages = LanguageRepositoryImpl(provider).also { languageRepository = it }
        val books = BookRepositoryImpl(provider)
        val terms = TermRepositoryImpl(provider)
        termRepository = terms
        settings = SettingsRepositoryImpl(MapSettings())
        val termService = TermService(terms, languages).also { this.termService = it }
        val readingService = ReadingService(books, languages, terms, WordsReadRepositoryImpl(provider), termService)
        val bookService = BookService(books, languages)
        languageId = languages.save(language)
        val bookId = bookService.create(BookDraft(languageId = languageId, title = "T", text = List(pages) { paragraph }.joinToString("\n\n"), wordsPerPage = wordsPerPage))
        val engine = object : TermTranslationProvider {
            override val name = "Fake"
            override suspend fun suggestTranslation(text: String, language: Language): String? = suggest(text)
        }
        val offline = object : OfflineDictionary {
            override suspend fun isAvailable(dictionary: DictionaryId) = false
            override suspend fun lookup(dictionary: DictionaryId, text: String) = error("not installed")
        }
        val words = WordTranslationService(terms, offline, engine, settings)
        val noExamples = object : ExampleSentencesProvider {
            override suspend fun search(query: ExampleSearchQuery) = ExampleSearchResult.EMPTY
            override suspend fun nextPage(nextPage: String, targetLanguage: String) = ExampleSearchResult.EMPTY
        }
        examplesProvider = examples ?: noExamples
        termPane = module {
            single { words }
            single { ExampleRecordings(KtorRecordingFetcher(createHttpClient()), MemorySpeechAudioCache()) }
            viewModel { (key: TermFormKey) ->
                val noPacks = object : DictionaryPackStore {
                    override suspend fun installedSize(pack: DictionaryPack): Long? = null
                    override suspend fun install(pack: DictionaryPack, onProgress: (Float?) -> Unit) = error("offline")
                    override suspend fun remove(pack: DictionaryPack) {}
                }
                val noEntries = object : DictionaryRepository {
                    override suspend fun isAvailable(dictionary: DictionaryId) = false
                    override suspend fun entries(dictionary: DictionaryId, wordLc: String) = emptyList<DictionaryEntry>()
                    override suspend fun lemmas(dictionary: DictionaryId, formLc: String) = emptyList<String>()
                    override suspend fun close(dictionary: DictionaryId) {}
                }
                val dictionaries = DictionaryService(noPacks, noEntries)
                TermFormViewModel(key, termService, terms, languages, settings, engine, examplesProvider, dictionaries, dictionaries)
            }
            viewModel { (id: Long, text: String) -> ExamplesSearchViewModel(id, text, languageRepository, settings, examplesProvider) }
        }
        sentenceAudio = SentenceAudio(speech, settings, MemorySpeechAudioCache())
        practicePane = module {
            viewModel { (source: com.idiomiko.core.domain.practice.PracticeSource) ->
                com.idiomiko.feature.terms.list.PracticeSetupViewModel(
                    source,
                    com.idiomiko.core.domain.practice.PracticeMaterialLoader(books, languages, readingService, terms),
                    object : SentenceTranslator { override suspend fun translate(text: String, language: Language): String? = translation },
                    settings,
                )
            }
            viewModel { (source: com.idiomiko.core.domain.practice.PracticeSource, setup: com.idiomiko.core.domain.practice.PracticeSetup) ->
                val translator = object : SentenceTranslator { override suspend fun translate(text: String, language: Language): String? = translation }
                val kept = com.idiomiko.core.data.repository.PracticeExampleRepositoryImpl(provider)
                val noExamples = object : com.idiomiko.core.domain.service.ExampleSentencesProvider {
                    override suspend fun search(query: com.idiomiko.core.domain.service.ExampleSearchQuery) = com.idiomiko.core.domain.service.ExampleSearchResult.EMPTY
                    override suspend fun nextPage(nextPage: String, targetLanguage: String) = com.idiomiko.core.domain.service.ExampleSearchResult.EMPTY
                }
                com.idiomiko.feature.reading.practice.PracticeViewModel(
                    source, setup,
                    com.idiomiko.core.domain.practice.PracticeMaterialLoader(books, languages, readingService, terms),
                    com.idiomiko.core.domain.practice.PracticeExampleStore(kept, noExamples, com.idiomiko.core.domain.practice.WordForms(null, terms), terms, languages, settings, translator),
                    kept, translator,
                )
            }
        }
        val vm = ReadingViewModel(
            bookId, null, readingService, books, termService,
            TermPopupBuilder(terms, languages, readingService), BookStatsService(books, languages, settings, readingService), settings,
            object : SentenceTranslator { override suspend fun translate(text: String, language: Language): String? = translation },
            LocalTranslation(null), speech, words, sentenceAudio,
            lessonOf = { lesson },
            lessonSummaries = com.idiomiko.core.domain.courses.LessonSummaries(
                terms, com.idiomiko.core.data.repository.FlashcardRepositoryImpl(provider), com.idiomiko.core.data.repository.PracticeProgressRepositoryImpl(provider),
            ),
            openLesson = openLesson,
            practiceCompletions = completions,
            anki = anki?.let { AnkiExportService(terms, languages, offline, object : SentenceTranslator { override suspend fun translate(text: String, language: Language): String? = null }, sentenceAudio, settings, AnkiPackagerImpl()) },
            ankiConnection = anki,
        )
        withTimeout(10_000) { while (vm.state.value.items.none { it.isWord }) delay(20) }
        return vm
    }

    private fun ReadingViewModel.index(word: String) = state.value.items.indexOfFirst { it.isWord && it.renderText == word }

    /** Hovers [word] and returns the translation on the card that appears, or null. */
    private suspend fun ReadingViewModel.hoverCard(word: String): String? {
        onHover(index(word))
        delay(700)
        val card = state.value.popup?.popup?.translation
        onHover(null)
        delay(50)
        return card
    }

    @Test
    fun unsavedWordsGetACardWithALookedUpTranslation() = runBlocking {
        val vm = reader()
        assertEquals("<lobo>", vm.hoverCard("lobo"))
    }

    @Test
    fun hoverKeepsWorkingWhileAnotherWordsPaneIsOpen() = runBlocking {
        val vm = reader()
        vm.onWordClick(vm.index("lobo"), shift = false)
        delay(200)
        assertEquals(setOf(vm.index("lobo")), vm.state.value.marked)
        assertEquals("<floresta>", vm.hoverCard("floresta"))
        assertNull(vm.hoverCard("lobo"), "the word whose pane is open needs no card")
    }

    /**
     * The reading stage counts the page's unknown words; checking it marks them known, which a toast
     * confirms, and moves on to listening. Nothing under the text finishes the book: its stages do.
     */
    @Test
    fun checkingTheReadingMarksTheUnknownWordsKnown() {
        val vm = runBlocking { reader(mainIsDefault = false) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }) }
        var home = false
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = { home = true }, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("stage-badge", useUnmergedTree = true).fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("stage-badge", useUnmergedTree = true).assertTextEquals("5")
        rule.onNodeWithTag("stage-read_aloud").assertIsSelected()
        System.getenv("READING_FOOTER_SCREENSHOT")?.let { path ->
            rule.waitForIdle()
            javax.imageio.ImageIO.write(rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
        }

        // Closing the stage's note hides it for this stage only: the next stage shows its own.
        rule.onNodeWithTag("stage-note-close").performClick()
        rule.onNodeWithTag("stage-note").assertDoesNotExist()
        // Its name stays, and opens it again.
        rule.onNodeWithTag("stage-title").assertTextEquals("Read aloud").performClick()
        rule.onNodeWithTag("stage-note").assertExists()
        rule.onNodeWithTag("stage-note-close").performClick()
        rule.onNodeWithContentDescription("Check: Read aloud").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithText("5 words marked as known").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("stage-note").assertExists()
        System.getenv("READING_TOAST_SCREENSHOT")?.let { path ->
            rule.waitForIdle()
            javax.imageio.ImageIO.write(rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
        }
        assertEquals(TermStatus.WELL_KNOWN, runBlocking { termRepository.findByTextLc(languageId, "lobo") }?.status)
        rule.waitUntil(5_000) { vm.state.value.stage == ReadingStage.LISTEN }
        assertEquals(setOf(ReadingStage.READ_ALOUD), vm.state.value.stages)
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("stage-badge", useUnmergedTree = true).fetchSemanticsNodes().isEmpty() }
        rule.onNodeWithTag("stage-listen").assertIsSelected()
        rule.waitUntil(8_000) { rule.onAllNodesWithText("5 words marked as known").fetchSemanticsNodes().isEmpty() }

        assertTrue(rule.onAllNodesWithContentDescription("Finish book").fetchSemanticsNodes().isEmpty())
        assertTrue(!home)
    }

    /** On the last page, among the buttons under the text, a round button puts the text in a playlist, or makes one with it. */
    @Test
    fun theReaderPutsTheTextInAPlaylist() {
        val vm = runBlocking { reader(mainIsDefault = false, pages = 3) }
        val languages = LanguageRepositoryImpl(provider)
        val books = BookRepositoryImpl(provider)
        val courses = com.idiomiko.core.domain.courses.CourseService(books, languages, BookService(books, languages), com.idiomiko.core.data.repository.CourseRepositoryImpl(provider)) { emptyList() }
        val time = com.idiomiko.core.domain.playlists.ListeningTime(settings)
        val repository = com.idiomiko.core.data.repository.PlaylistRepositoryImpl(provider)
        val playlists = com.idiomiko.core.domain.playlists.PlaylistService(repository, courses, languages, time)
        val silent = object : com.idiomiko.core.domain.playlists.SpeechOutput {
            override fun play(wav: ByteArray, speed: Float, onDone: () -> Unit) {}
            override fun speak(text: String, languageCode: String?, rate: Float, onWord: (IntRange) -> Unit, onDone: () -> Unit) {}
            override fun pause() = false
            override fun resume() {}
            override fun stop() {}
        }
        val player = com.idiomiko.core.domain.playlists.PlaylistPlayer(
            playlists, repository, books, languages, ReadingService(books, languages, termRepository, WordsReadRepositoryImpl(provider), termService), sentenceAudio,
            LocalSpeech(emptyList()), settings, silent, time, kotlinx.coroutines.CoroutineScope(Dispatchers.Default),
        )
        val morning = runBlocking {
            settings.update { it.copy(currentLanguageId = languageId) }
            playlists.create(languageId, com.idiomiko.core.domain.playlists.PlaylistDraft("Morning Portuguese"))
        }
        val koin = startKoin {
            modules(
                module {
                    single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio }; single { player }
                    viewModel { (source: com.idiomiko.core.domain.playlists.PlaylistSource) -> com.idiomiko.feature.playlists.AddToPlaylistViewModel(source, playlists, settings) }
                    viewModel { (mode: com.idiomiko.feature.playlists.PlaylistFormMode) -> com.idiomiko.feature.playlists.PlaylistFormViewModel(mode, playlists, settings) }
                },
            )
        }
        val visited = mutableListOf<com.idiomiko.core.ui.navigation.Route>()
        // Given its Koin outright: compositions of earlier tests can leave another one as the default.
        @Suppress("DEPRECATION")
        rule.setContent {
            org.koin.compose.KoinContext(koin.koin) {
                CompositionLocalProvider(LocalWindowWidth provides WindowWidth.COMPACT) {
                    ReadingScreen(bookId = 1, initialPage = null, onNavigate = { visited += it }, onHome = {}, viewModel = vm)
                }
            }
        }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo", substring = true).fetchSemanticsNodes().isNotEmpty() }
        rule.waitForIdle()
        assertTrue(rule.onAllNodesWithTag("add-to-playlist").fetchSemanticsNodes().isEmpty(), "only the last page offers the playlist button")
        vm.goToPage(vm.state.value.pageCount)
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("add-to-playlist").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("add-to-playlist").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithText("Morning Portuguese").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("menu-playlist-$morning").performClick()
        // The menu closes and the reader's toast confirms.
        rule.waitUntil(5_000) { rule.onAllNodesWithText("Added to Morning Portuguese").fetchSemanticsNodes().isNotEmpty() }
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("add-to-playlist-menu").fetchSemanticsNodes().isEmpty() }
        assertEquals(listOf(1L), runBlocking { playlists.playlist(morning)!!.items.map { it.bookId } })
        System.getenv("READING_PLAYLIST_SCREENSHOT")?.let { path ->
            rule.waitForIdle()
            javax.imageio.ImageIO.write(rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
        }
        rule.onNodeWithTag("add-to-playlist").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("menu-new-playlist").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("menu-new-playlist").performClick()
        // A new playlist is made in a dialog over the reader, starting with the open text.
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("new-playlist-dialog").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("playlist-name").performTextInput("Evening Portuguese")
        rule.onNodeWithTag("form-save").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithText("Added to Evening Portuguese").fetchSemanticsNodes().isNotEmpty() }
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("new-playlist-dialog").fetchSemanticsNodes().isEmpty() }
        val evening = runBlocking { playlists.observePlaylists(languageId).first().single { it.name == "Evening Portuguese" } }
        assertEquals(listOf(1L), evening.items.map { it.bookId })
        assertEquals(emptyList(), visited, "the reader stays open")
    }

    /** The compact toolbar shows where the page is in the book; nothing on the page turns to another. */
    @Test
    fun theToolbarShowsThePagePosition() {
        val vm = runBlocking { reader(mainIsDefault = false, pages = 12) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }) }
        rule.setContent {
            CompositionLocalProvider(LocalWindowWidth provides WindowWidth.COMPACT) {
                ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm)
            }
        }
        val count = vm.state.value.pageCount
        assertTrue(count > 2, "the book should have several pages")
        rule.waitUntil(5_000) { rule.onAllNodesWithContentDescription("Page 1 of $count").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(1, rule.onAllNodesWithText("T").fetchSemanticsNodes().size, "a phone shows the book title only in its toolbar")
        for (label in listOf("Previous page", "Next page")) assertTrue(rule.onAllNodesWithContentDescription(label).fetchSemanticsNodes().isEmpty(), label)
        System.getenv("PAGE_PROGRESS_SCREENSHOT")?.let { path ->
            rule.waitForIdle()
            javax.imageio.ImageIO.write(rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
        }
    }

    /** A one-page text still has the compact title bar, but no page controls that cannot do anything. */
    @Test
    fun theCompactToolbarHidesThePagerForAOnePageText() {
        val vm = runBlocking { reader(mainIsDefault = false) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }) }
        rule.setContent {
            CompositionLocalProvider(LocalWindowWidth provides WindowWidth.COMPACT) {
                ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm)
            }
        }

        rule.waitUntil(5_000) { rule.onAllNodesWithText("T").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(1, vm.state.value.pageCount)
        assertEquals(1, rule.onAllNodesWithText("T").fetchSemanticsNodes().size, "the title is not repeated above the text")
        assertTrue(rule.onAllNodesWithContentDescription("Page 1 of 1").fetchSemanticsNodes().isEmpty(), "a single page has no redundant page count")
        assertTrue(rule.onAllNodesWithContentDescription("Previous page").fetchSemanticsNodes().isEmpty(), "a single page has no previous-page control")
        assertTrue(rule.onAllNodesWithContentDescription("Next page").fetchSemanticsNodes().isEmpty(), "a single page has no next-page control")
        assertEquals(1, rule.onAllNodesWithContentDescription("Reader settings").fetchSemanticsNodes().size, "the settings are in the title bar, once")
        assertTrue(rule.onAllNodesWithContentDescription("Appearance").fetchSemanticsNodes().isEmpty(), "the title bar has no appearance button")
        rule.onNodeWithContentDescription("Back").assertExists()
    }

    /** Playback, with auto-pause, stays reachable in a fixed compact action bar over the stages, with accessible touch targets. */
    @Test
    fun theCompactReaderKeepsSentencePlaybackActionsStable() {
        val vm = runBlocking { reader(mainIsDefault = false) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }) }
        rule.setContent {
            CompositionLocalProvider(LocalWindowWidth provides WindowWidth.COMPACT) {
                ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm)
            }
        }

        rule.waitUntil(5_000) { rule.onAllNodesWithContentDescription("Read the page").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithContentDescription("Previous sentence").assertIsNotEnabled()
        rule.onNodeWithContentDescription("Next sentence").assertIsEnabled()
        for (description in listOf("Previous sentence", "Read the page", "Next sentence")) {
            val control = rule.onNodeWithContentDescription(description).getBoundsInRoot()
            assertTrue(control.right - control.left >= 48.dp, "$description is at least 48dp wide")
            assertTrue(control.bottom - control.top >= 48.dp, "$description is at least 48dp tall")
        }
        assertEquals(1, vm.state.value.pageNumber, "sentence controls do not replace page navigation")
        val play = rule.onNodeWithContentDescription("Read the page").getBoundsInRoot()
        assertTrue(play.bottom <= rule.onNodeWithTag("stage-chain").getBoundsInRoot().top, "the player sits over the stages")
        val player = rule.onNodeWithTag("mobile-player").getBoundsInRoot()
        val stages = rule.onNodeWithTag("mobile-stages").getBoundsInRoot()
        assertEquals(player.bottom - player.top, stages.bottom - stages.top, "the player is as tall as the stages")
        assertTrue(rule.onAllNodesWithContentDescription("Auto-pause off").fetchSemanticsNodes().isEmpty(), "auto-pause is in the settings, not the player")
        // Retelling has only the translation: nothing to read aloud.
        vm.selectStage(ReadingStage.RETELL)
        rule.waitUntil(5_000) { rule.onAllNodesWithContentDescription("Read the page").fetchSemanticsNodes().isEmpty() }
        vm.selectStage(ReadingStage.READ_ALOUD)
        rule.waitUntil(5_000) { rule.onAllNodesWithContentDescription("Read the page").fetchSemanticsNodes().isNotEmpty() }
        System.getenv("PHONE_READER_SCREENSHOT")?.let { path ->
            rule.waitForIdle()
            javax.imageio.ImageIO.write(rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
        }
    }

    /** Turning read-aloud controls off removes playback actions without removing reader settings. */
    @Test
    fun theCompactReaderRespectsTheReadAloudPreference() {
        val vm = runBlocking {
            reader(mainIsDefault = false).also {
                settings.update { current -> current.copy(showSentencePlay = false) }
            }
        }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }) }
        rule.setContent {
            CompositionLocalProvider(LocalWindowWidth provides WindowWidth.COMPACT) {
                ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm)
            }
        }

        rule.waitUntil(5_000) { rule.onAllNodesWithContentDescription("Reader settings").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(1, rule.onAllNodesWithContentDescription("Reader settings").fetchSemanticsNodes().size, "the settings stay in the title bar with no player")
        assertTrue(rule.onAllNodesWithContentDescription("Read the page").fetchSemanticsNodes().isEmpty())
        assertTrue(rule.onAllNodesWithContentDescription("Previous sentence").fetchSemanticsNodes().isEmpty())
        assertTrue(rule.onAllNodesWithContentDescription("Next sentence").fetchSemanticsNodes().isEmpty())
        // Listening needs the player whatever the preference.
        vm.selectStage(ReadingStage.LISTEN)
        rule.waitUntil(5_000) { rule.onAllNodesWithContentDescription("Read the page").fetchSemanticsNodes().isNotEmpty() }
    }

    /**
     * A book's page is a lesson of its own: nothing on it turns to another page. Its last stage checked shows its end,
     * which goes on to the next page's lesson, the book then open at it, or back to the book's pages.
     */
    @Test
    fun aBookPageIsALessonOfItsOwn() {
        val vm = runBlocking { reader(mainIsDefault = false, pages = 3) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, vocabularyList, practicePane, termPane) }
        var pages = 0
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, onPages = { pages++ }, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("stage-chain").fetchSemanticsNodes().isNotEmpty() }
        for (label in listOf("Next page", "Previous page")) assertTrue(rule.onAllNodesWithContentDescription(label).fetchSemanticsNodes().isEmpty(), label)
        assertTrue(rule.onAllNodesWithTag("footer-previous").fetchSemanticsNodes().isEmpty())

        repeat(vm.state.value.pageStages.size) {
            val before = vm.state.value.stages.size
            rule.runOnIdle { vm.checkStage() }
            rule.waitUntil(5_000) { vm.state.value.stages.size > before }
        }
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("page-complete").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("page-complete-title").assertTextEquals("Page 1 done")
        assertEquals(1, vm.state.value.pageNumber, "the page stays until asked to go on")
        val books = BookRepositoryImpl(provider)
        assertEquals(2, runBlocking { books.getBook(1)?.currentPageId?.let { id -> books.getPages(1).indexOfFirst { it.id == id } + 1 } }, "the book goes on at the next page")
        rule.onNodeWithTag("page-complete-next").performClick()
        rule.waitUntil(5_000) { vm.state.value.pageNumber == 2 && vm.state.value.stages.isEmpty() }

        repeat(vm.state.value.pageStages.size) {
            val before = vm.state.value.stages.size
            rule.runOnIdle { vm.checkStage() }
            rule.waitUntil(5_000) { vm.state.value.stages.size > before }
        }
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("page-complete").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("page-complete-pages").performClick()
        assertEquals(1, pages)
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("page-complete").fetchSemanticsNodes().isEmpty() }
    }

    /**
     * On a page done before, checking a stage again from its dialog closes the dialog and goes on to the stage after it;
     * checking the last stage again ends the page again.
     */
    @Test
    fun checkingAStageAgainOnADonePageGoesOnToTheNext() {
        val vm = runBlocking { reader(mainIsDefault = false, pages = 3) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, vocabularyList, practicePane, termPane) }
        // A page done before, opened again.
        runBlocking {
            withTimeout(5_000) { vm.state.first { it.pageStages.isNotEmpty() } }
            repeat(vm.state.value.pageStages.size) {
                val before = vm.state.value.stages.size
                vm.checkStage()
                withTimeout(5_000) { vm.state.first { it.stages.size > before } }
            }
            vm.pageDoneSeen()
        }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, onPages = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("stage-chain").fetchSemanticsNodes().isNotEmpty() }

        rule.onNodeWithTag("stage-words").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("lesson-vocabulary-dialog").fetchSemanticsNodes().isNotEmpty() }
        rule.onNode(hasTestTag("check-stage") and hasAnyAncestor(hasTestTag("lesson-vocabulary-dialog"))).performClick()
        rule.waitUntil(5_000) { vm.state.value.stage == ReadingStage.QUIZ }
        rule.waitForIdle()
        assertTrue(rule.onAllNodesWithTag("lesson-vocabulary-dialog").fetchSemanticsNodes().isEmpty(), "the words' dialog stays closed")

        // The last stage checked again ends the page again, which stays until asked to go on.
        rule.runOnIdle { vm.selectStage(vm.state.value.pageStages.last()) }
        rule.runOnIdle { vm.checkStage() }
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("page-complete").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("page-complete-title").assertTextEquals("Page 1 done")
        assertEquals(1, vm.state.value.pageNumber)
    }

    /**
     * A lesson's sentences are translated as it opens, with translations hidden, so its reverse translation finds them
     * ready; a book's page, translated by an online service, waits for the stage.
     */
    @Test
    fun aLessonIsTranslatedAheadForItsReverseTranslation() = runBlocking {
        val course = Course("pt-mini-0100", "pt", "Em casa e com a família", "", CourseLevel.A1, "", listOf(Lesson("pt-mini-0100-01", "A casa nova", "", "O lobo dorme.")))
        val lesson = reader(translation = "The wolf sleeps.", lesson = LessonReading(course, course.lessons[0]))
        assertEquals(false, lesson.state.value.settings.showTranslations)
        withTimeout(5_000) { lesson.state.first { s -> s.translations.values.any { it is SentenceTranslation.Done } } }
        assertEquals(ReadingStage.READ_ALOUD, lesson.state.value.stage)

        val book = reader(translation = "The wolf sleeps.")
        delay(500)
        assertTrue(book.state.value.translations.isEmpty(), "nothing is asked for ahead")
    }

    /** The stage of checking the words opens the page's words, filters folded away, and a word in them opens in a dialog over the list. */
    @Test
    fun aWordInTheLessonsVocabularyOpensInADialog() {
        val course = Course("pt-mini-0100", "pt", "Em casa e com a família", "", CourseLevel.A1, "", listOf(Lesson("pt-mini-0100-01", "A casa nova", "", "O lobo dorme.")))
        val vm = runBlocking { reader(mainIsDefault = false, lesson = LessonReading(course, course.lessons[0])) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, vocabularyList, termPane) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, onCourse = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("stage-words").fetchSemanticsNodes().isNotEmpty() }
        vm.markToLearn(vm.index("lobo"))
        rule.waitUntil(5_000) { runBlocking { vm.bookPracticeCount() } > 0 }
        rule.onNodeWithTag("stage-words").performClick()
        val inList = hasText("lobo") and hasAnyAncestor(hasTestTag("lesson-vocabulary-dialog"))
        rule.waitUntil(5_000) { rule.onAllNodes(inList).fetchSemanticsNodes().isNotEmpty() }
        assertEquals(ReadingStage.WORDS, vm.state.value.stage)
        assertTrue(rule.onAllNodesWithText("Filter vocabulary").fetchSemanticsNodes().isEmpty(), "the filters start folded away")
        rule.onAllNodes(inList)[0].performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("term-dialog").fetchSemanticsNodes().isNotEmpty() }
        System.getenv("TERM_DIALOG_SCREENSHOT")?.let { path ->
            rule.waitForIdle()
            javax.imageio.ImageIO.write(rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
        }
        rule.onNode(hasText("Cancel") and hasAnyAncestor(hasTestTag("term-dialog"))).performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("term-dialog").fetchSemanticsNodes().isEmpty() }
        rule.onNodeWithTag("lesson-vocabulary-dialog").assertExists()
    }

    /** On a phone, a tap on a word of a lesson's text, its sentences each on a line, opens the word's sheet. */
    @Test
    fun aPhoneLessonsWordOpensItsSheet() {
        val course = Course("pt-mini-0100", "pt", "Em casa e com a família", "", CourseLevel.A1, "", listOf(Lesson("pt-mini-0100-01", "A casa nova", "", "O lobo dorme.")))
        val vm = runBlocking { reader(mainIsDefault = false, lesson = LessonReading(course, course.lessons[0])) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, vocabularyList, termPane) }
        rule.setContent {
            CompositionLocalProvider(LocalWindowWidth provides WindowWidth.COMPACT) {
                ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, onCourse = {}, viewModel = vm)
            }
        }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        val paragraph = rule.onNodeWithText("lobo dorme", substring = true)
        val layouts = mutableListOf<TextLayoutResult>()
        paragraph.fetchSemanticsNode().config[SemanticsActions.GetTextLayoutResult].action?.invoke(layouts)
        val text = layouts.single().layoutInput.text.text
        fun at(word: String) = layouts.single().getBoundingBox(text.indexOf(word) + 1).center + Offset(0f, 6.dp.value * rule.density.density)
        paragraph.performTouchInput { click(at("lobo")) }
        rule.waitUntil(5_000) { vm.state.value.panel != ReadingPanel.None }
        System.getenv("LESSON_TAP_SCREENSHOT")?.let { path ->
            rule.waitForIdle()
            javax.imageio.ImageIO.write(rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
        }
        assertEquals(setOf(vm.index("lobo")), vm.state.value.marked)
    }

    /**
     * Escape on a lesson keeps it open: with no word chosen it does nothing, and it never reaches
     * the window, which would take an Escape left to it as "back".
     */
    @Test
    fun escapeStaysOnTheLesson() {
        val course = Course("pt-mini-0100", "pt", "Em casa e com a família", "", CourseLevel.A1, "", listOf(Lesson("pt-mini-0100-01", "A casa nova", "", "O lobo dorme.")))
        val vm = runBlocking { reader(mainIsDefault = false, lesson = LessonReading(course, course.lessons[0])) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }) }
        var reachedWindow = false
        rule.setContent {
            Box(Modifier.onKeyEvent { if (it.key == Key.Escape) reachedWindow = true; false }) {
                ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, onCourse = {}, viewModel = vm)
            }
        }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        rule.waitForIdle()
        rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].performKeyInput { pressKey(Key.Escape) }
        rule.waitForIdle()
        assertFalse(reachedWindow, "Escape is kept by the reader")
    }

    /** Reset puts back only the open tab's settings: the other tabs keep theirs. */
    @Test
    fun resetPutsBackOnlyTheOpenTab() {
        val vm = runBlocking { reader(mainIsDefault = false) }
        runBlocking { settings.update { it.copy(showTranslations = true, readingFontScale = 1.4f, splitSentences = true) } }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithContentDescription("Reader settings").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("pane-tab-APPEARANCE").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("pane-tab-APPEARANCE").performClick()
        rule.onNodeWithTag("reset-reader").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithText("Reset appearance settings?").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("reset-confirm").performClick()
        rule.waitUntil(5_000) { settings.current.readingFontScale == UserSettings().readingFontScale }
        assertEquals(UserSettings().splitSentences, settings.current.splitSentences, "the sentence layout is the Appearance tab's")
        assertTrue(settings.current.showTranslations, "the Translation tab keeps its settings")
    }

    /**
     * On a phone the stage of checking the words shows them in the text's place, under the lesson's bar and over its
     * stages, as the lesson's vocabulary with no button floating over it; the stages' check checks it and gives the text back.
     */
    @Test
    fun aPhoneShowsALessonsVocabularyInsideTheLesson() {
        val course = Course("pt-mini-0100", "pt", "Em casa e com a família", "", CourseLevel.A1, "", listOf(Lesson("pt-mini-0100-01", "A casa nova", "", "O lobo dorme.")))
        val vm = runBlocking { reader(mainIsDefault = false, lesson = LessonReading(course, course.lessons[0])) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, vocabularyList) }
        val visited = mutableListOf<com.idiomiko.core.ui.navigation.Route>()
        rule.setContent {
            CompositionLocalProvider(LocalWindowWidth provides WindowWidth.COMPACT) {
                ReadingScreen(bookId = 1, initialPage = null, onNavigate = { visited += it }, onHome = {}, onCourse = {}, viewModel = vm)
            }
        }
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("stage-words").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("stage-words").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithText("Total terms").fetchSemanticsNodes().isNotEmpty() }
        assertTrue(rule.onAllNodesWithTag("phone-sort").fetchSemanticsNodes().isEmpty(), "the lesson's words keep the default order")
        assertTrue(rule.onAllNodesWithTag("reader-settings").fetchSemanticsNodes().isEmpty(), "no reader, so no reader settings")
        assertTrue(visited.isEmpty(), "the lesson is not left")
        rule.onNodeWithContentDescription("Back to course").assertExists()
        rule.onNodeWithTag("stage-chain").assertExists()
        assertTrue(rule.onAllNodesWithTag("phone-add-term").fetchSemanticsNodes().isEmpty(), "nothing floats over the list")
        rule.onNodeWithText("Vocabulary").assertExists()
        assertTrue(rule.onAllNodesWithContentDescription("Read the page").fetchSemanticsNodes().isEmpty(), "nothing to read aloud over the words")
        assertEquals(1, rule.onAllNodesWithTag("check-stage").fetchSemanticsNodes().size, "only the stages' check")
        System.getenv("PHONE_LESSON_WORDS_SCREENSHOT")?.let { path ->
            rule.waitForIdle()
            javax.imageio.ImageIO.write(rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
        }
        rule.onNodeWithTag("check-stage").performClick()
        rule.waitUntil(5_000) { ReadingStage.WORDS in vm.state.value.stages }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("Total terms").fetchSemanticsNodes().isEmpty() }
        rule.onNodeWithTag("reader-settings").assertExists()
    }

    /** Another stage opens at the top of the text, also when a word far down it was picked before. */
    @Test
    fun aPhoneOpensAnotherStageAtTheTopOfTheText() {
        val course = Course("pt-mini-0100", "pt", "Em casa e com a família", "", CourseLevel.A1, "", listOf(Lesson("pt-mini-0100-01", "A casa nova", "", "O lobo dorme.")))
        val long = (1..40).joinToString(" ") { "A frase número $it fala do lobo." } + " O gato chega."
        val vm = runBlocking { reader(mainIsDefault = false, lesson = LessonReading(course, course.lessons[0]), paragraph = long, wordsPerPage = 1_000, translation = "Перевод.") }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, vocabularyList, termPane) }
        rule.setContent {
            CompositionLocalProvider(LocalWindowWidth provides WindowWidth.COMPACT) {
                ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, onCourse = {}, viewModel = vm)
            }
        }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("gato chega", substring = true).fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithText("gato chega", substring = true).performScrollTo()
        rule.runOnIdle { vm.onWordClick(vm.index("gato"), shift = false) }
        rule.waitForIdle()
        rule.runOnIdle { vm.closePanel() }
        rule.waitForIdle()
        assertTrue(vm.state.value.marked.isNotEmpty())
        rule.onNodeWithTag("stage-words").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithText("Total terms").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("stage-reverse").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithText("gato chega", substring = true).fetchSemanticsNodes().isNotEmpty() }
        rule.waitForIdle()
        val top = rule.onAllNodesWithText("Reverse translation", substring = true).fetchSemanticsNodes().firstOrNull()?.positionInRoot?.y
        assertTrue(top != null && top >= 0f && top < 300f, "the stage opens at the top of the text, its note in view: $top")
        assertTrue(vm.state.value.marked.isEmpty(), "the word picked before is let go")
    }

    /** On a phone the quiz's choices, then the quiz, show in the text's place too, under the lesson's bar and over its stages. */
    @Test
    fun aPhoneShowsALessonsQuizInsideTheLesson() {
        val course = Course("pt-mini-0100", "pt", "Em casa e com a família", "", CourseLevel.A1, "", listOf(Lesson("pt-mini-0100-01", "A casa nova", "", "O lobo dorme.")))
        val vm = runBlocking { reader(mainIsDefault = false, lesson = LessonReading(course, course.lessons[0])) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, practicePane) }
        val visited = mutableListOf<com.idiomiko.core.ui.navigation.Route>()
        rule.setContent {
            CompositionLocalProvider(LocalWindowWidth provides WindowWidth.COMPACT) {
                ReadingScreen(bookId = 1, initialPage = null, onNavigate = { visited += it }, onHome = {}, onCourse = {}, viewModel = vm)
            }
        }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        vm.markToLearn(vm.index("lobo"))
        rule.waitUntil(5_000) { vm.state.value.items.any { it.renderText == "lobo" && it.status.isLearning } }
        rule.onNodeWithTag("stage-quiz").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithText("Practise 1 word").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("stage-chain").assertExists()
        rule.onNodeWithContentDescription("Back to course").assertExists()
        assertTrue(rule.onAllNodesWithTag("reader-settings").fetchSemanticsNodes().isEmpty(), "no reader, so no reader settings")
        rule.onNodeWithTag("start-practice").performClick()
        rule.waitUntil(10_000) { rule.onAllNodesWithTag("practice-question").fetchSemanticsNodes().isNotEmpty() }
        assertTrue(visited.isEmpty(), "the lesson is not left")
        rule.onNodeWithTag("stage-chain").assertExists()
        rule.onNodeWithContentDescription("Back to course").assertExists()
        assertTrue(rule.onAllNodesWithText("The words you are learning", substring = true).fetchSemanticsNodes().isEmpty(), "no line about what is practised")
        System.getenv("PHONE_LESSON_QUIZ_SCREENSHOT")?.let { path ->
            rule.waitForIdle()
            javax.imageio.ImageIO.write(rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
        }
    }

    /** The flashcards stage opens the cards of the page's words being learned over the text. */
    @Test
    fun theFlashcardsStageOpensTheLessonsCardsOverTheText() {
        val course = Course("pt-mini-0100", "pt", "Em casa e com a família", "", CourseLevel.A1, "", listOf(Lesson("pt-mini-0100-01", "A casa nova", "", "O lobo dorme.")))
        val vm = runBlocking { reader(mainIsDefault = false, lesson = LessonReading(course, course.lessons[0])) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }) }
        val visited = mutableListOf<com.idiomiko.core.ui.navigation.Route>()
        var closeCards: (() -> Unit)? = null
        var given: List<Long>? = null
        rule.setContent {
            CompositionLocalProvider(LocalFlashcardsDialog provides { cards, onClose -> closeCards = onClose; given = cards.termIds; Box(Modifier.testTag("day-flashcards")) { LocalStageCheck.current?.invoke(onClose) } }) {
                ReadingScreen(bookId = 1, initialPage = null, onNavigate = { visited += it }, onHome = {}, onCourse = {}, viewModel = vm)
            }
        }
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("stage-flashcards").fetchSemanticsNodes().isNotEmpty() }
        vm.markToLearn(vm.index("lobo"))
        rule.waitUntil(5_000) { vm.state.value.items.any { it.renderText == "lobo" && it.status.isLearning } }
        rule.onNodeWithTag("stage-flashcards").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("day-flashcards").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(ReadingStage.FLASHCARDS, vm.state.value.stage)
        assertEquals(listOfNotNull(vm.state.value.items.first { it.renderText == "lobo" }.termId), given, "only the page's word being learned")
        assertTrue(visited.isEmpty(), "the text is not left")
        closeCards!!()
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("day-flashcards").fetchSemanticsNodes().isEmpty() }
        // The green check in the dialog closes it and checks the stage, as the footer's does.
        rule.onNodeWithTag("stage-flashcards").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("day-flashcards").fetchSemanticsNodes().isNotEmpty() }
        // The stand-in dialog is drawn in the page, under its footer, so the button is pressed through its semantics.
        rule.onNode(hasTestTag("check-stage") and hasAnyAncestor(hasTestTag("day-flashcards"))).performSemanticsAction(SemanticsActions.OnClick)
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("day-flashcards").fetchSemanticsNodes().isEmpty() }
        rule.waitUntil(5_000) { ReadingStage.FLASHCARDS in vm.state.value.stages }
    }

    /** On a phone the day's flashcards show in the text's place, under the lesson's bar and over its stages, whose check finishes them. */
    @Test
    fun aPhoneShowsTheDaysFlashcardsInsideTheLesson() {
        val course = Course("pt-mini-0100", "pt", "Em casa e com a família", "", CourseLevel.A1, "", listOf(Lesson("pt-mini-0100-01", "A casa nova", "", "O lobo dorme.")))
        val vm = runBlocking { reader(mainIsDefault = false, lesson = LessonReading(course, course.lessons[0])) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }) }
        var dialogs = 0
        rule.setContent {
            CompositionLocalProvider(
                LocalWindowWidth provides WindowWidth.COMPACT,
                LocalFlashcardsDialog provides { _, _ -> dialogs++ },
                com.idiomiko.core.ui.navigation.LocalFlashcardsPanel provides { _, _ -> Box(Modifier.testTag("inline-flashcards")) },
            ) {
                ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, onCourse = {}, viewModel = vm)
            }
        }
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("stage-flashcards").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("stage-flashcards").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("inline-flashcards").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(0, dialogs, "no dialog over the lesson")
        rule.onNodeWithContentDescription("Back to course").assertExists()
        rule.onNodeWithTag("stage-chain").assertExists()
        rule.onNodeWithTag("check-stage").performClick()
        rule.waitUntil(5_000) { ReadingStage.FLASHCARDS in vm.state.value.stages }
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("inline-flashcards").fetchSemanticsNodes().isEmpty() }
    }

    /** The vocabulary list a lesson opens over the reader. */
    private val vocabularyList get() = module {
        val noDictionary = object : com.idiomiko.core.domain.dictionary.OfflineDictionary {
            override suspend fun isAvailable(dictionary: com.idiomiko.core.domain.dictionary.DictionaryId) = false
            override suspend fun lookup(dictionary: com.idiomiko.core.domain.dictionary.DictionaryId, text: String) = error("not installed")
        }
        val noTranslator = object : com.idiomiko.core.domain.service.SentenceTranslator {
            override suspend fun translate(text: String, language: Language): String? = null
        }
        val anki = com.idiomiko.core.domain.export.AnkiExportService(termRepository, languageRepository, noDictionary, noTranslator, sentenceAudio, settings, com.idiomiko.core.data.export.AnkiPackagerImpl())
        viewModel { (ids: List<Long>?) -> com.idiomiko.feature.terms.list.TermsListViewModel(ids, termRepository, languageRepository, settings, termService, anki) }
    }

    /** The quiz stage practises the page's words, after asking for the kinds of question; a lesson has no whole-text practice beside it. */
    @Test
    fun theQuizStagePractisesThePagesWords() {
        val course = Course("pt-mini-0100", "pt", "Em casa e com a família", "", CourseLevel.A1, "", listOf(Lesson("pt-mini-0100-01", "A casa nova", "", "O lobo dorme.")))
        val vm = runBlocking { reader(mainIsDefault = false, lesson = LessonReading(course, course.lessons[0])) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, practicePane) }
        val visited = mutableListOf<com.idiomiko.core.ui.navigation.Route>()
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = { visited += it }, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        vm.markToLearn(vm.index("lobo"))
        rule.waitUntil(5_000) { vm.state.value.items.any { it.renderText == "lobo" && it.status.isLearning } }
        rule.onNodeWithTag("stage-quiz").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithText("Practise 1 word").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("start-practice").performClick()
        rule.waitUntil(5_000) { visited.isNotEmpty() }
        val setup = com.idiomiko.core.domain.practice.PracticeSetup.FIRST.encode()
        assertEquals(listOf<com.idiomiko.core.ui.navigation.Route>(com.idiomiko.core.ui.navigation.Route.Practice(1, 1, setup = setup)), visited)
        assertTrue(rule.onAllNodesWithTag("practice-all").fetchSemanticsNodes().isEmpty(), "a lesson is practised through its quiz")
    }

    /** A course lesson is shown as part of its course: no word of books or the library, and no editing. */
    @Test
    fun aLessonIsShownAsPartOfItsCourse() {
        val course = Course(
            "pt-mini-0100", "pt", "Em casa e com a família", "", CourseLevel.A1, "",
            listOf(Lesson("pt-mini-0100-01", "A casa nova", "", "O lobo dorme."), Lesson("pt-mini-0100-02", "Onde está o Tom?", "", "O lobo dorme.")),
        )
        val vm = runBlocking { reader(mainIsDefault = false, lesson = LessonReading(course, course.lessons[1])) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, vocabularyList) }
        val visited = mutableListOf<com.idiomiko.core.ui.navigation.Route>()
        var back = 0
        val courses = mutableListOf<String>()
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = { visited += it }, onHome = { back++ }, onCourse = { courses += it }, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("stage-chain").fetchSemanticsNodes().isNotEmpty() }
        System.getenv("LESSON_SCREENSHOT")?.let { path ->
            rule.waitForIdle()
            javax.imageio.ImageIO.write(rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
        }
        assertTrue(rule.onAllNodesWithContentDescription("Back to library").fetchSemanticsNodes().isEmpty(), "Back to library is not shown in a lesson")
        assertTrue(rule.onAllNodesWithContentDescription("Finish book").fetchSemanticsNodes().isEmpty(), "Finish book is not shown in a lesson")
        // Every way out of a lesson leads to its course, never to the library.
        rule.onNodeWithText(course.title).performClick()
        rule.waitUntil(5_000) { courses.size == 1 }
        assertTrue(rule.onAllNodesWithContentDescription("Back to course").fetchSemanticsNodes().isEmpty(), "the breadcrumb is the way back")
        // Checking the last of its stages finishes the lesson.
        assertTrue(rule.onAllNodesWithTag("stage-questions").fetchSemanticsNodes().isEmpty(), "a lesson without questions has no stage for them")
        for (checked in 1..ReadingStage.of(hasQuestions = false).size) {
            rule.onNodeWithTag("check-stage").performClick()
            rule.waitUntil(5_000) { vm.state.value.stages.size == checked || courses.size == 2 }
            rule.waitForIdle()
            // The words' stage opens its list by itself, which is closed to go on.
            if (rule.onAllNodesWithTag("lesson-vocabulary-dialog").fetchSemanticsNodes().isNotEmpty()) {
                rule.onNodeWithTag("close-terms-dialog").performClick()
                rule.waitUntil(5_000) { rule.onAllNodesWithTag("lesson-vocabulary-dialog").fetchSemanticsNodes().isEmpty() }
            }
        }
        // The last check shows what the lesson came to; the last lesson of its course has none after it.
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("lesson-complete").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithText("Lesson complete").assertExists()
        assertTrue(rule.onAllNodesWithTag("lesson-complete-next").fetchSemanticsNodes().isEmpty(), "no lesson after the last")
        rule.onNodeWithTag("lesson-complete-course").performClick()
        rule.waitUntil(5_000) { courses.size == 2 }
        assertEquals(List(2) { course.id }, courses)
        assertEquals(0, back, "a lesson never leaves for the library")

        // The lesson's saved words open from their stage, and list over the reader.
        rule.onNodeWithTag("stage-words").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("lesson-vocabulary-dialog").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithText("Lesson vocabulary").assertExists()
        System.getenv("LESSON_VOCABULARY_SCREENSHOT")?.let { path ->
            rule.waitForIdle()
            javax.imageio.ImageIO.write(rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
        }
        assertTrue(visited.none { it is com.idiomiko.core.ui.navigation.Route.Terms }, "the reader stays under the list")
        rule.onNode(hasTestTag("check-stage") and hasAnyAncestor(hasTestTag("lesson-vocabulary-dialog"))).assertExists()
        rule.onNodeWithTag("close-terms-dialog").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("lesson-vocabulary-dialog").fetchSemanticsNodes().isEmpty() }

        // Nothing is left for the reader's tools: no editing, and the vocabulary is at the end.
        rule.onNodeWithContentDescription("Reader settings").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithText("Sentence layout").fetchSemanticsNodes().isNotEmpty() }
        for (tool in listOf("tool-edit", "tool-bookmarks", "tool-vocabulary")) {
            assertTrue(rule.onAllNodesWithTag(tool).fetchSemanticsNodes().isEmpty(), "a lesson has no $tool")
        }
        assertTrue(rule.onAllNodesWithText("Reader tools").fetchSemanticsNodes().isEmpty(), "a lesson's pane has no tools section")
    }

    /** On a narrow phone a lesson's eight stages shrink to leave the check its whole size beside them. */
    @Test
    fun aNarrowPhoneKeepsTheCheckWholeBesideEightStages() {
        val questions = listOf(LessonQuestion("Onde dorme o lobo?", "O lobo dorme na floresta."))
        val course = Course("pt-mini-0100", "pt", "Em casa", "", CourseLevel.A1, "", listOf(Lesson("pt-mini-0100-01", "A casa nova", "", "O lobo dorme na floresta.", questions = questions)))
        val vm = runBlocking { reader(mainIsDefault = false, lesson = LessonReading(course, course.lessons[0])) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, vocabularyList) }
        rule.setContent {
            CompositionLocalProvider(LocalWindowWidth provides WindowWidth.COMPACT) {
                Box(Modifier.width(360.dp).fillMaxHeight()) { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, onCourse = {}, viewModel = vm) }
            }
        }
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("stage-chain").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(8, vm.state.value.pageStages.size)
        val check = rule.onNodeWithTag("check-stage").getBoundsInRoot()
        assertEquals(44.dp, check.right - check.left, "the check keeps its size")
        assertEquals(44.dp, check.bottom - check.top)
        val last = rule.onNodeWithTag("stage-retell").getBoundsInRoot()
        assertTrue(last.right <= check.left, "the last stage ends before the check")
        assertTrue(check.right <= 360.dp, "the check is on the screen")
    }

    /**
     * The quiz cannot be checked until the page's practice reaches its result, nor the flashcards until the cards of
     * the page's words being learned are answered; a page with none of those has nothing to wait for.
     */
    @Test
    fun theQuizAndFlashcardsWaitToBeDone() {
        val completions = com.idiomiko.core.domain.practice.PracticeCompletions()
        val course = Course("pt-mini-0100", "pt", "Em casa", "", CourseLevel.A1, "", listOf(Lesson("pt-mini-0100-01", "A casa nova", "", "O lobo dorme na floresta.")))
        val vm = runBlocking { reader(mainIsDefault = false, lesson = LessonReading(course, course.lessons[0]), completions = completions) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, vocabularyList) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, onCourse = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("stage-chain").fetchSemanticsNodes().isNotEmpty() }

        // With every word known there is no quiz to take and no card to answer.
        vm.selectStage(ReadingStage.QUIZ)
        rule.waitUntil(5_000) { vm.state.value.stage == ReadingStage.QUIZ }
        rule.waitUntil(5_000) { runCatching { rule.onNodeWithTag("check-stage").assertIsEnabled() }.isSuccess }
        vm.selectStage(ReadingStage.FLASHCARDS)
        rule.waitUntil(5_000) { vm.state.value.stage == ReadingStage.FLASHCARDS }
        rule.waitUntil(5_000) { runCatching { rule.onNodeWithTag("check-stage").assertIsEnabled() }.isSuccess }
        vm.markToLearn(vm.index("lobo"))
        rule.waitUntil(5_000) { vm.state.value.items.any { it.renderText == "lobo" && it.status.isLearning } }

        vm.selectStage(ReadingStage.QUIZ)
        rule.waitUntil(5_000) { vm.state.value.stage == ReadingStage.QUIZ }
        rule.onNodeWithTag("check-stage").assertIsNotEnabled()
        completions.finished(com.idiomiko.core.domain.practice.PracticeSource.Page(vm.state.value.book!!.id, vm.state.value.pageNumber))
        rule.waitUntil(5_000) { runCatching { rule.onNodeWithTag("check-stage").assertIsEnabled() }.isSuccess }

        vm.selectStage(ReadingStage.FLASHCARDS)
        rule.waitUntil(5_000) { vm.state.value.stage == ReadingStage.FLASHCARDS }
        rule.waitUntil(5_000) { runCatching { rule.onNodeWithTag("check-stage").assertIsNotEnabled() }.isSuccess }
        vm.lessonCardsDone()
        rule.waitUntil(5_000) { runCatching { rule.onNodeWithTag("check-stage").assertIsEnabled() }.isSuccess }
    }

    /** A lesson's questions are a stage of their own: the story gives way to them, each answer blurred, and Done checks it. */
    @Test
    fun aLessonsQuestionsAreAStageOfTheirOwn() {
        val questions = listOf(LessonQuestion("Onde dorme o lobo?", "O lobo dorme na floresta."), LessonQuestion("Quem dorme?", "O lobo."))
        val course = Course("pt-mini-0100", "pt", "Em casa", "", CourseLevel.A1, "", listOf(Lesson("pt-mini-0100-01", "A casa nova", "", "O lobo dorme na floresta.", questions = questions)))
        val vm = runBlocking { reader(mainIsDefault = false, lesson = LessonReading(course, course.lessons[0])) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, vocabularyList) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, onCourse = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("stage-chain").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(ReadingStage.of(hasQuestions = true), vm.state.value.pageStages)
        assertEquals(listOf(ReadingStage.REVERSE, ReadingStage.QUESTIONS, ReadingStage.RETELL), vm.state.value.pageStages.takeLast(3), "between reverse translation and retelling")

        rule.onNodeWithTag("stage-questions").performClick()
        rule.waitUntil(5_000) { vm.state.value.stage == ReadingStage.QUESTIONS && vm.state.value.items.any { it.renderText == "Quem" } }
        assertTrue(vm.state.value.page === vm.state.value.questionsPage, "the story gives way to the questions")
        System.getenv("QUESTIONS_SCREENSHOT")?.let { path ->
            rule.waitForIdle()
            javax.imageio.ImageIO.write(rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
        }
        // The questions show; their answers are blurred, a sentence each.
        assertEquals(2, rule.onAllNodesWithContentDescription("Hidden sentence").fetchSemanticsNodes().size)
        // Their words are the reader's: one is picked as on the story.
        vm.markToLearn(vm.index("Quem"))
        rule.waitUntil(5_000) { vm.state.value.items.any { it.renderText == "Quem" && it.status.isLearning } }

        rule.onAllNodesWithText("Done").assertCountEquals(0)
        rule.onNodeWithTag("check-stage").performClick()
        rule.waitUntil(5_000) { ReadingStage.QUESTIONS in vm.state.value.stages }
        rule.waitUntil(5_000) { vm.state.value.stage == ReadingStage.RETELL }
        assertTrue(vm.state.value.page === vm.state.value.storyPage, "the next stage works on the story again")
    }

    /** Checking a lesson's last stage shows what it came to over confetti, and opens the next lesson from there. */
    @Test
    fun aFinishedLessonShowsItsSummaryAndOpensTheNext() {
        val course = Course(
            "pt-mini-0100", "pt", "Em casa e com a família", "", CourseLevel.A1, "",
            listOf(Lesson("pt-mini-0100-01", "A casa nova", "", "O lobo dorme."), Lesson("pt-mini-0100-02", "Onde está o Tom?", "", "O lobo dorme.")),
        )
        val opened = mutableListOf<String>()
        val vm = runBlocking { reader(mainIsDefault = false, lesson = LessonReading(course, course.lessons[0]), openLesson = { _, lesson -> opened += lesson; 7L }) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, vocabularyList) }
        // Every stage but the last is checked before the screen shows, so no stage's dialog opens on the way.
        val visited = mutableListOf<com.idiomiko.core.ui.navigation.Route>()
        var shown by mutableStateOf(false)
        rule.setContent { if (shown) ReadingScreen(bookId = 1, initialPage = null, onNavigate = { visited += it }, onHome = {}, onCourse = {}, viewModel = vm) }
        vm.markToLearn(vm.index("lobo"))
        rule.waitUntil(5_000) { vm.state.value.items.any { it.renderText == "lobo" && it.status.isLearning } }
        for (stage in ReadingStage.of(hasQuestions = false).dropLast(1)) {
            vm.selectStage(stage)
            vm.checkStage()
            rule.waitUntil(5_000) { stage in vm.state.value.stages }
        }
        shown = true
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("stage-chain").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(ReadingStage.RETELL, vm.state.value.stage)
        // With the clock held, the confetti is caught in flight.
        rule.mainClock.autoAdvance = false
        rule.onNodeWithTag("check-stage").performClick()
        repeat(100) { if (rule.onAllNodesWithTag("lesson-complete").fetchSemanticsNodes().isEmpty()) { Thread.sleep(20); rule.mainClock.advanceTimeByFrame() } }
        rule.mainClock.advanceTimeBy(700)
        rule.onNodeWithTag("confetti").assertExists()
        System.getenv("LESSON_COMPLETE_SCREENSHOT")?.let { path ->
            javax.imageio.ImageIO.write(rule.onAllNodes(androidx.compose.ui.test.isRoot()).onLast().captureToImage().toAwtImage(), "png", File(path))
        }
        rule.mainClock.autoAdvance = true
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("lesson-complete").fetchSemanticsNodes().isNotEmpty() }
        val summary = vm.state.value.lessonSummary!!
        // lobo is being learned, the other four words were marked known by the reading.
        assertEquals(1, summary.learning)
        assertEquals(4, summary.known)
        assertEquals(5, summary.words)
        rule.onNodeWithText("4 of 5 lesson words are now known").assertExists()
        rule.onNodeWithTag("lesson-complete-next").performClick()
        rule.waitUntil(5_000) { visited.isNotEmpty() }
        assertEquals(listOf("pt-mini-0100-02"), opened)
        assertEquals(listOf<com.idiomiko.core.ui.navigation.Route>(com.idiomiko.core.ui.navigation.Route.Read(7, 1)), visited)
        assertTrue(rule.onAllNodesWithTag("lesson-complete").fetchSemanticsNodes().isEmpty(), "the summary goes with the lesson")
    }

    /** Checking a stage opens the next one's dialog at once, the page's words here; another stage starts at the top of the text. */
    @Test
    fun theStageReachedByCheckingOpensItsDialogAtTheTop() {
        val course = Course("pt-mini-0100", "pt", "Em casa e com a família", "", CourseLevel.A1, "", listOf(Lesson("pt-mini-0100-01", "A casa nova", "", "O lobo dorme.")))
        val long = (1..40).joinToString(" ") { "O lobo número $it dorme na floresta." }
        val vm = runBlocking { reader(mainIsDefault = false, lesson = LessonReading(course, course.lessons[0]), paragraph = long, wordsPerPage = 1000) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, vocabularyList, termPane) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, onCourse = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("stage-chain").fetchSemanticsNodes().isNotEmpty() }
        vm.selectStage(ReadingStage.LISTEN)
        rule.waitUntil(5_000) { rule.onAllNodesWithContentDescription("Stage 2 of 7: Listen").fetchSemanticsNodes().isNotEmpty() }
        rule.onNode(hasText("número 40 dorme", substring = true)).performScrollTo()
        rule.waitForIdle()
        assertTrue(rule.onNodeWithTag("stage-note").fetchSemanticsNode().boundsInRoot.bottom <= 0f, "scrolled down past the stage's note")

        rule.onNodeWithTag("check-stage").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("lesson-vocabulary-dialog").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(ReadingStage.WORDS, vm.state.value.stage)
        rule.waitUntil(5_000) { rule.onNodeWithTag("stage-note").fetchSemanticsNode().boundsInRoot.top > 0f }
    }

    /** The pane sorts its settings into Appearance, Translation and Audio tabs; a layout choice is saved as it is made. */
    @Test
    fun theReaderPaneSortsItsSettingsIntoTabs() {
        val vm = runBlocking { reader(mainIsDefault = false) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithContentDescription("Reader settings").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithText("Sentence layout").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithText("Typography").assertExists()
        rule.onNodeWithText("One per line").performScrollTo().performClick()
        rule.waitUntil(5_000) { settings.current.splitSentences }
        rule.onNodeWithTag("align-left").performScrollTo().performClick()
        rule.waitUntil(5_000) { !settings.current.justifyText }

        rule.onNodeWithTag("pane-tab-TRANSLATION").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithText("Translation engine").fetchSemanticsNodes().isNotEmpty() }
        System.getenv("READER_PANE_SCREENSHOT")?.let { path ->
            rule.waitForIdle()
            javax.imageio.ImageIO.write(rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File("$path-reading.png"))
        }
        for (shown in listOf("Translations", "Show translations", "Translation layout")) {
            rule.onNodeWithText(shown).assertExists()
        }
        assertTrue(rule.onAllNodesWithText("Sentence layout").fetchSemanticsNodes().isEmpty())
        rule.onNodeWithText("Below").performScrollTo().performClick()
        rule.waitUntil(5_000) { !settings.current.sideBySideTranslations }

        rule.onNodeWithTag("pane-tab-AUDIO").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithText("Playback").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithText("Speak selected words").assertExists()
        rule.onNodeWithTag("auto-pause-setting").performScrollTo().performClick()
        rule.waitUntil(5_000) { settings.current.autoPause }
        System.getenv("READER_PANE_SCREENSHOT")?.let { path ->
            rule.waitForIdle()
            javax.imageio.ImageIO.write(rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File("$path-audio.png"))
        }
        assertTrue(rule.onAllNodesWithText("Sentence layout").fetchSemanticsNodes().isEmpty())

        rule.onNodeWithTag("pane-tab-APPEARANCE").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithText("Typography").fetchSemanticsNodes().isNotEmpty() }
        System.getenv("READER_PANE_SCREENSHOT")?.let { path ->
            rule.waitForIdle()
            javax.imageio.ImageIO.write(rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File("$path-appearance.png"))
        }
    }

    /** A long setting name, as in Russian, goes above its choices rather than being squeezed beside them. */
    @Test
    fun aLongSettingNameGoesAboveItsChoices() {
        val vm = runBlocking { reader(mainIsDefault = false) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }) }
        com.idiomiko.core.ui.i18n.UiLanguage.set("ru")
        try {
            rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
            rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
            rule.onNodeWithContentDescription("Настройки чтения").performClick()
            rule.waitUntil(5_000) { rule.onAllNodesWithText("Предложения").fetchSemanticsNodes().isNotEmpty() }
            rule.onNodeWithText("Предложения").performScrollTo()
            System.getenv("READER_PANE_SCREENSHOT")?.let { path ->
                rule.waitForIdle()
                javax.imageio.ImageIO.write(rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File("$path-ru.png"))
            }
            val title = rule.onNodeWithText("Предложения").getBoundsInRoot()
            val choice = rule.onNodeWithText("По одному в строке").getBoundsInRoot()
            assertTrue(title.height < 40.dp, "one line, not one letter per line: ${title.height}")
            assertTrue(choice.top >= title.bottom, "the choices sit below the name")
        } finally {
            com.idiomiko.core.ui.i18n.UiLanguage.set("en")
        }
    }

    /** Typography offers the reading fonts; picking one saves it and the row shows it. */
    @Test
    fun theMenuChangesTheReadingFont() {
        val vm = runBlocking { reader(mainIsDefault = false) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithContentDescription("Reader settings").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("pane-tab-APPEARANCE").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("pane-tab-APPEARANCE").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("font-choice").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("font-choice").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithText("Lora").fetchSemanticsNodes().isNotEmpty() }
        System.getenv("FONT_MENU_SCREENSHOT")?.let { path ->
            rule.waitForIdle()
            javax.imageio.ImageIO.write(rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
        }
        rule.onNodeWithText("Lora").performClick()
        rule.waitUntil(5_000) { settings.current.readingFont == "lora" }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("Lora").fetchSemanticsNodes().isNotEmpty() }
    }

    /**
     * The reader's settings are only its settings: editing is on the book's list and its pages, the page's words are a
     * stage of their own, and books have no bookmarks.
     */
    @Test
    fun theSettingsHaveNoReaderTools() {
        val vm = runBlocking { reader(mainIsDefault = false, pages = 3) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithContentDescription("Reader settings").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("pane-tab-APPEARANCE").fetchSemanticsNodes().isNotEmpty() }
        for (tool in listOf("tool-edit", "tool-bookmarks", "tool-vocabulary")) assertTrue(rule.onAllNodesWithTag(tool).fetchSemanticsNodes().isEmpty(), tool)
        for (gone in listOf("LANGUAGE TOOLS", "Translate sentence", "Translate page", "Next theme", "Hotkeys")) {
            assertTrue(rule.onAllNodesWithText(gone).fetchSemanticsNodes().isEmpty(), "$gone is not in the pane")
        }
    }

    /** A translation under its sentence starts where the sentence does, with or without the play buttons before sentences. */
    /** A click on the word the pane shows leaves the pane open; only its close button puts it away. */
    @Test
    fun clickingTheShownWordAgainKeepsThePane() = runBlocking {
        val vm = reader()
        vm.onWordClick(vm.index("lobo"), shift = false)
        delay(200)
        val panel = vm.state.value.panel
        assertTrue(panel != ReadingPanel.None)
        vm.onWordClick(vm.index("lobo"), shift = false)
        delay(200)
        assertEquals(panel, vm.state.value.panel, "the same pane, still open")
        assertEquals(setOf(vm.index("lobo")), vm.state.value.marked)
        vm.closePanel()
        delay(200)
        assertEquals(ReadingPanel.None, vm.state.value.panel)
    }

    /** A phone reaches the appearance from the player's settings, in the part-height sheet over the text. */
    @Test
    fun aPhonesSettingsReachTheAppearanceTab() {
        val vm = runBlocking { reader(mainIsDefault = false, wordsPerPage = 20, paragraph = "O lobo dorme na floresta. A noite é fria.") }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }) }
        rule.setContent {
            CompositionLocalProvider(LocalWindowWidth provides WindowWidth.COMPACT) {
                ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm)
            }
        }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithContentDescription("Reader settings").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("pane-tab-APPEARANCE").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("pane-tab-APPEARANCE").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("font-choice").fetchSemanticsNodes().isNotEmpty() }
        // The preview shows the page's first sentences in the chosen font.
        rule.onNode(hasText("lobo dorme", substring = true) and hasText("noite é fria", substring = true) and hasAnyAncestor(hasTestTag("reader-preview"))).assertExists()
        // Reading aloud, a phone sets each sentence on its own line, so there is no layout to choose.
        assertTrue(settings.current.showSentencePlay)
        assertTrue(rule.onAllNodesWithText("One per line").fetchSemanticsNodes().isEmpty())
        // Nor is there room for translations beside their sentences.
        rule.onNodeWithTag("pane-tab-TRANSLATION").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithText("Show translations").fetchSemanticsNodes().isNotEmpty() }
        assertTrue(rule.onAllNodesWithText("Translation layout").fetchSemanticsNodes().isEmpty())
    }

    /** On a phone the pane is a sheet over a live page: a tap on the text above it does not put it away. */
    @Test
    fun aPhonesTermSheetStaysOpenWhenTheTextIsTapped() {
        val vm = runBlocking { reader(mainIsDefault = false) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, termPane) }
        rule.setContent {
            androidx.compose.runtime.CompositionLocalProvider(com.idiomiko.core.ui.components.LocalWindowWidth provides com.idiomiko.core.ui.components.WindowWidth.COMPACT) {
                ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm)
            }
        }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        vm.onWordTap(vm.index("lobo"))
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("term-pane-header", useUnmergedTree = true).fetchSemanticsNodes().isNotEmpty() }
        // The page behind is dimmed, yet a touch on it above the sheet is the text's own, not the dim's.
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("term-sheet-dim").fetchSemanticsNodes().isNotEmpty() }
        val root = rule.onAllNodes(androidx.compose.ui.test.isRoot())[0]
        System.getenv("TERM_SHEET_SCREENSHOT")?.let { rule.mainClock.advanceTimeBy(1_000); rule.waitForIdle(); javax.imageio.ImageIO.write(root.captureToImage().toAwtImage(), "png", java.io.File(it)) }
        root.performTouchInput { click(Offset(width / 2f, height * 0.2f)) }
        rule.waitForIdle()
        assertTrue(vm.state.value.panel != ReadingPanel.None, "the pane stays open")
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("term-pane-header", useUnmergedTree = true).fetchSemanticsNodes().isNotEmpty() }
        // Another word shows that word in the same sheet.
        vm.onWordTap(vm.index("floresta"))
        rule.waitUntil(5_000) { vm.state.value.marked == setOf(vm.index("floresta")) && vm.state.value.panel != ReadingPanel.None }
        // The new word's form loads before its heading shows.
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("term-pane-header", useUnmergedTree = true).fetchSemanticsNodes().isNotEmpty() }
    }

    /** Turning the translation back shows it first, on the left of its blurred sentence; retelling shows the translation alone. */
    @Test
    fun theReverseStageShowsTheTranslationFirstAndTheRetellingOnlyIt() {
        val vm = runBlocking { reader(mainIsDefault = false, translation = "The wolf sleeps in the forest.") }
        runBlocking { settings.update { it.copy(showTranslations = true, sideBySideTranslations = true, showSentencePlay = false) } }
        vm.refresh()
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("The wolf sleeps in the forest.").fetchSemanticsNodes().isNotEmpty() }
        val before = rule.onNodeWithText("The wolf sleeps in the forest.").fetchSemanticsNode().boundsInRoot
        val sentenceBefore = rule.onNodeWithText("lobo dorme", substring = true).fetchSemanticsNode().boundsInRoot
        assertTrue(before.left > sentenceBefore.left, "the translation is on the right while reading")

        vm.selectStage(ReadingStage.REVERSE)
        // The translation comes first, on the left.
        rule.waitUntil(5_000) {
            val translation = rule.onNodeWithText("The wolf sleeps in the forest.").fetchSemanticsNode().boundsInRoot
            val sentence = rule.onNodeWithText("lobo dorme", substring = true).fetchSemanticsNode().boundsInRoot
            translation.right <= sentence.left
        }

        vm.selectStage(ReadingStage.RETELL)
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("translation-only").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithText("The wolf sleeps in the forest.").assertExists()
        assertTrue(rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isEmpty(), "the original is not shown at all")
    }

    @Test
    fun aTranslationUnderItsSentenceLinesUpWithIt() = translationLinesUp(playButtons = false)

    @Test
    fun aTranslationLinesUpWithItsSentenceBesideAPlayButton() = translationLinesUp(playButtons = true)

    private fun translationLinesUp(playButtons: Boolean) {
        val vm = runBlocking { reader(mainIsDefault = false, translation = "The wolf sleeps in the forest.") }
        runBlocking { settings.update { it.copy(showTranslations = true, sideBySideTranslations = false, showSentencePlay = playButtons) } }
        // The page was loaded before translations were on; loading it again translates it.
        vm.refresh()
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("The wolf sleeps in the forest.").fetchSemanticsNodes().isNotEmpty() }
        System.getenv("TRANSLATION_SCREENSHOT")?.let { path ->
            rule.waitForIdle()
            javax.imageio.ImageIO.write(rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File(path.replace(".png", "-$playButtons.png")))
        }
        val sentence = rule.onNodeWithText("lobo dorme", substring = true).fetchSemanticsNode().boundsInRoot
        val translation = rule.onNodeWithText("The wolf sleeps in the forest.").fetchSemanticsNode().boundsInRoot
        assertEquals(sentence.left, translation.left, 1f, "the translation starts under the sentence's first letter")
    }

    /** A page with no word being learned has nothing to quiz: the quiz stage says so. */
    @Test
    fun theQuizStageNeedsAWordBeingLearned() {
        val vm = runBlocking { reader(mainIsDefault = false, pages = 3) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, practicePane) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("stage-quiz").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithText("No words on this page are being learned").fetchSemanticsNodes().isNotEmpty() }
        assertTrue(rule.onAllNodesWithText("Practise 1 word").fetchSemanticsNodes().isEmpty())
    }

    /** On the last page the footer offers every word being learned in the text, after asking for the kinds of question. */
    @Test
    fun theLastPageOffersTheWholeTextsWordsWithTheKindsChosen() {
        val vm = runBlocking { reader(mainIsDefault = false, pages = 3) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, practicePane) }
        val visited = mutableListOf<com.idiomiko.core.ui.navigation.Route>()
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = { visited += it }, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        vm.markToLearn(vm.index("lobo"))
        rule.waitUntil(5_000) { vm.state.value.items.any { it.renderText == "lobo" && it.status.isLearning } }
        // Not the last page yet.
        assertTrue(rule.onAllNodesWithTag("practice-all").fetchSemanticsNodes().isEmpty())

        vm.goToPage(vm.state.value.pageCount)
        rule.waitUntil(5_000) { vm.state.value.isLastPage && vm.state.value.pageNumber > 1 && vm.state.value.items.any { it.isWord } }
        vm.markToLearn(vm.index("floresta"))
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("practice-all").fetchSemanticsNodes().isNotEmpty() }
        System.getenv("PRACTICE_ALL_SCREENSHOT")?.let { path ->
            rule.waitForIdle()
            javax.imageio.ImageIO.write(rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
        }
        rule.onNodeWithContentDescription("Practise the book's words").performScrollTo().performClick()
        // Both pages' words: lobo, and floresta from this one.
        rule.waitUntil(5_000) { rule.onAllNodesWithText("Practise 2 words").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("practice-response-TYPE").performScrollTo().performClick()
        rule.onNodeWithTag("start-practice").performClick()
        rule.waitUntil(5_000) { visited.isNotEmpty() }
        val route = visited.single() as com.idiomiko.core.ui.navigation.Route.Practice
        assertEquals(null, route.page, "the whole text")
        val asked = com.idiomiko.core.domain.practice.PracticeSetup.decode(route.setup).rotation
        assertTrue(asked.isNotEmpty() && asked.none { it.second == com.idiomiko.core.domain.practice.PracticeResponse.TYPE }, asked.toString())
    }

    /** At the end of the text the footer puts the words being learned on all its pages into Anki: here straight into a running one. */
    @Test
    fun theLastPageSendsTheTextsWordsToARunningAnki() {
        val added = mutableListOf<AnkiCollection>()
        val running = object : AnkiConnection {
            override suspend fun version() = 6
            override suspend fun add(collection: AnkiCollection): AnkiAddResult {
                added += collection
                return AnkiAddResult(collection.notes.indices.toSet(), emptySet(), emptyMap())
            }
        }
        val vm = runBlocking { reader(mainIsDefault = false, pages = 3, anki = running) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, practicePane) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        vm.markToLearn(vm.index("lobo"))
        rule.waitUntil(5_000) { vm.state.value.items.any { it.renderText == "lobo" && it.status.isLearning } }
        assertTrue(rule.onAllNodesWithTag("export-to-anki").fetchSemanticsNodes().isEmpty(), "not on the first page")

        vm.goToPage(vm.state.value.pageCount)
        rule.waitUntil(5_000) { vm.state.value.isLastPage && vm.state.value.pageNumber > 1 && vm.state.value.items.any { it.isWord } }
        vm.markToLearn(vm.index("floresta"))
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("export-to-anki").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithContentDescription("Export to Anki").performScrollTo().performClick()
        rule.waitUntil(10_000) { added.isNotEmpty() }
        // Both pages' words: lobo, and floresta from this one.
        assertEquals(2, added.single().notes.size)
        rule.waitUntil(5_000) { rule.onAllNodesWithText("Added 2 cards to Anki").fetchSemanticsNodes().isNotEmpty() }
    }

    /** Hovering the page's vocabulary bar explains it; ignored words count as known. */
    @Test
    fun hoveringTheVocabularyBarShowsTheCountsByStatus() {
        val vm = runBlocking { reader(mainIsDefault = false) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, termPane) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        fun status(word: String) = runBlocking { termRepository.findByTextLc(languageId, word)?.status }
        fun mark(word: String, expected: TermStatus) {
            vm.markToLearn(vm.index(word))
            rule.waitUntil(5_000) { status(word) == expected && vm.state.value.items[vm.index(word)].status == expected }
        }
        mark("lobo", TermStatus.NEW_1)
        mark("dorme", TermStatus.NEW_1)
        mark("dorme", TermStatus.WELL_KNOWN)
        mark("floresta", TermStatus.NEW_1)
        runBlocking { termService.setStatus(listOf(termRepository.findByTextLc(languageId, "floresta")!!.id), TermStatus.IGNORED, emptyMap()) }
        vm.refresh()
        rule.waitUntil(5_000) { vm.state.value.items[vm.index("floresta")].status == TermStatus.IGNORED }

        rule.onNodeWithTag(STATUS_BAR_TAG, useUnmergedTree = true).performMouseInput { moveTo(center) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("Vocabulary on this page", substring = false).fetchSemanticsNodes().isNotEmpty() }
        assertEquals(2, rule.onAllNodesWithText("2 words (40%)").fetchSemanticsNodes().size, "unknown: o, na; known: dorme and the ignored floresta")
        rule.onNodeWithText("1 word (20%)").assertExists()
        rule.onNodeWithText("5 words in total").assertExists()
        fun tooltipShown() = rule.onAllNodesWithText("5 words in total").fetchSemanticsNodes().isNotEmpty()
        // Longer than the 1.5 s a timed tooltip stays for; that timeout runs on real time.
        Thread.sleep(2_500)
        rule.waitForIdle()
        assertTrue(tooltipShown(), "the tooltip stays while the pointer is on the bar")
        System.getenv("STATUS_BAR_SCREENSHOT")?.let { path ->
            rule.waitForIdle()
            javax.imageio.ImageIO.write(rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
        }
        // A click elsewhere while the tooltip is up reaches its target the first time: a focusable tooltip would swallow it.
        val paragraph = rule.onNodeWithText("lobo dorme", substring = true)
        val layouts = mutableListOf<TextLayoutResult>()
        paragraph.fetchSemanticsNode().config[SemanticsActions.GetTextLayoutResult].action?.invoke(layouts)
        val box = layouts.single().getBoundingBox(layouts.single().layoutInput.text.text.indexOf("lobo") + 1)
        paragraph.performMouseInput { click(Offset(box.center.x, box.center.y + 6.dp.toPx())) }
        rule.waitUntil(5_000) { vm.index("lobo") in vm.state.value.marked }
        rule.waitUntil(5_000) { !tooltipShown() }
    }

    /** The whole screen, as the app shows it: hovering a word with the mouse brings up its card. */
    @Test
    fun theReaderScreenShowsTheCardOfTheHoveredWord() {
        val vm = runBlocking { reader(mainIsDefault = false) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        // Matched by a phrase only the page has, since the card repeats the word.
        val paragraph = rule.onNodeWithText("lobo dorme", substring = true)
        val layouts = mutableListOf<TextLayoutResult>()
        paragraph.fetchSemanticsNode().config[SemanticsActions.GetTextLayoutResult].action?.invoke(layouts)
        val layout = layouts.single()
        val text = layout.layoutInput.text.text
        val start = text.indexOf("floresta")
        val box = layout.getBoundingBox(start + 2)
        paragraph.performMouseInput { moveTo(Offset(box.center.x, box.center.y + 6.dp.toPx())) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("<floresta>").fetchSemanticsNodes().isNotEmpty() }
        val card = rule.onNodeWithText("<floresta>").fetchSemanticsNode().boundsInWindow
        val words = paragraph.fetchSemanticsNode().boundsInWindow
        assertTrue(card.bottom <= words.top + box.top + 6.dp.value * 2 + 1, "the card should sit above the word")
    }

    /**
     * Every Chinese word is the one the mouse is over, before and after a word is saved that joins
     * the characters it was read as (我 and 们 becoming 我们) and moves the words after it.
     */
    @Test
    fun theHoveredChineseWordIsTheOneUnderTheMouse() {
        val mandarin = com.idiomiko.core.domain.language.LanguageDefinitions.all.first { it.name == "Mandarin Chinese" }.language
        val vm = runBlocking { reader(mainIsDefault = false, language = mandarin, paragraph = "我们是学生。他们也是学生，我们都喜欢读书。", wordsPerPage = 100) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("我们是学生", substring = true).fetchSemanticsNodes().isNotEmpty() }
        fun check(stage: String) {
            rule.waitForIdle()
            val paragraph = rule.onNodeWithText("我们是学生", substring = true)
            val layouts = mutableListOf<TextLayoutResult>()
            paragraph.fetchSemanticsNode().config[SemanticsActions.GetTextLayoutResult].action?.invoke(layouts)
            val layout = layouts.single()
            val text = layout.layoutInput.text.text
            val items = vm.state.value.items
            var offset = 0
            val wrong = mutableListOf<String>()
            items.forEachIndexed { index, item ->
                val start = text.indexOf(item.renderText, offset).takeIf { it >= 0 } ?: return@forEachIndexed
                offset = start + item.renderText.length
                if (!item.isWord) return@forEachIndexed
                val box = layout.getBoundingBox(start)
                paragraph.performMouseInput { moveTo(Offset(box.center.x, box.center.y + 6.dp.toPx())) }
                rule.waitForIdle()
                val hovered = vm.state.value.hovered
                if (hovered != index) wrong += "${item.renderText}@$index got ${hovered?.let { items[it].renderText }}@$hovered"
            }
            paragraph.performMouseInput { moveTo(Offset(-50f, -50f)) }
            assertTrue(wrong.isEmpty(), "$stage: $wrong")
        }
        check("as read")
        runBlocking {
            termService.save(com.idiomiko.core.domain.model.TermDraft(languageId = languageId, text = "我们", originalText = "", status = TermStatus.NEW_1))
        }
        vm.refresh()
        rule.waitUntil(5_000) { vm.state.value.items.any { it.renderText == "我们" } }
        check("after saving 我们")
        // A click picks the word under it too.
        val paragraph = rule.onNodeWithText("我们是学生", substring = true)
        val layouts = mutableListOf<TextLayoutResult>()
        paragraph.fetchSemanticsNode().config[SemanticsActions.GetTextLayoutResult].action?.invoke(layouts)
        val box = layouts.single().getBoundingBox(layouts.single().layoutInput.text.text.indexOf("是"))
        paragraph.performMouseInput { click(Offset(box.center.x, box.center.y + 6.dp.toPx())) }
        rule.waitUntil(5_000) { vm.state.value.marked.isNotEmpty() }
        assertEquals("是", vm.state.value.items[vm.state.value.marked.single()].renderText)
    }

    @Test
    fun everyLetterOfAWordHoversIt() = assertEveryLetterHovers("Portuguese", "O lobo dorme na floresta e sonha com 3 coelhos.")

    /** Right to left, the far half of a word's last letter is its left half; numbers and Latin words sit among the words. */
    @Test
    fun everyLetterOfAHebrewWordHoversIt() = assertEveryLetterHovers("Hebrew", "הילד קרא 3 ספרים על Python בבית הספר.")

    @Test
    fun everyLetterOfAnArabicWordHoversIt() = assertEveryLetterHovers("Arabic", "ذهب الولد إلى المدرسة في الصباح مع 3 كتب.")

    /** The marks of a pointed text sit on the letters, so the mouse over them is over the word. */
    @Test
    fun everyLetterOfAVowelledArabicWordHoversIt() = assertEveryLetterHovers("Arabic", "ذَهَبَ الْوَلَدُ إِلَى الْمَدْرَسَةِ صَبَاحًا.")

    @Test
    fun everyLetterOfAPointedHebrewWordHoversIt() = assertEveryLetterHovers("Hebrew", "הַיֶּלֶד קָרָא סֵפֶר בַּבַּיִת.")

    /** A word ending in a vowel sign (है, पानी) ends in a letter the sign is drawn with. */
    @Test
    fun everyLetterOfAHindiWordHoversIt() = assertEveryLetterHovers("Hindi", "लड़का किताब पढ़ता है और पानी पीता है।")

    /** 𠮷 is one character of two UTF-16 units, so the word after it begins two units on. */
    @Test
    fun everyLetterOfAJapaneseWordHoversIt() = assertEveryLetterHovers("Japanese", "𠮷野家で牛丼を食べた。")

    /** The mouse anywhere across a word of [paragraph], from edge to edge, hovers that word. */
    private fun assertEveryLetterHovers(name: String, paragraph: String) {
        val language = com.idiomiko.core.domain.language.LanguageDefinitions.all.first { it.name == name }.language
        val vm = runBlocking { reader(mainIsDefault = false, language = language, paragraph = paragraph, wordsPerPage = 100) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        val opening = paragraph.substring(0, 8)
        rule.waitUntil(5_000) { rule.onAllNodesWithText(opening, substring = true).fetchSemanticsNodes().isNotEmpty() }
        rule.waitForIdle()
        val node = rule.onNodeWithText(opening, substring = true)
        val layouts = mutableListOf<TextLayoutResult>()
        node.fetchSemanticsNode().config[SemanticsActions.GetTextLayoutResult].action?.invoke(layouts)
        val layout = layouts.single()
        val text = layout.layoutInput.text.text
        val items = vm.state.value.items
        var offset = 0
        val wrong = mutableListOf<String>()
        items.forEachIndexed { index, item ->
            val start = text.indexOf(item.renderText, offset).takeIf { it >= 0 } ?: return@forEachIndexed
            offset = start + item.renderText.length
            if (!item.isWord) return@forEachIndexed
            if (layout.getLineForOffset(start) != layout.getLineForOffset(offset - 1)) return@forEachIndexed
            // From the caret before the word to the caret after it, whichever way it runs: a mark has no box of its own.
            val a = layout.getHorizontalPosition(start, usePrimaryDirection = true)
            val b = layout.getHorizontalPosition(offset, usePrimaryDirection = true)
            val left = minOf(a, b)
            val width = maxOf(a, b) - left
            val line = layout.getLineForOffset(start)
            val y = (layout.getLineTop(line) + layout.getLineBottom(line)) / 2
            for (i in 0..20) {
                val x = left + 0.5f + (width - 1f) * i / 20f
                node.performMouseInput { moveTo(Offset(x, y + 6.dp.toPx())) }
                rule.waitForIdle()
                val hovered = vm.state.value.hovered
                if (hovered != index) wrong += "${item.renderText}@${(100 * (x - left) / width).toInt()}% got ${hovered?.let { items[it].renderText }}"
            }
        }
        assertTrue(wrong.isEmpty(), wrong.toString())
    }

    /** A phrase saved as one term joins the words it was read as; the words after it are still the ones under the mouse. */
    @Test
    fun theHoveredWordIsTheOneUnderTheMouseAfterAPhraseIsSaved() {
        val vm = runBlocking { reader(mainIsDefault = false, paragraph = "O lobo dorme na floresta e o lobo sonha.", wordsPerPage = 100) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        rule.waitForIdle()
        // The reader is in use before the phrase is saved: its pointer handlers are already running.
        rule.onNodeWithText("lobo dorme", substring = true).performMouseInput { moveTo(center) }
        rule.waitForIdle()
        runBlocking { termService.save(com.idiomiko.core.domain.model.TermDraft(languageId = languageId, text = "o lobo", originalText = "", status = TermStatus.NEW_1)) }
        vm.refresh()
        rule.waitUntil(5_000) { vm.state.value.items.any { it.renderText == "O lobo" } }
        rule.waitForIdle()
        val paragraph = rule.onNodeWithText("dorme na floresta", substring = true)
        val layouts = mutableListOf<TextLayoutResult>()
        paragraph.fetchSemanticsNode().config[SemanticsActions.GetTextLayoutResult].action?.invoke(layouts)
        val layout = layouts.single()
        val text = layout.layoutInput.text.text
        val wrong = mutableListOf<String>()
        for (word in listOf("dorme", "floresta", "sonha")) {
            val box = layout.getBoundingBox(text.indexOf(word) + 1)
            paragraph.performMouseInput { moveTo(Offset(box.center.x, box.center.y + 6.dp.toPx())) }
            rule.waitForIdle()
            val hovered = vm.state.value.hovered?.let { vm.state.value.items[it].renderText }
            if (hovered != word) wrong += "$word got $hovered"
        }
        assertTrue(wrong.isEmpty(), wrong.toString())
    }

    @Test
    fun noCardDuringADragSelection() = runBlocking {
        val vm = reader()
        vm.startSelection(vm.state.value.items[vm.index("lobo")].index)
        assertNull(vm.hoverCard("floresta"))
    }

    /** The speech engine and the language's voice are chosen from drop-down menus in the Audio tab. */
    @Test
    fun theVoiceIsChosenFromADropDown() {
        val piper = object : LocalSpeechEngine {
            override val engine = SpeechEngine.PIPER
            override val displayName = "Fake Piper"
            override val description = ""
            override val packagesDescription = ""
            override val hasRuntimeSetup = false
            override val progress = MutableStateFlow<String?>(null)
            override suspend fun status() = "ready"
            override suspend fun isReady() = true
            override suspend fun setUp() = "ready"
            override suspend fun packages() = emptyList<SpeechPackage>()
            override suspend fun installPackage(id: String) {}
            override suspend fun removePackage(id: String) {}
            override suspend fun voices(languageCode: String) = listOf(SpeechVoice("cadu", "Cadu (Brazil, medium)", languageCode), SpeechVoice("faber", "Faber (Brazil, medium)", languageCode))
            override suspend fun synthesize(text: String, languageCode: String, voiceId: String?, speed: Float) = silentWav()
        }
        val vm = runBlocking { reader(mainIsDefault = false, speech = LocalSpeech(listOf(piper))) }
        runBlocking { settings.update { it.copy(speechEngine = SpeechEngine.PIPER) } }
        startKoin { modules(module { single { LocalSpeech(listOf(piper)) }; single<SettingsRepository> { settings }; single { sentenceAudio } }) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithContentDescription("Reader settings").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("pane-tab-AUDIO").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("pane-tab-AUDIO").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("voice-choice").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithTag("speech-engine-choice").assertTextContains("Piper", substring = true)
        System.getenv("VOICE_CHOICE_SCREENSHOT")?.let { path ->
            rule.waitForIdle()
            javax.imageio.ImageIO.write(rule.onAllNodes(androidx.compose.ui.test.isRoot())[1].captureToImage().toAwtImage(), "png", File(path))
        }
        rule.onNodeWithTag("voice-choice").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithText("Faber (Brazil, medium)").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithText("Faber (Brazil, medium)").performClick()
        rule.waitUntil(5_000) { settings.current.speechVoices.values.contains("faber") }
    }

    /** The pane's "View all examples" opens the examples at the first click, with speech, translations and split sentences on. */
    @Test
    fun viewAllExamplesOpensAtTheFirstClick() {
        val examples = object : ExampleSentencesProvider {
            override suspend fun search(query: ExampleSearchQuery) = ExampleSearchResult(listOf(ExampleSentence(text = "O lobo uiva.", translation = "The wolf howls.")), 762, null)
            override suspend fun nextPage(nextPage: String, targetLanguage: String) = ExampleSearchResult.EMPTY
        }
        val vm = runBlocking { reader(mainIsDefault = false, translation = "The wolf sleeps in the forest.", examples = examples) }
        val piper = object : LocalSpeechEngine {
            override val engine = SpeechEngine.PIPER
            override val displayName = "Fake Piper"
            override val description = ""
            override val packagesDescription = ""
            override val hasRuntimeSetup = false
            override val progress = MutableStateFlow<String?>(null)
            override suspend fun status() = "ready"
            override suspend fun isReady() = true
            override suspend fun setUp() = "ready"
            override suspend fun packages() = emptyList<SpeechPackage>()
            override suspend fun installPackage(id: String) {}
            override suspend fun removePackage(id: String) {}
            override suspend fun voices(languageCode: String) = emptyList<SpeechVoice>()
            override suspend fun synthesize(text: String, languageCode: String, voiceId: String?, speed: Float): ByteArray {
                delay(300)
                return silentWav()
            }
        }
        runBlocking { settings.update { it.copy(speechEngine = SpeechEngine.PIPER, showSentencePlay = true, showTranslations = true, splitSentences = true, sideBySideTranslations = true) } }
        startKoin { modules(module { single { LocalSpeech(listOf(piper)) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, termPane) }
        val visited = mutableListOf<com.idiomiko.core.ui.navigation.Route>()
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = { visited += it }, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        val paragraph = rule.onNodeWithText("lobo dorme", substring = true)
        val layouts = mutableListOf<TextLayoutResult>()
        paragraph.fetchSemanticsNode().config[SemanticsActions.GetTextLayoutResult].action?.invoke(layouts)
        val box = layouts.single().getBoundingBox(layouts.single().layoutInput.text.text.indexOf("lobo") + 1)
        paragraph.performMouseInput { click(Offset(box.center.x, box.center.y + 6.dp.toPx())) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("View all", substring = true).fetchSemanticsNodes().isNotEmpty() }

        rule.onNodeWithText("View all", substring = true).performScrollTo().performMouseInput {
            moveTo(center)
            press()
            advanceEventTime(120)
            release()
        }
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("examples-dialog").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithText("Examples for ‘lobo’").assertExists()
        assertEquals(emptyList(), visited, "examples stay over the reader")
        rule.onNodeWithTag("close-examples-dialog").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("examples-dialog").fetchSemanticsNodes().isEmpty() }
        rule.onNodeWithText("lobo dorme", substring = true).assertExists()
        rule.onNodeWithText("View all", substring = true).assertExists()
    }

    /** The examples button beside the word heading the pane opens the examples of that word. */
    @Test
    fun theHeadingsExamplesButtonOpensTheExamples() {
        val vm = runBlocking { reader(mainIsDefault = false, translation = "The wolf sleeps in the forest.") }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, termPane) }
        val visited = mutableListOf<com.idiomiko.core.ui.navigation.Route>()
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = { visited += it }, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        val paragraph = rule.onNodeWithText("lobo dorme", substring = true)
        val layouts = mutableListOf<TextLayoutResult>()
        paragraph.fetchSemanticsNode().config[SemanticsActions.GetTextLayoutResult].action?.invoke(layouts)
        val box = layouts.single().getBoundingBox(layouts.single().layoutInput.text.text.indexOf("lobo") + 1)
        paragraph.performMouseInput { click(Offset(box.center.x, box.center.y + 6.dp.toPx())) }
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("term-heading").fetchSemanticsNodes().isNotEmpty() }

        rule.onNodeWithContentDescription("Examples").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("examples-dialog").fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithText("Examples for ‘lobo’").assertExists()
        assertEquals(emptyList(), visited, "the heading opens examples without replacing the reader")
        // On a desktop window the dialog fills it but for its margin.
        val window = rule.onAllNodes(isRoot())[0].fetchSemanticsNode().size
        val dialog = rule.onNodeWithTag("examples-dialog").fetchSemanticsNode().size
        val margin = with(rule.density) { 2 * AppSpacing.l.roundToPx() } + 1
        assertTrue(dialog.width >= window.width - margin && dialog.height >= window.height - margin, "the dialog $dialog in the window $window")
        rule.onNodeWithTag("close-examples-dialog").performClick()
        rule.waitUntil(5_000) { rule.onAllNodesWithTag("examples-dialog").fetchSemanticsNodes().isEmpty() }
        rule.onNodeWithTag("term-heading").assertExists()
    }

    /** Coming back to the reader (from the examples, say) finds the page scrolled where it was left; a new page starts at its top. */
    @Test
    fun comingBackToTheReaderKeepsThePlaceOnThePage() {
        val vm = runBlocking { reader(mainIsDefault = false, pages = 80, wordsPerPage = 1_000) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, termPane) }
        // Shown and hidden through a saveable state holder, as the navigation keeps a back-stack entry's state.
        val shown = androidx.compose.runtime.mutableStateOf(true)
        rule.setContent {
            val holder = androidx.compose.runtime.saveable.rememberSaveableStateHolder()
            if (shown.value) holder.SaveableStateProvider("reader") { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().size > 10 }
        rule.onAllNodesWithText("lobo dorme", substring = true)[60].performScrollTo()
        rule.waitForIdle()
        // Positions are unclipped, so a paragraph scrolled off the top sits above the root.
        val before = rule.onAllNodesWithText("lobo dorme", substring = true)[60].fetchSemanticsNode().positionInRoot
        assertTrue(rule.onAllNodesWithText("lobo dorme", substring = true)[0].fetchSemanticsNode().positionInRoot.y < 0, "the page is scrolled down")

        shown.value = false
        rule.waitForIdle()
        shown.value = true
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().size > 10 }
        val after = rule.onAllNodesWithText("lobo dorme", substring = true)[60].fetchSemanticsNode().positionInRoot
        assertEquals(before.y, after.y, "the paragraph is where it was")
    }

    /** Back from another screen with the term pane still open (the examples are opened from it), the hotkeys work again without a click on the text first. */
    @Test
    fun hotkeysWorkAgainAfterComingBackWithThePaneOpen() {
        val vm = runBlocking { reader(mainIsDefault = false) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, termPane) }
        val shown = androidx.compose.runtime.mutableStateOf(true)
        rule.setContent {
            val holder = androidx.compose.runtime.saveable.rememberSaveableStateHolder()
            if (shown.value) {
                holder.SaveableStateProvider("reader") { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
            } else {
                // The other screen takes the keyboard, as the examples list does.
                val focus = androidx.compose.runtime.remember { androidx.compose.ui.focus.FocusRequester() }
                androidx.compose.foundation.layout.Box(androidx.compose.ui.Modifier.focusRequester(focus).focusable())
                androidx.compose.runtime.LaunchedEffect(Unit) { focus.requestFocus() }
            }
        }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        vm.onWordClick(vm.index("lobo"), shift = false)
        rule.waitUntil(5_000) { rule.onAllNodes(androidx.compose.ui.test.hasSetTextAction() and androidx.compose.ui.test.hasText("Translation")).fetchSemanticsNodes().isNotEmpty() }

        shown.value = false
        rule.waitForIdle()
        shown.value = true
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        val font = settings.current.readingFontScale
        rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].performKeyInput { keyDown(Key.CtrlLeft); pressKey(Key.Equals); keyUp(Key.CtrlLeft) }
        rule.waitUntil(2_000) { settings.current.readingFontScale > font }
    }

    /** The display hotkeys work after a click in the term pane (a button keeps the focus) and stay out of a field being typed in. */
    @Test
    fun displayHotkeysWorkAfterAClickInThePaneButNotWhileTyping() {
        val vm = runBlocking { reader(mainIsDefault = false) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, termPane) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        vm.onWordClick(vm.index("lobo"), shift = false)
        val translationField = androidx.compose.ui.test.hasSetTextAction() and androidx.compose.ui.test.hasText("Translation")
        rule.waitUntil(5_000) { rule.onAllNodes(translationField).fetchSemanticsNodes().isNotEmpty() }
        fun larger() = rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].performKeyInput { keyDown(Key.CtrlLeft); pressKey(Key.Equals); keyUp(Key.CtrlLeft) }

        // A status button in the pane takes the focus when clicked; the hotkey still sizes the text.
        rule.onNode(androidx.compose.ui.test.hasText("3") and androidx.compose.ui.test.hasClickAction()).performClick()
        rule.waitUntil(5_000) { runBlocking { termRepository.findByTextLc(languageId, "lobo") }?.status == TermStatus.LEARNING_3 }
        val font = settings.current.readingFontScale
        larger()
        rule.waitUntil(2_000) { settings.current.readingFontScale > font }

        // Typing in the translation field: Ctrl + = is the field's, not a hotkey.
        rule.onNode(translationField).performClick()
        rule.waitForIdle()
        val typed = settings.current.readingFontScale
        larger()
        rule.waitForIdle()
        Thread.sleep(300)
        assertEquals(typed, settings.current.readingFontScale, "no hotkey while typing")
    }

    /** The pane's buttons stay put while the translation is looked up online: a reply arriving as the user clicks must not move them. */
    @Test
    fun thePaneDoesNotShiftWhenTheTranslationLookupEnds() {
        val examples = object : ExampleSentencesProvider {
            override suspend fun search(query: ExampleSearchQuery) = ExampleSearchResult(listOf(ExampleSentence(text = "O lobo uiva.", translation = "The wolf howls.")), 762, null)
            override suspend fun nextPage(nextPage: String, targetLanguage: String) = ExampleSearchResult.EMPTY
        }
        // The lookup answers only when the test lets it, after the examples are on screen.
        val reply = kotlinx.coroutines.CompletableDeferred<String?>()
        val vm = runBlocking { reader(mainIsDefault = false, examples = examples, suggest = { reply.await() }) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, termPane) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        vm.onWordClick(vm.index("lobo"), shift = false)
        rule.waitUntil(5_000) { rule.onAllNodesWithText("View all", substring = true).fetchSemanticsNodes().isNotEmpty() }
        rule.onNodeWithText("Looking up translation...").assertExists()
        // The dictionaries card sits below the translation field, in view; the examples and their button under it would move the same way.
        val before = rule.onNodeWithText("Dictionaries").fetchSemanticsNode().boundsInRoot

        reply.complete("wolf")
        rule.waitUntil(5_000) { rule.onAllNodesWithText("Looking up translation...").fetchSemanticsNodes().isEmpty() }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("wolf").fetchSemanticsNodes().isNotEmpty() }
        val after = rule.onNodeWithText("Dictionaries").fetchSemanticsNode().boundsInRoot
        assertEquals(before.top, after.top, "what is below the field is where it was")
    }

    /** With "Speak selected words" on, a click reads the word aloud with the chosen engine; with it off, nothing is said. */
    @Test
    fun clickingAWordSpeaksItWhenTheSettingIsOn() {
        val vm = runBlocking { reader(mainIsDefault = false) }
        val spoken = java.util.Collections.synchronizedList(mutableListOf<String>())
        val piper = object : LocalSpeechEngine {
            override val engine = SpeechEngine.PIPER
            override val displayName = "Fake Piper"
            override val description = ""
            override val packagesDescription = ""
            override val hasRuntimeSetup = false
            override val progress = MutableStateFlow<String?>(null)
            override suspend fun status() = "ready"
            override suspend fun isReady() = true
            override suspend fun setUp() = "ready"
            override suspend fun packages() = emptyList<SpeechPackage>()
            override suspend fun installPackage(id: String) {}
            override suspend fun removePackage(id: String) {}
            override suspend fun voices(languageCode: String) = emptyList<SpeechVoice>()
            override suspend fun synthesize(text: String, languageCode: String, voiceId: String?, speed: Float): ByteArray {
                spoken += "$languageCode:$text"
                return silentWav()
            }
        }
        runBlocking { settings.update { it.copy(speechEngine = SpeechEngine.PIPER, speakWordOnClick = true) } }
        startKoin { modules(module { single { LocalSpeech(listOf(piper)) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, termPane) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        val paragraph = rule.onNodeWithText("lobo dorme", substring = true)
        val layouts = mutableListOf<TextLayoutResult>()
        paragraph.fetchSemanticsNode().config[SemanticsActions.GetTextLayoutResult].action?.invoke(layouts)
        val text = layouts.single().layoutInput.text.text
        fun click(word: String) {
            val box = layouts.single().getBoundingBox(text.indexOf(word) + 1)
            paragraph.performMouseInput { click(Offset(box.center.x, box.center.y + 6.dp.toPx())) }
        }

        click("floresta")
        rule.waitUntil(5_000) { "pt:floresta" in spoken }

        vm.toggleSpeakWordOnClick()
        rule.waitUntil(2_000) { !settings.current.speakWordOnClick }
        click("lobo")
        rule.waitForIdle()
        Thread.sleep(500)
        assertEquals(listOf("pt:floresta"), spoken.toList())
    }

    /** Dragging across words colours the phrase's letters while the button is still held, and nothing else. */
    @Test
    fun aPhraseIsColouredWhileItIsBeingDragged() {
        val vm = runBlocking { reader(mainIsDefault = false) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, termPane) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        val paragraph = rule.onNodeWithText("lobo dorme", substring = true)
        val layouts = mutableListOf<TextLayoutResult>()
        paragraph.fetchSemanticsNode().config[SemanticsActions.GetTextLayoutResult].action?.invoke(layouts)
        val text = layouts.single().layoutInput.text.text
        val padding = with(rule.density) { 6.dp.toPx() }
        fun at(word: String): Offset = layouts.single().getBoundingBox(text.indexOf(word) + 1).let { Offset(it.center.x, it.center.y + padding) }
        fun selected(): String {
            val shown = paragraph.fetchSemanticsNode().config[SemanticsProperties.Text].single()
            return shown.getStringAnnotations(SELECTED_ANNOTATION, 0, shown.length).sortedBy { it.start }
                .joinToString("") { shown.text.substring(it.start, it.end) }
        }
        fun coloured(): String {
            val shown = paragraph.fetchSemanticsNode().config[SemanticsProperties.Text].single()
            return shown.spanStyles.filter { it.item.color == com.idiomiko.core.ui.theme.AppThemes.default.selectedText }.sortedBy { it.start }
                .joinToString("") { shown.text.substring(it.start, it.end) }
        }

        paragraph.performMouseInput { moveTo(at("lobo")); press() }
        paragraph.performMouseInput { moveTo(at("dorme")); moveTo(at("floresta")) }
        rule.waitForIdle()
        assertEquals("lobo dorme na floresta", selected(), "selected before the button is released")
        assertEquals("lobo dorme na floresta", coloured(), "coloured before the button is released")
        paragraph.performMouseInput { release() }
        rule.waitForIdle()
        assertEquals("lobo dorme na floresta", selected(), "still selected while its term is open")
        assertEquals("lobo dorme na floresta", coloured(), "still coloured while its term is open")
    }

    /**
     * With a local engine the page's sentences are made ahead: the button spins until its audio is
     * ready, and a click then plays it without making it again.
     */
    @Test
    fun sentencesArePreparedBeforeTheirButtonIsClicked() {
        val made = java.util.Collections.synchronizedList(mutableListOf<String>())
        val piper = object : LocalSpeechEngine {
            override val engine = SpeechEngine.PIPER
            override val displayName = "Slow Piper"
            override val description = ""
            override val packagesDescription = ""
            override val hasRuntimeSetup = false
            override val progress = MutableStateFlow<String?>(null)
            override suspend fun status() = "ready"
            override suspend fun isReady() = true
            override suspend fun setUp() = "ready"
            override suspend fun packages() = emptyList<SpeechPackage>()
            override suspend fun installPackage(id: String) {}
            override suspend fun removePackage(id: String) {}
            override suspend fun voices(languageCode: String) = emptyList<SpeechVoice>()
            override suspend fun synthesize(text: String, languageCode: String, voiceId: String?, speed: Float): ByteArray {
                delay(1_000)
                made += text
                return silentWav()
            }
        }
        val speech = LocalSpeech(listOf(piper))
        val vm = runBlocking {
            val reader = reader(mainIsDefault = false, speech = speech)
            settings.update { it.copy(speechEngine = SpeechEngine.PIPER) }
            reader
        }
        startKoin { modules(module { single { speech }; single<SettingsRepository> { settings }; single { sentenceAudio } }, termPane) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        vm.goToPage(1)

        rule.waitUntil(5_000) { rule.onAllNodesWithContentDescription("Preparing sentence").fetchSemanticsNodes().isNotEmpty() }
        rule.waitUntil(5_000) { rule.onAllNodesWithContentDescription("Play sentence").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(listOf("O lobo dorme na floresta."), made.toList())

        rule.onNodeWithContentDescription("Play sentence").performClick()
        rule.waitUntil(1_000) { rule.onAllNodesWithContentDescription("Stop").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(1, made.size, "the prepared audio is played, not made again")
    }

    /** With a word selected, Ctrl (⌘) with the up and down arrows steps its status up and down. */
    @Test
    fun ctrlArrowsStepTheSelectedWordsStatus() {
        val vm = runBlocking { reader(mainIsDefault = false) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, termPane) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        val wolf = vm.state.value.items.indexOfFirst { it.isWord && it.renderText == "lobo" }
        vm.onWordClick(wolf, shift = false)
        rule.waitForIdle()
        fun status() = runBlocking { termRepository.findByTextLc(languageId, "lobo")?.status }
        fun press(key: Key, meta: Boolean = false) = rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].performKeyInput {
            val modifier = if (meta) Key.MetaLeft else Key.CtrlLeft
            keyDown(modifier)
            pressKey(key)
            keyUp(modifier)
        }

        press(Key.DirectionUp)
        rule.waitUntil(5_000) { status() == TermStatus.NEW_1 }
        press(Key.DirectionUp)
        rule.waitUntil(5_000) { status() == TermStatus.NEW_2 }
        press(Key.DirectionDown)
        rule.waitUntil(5_000) { status() == TermStatus.NEW_1 }
        press(Key.DirectionUp, meta = true)
        rule.waitUntil(5_000) { status() == TermStatus.NEW_2 }
        press(Key.DirectionDown, meta = true)
        rule.waitUntil(5_000) { status() == TermStatus.NEW_1 }
    }

    /** A word opened in the pane at status 3: Ctrl+↓ makes it 2, and the pane does not put it back. */
    @Test
    fun ctrlDownLowersAnOpenWordAndStaysLowered() {
        val vm = runBlocking {
            val reader = reader(mainIsDefault = false)
            val id = termRepository.findByTextLc(languageId, "lobo")!!.id
            termRepository.updateStatus(listOf(id), TermStatus.LEARNING_3)
            reader.refresh()
            reader
        }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, termPane) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        rule.waitUntil(5_000) { vm.state.value.items.any { it.renderText == "lobo" && it.status == TermStatus.LEARNING_3 } }
        vm.onWordClick(vm.state.value.items.indexOfFirst { it.isWord && it.renderText == "lobo" }, shift = false)
        rule.waitUntil(5_000) { rule.onAllNodes(androidx.compose.ui.test.hasTestTag("term-heading") and androidx.compose.ui.test.hasText("lobo")).fetchSemanticsNodes().isNotEmpty() }
        rule.waitForIdle()
        fun status() = runBlocking { termRepository.findByTextLc(languageId, "lobo")?.status }

        rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].performKeyInput {
            keyDown(Key.CtrlLeft)
            pressKey(Key.DirectionDown)
            keyUp(Key.CtrlLeft)
        }
        rule.waitUntil(5_000) { status() == TermStatus.NEW_2 }
        Thread.sleep(1_500)
        rule.waitForIdle()
        assertEquals(TermStatus.NEW_2, status(), "the open pane must not restore the old status")
    }

    /** An unknown word opens with U selected and keeps it when given a translation, as the rest of the page's unknown words are marked known with it. */
    @Test
    fun unknownWordsShowAndKeepTheUnknownStatus() {
        val vm = runBlocking { reader(mainIsDefault = false) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, termPane) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        vm.onWordClick(vm.state.value.items.indexOfFirst { it.isWord && it.renderText == "lobo" }, shift = false)
        fun status() = runBlocking { termRepository.findByTextLc(languageId, "lobo")?.status }
        fun selected(label: String) = rule.onAllNodes(androidx.compose.ui.test.hasText(label) and androidx.compose.ui.test.isSelected()).fetchSemanticsNodes().isNotEmpty()

        rule.waitUntil(5_000) { selected("U") }
        assertEquals(TermStatus.UNKNOWN, status())

        rule.onNode(androidx.compose.ui.test.hasSetTextAction() and androidx.compose.ui.test.hasText("Translation")).performTextInput("lobo em russo")
        fun translation() = runBlocking { termRepository.findByTextLc(languageId, "lobo")?.translation }
        rule.waitUntil(5_000) { translation().orEmpty().startsWith("lobo em russo") }
        rule.waitForIdle()
        assertEquals(TermStatus.UNKNOWN, status())
        assertTrue(selected("U"))

        rule.onNode(androidx.compose.ui.test.hasText("1") and androidx.compose.ui.test.hasClickAction()).performClick()
        rule.waitUntil(5_000) { status() == TermStatus.NEW_1 }
        rule.onNode(androidx.compose.ui.test.hasText("U") and androidx.compose.ui.test.hasClickAction()).performClick()
        rule.waitUntil(5_000) { status() == TermStatus.UNKNOWN }

        vm.markPageRead(true, 0)
        rule.waitUntil(5_000) { status() == TermStatus.WELL_KNOWN }
        assertTrue(translation().orEmpty().startsWith("lobo em russo"))
    }

    /** Ctrl+Shift with the arrows jumps between coloured words, skipping known and ignored ones. */
    @Test
    fun ctrlShiftArrowsJumpBetweenColouredWords() {
        val vm = runBlocking {
            val reader = reader(mainIsDefault = false)
            termRepository.updateStatus(listOf(termRepository.findByTextLc(languageId, "lobo")!!.id), TermStatus.WELL_KNOWN)
            termRepository.updateStatus(listOf(termRepository.findByTextLc(languageId, "dorme")!!.id), TermStatus.IGNORED)
            reader.refresh()
            reader
        }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, termPane) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { vm.state.value.items.any { it.renderText == "dorme" && it.status == TermStatus.IGNORED } }
        fun press(key: Key) = rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].performKeyInput {
            keyDown(Key.CtrlLeft); keyDown(Key.ShiftLeft)
            pressKey(key)
            keyUp(Key.ShiftLeft); keyUp(Key.CtrlLeft)
        }
        fun selected() = vm.state.value.marked.singleOrNull()?.let { vm.state.value.items[it].renderText }

        press(Key.DirectionRight)
        rule.waitUntil(2_000) { selected() == "O" }
        press(Key.DirectionRight)
        rule.waitUntil(2_000) { selected() == "na" }
        press(Key.DirectionRight)
        rule.waitUntil(2_000) { selected() == "floresta" }
        press(Key.DirectionLeft)
        rule.waitUntil(2_000) { selected() == "na" }
        press(Key.DirectionLeft)
        rule.waitUntil(2_000) { selected() == "O" }
    }

    /** E hides the term pane of the selected word and shows it again, keeping the word selected. */
    @Test
    fun eTogglesTheTermPane() {
        val vm = runBlocking { reader(mainIsDefault = false) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, termPane) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        val wolf = vm.state.value.items.indexOfFirst { it.isWord && it.renderText == "lobo" }
        vm.onWordClick(wolf, shift = false)
        rule.waitUntil(5_000) { vm.state.value.panel != ReadingPanel.None }
        fun press() = rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].performKeyInput { pressKey(Key.E) }

        press()
        rule.waitUntil(2_000) { vm.state.value.panel == ReadingPanel.None }
        assertEquals(setOf(wolf), vm.state.value.marked, "the word stays selected")
        press()
        rule.waitUntil(2_000) { vm.state.value.panel != ReadingPanel.None }
        rule.waitUntil(5_000) { rule.onAllNodes(androidx.compose.ui.test.hasTestTag("term-heading") and androidx.compose.ui.test.hasText("lobo")).fetchSemanticsNodes().isNotEmpty() }
    }

    /** E with no word selected opens an empty pane whose term field looks words up as they are typed. */
    @Test
    fun eWithNothingSelectedOpensAnEmptyPaneThatLooksWordsUp() {
        val vm = runBlocking { reader(mainIsDefault = false) }
        runBlocking { termService.save(termService.findOrNew(languageId, "lobo").copy(translation = "wolf", status = TermStatus.LEARNING_3)) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, termPane) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].performKeyInput { pressKey(Key.E) }
        rule.waitUntil(2_000) { vm.state.value.panel == ReadingPanel.NewTerm(languageId, "") }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("Type a word or phrase to look it up.").fetchSemanticsNodes().isNotEmpty() }
        val field = rule.onAllNodes(androidx.compose.ui.test.hasSetTextAction())[0]
        field.assertIsFocused()
        fun shows(text: String) = rule.onAllNodes(androidx.compose.ui.test.hasSetTextAction() and androidx.compose.ui.test.hasText(text)).fetchSemanticsNodes().isNotEmpty()

        field.performTextInput("casa")
        rule.waitUntil(5_000) { shows("<casa>") }
        field.performTextClearance()
        field.performTextInput("lobo")
        rule.waitUntil(5_000) { shows("wolf") }
        assertTrue(rule.onAllNodes(androidx.compose.ui.test.hasText("3") and androidx.compose.ui.test.isSelected()).fetchSemanticsNodes().isNotEmpty(), "the stored status shows")
        field.performTextClearance()
        field.performTextInput("floresta")
        rule.waitUntil(5_000) { shows("<floresta>") }
        rule.runOnIdle { vm.closePanel() }
        rule.waitForIdle()
        runBlocking {
            assertEquals(null, termRepository.findByTextLc(languageId, "casa"), "a looked-up word is not stored")
            assertEquals(TermStatus.UNKNOWN, termRepository.findByTextLc(languageId, "floresta")?.status, "looking a word up leaves it unknown")
            assertEquals("wolf", termRepository.findByTextLc(languageId, "lobo")?.translation)
        }
    }

    /** Marking the rest of a page known can be undone: its words go back to unknown. */
    @Test
    fun markingTheRestKnownCanBeUndone() = runBlocking {
        val vm = reader()
        suspend fun lobo() = termRepository.findByTextLc(languageId, "lobo")?.status
        withTimeout(5_000) { while (vm.state.value.items.isEmpty()) delay(20) }
        vm.markPageRead(true, 0)
        withTimeout(5_000) { while (!vm.canUndoMarkKnown) delay(20) }
        assertEquals(TermStatus.WELL_KNOWN, lobo())
        vm.undoMarkKnown()
        withTimeout(5_000) { while (lobo() == TermStatus.WELL_KNOWN) delay(20) }
        assertEquals(TermStatus.UNKNOWN, lobo() ?: TermStatus.UNKNOWN)
    }

    /** A word that starts being learned keeps the sentence it was read in, for its card, whatever status it goes to. */
    @Test
    fun aWordStartingToBeLearnedKeepsItsSentence() = runBlocking {
        val vm = reader()
        suspend fun lobo() = termRepository.findByTextLc(languageId, "lobo")
        suspend fun await(status: TermStatus) = withTimeout(5_000) { while (lobo()?.status != status) delay(20) }

        vm.markToLearn(vm.index("lobo"))
        await(TermStatus.NEW_1)
        assertEquals("O lobo dorme na floresta.", lobo()?.sentence, "a right click stores the sentence")
        // The right click left the word selected, so the status keys act on it.
        vm.shiftStatus(1)
        await(TermStatus.NEW_2)
        assertEquals("O lobo dorme na floresta.", lobo()?.sentence, "kept while the word goes on being learned")
        vm.setStatus(TermStatus.WELL_KNOWN)
        await(TermStatus.WELL_KNOWN)
        assertEquals("O lobo dorme na floresta.", lobo()?.sentence, "kept once the word is known")
        vm.markToLearn(vm.index("lobo"))
        await(TermStatus.NEW_1)
        assertEquals("O lobo dorme na floresta.", lobo()?.sentence)
        vm.setStatus(TermStatus.UNKNOWN)
        await(TermStatus.UNKNOWN)
        assertEquals("O lobo dorme na floresta.", lobo()?.sentence, "kept once the word is unknown again")
    }

    /** A status set on another screen (the examples, say) shows once the reader comes back to the front. */
    @Test
    fun comingBackToTheReaderShowsStatusesChangedElsewhere() = runBlocking {
        val vm = reader()
        vm.onResumed()
        assertEquals(TermStatus.UNKNOWN, vm.state.value.items[vm.index("lobo")].status)
        termService.save(termService.findOrNew(languageId, "lobo").copy(status = TermStatus.LEARNING_3))
        vm.onResumed()
        withTimeout(5_000) { while (vm.state.value.items[vm.index("lobo")].status != TermStatus.LEARNING_3) delay(20) }
    }

    /** A status picked in the term pane stores the sentence the word was opened from. */
    @Test
    fun theTermPaneStoresTheSentenceOfTheOpenedWord() {
        val vm = runBlocking { reader(mainIsDefault = false) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, termPane) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        vm.onWordClick(vm.index("lobo"), shift = false)
        val three = androidx.compose.ui.test.hasText("3") and androidx.compose.ui.test.hasClickAction()
        rule.waitUntil(5_000) { rule.onAllNodes(three).fetchSemanticsNodes().isNotEmpty() }
        System.getenv("TERM_PANE_SCREENSHOT")?.let { path ->
            rule.waitForIdle()
            javax.imageio.ImageIO.write(rule.onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
        }
        rule.onAllNodes(three)[0].performClick()
        fun lobo() = runBlocking { termRepository.findByTextLc(languageId, "lobo") }
        rule.waitUntil(5_000) { lobo()?.status == TermStatus.LEARNING_3 }
        assertEquals("O lobo dorme na floresta.", lobo()?.sentence)
    }

    /** A phrase picked in the reader and given a status in the term pane stores the sentences it spans, past a full stop too. */
    @Test
    fun theTermPaneStoresTheSentencesOfASelectedPhrase() {
        val vm = runBlocking { reader(mainIsDefault = false, paragraph = "O lobo dorme. A raposa corre na floresta.", wordsPerPage = 100) }
        startKoin { modules(module { single { LocalSpeech(emptyList()) }; single<SettingsRepository> { settings }; single { sentenceAudio } }, termPane) }
        rule.setContent { ReadingScreen(bookId = 1, initialPage = null, onNavigate = {}, onHome = {}, viewModel = vm) }
        rule.waitUntil(5_000) { rule.onAllNodesWithText("lobo dorme", substring = true).fetchSemanticsNodes().isNotEmpty() }
        val items = vm.state.value.items
        vm.startSelection(items[vm.index("dorme")].index)
        vm.endSelection(items[vm.index("A")].index, copy = false)
        val three = androidx.compose.ui.test.hasText("3") and androidx.compose.ui.test.hasClickAction()
        rule.waitUntil(5_000) { rule.onAllNodes(three).fetchSemanticsNodes().isNotEmpty() }
        rule.onAllNodes(three)[0].performClick()
        fun phrase() = runBlocking { termRepository.list(com.idiomiko.core.domain.repository.TermListFilter(languageId = languageId, minStatus = TermStatus.LEARNING_3, maxStatus = TermStatus.LEARNING_3), com.idiomiko.core.domain.repository.TermListSort(), 0, 5) }.items.singleOrNull()
        rule.waitUntil(5_000) { phrase() != null }
        assertEquals("dorme. A", phrase()?.displayText)
        assertEquals("O lobo dorme. A raposa corre na floresta.", phrase()?.sentence)
    }

    /**
     * A saved phrase running past a full stop is read in both sentences, and so is a word of the
     * second, which is shown without the words the phrase covers.
     */
    @Test
    fun aPhraseAcrossAFullStopIsReadInBothSentences() = runBlocking {
        val vm = reader(paragraph = "O lobo dorme. A raposa corre na floresta. O lobo sonha.", wordsPerPage = 100)
        val id = termService.save(termService.findOrNew(languageId, "dorme. A").copy(status = TermStatus.WELL_KNOWN))
        vm.refresh()
        withTimeout(5_000) { while (vm.index("dorme. A") < 0) delay(20) }
        suspend fun sentence(id: Long?) = id?.let { termRepository.getById(it) }?.takeIf { it.status.isLearning }?.sentence

        vm.markToLearn(vm.index("dorme. A"))
        withTimeout(5_000) { while (sentence(id) == null) delay(20) }
        assertEquals("O lobo dorme. A raposa corre na floresta.", sentence(id))
        vm.markToLearn(vm.index("raposa"))
        withTimeout(5_000) { while (sentence(termRepository.findByTextLc(languageId, "raposa")?.id) == null) delay(20) }
        assertEquals("O lobo dorme. A raposa corre na floresta.", sentence(termRepository.findByTextLc(languageId, "raposa")?.id))
        vm.markToLearn(vm.index("sonha"))
        withTimeout(5_000) { while (sentence(termRepository.findByTextLc(languageId, "sonha")?.id) == null) delay(20) }
        assertEquals("O lobo sonha.", sentence(termRepository.findByTextLc(languageId, "sonha")?.id), "the sentences after it are their own")
    }

    /** A status given to several words and a phrase at once in the bulk pane stores the sentences they are read in. */
    @Test
    fun theBulkPaneStoresTheSentences() = runBlocking {
        val vm = reader(paragraph = "O lobo dorme. A raposa corre na floresta.", wordsPerPage = 100)
        val lobo = termService.save(termService.findOrNew(languageId, "lobo").copy(status = TermStatus.WELL_KNOWN))
        val phrase = termService.save(termService.findOrNew(languageId, "raposa corre").copy(status = TermStatus.WELL_KNOWN))
        vm.refresh()
        withTimeout(5_000) { while (vm.index("raposa corre") < 0) delay(20) }

        vm.onWordClick(vm.index("lobo"), shift = true)
        vm.onWordClick(vm.index("raposa corre"), shift = true)
        withTimeout(5_000) { while ((vm.state.value.panel as? ReadingPanel.BulkEdit)?.termIds?.size != 2) delay(20) }
        vm.applyBulkUpdate(com.idiomiko.core.domain.service.BulkTermUpdate(emptyList(), status = TermStatus.NEW_1))
        withTimeout(5_000) { while (termRepository.getById(phrase)?.status != TermStatus.NEW_1) delay(20) }
        assertEquals("O lobo dorme.", termRepository.getById(lobo)?.sentence)
        assertEquals("A raposa corre na floresta.", termRepository.getById(phrase)?.sentence)
    }

    private fun silentWav(samples: Int = 800): ByteArray {
        val data = samples * 2
        val header = java.nio.ByteBuffer.allocate(44).order(java.nio.ByteOrder.LITTLE_ENDIAN).apply {
            put("RIFF".toByteArray()); putInt(36 + data); put("WAVE".toByteArray())
            put("fmt ".toByteArray()); putInt(16); putShort(1); putShort(1); putInt(16_000); putInt(32_000); putShort(2); putShort(16)
            put("data".toByteArray()); putInt(data)
        }.array()
        return header + ByteArray(data)
    }
}
