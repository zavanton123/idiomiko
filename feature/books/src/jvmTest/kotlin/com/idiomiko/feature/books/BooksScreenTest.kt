package com.idiomiko.feature.books

import androidx.compose.foundation.layout.Column
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.graphics.toAwtImage
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.test.ComposeUiTest
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.isRoot
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.unit.Density
import com.idiomiko.core.domain.dictionary.PackState
import androidx.compose.ui.test.runDesktopComposeUiTest
import com.idiomiko.core.domain.model.BookListItem
import com.idiomiko.core.domain.model.BookStats
import com.idiomiko.core.domain.model.TermStatus
import com.idiomiko.core.ui.components.AppTopBar
import com.idiomiko.core.ui.components.LearningLanguageState
import com.idiomiko.core.ui.components.LocalLearningLanguage
import com.idiomiko.core.ui.components.NavSection
import com.idiomiko.core.ui.components.ProvideWindowWidth
import com.idiomiko.core.ui.theme.IdiomikoTheme
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onAllNodesWithContentDescription
import kotlin.test.assertTrue
import androidx.compose.ui.test.hasScrollToIndexAction
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performScrollToNode
import java.io.File
import javax.imageio.ImageIO
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.time.Clock
import kotlin.time.Duration.Companion.days
import kotlin.time.Duration.Companion.hours
import kotlin.time.Duration.Companion.minutes

@OptIn(ExperimentalTestApi::class)
class BooksScreenTest {

    private val now = Clock.System.now()

    private fun book(id: Long, title: String, page: Int, pages: Int, words: Int, opened: kotlin.time.Duration?, finished: Boolean, unknownPercent: Int, tags: List<String> = emptyList(), sourceUri: String? = null) = BookListItem(
        id = id,
        title = title,
        languageId = 1,
        languageName = "Portuguese",
        tags = tags,
        currentPage = page,
        pageCount = pages,
        wordCount = words,
        lastOpened = opened?.let { now - it },
        isCompleted = finished,
        isArchived = false,
        stats = BookStats(100, unknownPercent, unknownPercent, mapOf(TermStatus.UNKNOWN to unknownPercent, TermStatus.WELL_KNOWN to 100 - unknownPercent)),
        sourceUri = sourceUri,
    )

    private val books = listOf(
        book(1, "Long text", 3, 5, 1223, 2.minutes, finished = false, unknownPercent = 31, tags = listOf("news", "travel")),
        book(2, "Um sábado tranquilo", 1, 1, 103, 54.minutes, finished = true, unknownPercent = 26, tags = listOf("travel"), sourceUri = "https://www.example.com/books/sabado"),
        book(3, "Demo", 2, 2, 386, 1.hours, finished = true, unknownPercent = 39),
        book(4, "Short Demo", 1, 1, 96, 70.minutes, finished = true, unknownPercent = 24),
        book(5, "A Maldição", 1, 1, 163, 4.days, finished = true, unknownPercent = 61, tags = listOf("news")),
        book(6, "Not opened", 1, 3, 420, null, finished = false, unknownPercent = 80),
    )

    /** The books a bulk action was asked for, by action. */
    private val bulk = mutableMapOf<String, List<String>>()

    private fun ComposeUiTest.show(library: List<BookListItem> = books, phone: Boolean = false) = setContent {
        var state by remember { mutableStateOf(BooksUiState(loading = false, books = library)) }
        IdiomikoTheme {
            ProvideWindowWidth {
                CompositionLocalProvider(LocalLearningLanguage provides LearningLanguageState(listOf(1L to "Portuguese"), 1L) {}) {
                    Surface(color = MaterialTheme.colorScheme.surfaceContainerLow) {
                        Column {
                            AppTopBar(title = "Idiomiko", onNavigate = {}, section = NavSection.BOOKS)
                            val callbacks = BooksCallbacks(
                                    onSort = { state = state.copy(sort = it) },
                                    onProgress = { state = state.copy(progress = it) },
                                    onTags = { tags, all -> state = state.copy(tags = tags, matchAllTags = all) },
                                    onView = { state = state.copy(view = it) },
                                    onToggle = { book -> state = state.copy(selected = if (book.id in state.selected) state.selected - book.id else state.selected + book.id) },
                                    onSelectAll = { all -> state = state.copy(selected = if (all) state.filteredBooks.map { it.id }.toSet() else emptySet()) },
                                    onArchiveSelected = { bulk["archive"] = state.selectedBooks.map { it.title } },
                                    onDeleteSelected = { bulk["delete"] = state.selectedBooks.map { it.title } },
                                )
                            if (phone) PhoneBooksContent(state, callbacks, onDone = {}) else BooksContent(state, callbacks)
                        }
                    }
                }
            }
        }
    }

    @Test
    fun theTableShowsReadingProgressStatusAndVocabulary() = runDesktopComposeUiTest(width = 1600, height = 1000) {
        show()
        waitForIdle()
        System.getenv("BOOKS_SCREENSHOT")?.let { save(it) }

        // The card of the book being read gives its page and the minutes left; its row gives the page as its status.
        onNodeWithText("Page 3 of 5 · 13 min left").assertExists()
        onNodeWithText("Page 3 of 5").assertExists()
        onNodeWithText("CONTINUE READING").assertExists()
        // The table lists every book, the one on the card too.
        assertEquals(2, onAllNodesWithText("Long text").fetchSemanticsNodes().size)
        assertTrue(onAllNodesWithText("40%").fetchSemanticsNodes().isNotEmpty())
        // The tab, and the four finished books' pills.
        onNodeWithText("Reading 1").assertExists()
        assertEquals(4, onAllNodesWithText("Finished").fetchSemanticsNodes().size)
        onNode(hasScrollToIndexAction()).performScrollToNode(hasText("6 books · 2,391 words"))
        onNodeWithText("6 books · 2,391 words").assertExists()
        // A book never opened has no time.
        onNodeWithText("—").assertExists()
    }

    /** Continue goes on with what was read last and not finished: a news article read since the book, though it is not listed with them. */
    @Test
    fun continueGoesOnWithAnArticleReadSinceTheBook() {
        val article = book(9, "O lobo volta", 1, 1, 200, 1.minutes, finished = false, unknownPercent = 20)
        val state = BooksUiState(loading = false, books = books, articles = listOf(article))
        assertEquals("O lobo volta", state.continueWith?.title)
        assertEquals("Long text", state.copy(articles = listOf(article.copy(isCompleted = true))).continueWith?.title, "a finished article leaves the book")
        assertTrue(state.filteredBooks.none { it.id == 9L }, "articles stay out of the books list")
    }

    /** A filter matching only the book on the Continue card still lists it in the table. */
    @Test
    fun aFilterMatchingOnlyTheContinuedBookListsIt() = runDesktopComposeUiTest(width = 1600, height = 1000) {
        show()
        onNodeWithTag("progress-READING").performClick()
        waitForIdle()
        onNodeWithText("CONTINUE READING").assertExists()
        onNodeWithTag("book-row-1").assertExists()
        onNodeWithText("No other books yet").assertDoesNotExist()
        onNodeWithText("No books match these filters.").assertDoesNotExist()
    }

    /** A phone library holding only the book being read shows its card and no claim that filters hide the rest. */
    @Test
    fun aPhoneLibraryOfOnlyTheContinuedBookOffersOtherBooks() = runDesktopComposeUiTest(width = 420, height = 900) {
        show(books.take(1), phone = true)
        waitForIdle()
        onNodeWithText("CONTINUE READING").assertExists()
        // A new book is added from a button on the page, under the book being read.
        onNodeWithTag("phone-new-book").assertExists()
        assertTrue(onNodeWithTag("phone-new-book").fetchSemanticsNode().boundsInRoot.top > onNodeWithTag("continue-card").fetchSemanticsNode().boundsInRoot.bottom)
        System.getenv("BOOKS_PHONE_SCREENSHOT")?.let { save(it) }
        onNode(hasScrollToIndexAction()).performScrollToNode(hasText("No other books yet"))
        onNodeWithText("No other books yet").assertExists()
        onNodeWithText("No books match these filters.").assertDoesNotExist()
        System.getenv("BOOKS_EMPTY_SCREENSHOT")?.let { save(it.replace(".png", "-phone.png")) }
    }

    @Test
    fun theProgressTabsKeepOnlyMatchingBooks() = runDesktopComposeUiTest(width = 1600, height = 1000) {
        show()
        onNodeWithTag("progress-NOT_STARTED").performClick()
        waitForIdle()
        onNodeWithText("1 book · 420 words").assertExists()
        onNodeWithText("Not opened").assertExists()
        // Only in the card of the book being read, which the filter leaves out of the table.
        assertEquals(1, onAllNodesWithText("Long text").fetchSemanticsNodes().size)
    }

    @Test
    fun selectingBooksOffersTheBulkActions() = runDesktopComposeUiTest(width = 1600, height = 1000) {
        show()
        assertEquals(0, onAllNodesWithContentDescription("Select Long text").fetchSemanticsNodes().size, "no checkboxes until Select")
        onNode(hasScrollToIndexAction()).performScrollToNode(hasTestTag("select-books"))
        onNodeWithTag("select-books").performClick()
        onNodeWithContentDescription("Select Long text").performScrollTo()
        onNodeWithContentDescription("Select Long text").performClick()
        onNodeWithContentDescription("Select Demo").performClick()
        onNodeWithText("2 of 6 selected").assertExists()
        System.getenv("BOOKS_SELECTED_SCREENSHOT")?.let { save(it) }
        onNodeWithText("Archive").performScrollTo().performClick()
        waitForIdle()
        assertEquals(listOf("Long text", "Demo"), bulk["archive"])

        onNodeWithContentDescription("Select all books").performClick()
        onNodeWithText("6 of 6 selected").assertExists()
        onNodeWithTag("done-selecting").performClick()
        assertEquals(0, onAllNodesWithContentDescription("Select Long text").fetchSemanticsNodes().size)
    }

    @Test
    fun cardsCanBeSelectedToo() = runDesktopComposeUiTest(width = 1600, height = 1000) {
        show()
        onNodeWithContentDescription("grid view").performClick()
        System.getenv("BOOKS_GRID_SCREENSHOT")?.let { save(it) }
        onNode(hasScrollToIndexAction()).performScrollToNode(hasTestTag("select-books"))
        onNodeWithTag("select-books").performClick()
        onNodeWithContentDescription("Select Short Demo").performClick()
        onNodeWithText("1 of 6 selected").assertExists()
        onNodeWithText("Delete").performScrollTo().performClick()
        waitForIdle()
        assertEquals(listOf("Short Demo"), bulk["delete"])
        onNodeWithTag("done-selecting").performClick()
        assertEquals(0, onAllNodesWithText("1 of 6 selected").fetchSemanticsNodes().size)
    }

    @Test
    fun progressCountsThePagesFinishedAndIsFullOnlyOnceFinished() {
        assertEquals(40, books[0].progressPercent)
        assertEquals(100, books[1].progressPercent)
        assertEquals(0, books[5].progressPercent)
        assertEquals(75, book(7, "Last page", 4, 4, 10, 1.minutes, finished = false, unknownPercent = 0).progressPercent)
        assertEquals(0, book(8, "One page", 1, 1, 10, 1.minutes, finished = false, unknownPercent = 0).progressPercent)
    }

    private fun ComposeUiTest.save(path: String) {
        waitForIdle()
        ImageIO.write(onAllNodes(isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
    }

    /** A phone shows the book being read as a card, the library as cards, and sorts and filters from sheets. */
    @Test
    fun aPhoneListsBooksAsCardsAndFiltersFromSheets() = runDesktopComposeUiTest(width = 400, height = 1400) {
        val opened = mutableListOf<String>()
        setContent {
            var state by remember { mutableStateOf(BooksUiState(loading = false, books = books)) }
            IdiomikoTheme {
                ProvideWindowWidth {
                    CompositionLocalProvider(LocalLearningLanguage provides LearningLanguageState(listOf(1L to "Portuguese"), 1L) {}) {
                        Surface(color = MaterialTheme.colorScheme.surfaceContainerLow) {
                            Column {
                                AppTopBar(title = "Books", onNavigate = {}, section = NavSection.BOOKS)
                                PhoneBooksContent(
                                    state,
                                    BooksCallbacks(
                                        onOpen = { opened += it.title },
                                        onSort = { state = state.copy(sort = it) },
                                        onProgress = { state = state.copy(progress = it) },
                                        onTags = { tags, all -> state = state.copy(tags = tags, matchAllTags = all) },
                                        onToggle = { book -> state = state.copy(selected = if (book.id in state.selected) state.selected - book.id else state.selected + book.id) },
                                        onSelectAll = { all -> state = state.copy(selected = if (all) state.filteredBooks.map { it.id }.toSet() else emptySet()) },
                                        onArchiveSelected = { bulk["archive"] = state.selectedBooks.map { it.title } },
                                    ),
                                    onDone = { state = state.copy(selected = emptySet()) },
                                )
                            }
                        }
                    }
                }
            }
        }
        waitForIdle()
        onNodeWithText("Page 3 of 5 · 13 min left").assertExists()
        onNodeWithText("Pages read").assertExists()
        onNodeWithText("69%").assertExists()
        onNodeWithText("Your library").assertDoesNotExist()
        onNodeWithText("Read, learn, and build your vocabulary with every text.").assertDoesNotExist()
        assertEquals(1, onAllNodesWithText("Long text").fetchSemanticsNodes().size)
        onNodeWithTag("book-row-1").assertDoesNotExist()
        onNodeWithText("103 words · 2 min").assertExists()
        onNodeWithText("74% known").assertExists()
        System.getenv("BOOKS_SCREENSHOT")?.let { save(it.replace(".png", "-phone.png")) }

        // The status, the tags and the order share one sheet behind Filters.
        onNodeWithTag("phone-filters").performClick()
        onNodeWithTag("status-NOT_STARTED").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("book-row-6").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("too hard now").assertExists()
        onNodeWithTag("status-ALL").performClick()
        onNodeWithTag("sort-TITLE").performClick()

        // The full tag filter, applied at once.
        onNodeWithTag("tag-filter").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("tag-news").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("tag-news").performClick()
        onNodeWithTag("apply-tags").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("Demo").fetchSemanticsNodes().isEmpty() }
        onNodeWithText("A Maldição").assertExists()

        // The bar has no menu: each book has its checkbox, and the card itself opens the book.
        onNodeWithContentDescription("List actions").assertDoesNotExist()
        onNodeWithTag("book-row-5").performClick()
        assertEquals(listOf("A Maldição"), opened)
        onNodeWithText("1 of 2 selected").assertDoesNotExist()
        onNodeWithContentDescription("Select A Maldição").performClick()
        onNodeWithText("1 of 2 selected").assertExists()
        onNodeWithText("CONTINUE READING").assertDoesNotExist()
        onNodeWithTag("book-row-1").assertExists()
        onNodeWithText("Archive").performClick()
        assertEquals(listOf("A Maldição"), bulk["archive"])
        onNodeWithTag("done-selecting").performClick()
        onNodeWithText("CONTINUE READING").assertExists()
        assertEquals(1, onAllNodesWithContentDescription("Select A Maldição").fetchSemanticsNodes().size, "the checkbox stays")
    }

    @Test
    fun phoneBookControlsFitAtLargeText() = runDesktopComposeUiTest(width = 400, height = 860) {
        setContent {
            IdiomikoTheme {
                ProvideWindowWidth {
                    val density = LocalDensity.current
                    CompositionLocalProvider(
                        LocalDensity provides Density(density.density, 1.3f),
                        LocalLearningLanguage provides LearningLanguageState(listOf(1L to "Portuguese"), 1L) {},
                    ) {
                        Surface(color = MaterialTheme.colorScheme.surfaceContainerLow) {
                            PhoneBooksContent(BooksUiState(loading = false, books = books), BooksCallbacks(), onDone = {})
                        }
                    }
                }
            }
        }
        waitForIdle()
        val rootWidth = onAllNodes(isRoot())[0].fetchSemanticsNode().size.width
        listOf("phone-filters").forEach { tag ->
            val node = onNodeWithTag(tag).assertIsDisplayed().fetchSemanticsNode()
            assertTrue(node.positionInRoot.x >= 0f && node.positionInRoot.x + node.size.width <= rootWidth, "$tag stays inside the viewport at 130% text")
        }
    }

    /** An empty library offers the language's free book pack, and the offer waits while it downloads. */
    @Test
    fun anEmptyLibraryOffersTheBookPack() = runDesktopComposeUiTest(width = 1600, height = 1000) {
        var state by mutableStateOf(BooksUiState(loading = false, books = emptyList(), languages = emptyList(), currentLanguageId = 1, packAvailable = true))
        var asked = 0
        setContent {
            IdiomikoTheme {
                ProvideWindowWidth {
                    CompositionLocalProvider(LocalLearningLanguage provides LearningLanguageState(listOf(1L to "Portuguese"), 1L) {}) {
                        Surface(color = MaterialTheme.colorScheme.surfaceContainerLow) {
                            Column {
                                AppTopBar(title = "Idiomiko", onNavigate = {}, section = NavSection.BOOKS)
                                BooksContent(state.copy(languages = listOf(com.idiomiko.core.domain.model.Language(id = 1, name = "Portuguese"))), BooksCallbacks(onDownloadBooks = { asked++ }))
                            }
                        }
                    }
                }
            }
        }
        onNodeWithText("Your library is empty").assertExists()
        System.getenv("BOOKS_EMPTY_SCREENSHOT")?.let { save(it) }
        onNodeWithTag("download-books").performClick()
        assertEquals(1, asked)
        state = state.copy(packState = PackState.Downloading(0.3f))
        waitForIdle()
        onNodeWithText("Downloading…").assertExists()
        onNodeWithTag("download-books").assertIsNotEnabled()
    }

    @Test
    fun theBooksCanBeFilteredByAnyOrAllOfSeveralTags() = runDesktopComposeUiTest(width = 1600, height = 1000) {
        show()
        waitForIdle()
        onNodeWithTag("tag-filter").performClick()
        onNodeWithTag("tag-news").performClick()
        onNodeWithTag("tag-travel").performClick()
        onNodeWithTag("apply-tags").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("3 books · 1,489 words").fetchSemanticsNodes().isNotEmpty() }
        for (title in listOf("Long text", "Um sábado tranquilo", "A Maldição")) assertTrue(onAllNodesWithText(title).fetchSemanticsNodes().isNotEmpty(), title)
        assertEquals(0, onAllNodesWithText("Demo").fetchSemanticsNodes().size)

        onNodeWithTag("tag-filter").performClick()
        onNodeWithTag("match-all").performClick()
        onNodeWithTag("apply-tags").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("1 book · 1,223 words").fetchSemanticsNodes().isNotEmpty() }
        // On the card of the book being read, and as the one row of the table.
        assertEquals(2, onAllNodesWithText("Long text").fetchSemanticsNodes().size)
    }

}
