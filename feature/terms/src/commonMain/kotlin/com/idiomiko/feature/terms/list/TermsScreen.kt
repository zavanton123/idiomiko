package com.idiomiko.feature.terms.list

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.hoverable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsHoveredAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Close
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.idiomiko.core.domain.language.LanguageCodes
import com.idiomiko.core.domain.model.Term
import com.idiomiko.core.domain.model.TermStatus
import com.idiomiko.core.domain.practice.PracticeSource
import com.idiomiko.core.domain.repository.TermListSort
import com.idiomiko.core.domain.repository.TermSortField
import com.idiomiko.core.domain.service.SentenceAudio
import com.idiomiko.core.ui.audio.SpeakButton
import com.idiomiko.core.ui.audio.Speaker
import com.idiomiko.core.ui.audio.rememberSpeaker
import com.idiomiko.core.ui.components.ActiveFilterSummary
import com.idiomiko.core.ui.components.AppCheckbox
import com.idiomiko.core.ui.components.AppDialogSurface
import com.idiomiko.core.ui.components.AppDivider
import com.idiomiko.core.ui.components.AppIconButton
import com.idiomiko.core.ui.components.AppIcons
import com.idiomiko.core.ui.components.AppMenu
import com.idiomiko.core.ui.components.AppMenuItem
import com.idiomiko.core.ui.components.AppSnackbar
import com.idiomiko.core.ui.components.AppTopBar
import com.idiomiko.core.ui.components.ButtonTone
import com.idiomiko.core.ui.components.ChipLeading
import com.idiomiko.core.ui.components.ConfirmDialog
import com.idiomiko.core.ui.components.EmptyState
import com.idiomiko.core.ui.components.IconButtonSize
import com.idiomiko.core.ui.components.IconButtonStyle
import com.idiomiko.core.ui.components.ListPager
import com.idiomiko.core.ui.components.LocalWindowWidth
import com.idiomiko.core.ui.components.NavSection
import com.idiomiko.core.ui.components.OverflowMenu
import com.idiomiko.core.ui.components.PrimaryButton
import com.idiomiko.core.ui.components.QuietButton
import com.idiomiko.core.ui.components.RemovableChip
import com.idiomiko.core.ui.components.ScreenHeader
import com.idiomiko.core.ui.components.ScrollList
import com.idiomiko.core.ui.components.SearchField
import com.idiomiko.core.ui.components.SecondaryButton
import com.idiomiko.core.ui.components.SelectMenu
import com.idiomiko.core.ui.components.SelectableChip
import com.idiomiko.core.ui.components.SelectionBar
import com.idiomiko.core.ui.components.TableHeader
import com.idiomiko.core.ui.components.TableHeaderCell
import com.idiomiko.core.ui.components.ToggleButton
import com.idiomiko.core.ui.components.cardSurface
import com.idiomiko.core.ui.components.chosenFor
import com.idiomiko.core.ui.components.itemMotion
import com.idiomiko.core.ui.components.learningLevels
import com.idiomiko.core.ui.components.shownAbbreviation
import com.idiomiko.core.ui.components.shownName
import com.idiomiko.core.ui.components.shownStatuses
import com.idiomiko.core.ui.files.saveBinaryFile
import com.idiomiko.core.ui.i18n.formatCount
import com.idiomiko.core.ui.i18n.tr
import com.idiomiko.core.ui.i18n.trPlural
import com.idiomiko.core.ui.navigation.Route
import com.idiomiko.core.ui.navigation.rememberPracticeOpener
import com.idiomiko.core.ui.state.CollectEvents
import com.idiomiko.core.ui.theme.AppAccents
import com.idiomiko.core.ui.theme.AppAlpha
import com.idiomiko.core.ui.theme.AppBorders
import com.idiomiko.core.ui.theme.AppShapes
import com.idiomiko.core.ui.theme.AppSizes
import com.idiomiko.core.ui.theme.AppSpacing
import com.idiomiko.core.ui.theme.AppText
import com.idiomiko.core.ui.theme.IdiomikoTheme
import com.idiomiko.feature.terms.anki.ankiLabel
import com.idiomiko.feature.terms.form.TERM_DIALOG_WIDTH
import com.idiomiko.feature.terms.form.TermEditScreen
import com.idiomiko.feature.terms.form.TermFormKey
import kotlin.time.Clock
import kotlin.time.Instant
import kotlinx.coroutines.launch
import kotlinx.datetime.DateTimeUnit
import kotlinx.datetime.TimeZone
import kotlinx.datetime.minus
import kotlinx.datetime.toLocalDateTime
import org.koin.compose.koinInject
import org.koin.compose.viewmodel.koinViewModel
import org.koin.core.parameter.parametersOf

internal enum class TermSortOption(val sort: TermListSort) {
    RECENT(TermListSort(TermSortField.CREATED, ascending = false)),
    OLDEST(TermListSort(TermSortField.CREATED, ascending = true)),
    TEXT(TermListSort(TermSortField.TEXT, ascending = true)),
    STATUS(TermListSort(TermSortField.STATUS, ascending = true));

    val label: String
        get() = when (this) {
            RECENT -> tr("Recently added")
            OLDEST -> tr("Oldest first")
            TEXT -> tr("Term A–Z")
            STATUS -> tr("Status")
        }
}


@Composable
fun TermsScreen(
    termIds: List<Long>?,
    onNavigate: (Route) -> Unit,
    onBack: (() -> Unit)?,
    /** Shown over another screen, under [title] with a way to close, without the app bar or the whole vocabulary's counts. */
    dialog: Boolean = false,
    title: String? = null,
    viewModel: TermsListViewModel = koinViewModel(key = "terms-${termIds?.hashCode()}") { parametersOf(termIds) },
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    var bulkEdit by remember { mutableStateOf(false) }
    var confirmDelete by remember { mutableStateOf(false) }
    var practising by remember { mutableStateOf(false) }
    var pendingDelete by remember { mutableStateOf<Term?>(null) }
    // Over another screen a term opens in a dialog of its own, over the list.
    var editing by remember { mutableStateOf<TermFormKey?>(null) }
    val scope = androidx.compose.runtime.rememberCoroutineScope()
    CollectEvents(viewModel.events) { event ->
        when (event) {
            is TermsListEvent.AnkiReady -> scope.launch { if (saveBinaryFile(event.export.fileName.removeSuffix(".apkg"), "apkg", event.export.bytes)) viewModel.ankiSaved(event.export) }
        }
    }
    val compact = LocalWindowWidth.current.isCompact
    val listActions = ListActions(onBulk = { bulkEdit = true }, onDelete = { confirmDelete = true }, onPractice = { practising = true })
    val speaker = rememberSpeaker(koinInject(), koinInject(), koinInject<SentenceAudio>())
    val rowActions = RowActions(
        speaker = speaker,
        onOpen = { if (dialog) editing = TermFormKey.ById(it.id) else onNavigate(Route.EditTerm(it.id)) },
        onDelete = { pendingDelete = it },
        onStatus = { term, status -> viewModel.setStatus(term.id, status) },
        onToggle = { viewModel.toggleSelected(it.id) },
    )

    if (compact) {
        PhoneTermsScreen(state, viewModel, listActions, rowActions, onNavigate = onNavigate, onBack = onBack, onNew = { onNavigate(Route.NewTerm) }, inside = dialog)
    } else Scaffold(
        topBar = {
            if (!dialog) AppTopBar(
                title = "Idiomiko",
                onNavigate = onNavigate,
                section = NavSection.TERMS,
                onBack = onBack,
            )
        },
        snackbarHost = {
            state.message?.let { AppSnackbar(it, actionLabel = tr("OK"), onAction = viewModel::dismissMessage) }
        },
    ) { padding ->
        val gutter = if (compact) AppSpacing.l else AppSpacing.xxxl
        val list = rememberLazyListState()
        // Another page starts at the toolbar over its list, not where the pager left it at the foot.
        TopOnPageTurn(state.page, list, if (dialog) 1 else 2)
        ScrollList(Modifier.padding(padding).fillMaxSize(), state = list, contentPadding = PaddingValues(horizontal = gutter, vertical = AppSpacing.l)) {
            if (dialog) {
                item { DialogHeader(title.orEmpty(), onClose = { onBack?.invoke() }) }
            } else {
                item { PageHeader(exporting = state.exporting, sending = state.sendingToAnki, onExport = viewModel::exportAnki, onNew = { onNavigate(Route.NewTerm) }) }
                item { VocabularyOverview(state.totalTerms, known = state.knownCount, learning = state.learningCount, Modifier.padding(bottom = AppSpacing.xl)) }
            }
            item { Toolbar(state, viewModel, compact, overText = dialog) }
            if (state.filtersVisible) item(key = "filters") { Column(itemMotion()) { FilterPanel(state, viewModel, pageNote = !dialog) } }
            if (!dialog && state.activeFilterCount > 0) item { ActiveFilters(state, viewModel, onEdit = { if (!state.filtersVisible) viewModel.toggleFilters() }) }
            // Ticking terms brings their actions into view, above the list.
            if (state.selected.isNotEmpty()) item(key = "selection") { Column(itemMotion()) { TermsSelectionBar(state, listActions, onClear = { viewModel.selectAllVisible(false) }) } }
            if (state.loading) {
                item { Text(tr("Loading..."), Modifier.padding(AppSpacing.l), color = MaterialTheme.colorScheme.onSurfaceVariant) }
            } else if (state.terms.isEmpty()) {
                item { EmptyState(if (state.filter.termIds?.isEmpty() == true) tr("No saved words here yet.") else tr("No terms match the current filters.")) }
            } else if (compact) {
                itemsIndexed(state.terms, key = { _, term -> term.id }) { _, term -> Column(itemMotion()) {
                    CompactTermRow(term, state.languageName(term.languageId), term.id in state.selected, rowActions)
                    AppDivider()
                }}
            } else {
                item { TermsTableHeader(state, viewModel, listActions) }
                itemsIndexed(state.terms, key = { _, term -> term.id }) { index, term -> Column(itemMotion()) {
                    TermTableRow(term, state.languageName(term.languageId), term.id in state.selected, index, rowActions)
                }}
            }
            item { ListPager(state.page, state.pageSize, state.totalCount, viewModel::setPageSize, viewModel::goToPage, compact) }
        }
    }

    editing?.let { key ->
        AppDialogSurface(
            onDismissRequest = { editing = null },
            modifier = Modifier.fillMaxHeight().windowInsetsPadding(WindowInsets.safeDrawing).testTag("term-dialog"),
            maxWidth = TERM_DIALOG_WIDTH,
            dismissible = false,
        ) {
            TermEditScreen(
                key,
                // Another term, its parent or a duplicate, opens in the same dialog.
                onNavigate = { route ->
                    when (route) {
                        is Route.EditTerm -> editing = TermFormKey.ById(route.termId)
                        is Route.EditTermByText -> editing = TermFormKey.ByText(route.languageId, route.text)
                        else -> { editing = null; onNavigate(route) }
                    }
                },
                onBack = { editing = null },
                onDone = { editing = null },
                onOpenParent = { languageId, text -> editing = TermFormKey.ByText(languageId, text) },
                dialog = true,
            )
        }
    }

    // Beyond a phone the practice opens over the list, which keeps its selection.
    val practise = rememberPracticeOpener(onNavigate)
    if (bulkEdit) {
        val keepLevels = !learningLevels
        BulkEditDialog(count = state.selected.size, onApply = { viewModel.applyBulkUpdate(it, keepLearningLevels = keepLevels); bulkEdit = false }, onDismiss = { bulkEdit = false })
    }
    if (practising) {
        val chosen = state.selected.toList()
        PracticeSetupDialog(PracticeSource.Words(chosen), onStart = { setup -> practising = false; practise(Route.PracticeWords(chosen, setup = setup.encode())) }, onDismiss = { practising = false })
    }
    if (confirmDelete) {
        ConfirmDialog(
            title = trPlural(state.selected.size, "Delete {0} term?", "Delete {0} terms?"),
            text = null,
            confirmLabel = tr("Delete"),
            destructive = true,
            onConfirm = { viewModel.deleteSelected(); confirmDelete = false },
            onDismiss = { confirmDelete = false },
        )
    }
    pendingDelete?.let { term ->
        ConfirmDialog(
            title = tr("Delete \"{0}\"?", term.displayText),
            text = null,
            confirmLabel = tr("Delete"),
            destructive = true,
            onConfirm = { viewModel.delete(term.id); pendingDelete = null },
            onDismiss = { pendingDelete = null },
        )
    }
}

internal class ListActions(val onBulk: () -> Unit, val onDelete: () -> Unit, val onPractice: () -> Unit)

internal class RowActions(
    /** Reads a word or its example aloud. */
    val speaker: Speaker,
    val onOpen: (Term) -> Unit,
    val onDelete: (Term) -> Unit,
    val onStatus: (Term, TermStatus) -> Unit,
    val onToggle: (Term) -> Unit,
)

/** While terms are ticked on a wide window: how many, and what can be done with them together. */
@Composable
private fun TermsSelectionBar(state: TermsListUiState, actions: ListActions, onClear: () -> Unit) {
    SelectionBar(tr("{0} of {1} selected", state.selected.size, state.totalCount), Modifier.padding(bottom = AppSpacing.l).testTag("terms-selection-bar")) {
        QuietButton(tr("Practise"), onClick = actions.onPractice, modifier = Modifier.testTag("selection-practise"))
        QuietButton(tr("Edit"), onClick = actions.onBulk, modifier = Modifier.testTag("selection-edit"))
        QuietButton(tr("Delete"), onClick = actions.onDelete, tone = ButtonTone.Danger, modifier = Modifier.testTag("selection-delete"))
        QuietButton(tr("Clear selection"), onClick = onClear)
    }
}

@Composable
internal fun PageHeader(exporting: String?, sending: Boolean, onExport: () -> Unit, onNew: () -> Unit) {
    Column(Modifier.fillMaxWidth().padding(bottom = AppSpacing.xl)) {
        ScreenHeader(tr("Vocabulary"), null) {
            SecondaryButton(ankiLabel(exporting, sending), onClick = onExport, modifier = Modifier.testTag("export-to-anki"), icon = AppIcons.Download, enabled = exporting == null)
            PrimaryButton(tr("Add term"), onClick = onNew, icon = Icons.Default.Add)
        }
    }
}

/** The header of the list shown over another screen: its own title and a way to close. */
@Composable
private fun DialogHeader(title: String, onClose: () -> Unit) {
    Column(Modifier.fillMaxWidth().padding(bottom = AppSpacing.xl)) {
        ScreenHeader(title, null) {
            AppIconButton(Icons.Default.Close, tr("Close"), onClick = onClose, modifier = Modifier.testTag("close-terms-dialog"), style = IconButtonStyle.Tonal)
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Toolbar(state: TermsListUiState, viewModel: TermsListViewModel, compact: Boolean, overText: Boolean) {
    val colors = MaterialTheme.colorScheme
    val filter = state.filter
    val sortLabel = TermSortOption.entries.firstOrNull { it.sort == state.sort }?.label ?: tr("Custom order")
    FlowRow(
        Modifier.fillMaxWidth().padding(bottom = AppSpacing.l),
        horizontalArrangement = Arrangement.spacedBy(AppSpacing.m),
        verticalArrangement = Arrangement.spacedBy(AppSpacing.m),
        itemVerticalAlignment = Alignment.CenterVertically,
    ) {
        // Over a text the list is that text's few words, in the default order: no search, sorting or filters.
        if (!overText) SearchField(filter.search, { q -> viewModel.updateFilter { it.copy(search = q) } }, tr("Search terms or translations"), if (compact) Modifier.fillMaxWidth() else Modifier.width(SEARCH_FIELD_WIDTH))
        if (!overText) SelectMenu(
            options = TermSortOption.entries,
            selected = TermSortOption.entries.firstOrNull { it.sort == state.sort },
            onSelect = { viewModel.setSort(it.sort) },
            optionLabel = { it.label },
            value = tr("Sort: {0}", sortLabel),
            icon = AppIcons.SwapVert,
        )
        if (!overText) FiltersButton(open = state.filtersVisible, count = state.activeFilterCount, onClick = viewModel::toggleFilters)
        if (!compact) {
            Spacer(Modifier.weight(1f))
            Text(
                trPlural(state.totalCount, "{0} term", "{0} terms"),
                style = MaterialTheme.typography.bodyMedium,
                color = colors.onSurfaceVariant,
            )
        }
    }
}

/** Scrolls [list] to its item [start] when [page] changes, so another page is read from its top. */
@Composable
internal fun TopOnPageTurn(page: Int, list: LazyListState, start: Int) {
    var shown by remember { mutableStateOf(page) }
    LaunchedEffect(page) {
        if (page == shown) return@LaunchedEffect
        shown = page
        if (list.firstVisibleItemIndex > start) list.animateScrollToItem(start)
    }
}

/** Opens and closes the filter panel; the badge counts the kinds of filter that are on. */
@Composable
internal fun FiltersButton(open: Boolean, count: Int, onClick: () -> Unit) {
    ToggleButton(
        tr("Filters"),
        active = open || count > 0,
        onClick = onClick,
        icon = AppIcons.Tune,
        badge = count,
        contentDescription = if (count > 0) trPlural(count, "{0} filter on", "{0} filters on") else null,
    )
}

/** "New", "Learning", "Known" or "Ignored": the status's name without its number, which the badge shows. */
/** A status on a chip beside its badge, which already gives the level: "Learning" for any of 1 to 4. */
internal val TermStatus.chipName: String get() = if (isLearning) tr("Learning") else tr(label)

/** The status's highlight colour, or a neutral one where the theme has none. */
@Composable
internal fun statusTint(status: TermStatus): Color =
    IdiomikoTheme.current.statusColors.background(status).takeIf { it != Color.Transparent } ?: MaterialTheme.colorScheme.surfaceVariant

/** The filters, applied as soon as they change: the statuses to show and how long ago terms were added. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun FilterPanel(state: TermsListUiState, viewModel: TermsListViewModel, pageNote: Boolean) {
    val colors = MaterialTheme.colorScheme
    val filter = state.filter
    Column(
        Modifier.fillMaxWidth().padding(bottom = AppSpacing.l).cardSurface(AppShapes.card).padding(horizontal = AppSpacing.xl, vertical = AppSpacing.l),
    ) {
        Text(tr("Filter vocabulary"), style = AppText.itemTitle)
        Text(tr("Learning status"), style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(top = AppSpacing.xs, bottom = AppSpacing.m))
        FlowRow(horizontalArrangement = Arrangement.spacedBy(AppSpacing.m), verticalArrangement = Arrangement.spacedBy(AppSpacing.m)) {
            // Without the levels, Learning is one chip for all four.
            val group = !learningLevels
            shownStatuses(TermStatus.selectable).forEach { status ->
                if (group && status.isLearning) StatusFilterChip(status, selected = state.chosenStatuses.any { it.isLearning }) { viewModel.toggleLearning() }
                else StatusFilterChip(status, selected = status in state.chosenStatuses) { viewModel.toggleStatus(status) }
            }
        }
        AppDivider(Modifier.padding(vertical = AppSpacing.l))
        Text(tr("Added"), style = MaterialTheme.typography.bodyMedium, modifier = Modifier.padding(bottom = AppSpacing.m))
        AddedPresets(filter.minAgeDays, filter.maxAgeDays, viewModel::setAddedRange)
        if (pageNote && filter.termIds != null) {
            Text(
                trPlural(filter.termIds!!.size, "Showing {0} term from the current page.", "Showing {0} terms from the current page."),
                style = MaterialTheme.typography.bodyMedium,
                color = colors.onSurfaceVariant,
                modifier = Modifier.padding(top = AppSpacing.m),
            )
        }
    }
}

/** A status to tick: its colour, its badge, its name and a tick box. */
@Composable
private fun StatusFilterChip(status: TermStatus, selected: Boolean, onClick: () -> Unit) {
    val tint = statusTint(status)
    val strong = tint.darken(0.7f)
    Row(
        Modifier.testTag("status-filter-${status.abbreviation}").height(AppSizes.control).clip(AppShapes.control)
            .background(tint.copy(alpha = if (selected) AppAlpha.disabled else AppAlpha.line))
            .border(if (selected) AppBorders.selected(strong) else AppBorders.hairline(tint), AppShapes.control)
            .clickable(onClickLabel = if (selected) tr("Stop showing {0}", tr(status.label)) else tr("Show {0}", tr(status.label)), onClick = onClick)
            .padding(horizontal = AppSpacing.m),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(AppSpacing.s),
    ) {
        // As on the phone: the badge, the name, then a tick box, since any number of statuses can be shown.
        StatusBadge(status)
        Text(status.chipName, style = AppText.label, color = MaterialTheme.colorScheme.onSurface)
        Box(
            Modifier.size(TICK_DISC).clip(AppShapes.small).background(if (selected) strong else Color.Transparent).border(AppBorders.selected(strong), AppShapes.small),
            contentAlignment = Alignment.Center,
        ) {
            if (selected) Icon(Icons.Default.Check, contentDescription = null, tint = AppAccents.onAccent, modifier = Modifier.size(AppSizes.iconTiny))
        }
    }
}

/** The status's number or letter on its colour. */
@Composable
internal fun StatusBadge(status: TermStatus) {
    Text(
        status.shownAbbreviation(),
        Modifier.clip(AppShapes.small).background(statusTint(status).copy(alpha = AppAlpha.strong)).padding(horizontal = AppSpacing.s, vertical = AppSpacing.xxs),
        style = AppText.badge,
        color = IdiomikoTheme.current.statusColors.onHighlight.takeIf { it != Color.Unspecified } ?: AppAccents.ink,
    )
}

/**
 * What the list is narrowed to, as one line with the number of terms it leaves ("Learning 1–4 ·
 * 12 terms"), beside the way back to every word. [onEdit] reopens the filters.
 */
@Composable
internal fun ActiveFilters(state: TermsListUiState, viewModel: TermsListViewModel, onEdit: () -> Unit) {
    ActiveFilterSummary(filterSummary(state), tr("Clear filters"), onClear = viewModel::clearFilters, modifier = Modifier.padding(bottom = AppSpacing.l), onEdit = onEdit)
}

/** The filters on, in words: the statuses shown, then when the terms were added, then how many terms that leaves. */
@Composable
internal fun filterSummary(state: TermsListUiState): String {
    val filter = state.filter
    val parts = mutableListOf<String>()
    if (state.chosenStatuses.isNotEmpty()) {
        // Every learning status, or any of them without the levels, reads as the one Learning.
        val learningGroup = state.allLearning || (!learningLevels && state.chosenStatuses.any { it.isLearning })
        val names = buildList {
            if (learningGroup) add(if (learningLevels) tr("Learning 1–4") else tr("Learning"))
            TermStatus.selectable.filter { it in state.chosenStatuses && !(learningGroup && it.isLearning) }.forEach { add(it.shownName()) }
        }
        parts += names.joinToString(", ")
    }
    if (state.ageFiltered) {
        val from = filter.minAgeDays
        val to = filter.maxAgeDays
        parts += when {
            from != null && to != null -> trPlural(to, "Added: {1}–{0} day", "Added: {1}–{0} days", from)
            to == 0 -> tr("Added today")
            to != null -> trPlural(to, "Added in the last {0} day", "Added in the last {0} days")
            else -> trPlural(from ?: 0, "Added over {0} day ago", "Added over {0} days ago")
        }
    }
    parts += trPlural(state.totalCount, "{1} term", "{1} terms", formatCount(state.totalCount))
    return parts.joinToString(" · ")
}

// Column weights shared by the table header and rows.
private const val TERM_WEIGHT = 1.6f
private const val TRANSLATION_WEIGHT = 2.4f
private const val EXAMPLE_WEIGHT = 3f
private val STATUS_WIDTH = 120.dp
private val ADDED_WIDTH = 110.dp
private val MENU_WIDTH = 48.dp
private val SPEAK_BUTTON = 32.dp
private val PLAY_BUTTON = 26.dp
private val SEARCH_FIELD_WIDTH = 560.dp
private val TICK_DISC = 20.dp

@Composable
private fun TermsTableHeader(state: TermsListUiState, viewModel: TermsListViewModel, actions: ListActions) {
    val allSelected = state.terms.isNotEmpty() && state.terms.all { it.id in state.selected }
    val style = AppText.emphasis
    TableHeader(padding = PaddingValues(horizontal = AppSpacing.s, vertical = AppSpacing.s)) {
        AppCheckbox(checked = allSelected, onCheckedChange = viewModel::selectAllVisible)
        TableHeaderCell(tr("Term"), Modifier.weight(TERM_WEIGHT), AppIcons.UnfoldMore, active = state.sort.field == TermSortField.TEXT, style = style) { viewModel.sortBy(TermSortField.TEXT) }
        TableHeaderCell(tr("Translation"), Modifier.weight(TRANSLATION_WEIGHT), style = style)
        TableHeaderCell(tr("Example"), Modifier.weight(EXAMPLE_WEIGHT), style = style)
        TableHeaderCell(tr("Status"), Modifier.width(STATUS_WIDTH), active = state.sort.field == TermSortField.STATUS, style = style) { viewModel.sortBy(TermSortField.STATUS) }
        TableHeaderCell(tr("Added"), Modifier.width(ADDED_WIDTH), AppIcons.UnfoldMore, active = state.sort.field == TermSortField.CREATED, style = style) { viewModel.sortBy(TermSortField.CREATED) }
        Spacer(Modifier.width(MENU_WIDTH))
    }
}

@Composable
private fun TermTableRow(term: Term, languageName: String, selected: Boolean, index: Int, actions: RowActions) {
    val colors = MaterialTheme.colorScheme
    val interaction = remember { MutableInteractionSource() }
    val hovered by interaction.collectIsHoveredAsState()
    val background = when {
        selected || hovered -> colors.primary.copy(alpha = AppAlpha.tint)
        index % 2 == 1 -> colors.surfaceVariant.copy(alpha = AppAlpha.line)
        else -> Color.Transparent
    }
    Row(
        Modifier.fillMaxWidth().heightIn(min = AppSizes.touch).background(background).hoverable(interaction).clickable { actions.onOpen(term) }
            .padding(horizontal = AppSpacing.s, vertical = AppSpacing.xs),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        AppCheckbox(checked = selected, onCheckedChange = { actions.onToggle(term) })
        val code = LanguageCodes.codeFor(languageName)
        Row(Modifier.weight(TERM_WEIGHT).padding(start = AppSpacing.s, end = AppSpacing.m), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.s)) {
            PlayButton(term.displayText, code, actions.speaker)
            Text(term.displayText, style = AppText.itemTitleBold, color = colors.primary, maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
        CaptionedCell(tr("Translation"), term.translation, Modifier.weight(TRANSLATION_WEIGHT).padding(end = AppSpacing.m))
        Row(Modifier.weight(EXAMPLE_WEIGHT).padding(end = AppSpacing.m), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.s)) {
            term.sentence?.let { PlayButton(it, code, actions.speaker) }
            CaptionedCell(tr("Example"), term.sentence, Modifier.weight(1f, fill = false))
        }
        Box(Modifier.width(STATUS_WIDTH)) { StatusChip(term.status, named = true) { actions.onStatus(term, it) } }
        Text(term.createdAt?.let(::addedLabel).orEmpty(), Modifier.width(ADDED_WIDTH), style = MaterialTheme.typography.bodyMedium, color = colors.onSurfaceVariant)
        Box(Modifier.width(MENU_WIDTH), contentAlignment = Alignment.Center) { RowMenu(term, actions) }
    }
}

@Composable
private fun CompactTermRow(term: Term, languageName: String, selected: Boolean, actions: RowActions) {
    val colors = MaterialTheme.colorScheme
    Row(
        Modifier.fillMaxWidth().background(if (selected) colors.primary.copy(alpha = AppAlpha.tint) else Color.Transparent).clickable { actions.onOpen(term) }.padding(horizontal = AppSpacing.xs, vertical = AppSpacing.s),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        AppCheckbox(checked = selected, onCheckedChange = { actions.onToggle(term) })
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(AppSpacing.xxs)) {
            val code = LanguageCodes.codeFor(languageName)
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(term.displayText, style = AppText.emphasis, color = colors.primary)
                SpeakButton(term.displayText, code, actions.speaker, Modifier.size(SPEAK_BUTTON))
            }
            term.translation?.takeIf { it.isNotBlank() }?.let { Text(it, style = MaterialTheme.typography.bodyMedium, maxLines = 2, overflow = TextOverflow.Ellipsis) }
            term.sentence?.let { sentence ->
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text(sentence, Modifier.weight(1f, fill = false), style = MaterialTheme.typography.bodySmall, color = colors.onSurfaceVariant, maxLines = 2, overflow = TextOverflow.Ellipsis)
                    SpeakButton(sentence, code, actions.speaker, Modifier.size(SPEAK_BUTTON))
                }
            }
            term.createdAt?.let { Text(addedLabel(it), style = MaterialTheme.typography.bodySmall, color = colors.onSurfaceVariant) }
        }
        StatusChip(term.status) { actions.onStatus(term, it) }
        RowMenu(term, actions)
    }
}

/** A word or sentence read aloud from a round button in the table. */
@Composable
private fun PlayButton(text: String, languageCode: String?, speaker: Speaker) =
    SpeakButton(text, languageCode, speaker, Modifier.size(PLAY_BUTTON), style = IconButtonStyle.Tonal, size = IconButtonSize.Small, shape = AppShapes.circle, icon = AppIcons.PlayArrow)

/** A cell's value under a small caption naming it; nothing where there is no value. */
@Composable
private fun CaptionedCell(caption: String, value: String?, modifier: Modifier = Modifier) {
    Column(modifier) {
        if (!value.isNullOrBlank()) {
            Text(caption, style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text(value, style = MaterialTheme.typography.bodyMedium, maxLines = 2, overflow = TextOverflow.Ellipsis)
        }
    }
}

/** The status on its colour, as its badge or, [named], its name; a click picks another. */
@Composable
private fun StatusChip(status: TermStatus, named: Boolean = false, onSelect: (TermStatus) -> Unit) {
    val colors = IdiomikoTheme.current.statusColors
    var open by remember { mutableStateOf(false) }
    val background = colors.background(status).takeIf { it != Color.Transparent } ?: MaterialTheme.colorScheme.surfaceVariant
    Box {
        Text(
            if (named) status.shownName() else status.shownAbbreviation(),
            Modifier.clip(AppShapes.small).background(background).border(AppBorders.hairline(background.darken()), AppShapes.small)
                .clickable { open = true }.padding(horizontal = if (named) AppSpacing.m else AppSpacing.s, vertical = AppSpacing.xs),
            color = if (colors.onHighlight != Color.Unspecified) colors.onHighlight else AppAccents.ink,
            style = if (named) AppText.labelStrong else AppText.badge,
            maxLines = 1,
        )
        AppMenu(expanded = open, onDismissRequest = { open = false }) {
            shownStatuses(TermStatus.selectable).forEach { option ->
                val chosen = option.chosenFor(status)
                AppMenuItem(text = { Text(option.shownName()) }, onClick = { open = false; onSelect(chosen) })
            }
        }
    }
}

internal fun Color.darken(factor: Float = 0.85f): Color = Color(red * factor, green * factor, blue * factor, alpha)

@Composable
internal fun RowMenu(term: Term, actions: RowActions) {
    OverflowMenu(tr("Term actions")) { close ->
        AppMenuItem(text = { Text(tr("Edit")) }, onClick = { close(); actions.onOpen(term) })
        AppMenuItem(text = { Text(tr("Delete")) }, onClick = { close(); actions.onDelete(term) })
    }
}

/** "Today", "Yesterday", or a short date. */
internal fun addedLabel(instant: Instant, now: Instant = Clock.System.now()): String {
    val zone = TimeZone.currentSystemDefault()
    val date = instant.toLocalDateTime(zone).date
    val today = now.toLocalDateTime(zone).date
    return when (date) {
        today -> tr("Today")
        today.minus(1, DateTimeUnit.DAY) -> tr("Yesterday")
        else -> if (date.year == today.year) shortDate(date.month.ordinal, date.day) else shortDate(date.month.ordinal, date.day, date.year)
    }
}

/** "Jan 5", or "Jan 5, 2024" with a [year]. */
internal fun shortDate(month: Int, day: Int, year: Int? = null): String = if (year == null) {
    when (month) {
        0 -> tr("Jan {0}", day)
        1 -> tr("Feb {0}", day)
        2 -> tr("Mar {0}", day)
        3 -> tr("Apr {0}", day)
        4 -> tr("May {0}", day)
        5 -> tr("Jun {0}", day)
        6 -> tr("Jul {0}", day)
        7 -> tr("Aug {0}", day)
        8 -> tr("Sep {0}", day)
        9 -> tr("Oct {0}", day)
        10 -> tr("Nov {0}", day)
        else -> tr("Dec {0}", day)
    }
} else {
    when (month) {
        0 -> tr("Jan {0}, {1}", day, year)
        1 -> tr("Feb {0}, {1}", day, year)
        2 -> tr("Mar {0}, {1}", day, year)
        3 -> tr("Apr {0}, {1}", day, year)
        4 -> tr("May {0}, {1}", day, year)
        5 -> tr("Jun {0}, {1}", day, year)
        6 -> tr("Jul {0}, {1}", day, year)
        7 -> tr("Aug {0}, {1}", day, year)
        8 -> tr("Sep {0}, {1}", day, year)
        9 -> tr("Oct {0}, {1}", day, year)
        10 -> tr("Nov {0}, {1}", day, year)
        else -> tr("Dec {0}, {1}", day, year)
    }
}

/** When terms were added, as a few plain choices: their least and most days ago, null for no bound. */
private enum class AddedPreset(val label: String, val min: Int?, val max: Int?) {
    ANY("Any time", null, null),
    TODAY("Today", null, 0),
    WEEK("Last 7 days", null, 7),
    MONTH("Last 30 days", null, 30),
    OLDER("Older than 30 days", 30, null),
}

/** The added-date filter as chips, the same on a phone and a wide screen; a range set elsewhere ticks none. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun AddedPresets(min: Int?, max: Int?, onChange: (Int?, Int?) -> Unit) {
    FlowRow(horizontalArrangement = Arrangement.spacedBy(AppSpacing.s), verticalArrangement = Arrangement.spacedBy(AppSpacing.s)) {
        AddedPreset.entries.forEach { preset ->
            SelectableChip(tr(preset.label), preset.min == min && preset.max == max, onClick = { onChange(preset.min, preset.max) }, modifier = Modifier.testTag("added-${preset.name}"), leading = ChipLeading.Check)
        }
    }
}

/** How wide the empty vocabulary's mascot is drawn. */
