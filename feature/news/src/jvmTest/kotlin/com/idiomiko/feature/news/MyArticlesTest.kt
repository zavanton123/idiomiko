package com.idiomiko.feature.news

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.ui.graphics.toAwtImage
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.runDesktopComposeUiTest
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.idiomiko.core.data.db.DatabaseDriverFactory
import com.idiomiko.core.data.db.DatabaseProvider
import com.idiomiko.core.data.repository.BookRepositoryImpl
import com.idiomiko.core.data.repository.LanguageRepositoryImpl
import com.idiomiko.core.data.repository.TermRepositoryImpl
import com.idiomiko.core.data.repository.WordsReadRepositoryImpl
import com.idiomiko.core.data.settings.SettingsRepositoryImpl
import com.idiomiko.core.domain.model.BookDraft
import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.service.BookService
import com.idiomiko.core.domain.service.BookStatsService
import com.idiomiko.core.domain.service.ReadingService
import com.idiomiko.core.domain.service.TermService
import com.idiomiko.core.ui.components.LearningLanguageState
import com.idiomiko.core.ui.components.LocalLearningLanguage
import com.idiomiko.core.ui.components.LocalWindowWidth
import com.idiomiko.core.ui.components.WindowWidth
import com.idiomiko.core.ui.navigation.Route
import com.idiomiko.core.ui.theme.IdiomikoTheme
import com.russhwolf.settings.MapSettings
import kotlinx.coroutines.runBlocking
import java.io.File
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.time.Clock
import kotlin.time.Duration.Companion.hours

/** The articles opened stay listed, though the feeds move on: those in progress, then those finished, each opening where it was left. */
@OptIn(ExperimentalTestApi::class)
class MyArticlesTest {
    @Test
    fun theArticlesOpenedAreKeptAndOpenAgain() = runDesktopComposeUiTest(width = 400, height = 860) {
        val provider = DatabaseProvider(DatabaseDriverFactory(File.createTempFile("idiomiko-my-articles", ".db").also { it.delete() }))
        val books = BookRepositoryImpl(provider)
        val languages = LanguageRepositoryImpl(provider)
        val terms = TermRepositoryImpl(provider)
        val settings = SettingsRepositoryImpl(MapSettings())
        val service = BookService(books, languages)
        val reading = ReadingService(books, languages, terms, WordsReadRepositoryImpl(provider), TermService(terms, languages))
        val (languageId, inProgress, finished) = runBlocking {
            val id = languages.save(Language(name = "Portuguese"))
            settings.update { it.copy(currentLanguageId = id) }
            suspend fun article(title: String, url: String, openedHoursAgo: Int, done: Boolean): Long {
                val bookId = service.create(BookDraft(languageId = id, title = title, text = "O lobo dorme na floresta.", sourceUri = url, tags = listOf("news")))
                books.linkNews(url, bookId)
                val page = books.getPage(bookId, 1)!!
                books.setPageStartDate(page.id, Clock.System.now() - openedHoursAgo.hours)
                if (done) books.setPageReadDate(page.id, Clock.System.now())
                return bookId
            }
            // A text of the library is no article: it stays out of the list.
            service.create(BookDraft(languageId = id, title = "Um livro", text = "O gato dorme."))
            Triple(id, article("O lobo volta", "https://www.jornal.example/lobo", 1, done = false), article("A noite fria", "https://pt.wikipedia.org/wiki/Noite", 5, done = true))
        }
        val viewModel = MyArticlesViewModel(books, settings, service, BookStatsService(books, languages, settings, reading))
        val visited = mutableListOf<Route>()
        setContent {
            IdiomikoTheme {
                CompositionLocalProvider(LocalWindowWidth provides WindowWidth.COMPACT, LocalLearningLanguage provides LearningLanguageState(listOf(languageId to "Portuguese"), languageId) {}) {
                    Surface(color = MaterialTheme.colorScheme.surfaceContainerLow) {
                        val state by viewModel.state.collectAsStateWithLifecycle()
                        MyArticlesContent(state, onNavigate = { visited += it }, onDelete = viewModel::delete)
                    }
                }
            }
        }
        waitUntil(timeoutMillis = 5_000) { viewModel.state.value.reading.size + viewModel.state.value.finished.size == 2 }
        assertEquals(listOf("O lobo volta"), viewModel.state.value.reading.map { it.title })
        assertEquals(listOf("A noite fria"), viewModel.state.value.finished.map { it.title })
        onNodeWithTag("my-articles-reading").assertExists()
        onNodeWithTag("my-articles-finished").assertExists()
        onNodeWithText("jornal.example").assertExists()
        onNodeWithText("pt.wikipedia.org").assertExists()
        System.getenv("MY_ARTICLES_SCREENSHOT")?.let { path ->
            waitForIdle()
            javax.imageio.ImageIO.write(onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
        }

        onNodeWithTag("my-article-$inProgress").performClick()
        assertEquals(listOf<Route>(Route.Read(inProgress)), visited)

        // Deleting asks first, then the article goes.
        onNodeWithTag("my-article-menu-$finished").performClick()
        onNodeWithText("Delete").performClick()
        onNodeWithText("Delete this article?").assertExists()
        onAllNodes(hasText("Delete"))[0].performClick()
        waitUntil(timeoutMillis = 5_000) { viewModel.state.value.finished.isEmpty() }
        assertEquals(null, runBlocking { books.getBook(finished) })
    }
}
