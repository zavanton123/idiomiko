package com.idiomiko.feature.news

import androidx.compose.foundation.LocalIndication
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.idiomiko.core.domain.model.BookListItem
import com.idiomiko.core.domain.repository.BookRepository
import com.idiomiko.core.domain.service.BookService
import com.idiomiko.core.domain.service.BookStatsService
import com.idiomiko.core.domain.settings.SettingsRepository
import com.idiomiko.core.ui.components.AppMenuItem
import com.idiomiko.core.ui.components.BookCover
import com.idiomiko.core.ui.components.ConfirmDialog
import com.idiomiko.core.ui.components.EmptyState
import com.idiomiko.core.ui.components.LocalWindowWidth
import com.idiomiko.core.ui.components.OverflowMenu
import com.idiomiko.core.ui.components.inLearnedScript
import com.idiomiko.core.ui.components.pressScale
import com.idiomiko.core.ui.i18n.tr
import com.idiomiko.core.ui.navigation.Route
import com.idiomiko.core.ui.theme.AppAccents
import com.idiomiko.core.ui.theme.AppBorders
import com.idiomiko.core.ui.theme.AppShapes
import com.idiomiko.core.ui.theme.AppSpacing
import com.idiomiko.core.ui.theme.AppText
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.onEach
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import kotlin.time.Instant

/** The articles opened in the language being learned: those still being read, and those finished, the latest opened first. */
data class MyArticlesUiState(
    val loading: Boolean = true,
    val reading: List<BookListItem> = emptyList(),
    val finished: List<BookListItem> = emptyList(),
)

/** The news and wiki articles opened, kept for good as texts of their own though the feeds move on. */
class MyArticlesViewModel(
    books: BookRepository,
    settings: SettingsRepository,
    private val bookService: BookService,
    private val bookStats: BookStatsService,
) : ViewModel() {
    private val counting = mutableSetOf<Long>()

    val state: StateFlow<MyArticlesUiState> = combine(books.observeNewsArticles().onEach(::countWords), settings.settings) { articles, prefs ->
        val mine = articles.filter { it.languageId == prefs.currentLanguageId }.sortedByDescending { it.lastOpened ?: Instant.DISTANT_PAST }
        MyArticlesUiState(loading = false, reading = mine.filterNot { it.isCompleted }, finished = mine.filter { it.isCompleted })
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), MyArticlesUiState())

    fun delete(article: BookListItem) {
        viewModelScope.launch { bookService.delete(article.id) }
    }

    /** Works out the share of their words known for articles not counted yet, as the books list does. */
    private fun countWords(articles: List<BookListItem>) {
        val missing = articles.filter { it.stats == null && counting.add(it.id) }
        if (missing.isEmpty()) return
        viewModelScope.launch { missing.forEach { runCatching { bookStats.stats(it.id) } } }
    }
}

/** The articles opened, under the tabs: those being read, then those finished; each opens where it was left. */
@Composable
internal fun MyArticlesContent(state: MyArticlesUiState, onNavigate: (Route) -> Unit, onDelete: (BookListItem) -> Unit, modifier: Modifier = Modifier, tabs: @Composable () -> Unit = {}) {
    val compact = LocalWindowWidth.current.isCompact
    var deleting by remember { mutableStateOf<BookListItem?>(null) }
    Box(modifier.fillMaxSize(), contentAlignment = Alignment.TopCenter) {
        NewsPage(compact) {
            part(gap = !compact) { tabs() }
            if (!state.loading && state.reading.isEmpty() && state.finished.isEmpty()) {
                part { EmptyState(tr("Articles you open from the news sites and the wikis stay here, to come back to.")) }
            }
            section(tr("In progress"), "reading", state.reading, onNavigate) { deleting = it }
            section(tr("Finished"), "finished", state.finished, onNavigate) { deleting = it }
        }
    }
    deleting?.let { article ->
        ConfirmDialog(
            title = tr("Delete this article?"),
            text = tr("\"{0}\" and how far you got in it are deleted. The words you saved stay.", article.title),
            confirmLabel = tr("Delete"),
            destructive = true,
            onConfirm = { deleting = null; onDelete(article) },
            onDismiss = { deleting = null },
        )
    }
}

private fun androidx.compose.foundation.lazy.LazyListScope.section(
    title: String,
    tag: String,
    articles: List<BookListItem>,
    onNavigate: (Route) -> Unit,
    onDelete: (BookListItem) -> Unit,
) {
    if (articles.isEmpty()) return
    part(key = "title-$tag") { Text(title, style = AppText.sectionTitle, modifier = Modifier.testTag("my-articles-$tag")) }
    articles.forEach { article -> part(key = article.id) { ArticleRow(article, onOpen = { onNavigate(Route.Read(article.id)) }, onDelete = { onDelete(article) }) } }
}

/** An article as a card: its cover, title, where it is from and how far it has come, the share of its words known, and its menu. */
@Composable
private fun ArticleRow(article: BookListItem, onOpen: () -> Unit, onDelete: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    val shape = AppShapes.card
    val press = remember { MutableInteractionSource() }
    Row(
        Modifier.fillMaxWidth().pressScale(press).clip(shape).border(AppBorders.hairline(colors.outlineVariant), shape).background(colors.surface)
            .clickable(press, LocalIndication.current, onClick = onOpen)
            .testTag("my-article-${article.id}")
            .padding(start = AppSpacing.m, top = AppSpacing.m, bottom = AppSpacing.m, end = AppSpacing.xs),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(AppSpacing.m),
    ) {
        BookCover(article.title, COVER, titled = false)
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(AppSpacing.xxs)) {
            Text(article.title.inLearnedScript(), style = AppText.itemTitle, maxLines = 2, overflow = TextOverflow.Ellipsis)
            Text(placeOf(article), style = MaterialTheme.typography.bodyMedium, color = colors.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis)
            article.stats?.takeIf { it.distinctTerms > 0 }?.let { stats ->
                val known = 100 - stats.unknownPercent
                Text(tr("{0}% known", known), style = AppText.labelStrong, color = if (known >= COMFORTABLE) AppAccents.green else AppAccents.orange)
            }
        }
        OverflowMenu(tr("Actions"), buttonModifier = Modifier.testTag("my-article-menu-${article.id}")) { close ->
            AppMenuItem(text = { Text(tr("Delete"), color = colors.error) }, onClick = { close(); onDelete() })
        }
    }
}

/** Where the article is from, by its site's address, and the page the reader is on in a long one being read. */
private fun placeOf(article: BookListItem): String {
    val site = article.sourceUri?.substringAfter("://")?.substringBefore('/')?.removePrefix("www.").orEmpty()
    val place = tr("Page {0} of {1}", article.currentPage, article.pageCount).takeIf { article.pageCount > 1 && !article.isCompleted }
    return listOfNotNull(site.takeIf { it.isNotEmpty() }, place).joinToString(" · ")
}

private val COVER = 44.dp

/** The share known from which a text reads well, as the books list colours it (green from there, orange below). */
private const val COMFORTABLE = 50
