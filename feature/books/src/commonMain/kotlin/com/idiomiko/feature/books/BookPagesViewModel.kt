package com.idiomiko.feature.books

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.idiomiko.core.domain.model.ReadingStage
import com.idiomiko.core.domain.parse.isSupported
import com.idiomiko.core.domain.repository.BookRepository
import com.idiomiko.core.domain.repository.LanguageRepository
import com.idiomiko.core.domain.service.ReadingService
import com.idiomiko.core.domain.stats.BookStatsCalculator
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

/**
 * One page of a book, as its lesson: [preview] is how it opens, [stagesDone] of [stageCount] are checked; [newWords]
 * and [knownPercent] are null until the page is counted.
 */
data class BookPageRow(
    val number: Int,
    val preview: String,
    val stagesDone: Int,
    val stageCount: Int,
    val newWords: Int? = null,
    val knownPercent: Int? = null,
) {
    val done: Boolean get() = stagesDone >= stageCount
}

data class BookPagesUiState(
    val loading: Boolean = true,
    val title: String = "",
    /** The book's id and source, for its cover. */
    val bookId: Long = 0,
    val sourceUri: String? = null,
    val rightToLeft: Boolean = false,
    /** The page the book is open at, which Continue goes on with. */
    val currentPage: Int = 1,
    val pages: List<BookPageRow> = emptyList(),
) {
    val pagesDone: Int get() = pages.count { it.done }
}

/** A book's pages, each a lesson of its own, with how far each has come and how hard it is. */
class BookPagesViewModel(
    private val bookId: Long,
    private val books: BookRepository,
    private val languages: LanguageRepository,
    private val reading: ReadingService,
) : ViewModel() {
    private val _state = MutableStateFlow(BookPagesUiState())
    val state: StateFlow<BookPagesUiState> = _state.asStateFlow()
    private var counting: Job? = null

    /** Reads the pages again: coming back from a lesson finds its stages and words as they are now. */
    fun load() {
        counting?.cancel()
        counting = viewModelScope.launch {
            val book = books.getBook(bookId) ?: return@launch _state.update { it.copy(loading = false) }
            val language = languages.getById(book.languageId)
            val pages = books.getPages(bookId).sortedBy { it.order }
            val stageCount = ReadingStage.of(hasQuestions = false).size
            val counted = _state.value.pages.associateBy { it.number }
            val rows = pages.mapIndexed { i, page ->
                val number = i + 1
                BookPageRow(
                    number = number,
                    preview = preview(page.text),
                    stagesDone = page.stages.count { it in ReadingStage.of(hasQuestions = false) },
                    stageCount = stageCount,
                    newWords = counted[number]?.newWords,
                    knownPercent = counted[number]?.knownPercent,
                )
            }
            val current = pages.indexOfFirst { it.id == book.currentPageId }.takeIf { it >= 0 }?.plus(1) ?: 1
            _state.update { BookPagesUiState(loading = false, title = book.title, bookId = book.id, sourceUri = book.sourceUri, rightToLeft = language?.rightToLeft == true, currentPage = current, pages = rows) }
            if (language == null || !language.isSupported) return@launch
            // Each page's words are counted in turn, the current page's first, and shown as they come.
            val index = reading.multiwordIndex(language)
            val order = pages.indices.sortedBy { if (it + 1 >= current) it - pages.size else it }
            for (i in order) {
                val stats = BookStatsCalculator.calculate(reading.renderItems(pages[i].text, language, index))
                val known = if (stats.distinctTerms > 0) 100 - stats.unknownPercent else null
                _state.update { s -> s.copy(pages = s.pages.map { if (it.number == i + 1) it.copy(newWords = stats.distinctUnknowns, knownPercent = known) else it }) }
            }
        }
    }

    private fun preview(text: String): String {
        val line = text.lineSequence().map { it.trim() }.firstOrNull { it.isNotEmpty() }.orEmpty()
        return if (line.length <= PREVIEW_LENGTH) line else line.take(PREVIEW_LENGTH).trimEnd() + "…"
    }

    private companion object {
        const val PREVIEW_LENGTH = 160
    }
}
