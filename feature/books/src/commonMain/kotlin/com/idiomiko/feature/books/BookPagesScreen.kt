package com.idiomiko.feature.books

import com.idiomiko.core.ui.components.rememberBookCover
import com.idiomiko.core.ui.components.PictureCover
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.LocalIndication
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.items
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextDirection
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.idiomiko.core.ui.components.AppIcons
import com.idiomiko.core.ui.components.AppMenuItem
import com.idiomiko.core.ui.components.OverflowMenu
import com.idiomiko.core.ui.components.AppTopBar
import com.idiomiko.core.ui.components.LoadingIndicator
import com.idiomiko.core.ui.components.LocalWindowWidth
import com.idiomiko.core.ui.components.NavSection
import com.idiomiko.core.ui.components.PrimaryButton
import com.idiomiko.core.ui.components.ScreenTitle
import com.idiomiko.core.ui.components.ScrollList
import com.idiomiko.core.ui.components.inLearnedScript
import com.idiomiko.core.ui.components.itemMotion
import com.idiomiko.core.ui.components.pressScale
import com.idiomiko.core.ui.i18n.tr
import com.idiomiko.core.ui.i18n.trPlural
import com.idiomiko.core.ui.navigation.Route
import com.idiomiko.core.ui.theme.AppAccents
import com.idiomiko.core.ui.theme.AppAlpha
import com.idiomiko.core.ui.theme.AppBorders
import com.idiomiko.core.ui.theme.AppShapes
import com.idiomiko.core.ui.theme.AppSpacing
import com.idiomiko.core.ui.theme.AppText
import org.koin.compose.viewmodel.koinViewModel
import org.koin.core.parameter.parametersOf

/**
 * A book's pages, each opening as a lesson of its own: how each begins, its stages done, its new words and the share
 * of them known; the way on from the page the book is open at.
 */
@Composable
fun BookPagesScreen(
    bookId: Long,
    onNavigate: (Route) -> Unit,
    onBack: () -> Unit,
    viewModel: BookPagesViewModel = koinViewModel(key = "book-pages-$bookId") { parametersOf(bookId) },
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    // Back from a page's lesson, its stages and words are read again.
    LaunchedEffect(Unit) { viewModel.load() }
    val compact = LocalWindowWidth.current.isCompact
    Scaffold(topBar = { AppTopBar(title = state.title.inLearnedScript(), onNavigate = onNavigate, section = NavSection.BOOKS, onBack = onBack) }) { padding ->
        if (state.loading) {
            LoadingIndicator(Modifier.padding(padding))
            return@Scaffold
        }
        Box(Modifier.padding(padding).fillMaxSize(), contentAlignment = Alignment.TopCenter) {
            ScrollList(
                Modifier.widthIn(max = PAGES_WIDTH).fillMaxSize(),
                contentPadding = PaddingValues(horizontal = if (compact) AppSpacing.l else AppSpacing.xxxl, vertical = AppSpacing.l),
                verticalArrangement = Arrangement.spacedBy(AppSpacing.m),
            ) {
                item {
                    Column(Modifier.padding(bottom = AppSpacing.s), verticalArrangement = Arrangement.spacedBy(AppSpacing.m)) {
                        val cover = rememberBookCover(state.bookId, state.sourceUri)
                        // The book's cover beside its title, where it has one of its own.
                        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.xl)) {
                            if (cover != null) PictureCover(cover, if (compact) PAGES_COVER_COMPACT else PAGES_COVER)
                            Column(verticalArrangement = Arrangement.spacedBy(AppSpacing.m)) {
                                if (!compact) ScreenTitle(state.title.inLearnedScript())
                                Text(
                                    tr("{0} of {1} pages done", state.pagesDone, state.pages.size),
                                    style = MaterialTheme.typography.bodyLarge,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    modifier = Modifier.testTag("pages-done"),
                                )
                            }
                        }
                        PrimaryButton(
                            tr("Continue with page {0}", state.currentPage),
                            onClick = { onNavigate(Route.Read(bookId, state.currentPage)) },
                            modifier = Modifier.fillMaxWidth().testTag("continue-page"),
                            icon = AppIcons.MenuBook,
                        )
                    }
                }
                items(state.pages, key = { it.number }) { page ->
                    PageRow(
                        page,
                        current = page.number == state.currentPage,
                        rightToLeft = state.rightToLeft,
                        onEdit = { onNavigate(Route.EditPage(bookId, page.number)) },
                        modifier = itemMotion(),
                    ) { onNavigate(Route.Read(bookId, page.number)) }
                }
            }
        }
    }
}

/** A page as a card: its number, how it begins, its new words and the share known, its stages done, and its actions. */
@Composable
private fun PageRow(page: BookPageRow, current: Boolean, rightToLeft: Boolean, onEdit: () -> Unit, modifier: Modifier = Modifier, onOpen: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    val shape = AppShapes.card
    val press = remember { MutableInteractionSource() }
    Row(
        modifier.fillMaxWidth().pressScale(press).clip(shape)
            .border(AppBorders.hairline(if (current) colors.primary.copy(alpha = AppAlpha.half) else colors.outlineVariant), shape)
            .background(if (current) colors.primary.copy(alpha = AppAlpha.wash) else colors.surface)
            .clickable(press, LocalIndication.current, onClick = onOpen)
            .testTag("page-row-${page.number}")
            .padding(start = AppSpacing.m, top = AppSpacing.m, bottom = AppSpacing.m, end = AppSpacing.xs),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(AppSpacing.m),
    ) {
        val tile = when {
            page.done -> AppAccents.green
            current -> colors.primary
            else -> colors.onSurfaceVariant
        }
        Box(
            Modifier.size(NUMBER_TILE).clip(AppShapes.panel).background(tile.copy(alpha = AppAlpha.tint))
                .semantics { contentDescription = tr("Page {0}", page.number) },
            contentAlignment = Alignment.Center,
        ) {
            Text("${page.number}", style = AppText.itemTitle, color = tile, maxLines = 1, softWrap = false)
        }
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(AppSpacing.xxs)) {
            Text(
                page.preview.inLearnedScript(),
                style = MaterialTheme.typography.bodyLarge.copy(textDirection = if (rightToLeft) TextDirection.Rtl else TextDirection.Ltr),
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
            )
            PageWords(page)
        }
        StageRing(page)
        OverflowMenu(tr("Actions"), buttonModifier = Modifier.testTag("page-menu-${page.number}")) { close ->
            AppMenuItem(text = { Text(tr("Edit page")) }, onClick = { close(); onEdit() })
        }
    }
}

/** The page's new words, and the share of its words known, in green or orange as the books show it; "…" until counted. */
@Composable
private fun PageWords(page: BookPageRow) {
    val colors = MaterialTheme.colorScheme
    val newWords = page.newWords
    Row(Modifier.testTag("page-words-${page.number}"), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.s)) {
        if (newWords == null) {
            Text("…", style = MaterialTheme.typography.bodyMedium, color = colors.onSurfaceVariant)
            return@Row
        }
        Text(trPlural(newWords, "{0} new word", "{0} new words"), style = MaterialTheme.typography.bodyMedium, color = if (newWords > 0) colors.primary else colors.onSurfaceVariant, maxLines = 1)
        page.knownPercent?.let { percent ->
            Text("·", style = MaterialTheme.typography.bodyMedium, color = colors.onSurfaceVariant)
            Text(tr("{0}% known", percent), style = AppText.labelStrong, color = knownColor(percent), maxLines = 1, softWrap = false)
        }
    }
}

/** The page's stages done, as a ring with the count in it; a page with every stage done is a green tick. */
@Composable
private fun StageRing(page: BookPageRow) {
    val colors = MaterialTheme.colorScheme
    val description = if (page.done) tr("Finished") else tr("{0} of {1} stages done", page.stagesDone, page.stageCount)
    Box(Modifier.size(STAGE_RING).semantics { contentDescription = description }.testTag("page-stages-${page.number}"), contentAlignment = Alignment.Center) {
        if (page.done) {
            Box(Modifier.fillMaxSize().clip(AppShapes.circle).background(AppAccents.green))
            Icon(Icons.Default.Check, contentDescription = null, tint = AppAccents.onAccent, modifier = Modifier.size(STAGE_RING * 0.45f))
            return@Box
        }
        val track = colors.surfaceContainerHighest
        val fill = colors.primary
        val share = page.stagesDone.toFloat() / page.stageCount.coerceAtLeast(1)
        Canvas(Modifier.fillMaxSize()) {
            val stroke = size.width * RING_STROKE
            val inset = stroke / 2
            val arc = Size(size.width - stroke, size.height - stroke)
            drawArc(track, 0f, 360f, useCenter = false, topLeft = Offset(inset, inset), size = arc, style = Stroke(stroke))
            if (share > 0f) drawArc(fill, -90f, 360f * share, useCenter = false, topLeft = Offset(inset, inset), size = arc, style = Stroke(stroke))
        }
        Text("${page.stagesDone}/${page.stageCount}", style = AppText.label, color = if (page.stagesDone == 0) colors.onSurfaceVariant else colors.onSurface, maxLines = 1, softWrap = false)
    }
}

private val PAGES_WIDTH = 900.dp
private val NUMBER_TILE = 44.dp
private val STAGE_RING = 44.dp
private const val RING_STROKE = 0.1f

/** The width of the book's cover over its pages, on a phone and wider. */
private val PAGES_COVER_COMPACT = 72.dp
private val PAGES_COVER = 112.dp
