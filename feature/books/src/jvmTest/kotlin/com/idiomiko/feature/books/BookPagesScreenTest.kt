package com.idiomiko.feature.books

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.assertContentDescriptionEquals
import androidx.compose.ui.test.assertTextEquals
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.runDesktopComposeUiTest
import com.idiomiko.core.data.db.DatabaseDriverFactory
import com.idiomiko.core.data.db.DatabaseProvider
import com.idiomiko.core.data.repository.BookRepositoryImpl
import com.idiomiko.core.data.repository.LanguageRepositoryImpl
import com.idiomiko.core.data.repository.TermRepositoryImpl
import com.idiomiko.core.data.repository.WordsReadRepositoryImpl
import com.idiomiko.core.domain.model.BookDraft
import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.model.ReadingStage
import com.idiomiko.core.domain.model.Term
import com.idiomiko.core.domain.model.TermStatus
import com.idiomiko.core.domain.service.BookService
import com.idiomiko.core.domain.service.ReadingService
import com.idiomiko.core.domain.service.TermService
import com.idiomiko.core.ui.components.LearningLanguageState
import com.idiomiko.core.ui.components.LocalLearningLanguage
import com.idiomiko.core.ui.components.ProvideWindowWidth
import com.idiomiko.core.ui.navigation.Route
import com.idiomiko.core.ui.theme.IdiomikoTheme
import kotlinx.coroutines.runBlocking
import java.io.File
import kotlin.test.Test
import kotlin.test.assertEquals

/** A book's pages, each its own lesson: how each begins, its stages done and its words, and the way into each. */
@OptIn(ExperimentalTestApi::class)
class BookPagesScreenTest {
    private val provider = DatabaseProvider(DatabaseDriverFactory(File.createTempFile("idiomiko-pages", ".db").also { it.delete() }))
    private val books = BookRepositoryImpl(provider)
    private val languages = LanguageRepositoryImpl(provider)
    private val terms = TermRepositoryImpl(provider)
    private val reading = ReadingService(books, languages, terms, WordsReadRepositoryImpl(provider), TermService(terms, languages))

    @Test
    fun eachPageShowsHowItBeginsItsStagesAndItsWords() = runDesktopComposeUiTest(width = 1200, height = 900) {
        val bookId = runBlocking {
            val languageId = languages.save(Language(name = "Portuguese"))
            terms.save(Term(languageId = languageId, text = "lobo", textLc = "lobo", status = TermStatus.WELL_KNOWN))
            val id = BookService(books, languages).create(BookDraft(languageId = languageId, title = "Três páginas", text = "O lobo dorme.\n\nA noite é fria.\n\nO dia chega.", wordsPerPage = 3))
            reading.checkStage(id, 1, ReadingStage.READ_ALOUD)
            reading.checkStage(id, 1, ReadingStage.LISTEN)
            id
        }
        val visited = mutableListOf<Route>()
        val viewModel = BookPagesViewModel(bookId, books, languages, reading)
        setContent {
            IdiomikoTheme {
                ProvideWindowWidth {
                    CompositionLocalProvider(LocalLearningLanguage provides LearningLanguageState(listOf(1L to "Portuguese"), 1L) {}) {
                        Surface(color = MaterialTheme.colorScheme.surfaceContainerLow) {
                            BookPagesScreen(bookId, onNavigate = { visited += it }, onBack = {}, viewModel = viewModel)
                        }
                    }
                }
            }
        }
        waitUntil(timeoutMillis = 5_000) { viewModel.state.value.pages.size == 2 && viewModel.state.value.pages.all { it.newWords != null } }
        onNodeWithText("O lobo dorme.").assertExists()
        onNodeWithText("O dia chega.").assertExists()
        onNodeWithTag("pages-done").assertTextEquals("0 of 2 pages done")
        onNodeWithTag("page-stages-1", useUnmergedTree = true).assertContentDescriptionEquals("2 of 7 stages done")
        // "lobo" is known: six new words of seven on the first page.
        assertEquals(6, viewModel.state.value.pages[0].newWords)
        assertEquals(14, viewModel.state.value.pages[0].knownPercent)
        onNodeWithTag("page-words-1", useUnmergedTree = true).assertExists()
        onNode(hasText("6 new words"), useUnmergedTree = true).assertExists()

        onNodeWithTag("page-row-2").performClick()
        onNodeWithTag("continue-page").performClick()
        onNodeWithTag("page-menu-2").performClick()
        onNodeWithText("Edit page").performClick()
        assertEquals(listOf<Route>(Route.Read(bookId, 2), Route.Read(bookId, 1), Route.EditPage(bookId, 2)), visited)
    }
}
