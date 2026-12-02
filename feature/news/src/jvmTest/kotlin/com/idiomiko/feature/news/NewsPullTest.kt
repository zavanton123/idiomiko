package com.idiomiko.feature.news

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.graphics.toAwtImage
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.runDesktopComposeUiTest
import androidx.compose.ui.test.swipeDown
import com.idiomiko.core.data.db.DatabaseDriverFactory
import com.idiomiko.core.data.db.DatabaseProvider
import com.idiomiko.core.data.repository.BookRepositoryImpl
import com.idiomiko.core.data.repository.LanguageRepositoryImpl
import com.idiomiko.core.data.repository.TermRepositoryImpl
import com.idiomiko.core.data.repository.WordsReadRepositoryImpl
import com.idiomiko.core.data.settings.SettingsRepositoryImpl
import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.news.NewsArticle
import com.idiomiko.core.domain.news.NewsFeedReader
import com.idiomiko.core.domain.news.NewsService
import com.idiomiko.core.domain.news.NewsSource
import com.idiomiko.core.domain.news.Wiki
import com.idiomiko.core.domain.news.WikiPage
import com.idiomiko.core.domain.news.WikiReader
import com.idiomiko.core.domain.service.BookService
import com.idiomiko.core.domain.service.BookStatsService
import com.idiomiko.core.domain.service.ReadingService
import com.idiomiko.core.domain.service.TermService
import com.idiomiko.core.ui.components.LearningLanguageState
import com.idiomiko.core.ui.components.LocalLearningLanguage
import com.idiomiko.core.ui.components.LocalWindowWidth
import com.idiomiko.core.ui.components.WindowWidth
import com.idiomiko.core.ui.theme.IdiomikoTheme
import com.russhwolf.settings.MapSettings
import kotlinx.coroutines.runBlocking
import java.io.File
import java.io.IOException
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue
import kotlin.time.Clock

/** On a phone the news has no refresh button: pulling the page down fetches the feeds again, and offline says so. */
@OptIn(ExperimentalTestApi::class)
class NewsPullTest {
    private val source = NewsSource("pt", "Jornal", "https://jornal.example/rss", "https://jornal.example", textInFeed = true)

    /** A feed that counts its fetches, and fails while [offline]. */
    private inner class Feed : NewsFeedReader {
        var fetches = 0
        var offline = false
        override suspend fun articles(source: NewsSource): List<NewsArticle> {
            fetches++
            if (offline) throw IOException("offline")
            return listOf(NewsArticle(source, "https://jornal.example/1", "O lobo volta à floresta", "", Clock.System.now(), feedText = "O lobo volta à floresta."))
        }
        override suspend fun text(article: NewsArticle) = article.feedText.orEmpty()
    }

    private object NoWikis : WikiReader {
        override suspend fun mostRead(wiki: Wiki, languageCode: String, page: Int) = WikiPage(emptyList(), hasMore = false)
        override suspend fun search(wiki: Wiki, languageCode: String, query: String, page: Int) = WikiPage(emptyList(), hasMore = false)
        override suspend fun wholeText(article: NewsArticle) = ""
    }

    @Test
    fun pullingDownFetchesTheNewsAgainAndOfflineSaysSo() = runDesktopComposeUiTest(width = 400, height = 860) {
        val provider = DatabaseProvider(DatabaseDriverFactory(File.createTempFile("idiomiko-news-pull", ".db").also { it.delete() }))
        val books = BookRepositoryImpl(provider)
        val languages = LanguageRepositoryImpl(provider)
        val terms = TermRepositoryImpl(provider)
        val settings = SettingsRepositoryImpl(MapSettings())
        val languageId = runBlocking { languages.save(Language(name = "Portuguese")).also { id -> settings.update { it.copy(currentLanguageId = id) } } }
        val feed = Feed()
        val reading = ReadingService(books, languages, terms, WordsReadRepositoryImpl(provider), TermService(terms, languages))
        val news = NewsService(feed, NoWikis, reading, BookService(books, languages), books, catalog = listOf(source))
        val viewModel = NewsViewModel(news, languages, settings)
        val wiki = WikipediaViewModel(news, languages, settings)
        val mine = MyArticlesViewModel(books, settings, BookService(books, languages), BookStatsService(books, languages, settings, reading))
        setContent {
            IdiomikoTheme {
                CompositionLocalProvider(LocalWindowWidth provides WindowWidth.COMPACT, LocalLearningLanguage provides LearningLanguageState(listOf(languageId to "Portuguese"), languageId) {}) {
                    Surface(color = MaterialTheme.colorScheme.surfaceContainerLow) { NewsScreen(onNavigate = {}, viewModel = viewModel, wiki = wiki, mine = mine) }
                }
            }
        }
        waitUntil(timeoutMillis = 10_000) { onAllNodes(hasText("O lobo volta à floresta")).fetchSemanticsNodes().isNotEmpty() }
        assertTrue(onAllNodes(androidx.compose.ui.test.hasContentDescription("Refresh")).fetchSemanticsNodes().isEmpty(), "no refresh button in the bar")
        val before = feed.fetches
        System.getenv("NEWS_TABS_SCREENSHOT")?.let { path ->
            waitForIdle()
            javax.imageio.ImageIO.write(onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
        }

        feed.offline = true
        onNodeWithTag("news-pull-indicator").assertExists()
        onAllNodes(hasText("O lobo volta à floresta"))[0].performTouchInput { swipeDown(startY = top + 10f, endY = top + 600f) }
        waitUntil(timeoutMillis = 10_000) { feed.fetches > before }
        waitUntil(timeoutMillis = 10_000) { onAllNodes(hasText("The news can't be reached right now")).fetchSemanticsNodes().isNotEmpty() }
        assertEquals(true, viewModel.state.value.allFailed)
    }
}
