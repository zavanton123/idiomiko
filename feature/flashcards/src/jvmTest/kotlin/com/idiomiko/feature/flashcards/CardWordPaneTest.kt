package com.idiomiko.feature.flashcards

import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.graphics.toAwtImage
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.test.ComposeUiTest
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.isRoot
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.hasAnyAncestor
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performFirstLinkClick
import androidx.compose.ui.test.performKeyInput
import androidx.compose.ui.test.pressKey
import androidx.compose.ui.test.runDesktopComposeUiTest
import androidx.compose.ui.text.LinkAnnotation
import com.idiomiko.core.data.db.DatabaseDriverFactory
import com.idiomiko.core.data.db.DatabaseProvider
import com.idiomiko.core.data.repository.BookRepositoryImpl
import com.idiomiko.core.data.repository.FlashcardRepositoryImpl
import com.idiomiko.core.data.repository.LanguageRepositoryImpl
import com.idiomiko.core.data.repository.TermRepositoryImpl
import com.idiomiko.core.data.repository.WordsReadRepositoryImpl
import com.idiomiko.core.data.settings.SettingsRepositoryImpl
import com.idiomiko.core.domain.dictionary.DictionaryEntry
import com.idiomiko.core.domain.dictionary.DictionaryId
import com.idiomiko.core.domain.dictionary.DictionaryPack
import com.idiomiko.core.domain.dictionary.DictionaryPackStore
import com.idiomiko.core.domain.dictionary.OfflineDictionary
import com.idiomiko.core.domain.flashcards.FlashcardService
import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.model.Term
import com.idiomiko.core.domain.model.TermStatus
import com.idiomiko.core.domain.repository.DictionaryRepository
import com.idiomiko.core.domain.service.DictionaryService
import com.idiomiko.core.domain.service.ExampleSearchQuery
import com.idiomiko.core.domain.service.ExampleSearchResult
import com.idiomiko.core.domain.service.ExampleSentencesProvider
import com.idiomiko.core.domain.service.LocalSpeech
import com.idiomiko.core.domain.service.MemorySpeechAudioCache
import com.idiomiko.core.domain.service.ReadingService
import com.idiomiko.core.domain.service.SentenceAudio
import com.idiomiko.core.domain.service.SentenceTranslator
import com.idiomiko.core.domain.service.TermService
import com.idiomiko.core.domain.service.TermTranslationProvider
import com.idiomiko.core.domain.service.WordTranslationService
import com.idiomiko.core.domain.settings.SettingsRepository
import com.idiomiko.core.ui.theme.IdiomikoTheme
import com.idiomiko.core.ui.components.ProvideWindowWidth
import com.idiomiko.feature.terms.form.TermFormKey
import com.idiomiko.feature.terms.form.TermFormViewModel
import com.russhwolf.settings.MapSettings
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.koin.core.context.startKoin
import org.koin.core.context.stopKoin
import org.koin.core.module.dsl.viewModel
import org.koin.dsl.module
import java.io.File
import javax.imageio.ImageIO
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

/** The words of a card's sentence open in the word pane, beside the card: before the answer all but the card's own. */
@OptIn(ExperimentalTestApi::class)
class CardWordPaneTest {
    private val provider = DatabaseProvider(DatabaseDriverFactory(File.createTempFile("idiomiko-card-pane", ".db").also { it.delete() }))
    private val languages = LanguageRepositoryImpl(provider)
    private val terms = TermRepositoryImpl(provider)
    private val settings = SettingsRepositoryImpl(MapSettings())
    private val sentence = "O lobo dorme na floresta."

    @After
    fun tearDown() {
        stopKoin()
    }

    private fun ComposeUiTest.show(): Pair<FlashcardsViewModel, Long> {
        val (languageId, lobo) = runBlocking {
            val id = languages.save(Language(name = "Portuguese"))
            settings.update { it.copy(currentLanguageId = id, nativeLanguage = "ru") }
            id to terms.save(Term(languageId = id, text = "lobo", textLc = "lobo", status = TermStatus.NEW_1, translation = "волк", sentence = sentence))
        }
        val noDictionary = object : OfflineDictionary {
            override suspend fun isAvailable(dictionary: DictionaryId) = false
            override suspend fun lookup(dictionary: DictionaryId, text: String) = error("not installed")
        }
        val engine = object : TermTranslationProvider {
            override val name = "Fake"
            override suspend fun suggestTranslation(text: String, language: Language): String? = "<$text>"
        }
        val words = WordTranslationService(terms, noDictionary, engine, settings)
        val termService = TermService(terms, languages)
        val reading = ReadingService(BookRepositoryImpl(provider), languages, terms, WordsReadRepositoryImpl(provider), termService)
        val translator = object : SentenceTranslator { override suspend fun translate(text: String, language: Language): String? = "Волк спит в лесу." }
        val viewModel = FlashcardsViewModel(FlashcardService(FlashcardRepositoryImpl(provider), terms, settings), languages, settings, translator, noDictionary, words, reading = reading)
        val noExamples = object : ExampleSentencesProvider {
            override suspend fun search(query: ExampleSearchQuery) = ExampleSearchResult.EMPTY
            override suspend fun nextPage(nextPage: String, targetLanguage: String) = ExampleSearchResult.EMPTY
        }
        val dictionaries = DictionaryService(
            object : DictionaryPackStore {
                override suspend fun installedSize(pack: DictionaryPack): Long? = null
                override suspend fun install(pack: DictionaryPack, onProgress: (Float?) -> Unit) = error("offline")
                override suspend fun remove(pack: DictionaryPack) {}
            },
            object : DictionaryRepository {
                override suspend fun isAvailable(dictionary: DictionaryId) = false
                override suspend fun entries(dictionary: DictionaryId, wordLc: String) = emptyList<DictionaryEntry>()
                override suspend fun lemmas(dictionary: DictionaryId, formLc: String) = emptyList<String>()
                override suspend fun close(dictionary: DictionaryId) {}
            },
        )
        val speech = LocalSpeech(emptyList())
        startKoin {
            modules(module {
                single { speech }
                single<SettingsRepository> { settings }
                single { SentenceAudio(speech, settings, MemorySpeechAudioCache()) }
                single { words }
                single { com.idiomiko.core.domain.service.ExampleRecordings(com.idiomiko.core.data.network.KtorRecordingFetcher(com.idiomiko.core.data.network.createHttpClient()), MemorySpeechAudioCache()) }
                single {
                    com.idiomiko.core.domain.account.SyncRunner(object : com.idiomiko.core.domain.account.LibrarySync {
                        override suspend fun syncNow(progress: (com.idiomiko.core.domain.account.SyncProgress) -> Unit) = com.idiomiko.core.domain.account.SyncSummary(0, 0, 0)
                        override suspend fun needsCombining() = false
                    })
                }
                viewModel { (key: TermFormKey) -> TermFormViewModel(key, termService, terms, languages, settings, engine, noExamples, dictionaries, dictionaries) }
            })
        }
        setContent { IdiomikoTheme { ProvideWindowWidth { FlashcardsScreen(onNavigate = {}, viewModel = viewModel) } } }
        waitUntil(timeoutMillis = 5_000) { viewModel.state.value.words.isNotEmpty() }
        return viewModel to lobo
    }

    private fun ComposeUiTest.save(path: String?) {
        path ?: return
        waitForIdle()
        ImageIO.write(onAllNodes(isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
    }

    private fun ComposeUiTest.clickWord(index: Int) =
        onNodeWithTag("flashcard-front").performFirstLinkClick { (it.item as? LinkAnnotation.Clickable)?.tag == "word-$index" }

    private fun ComposeUiTest.hasWordLink(index: Int): Boolean = runCatching { clickWord(index) }.isSuccess

    @Test
    fun aWordOfTheSentenceOpensBesideTheCardAndItsOwnWordOnlyOnceAnswered() = runDesktopComposeUiTest(width = 1586, height = 1000) {
        val (viewModel, lobo) = show()
        val words = viewModel.state.value.words.map { it.text }
        assertEquals(listOf("O", "lobo", "dorme", "na", "floresta"), words)
        assertEquals(listOf("lobo"), runBlocking { terms.findByTextLcs(viewModel.state.value.card!!.languageId, words.map { it.lowercase() }) }.map { it.text }, "showing a card saves none of its words")

        // Before the answer, the card's own word is a blank, and no link gives it away.
        assertTrue(!hasWordLink(1), "the hidden word is not a link")
        clickWord(4)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("card-term-pane").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(TermFormKey.ByText(viewModel.state.value.card!!.languageId, "floresta", sentence), viewModel.state.value.term)
        assertEquals(false, viewModel.state.value.revealed)
        waitUntil(timeoutMillis = 5_000) { onAllNodes(hasTestTag("term-heading") and hasAnyAncestor(hasTestTag("card-term-pane"))).fetchSemanticsNodes().isNotEmpty() }
        save(System.getenv("CARD_PANE_SCREENSHOT"))

        // What is typed in the pane is the pane's: a space typed there shows no answer, a digit gives none.
        val field = onAllNodes(hasSetTextAction() and hasAnyAncestor(hasTestTag("card-term-pane")))[0]
        field.performClick()
        field.performKeyInput { pressKey(Key.Spacebar); pressKey(Key.One) }
        waitForIdle()
        assertEquals(false, viewModel.state.value.revealed)

        viewModel.closeTerm()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("card-term-pane").fetchSemanticsNodes().isEmpty() }
        viewModel.reveal()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("flashcard-answer").fetchSemanticsNodes().isNotEmpty() }
        clickWord(1)
        waitUntil(timeoutMillis = 5_000) { viewModel.state.value.term != null }
        assertEquals(TermFormKey.ById(lobo, sentence), viewModel.state.value.term, "the card's own word, once answered")
    }

    @Test
    fun aPhoneOpensTheWordInASheet() = runDesktopComposeUiTest(width = 400, height = 860) {
        val (viewModel, _) = show()
        clickWord(2)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("card-term-pane").fetchSemanticsNodes().isNotEmpty() }
        assertEquals("dorme", (viewModel.state.value.term as TermFormKey.ByText).text)
        save(System.getenv("CARD_PANE_PHONE_SCREENSHOT"))
        // Looked up and closed, the word is not saved: only what is changed in the pane is.
        onNode(hasContentDescription("Close") and hasAnyAncestor(hasTestTag("card-term-pane"))).performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("card-term-pane").fetchSemanticsNodes().isEmpty() }
        waitForIdle()
        assertEquals(null, runBlocking { terms.findByTextLc(viewModel.state.value.card!!.languageId, "dorme") })
    }
}
