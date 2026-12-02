package com.idiomiko.feature.stats

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.toAwtImage
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.onRoot
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.runDesktopComposeUiTest
import com.idiomiko.core.data.db.DatabaseDriverFactory
import com.idiomiko.core.data.db.DatabaseProvider
import com.idiomiko.core.data.repository.FlashcardRepositoryImpl
import com.idiomiko.core.data.repository.LanguageRepositoryImpl
import com.idiomiko.core.data.repository.LearningStatsRepositoryImpl
import com.idiomiko.core.data.repository.TermRepositoryImpl
import com.idiomiko.core.data.repository.WordsReadRepositoryImpl
import com.idiomiko.core.domain.flashcards.CardState
import com.idiomiko.core.domain.flashcards.FlashcardReview
import com.idiomiko.core.domain.flashcards.Rating
import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.model.Term
import com.idiomiko.core.domain.model.TermStatus
import com.idiomiko.core.domain.model.WordsReadEntry
import com.idiomiko.core.domain.service.StatsService
import com.idiomiko.core.ui.components.PageColumn
import com.idiomiko.core.ui.components.ProvideWindowWidth
import com.idiomiko.core.ui.navigation.Route
import com.idiomiko.core.ui.theme.IdiomikoTheme
import java.io.File
import java.sql.DriverManager
import javax.imageio.ImageIO
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue
import kotlin.time.Clock
import kotlin.time.Duration.Companion.hours
import kotlin.time.Instant
import kotlinx.coroutines.runBlocking
import kotlinx.datetime.LocalDate
import kotlinx.datetime.TimeZone
import kotlinx.datetime.atStartOfDayIn

/** The statistics of the language being learned, worked out from what the database records. */
@OptIn(ExperimentalTestApi::class)
class StatsScreenTest {
    private val file = File.createTempFile("idiomiko-stats", ".db").also { it.delete() }
    private val provider = DatabaseProvider(DatabaseDriverFactory(file))
    private val zone = TimeZone.UTC
    private val today = LocalDate(2026, 10, 7)
    private val clock = object : Clock { override fun now(): Instant = today.atStartOfDayIn(zone) + 15.hours }
    private val stats = StatsService(WordsReadRepositoryImpl(provider, zone), LearningStatsRepositoryImpl(provider, zone), clock, zone)

    private fun at(daysAgo: Int): Instant = today.atStartOfDayIn(zone) - (daysAgo * 24).hours + 12.hours

    private val portuguese = runBlocking {
        val id = LanguageRepositoryImpl(provider).save(Language(name = "Portuguese"))
        val words = WordsReadRepositoryImpl(provider, zone)
        // Read on the last three days, and on four days in a row a month ago.
        for ((daysAgo, count) in listOf(0 to 300, 1 to 450, 2 to 120, 30 to 200, 31 to 200, 32 to 200, 33 to 200)) {
            words.add(WordsReadEntry(languageId = id, pageId = null, readAt = at(daysAgo), wordCount = count))
        }
        val terms = TermRepositoryImpl(provider)
        val saved = listOf(TermStatus.NEW_1, TermStatus.NEW_1, TermStatus.LEARNING_3, TermStatus.WELL_KNOWN, TermStatus.WELL_KNOWN, TermStatus.WELL_KNOWN, TermStatus.IGNORED)
            .mapIndexed { i, status -> terms.save(Term(languageId = id, text = "palavra$i", textLc = "palavra$i", status = status)) }
        // Two words were saved this week (one of them today), the others three weeks ago; only the words being learned count as saved.
        DriverManager.getConnection("jdbc:sqlite:${file.absolutePath}").use { c ->
            saved.drop(2).forEach { c.createStatement().execute("UPDATE terms SET created_at = ${at(21).toEpochMilliseconds()} WHERE id = $it") }
            c.createStatement().execute("UPDATE terms SET created_at = ${at(0).toEpochMilliseconds()} WHERE id = ${saved[0]}")
            c.createStatement().execute("UPDATE terms SET created_at = ${at(1).toEpochMilliseconds()} WHERE id = ${saved[1]}")
        }
        val cards = FlashcardRepositoryImpl(provider)
        for ((i, rating) in listOf(Rating.GOOD, Rating.AGAIN, Rating.EASY, Rating.GOOD).withIndex()) {
            cards.addReview(FlashcardReview(termId = saved[i % 2], at = at(i), rating = rating, stateBefore = CardState.REVIEW, intervalDays = 1, elapsedDays = 1))
        }
        id
    }

    /** With nothing read, saved or reviewed, the page is one message and a way to start. */
    @Test
    fun aLanguageWithNothingYetGetsOneMessage() = runDesktopComposeUiTest(width = 1586, height = 1000) {
        val empty = runBlocking { stats.overview(portuguese, "Portuguese") }.copy(wordsRead = 0, termsByStatus = emptyMap(), reviewsTotal = 0)
        val visited = mutableListOf<Route>()
        setContent {
            IdiomikoTheme {
                ProvideWindowWidth {
                    Surface(color = MaterialTheme.colorScheme.surfaceContainerLow) {
                        PageColumn(PaddingValues()) { StatsContent(StatsUiState(loading = false, overview = empty), onNavigate = { visited += it }) }
                    }
                }
            }
        }
        waitUntil(timeoutMillis = 5_000) { onAllNodes(hasText("Nothing to count yet")).fetchSemanticsNodes().isNotEmpty() }
        assertEquals(0, onAllNodes(hasText("Study activity")).fetchSemanticsNodes().size)
        System.getenv("STATS_EMPTY_SCREENSHOT")?.let { path ->
            waitForIdle()
            ImageIO.write(onRoot().captureToImage().toAwtImage(), "png", File(path))
        }
        onNodeWithTag("stats-start").performClick()
        assertEquals(listOf<Route>(Route.Books), visited)
    }

    /** On a phone the bar holds the title, so the figures start right under it, with no empty heading's gap above them. */
    @Test
    fun aPhoneStartsWithTheFigures() = runDesktopComposeUiTest(width = 400, height = 900) {
        val overview = runBlocking { stats.overview(portuguese, "Portuguese") }
        setContent {
            IdiomikoTheme {
                androidx.compose.runtime.CompositionLocalProvider(com.idiomiko.core.ui.components.LocalWindowWidth provides com.idiomiko.core.ui.components.WindowWidth.COMPACT) {
                    Surface(color = MaterialTheme.colorScheme.surfaceContainerLow) {
                        PageColumn(PaddingValues()) { StatsContent(StatsUiState(loading = false, overview = overview)) }
                    }
                }
            }
        }
        waitUntil(timeoutMillis = 5_000) { onAllNodes(hasText("Words read")).fetchSemanticsNodes().isNotEmpty() }
        System.getenv("STATS_PHONE_SCREENSHOT")?.let { path ->
            waitForIdle()
            ImageIO.write(onRoot().captureToImage().toAwtImage(), "png", File(path))
        }
        val top = onAllNodes(hasText("Words read")).fetchSemanticsNodes().first().positionInRoot.y
        assertTrue(top < 45f, "the first figure starts under the bar, not after an empty heading: $top")
    }

    @Test
    fun theOverviewCountsReadingWordsAndReviews() = runDesktopComposeUiTest(width = 1586, height = 1900) {
        val overview = runBlocking { stats.overview(portuguese, "Portuguese") }
        assertEquals(1670, overview.wordsRead)
        assertEquals(870, overview.wordsReadThisWeek)
        assertEquals(7, overview.daysRead)
        assertEquals(4, overview.streak)
        assertEquals(4, overview.longestStreak)
        assertEquals(overview.study.streak, overview.streak)
        assertEquals(3, overview.known)
        assertEquals(3, overview.learning)
        assertEquals(1, overview.ignored)
        assertEquals(2, overview.savedThisWeek)
        assertEquals(1, overview.savedToday)
        assertEquals(listOf(0, 0, 0, 0, 0, 0, 0, 0, 1, 0, 0, 2), overview.savedByWeek)
        assertEquals(4, overview.reviewsTotal)
        assertEquals(75, overview.rememberedPercent)

        val summary = runBlocking { stats.summary() }
        val visited = mutableListOf<Route>()
        setContent {
            IdiomikoTheme {
                ProvideWindowWidth {
                    Surface(color = MaterialTheme.colorScheme.surfaceContainerLow) {
                        PageColumn(PaddingValues()) { StatsContent(StatsUiState(loading = false, overview = overview, summary = summary), onNavigate = { visited += it }) }
                    }
                }
            }
        }
        waitUntil(timeoutMillis = 5_000) { onAllNodes(hasText("Study activity")).fetchSemanticsNodes().isNotEmpty() }
        System.getenv("STATS_SCREENSHOT")?.let { path ->
            waitForIdle()
            ImageIO.write(onRoot().captureToImage().toAwtImage(), "png", File(path))
        }
        // In its tile, as the year and total of the language in the table, and at the top of the cumulative chart.
        assertEquals(4, onAllNodesWithText("1,670").fetchSemanticsNodes().size)
        // The streak counts the flashcards three days ago, as the activity squares do: reading, reviews and words saved.
        onNodeWithText("4 days").assertExists()
        onNodeWithText("Longest: 4 days").assertExists()
        onNodeWithText("9 days studied in 2026").assertExists()
        onNodeWithText("Words saved today").assertExists()
        onNodeWithText("2 words saved this week").assertExists()
        onNodeWithText("3 words being learned").assertExists()
        onNodeWithText("4 reviews, remembered 75% of the time").assertExists()
        onNodeWithTag("heatmap").assertExists()
        onNodeWithTag("flashcard-stats-more").performClick()
        assertEquals(listOf<Route>(Route.FlashcardStats), visited)
    }
}
