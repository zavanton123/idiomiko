package com.idiomiko.feature.terms.list

import com.idiomiko.core.ui.i18n.trPlural
import com.idiomiko.core.ui.i18n.tr
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.model.Term
import com.idiomiko.core.domain.model.TermStatus
import com.idiomiko.core.domain.repository.LanguageRepository
import com.idiomiko.core.domain.repository.TermListFilter
import com.idiomiko.core.domain.repository.TermListPage
import com.idiomiko.core.domain.repository.TermListSort
import com.idiomiko.core.domain.repository.TermRepository
import com.idiomiko.core.domain.repository.TermSortField
import com.idiomiko.core.domain.service.BulkTermUpdate
import com.idiomiko.core.domain.service.TermService
import com.idiomiko.core.domain.export.AnkiConnection
import com.idiomiko.core.domain.export.AnkiExportService
import com.idiomiko.core.domain.service.TermValidationException
import com.idiomiko.core.domain.settings.SettingsRepository
import com.idiomiko.core.ui.state.UiEvents
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch
import com.idiomiko.feature.terms.anki.AnkiOutcome
import com.idiomiko.feature.terms.anki.ankiSaved
import com.idiomiko.feature.terms.anki.putIntoAnki

data class TermsListUiState(
    val loading: Boolean = true,
    val filter: TermListFilter = TermListFilter(minStatus = TermStatus.NEW_1),
    val sort: TermListSort = TermListSort(),
    val page: Int = 0,
    val pageSize: Int = 50,
    val terms: List<Term> = emptyList(),
    val totalCount: Int = 0,
    val languages: List<Language> = emptyList(),
    val selected: Set<Long> = emptySet(),
    val message: String? = null,
    val filtersVisible: Boolean = false,
    /** Counts for the current language filter, ignoring the other filters. */
    val totalTerms: Int = 0,
    val learningCount: Int = 0,
    val knownCount: Int = 0,
    /** Progress of an Anki export under way, e.g. "3 of 12", or null. */
    val exporting: String? = null,
    /** Whether that export goes straight into the running Anki rather than to a file. */
    val sendingToAnki: Boolean = false,
) {
    /** The statuses ticked in the filter panel; none means every learning status and known. */
    val chosenStatuses: Set<TermStatus> get() = filter.statuses.orEmpty()

    val ageFiltered: Boolean get() = filter.minAgeDays != null || filter.maxAgeDays != null

    /** All four learning statuses are ticked, shown as one chip. */
    val allLearning: Boolean get() = chosenStatuses.containsAll(TermStatus.selectable.filter { it.isLearning })

    /** How many kinds of filter are on, for the badge on the Filters button: the statuses are one, when the terms were added another. */
    val activeFilterCount: Int get() = (if (chosenStatuses.isNotEmpty()) 1 else 0) + (if (ageFiltered) 1 else 0)

    val pageCount: Int get() = if (totalCount == 0) 1 else (totalCount + pageSize - 1) / pageSize
    fun languageName(id: Long): String = languages.firstOrNull { it.id == id }?.name ?: ""
}

sealed interface TermsListEvent {
    class AnkiReady(val export: AnkiExportService.Export) : TermsListEvent
}

class TermsListViewModel(
    initialTermIds: List<Long>?,
    private val terms: TermRepository,
    languages: LanguageRepository,
    private val settings: SettingsRepository,
    private val termService: TermService,
    private val anki: AnkiExportService,
    /** A running Anki to add notes to directly; only the desktop has one. */
    private val ankiConnection: AnkiConnection? = null,
) : ViewModel() {

    private val filter = MutableStateFlow(
        TermListFilter(
            // The words being learned: in the language chosen, or among the given terms whatever their language.
            languageId = settings.current.currentLanguageId.takeIf { it != 0L && initialTermIds == null },
            minStatus = TermStatus.NEW_1,
            statuses = LEARNING_STATUSES,
            termIds = initialTermIds,
        ),
    )
    private val sort = MutableStateFlow(TermListSort())
    private val page = MutableStateFlow(0)
    private val pageSize = MutableStateFlow(PAGE_SIZE)
    private val selected = MutableStateFlow<Set<Long>>(emptySet())
    private val message = MutableStateFlow<String?>(null)
    private val exporting = MutableStateFlow<String?>(null)
    private val sendingToAnki = MutableStateFlow(false)
    private val filtersVisible = MutableStateFlow(false)
    val events = UiEvents<TermsListEvent>()

    init {
        // The list follows the language chosen in the top bar.
        if (initialTermIds == null) {
            viewModelScope.launch {
                settings.settings.map { it.currentLanguageId }.distinctUntilChanged().collect { id ->
                    if (filter.value.languageId != id.takeIf { it != 0L }) updateFilter { it.copy(languageId = id.takeIf { it != 0L }) }
                }
            }
        }
    }

    @OptIn(ExperimentalCoroutinesApi::class)
    private val pageFlow = combine(filter, sort, page, pageSize) { f, s, p, size -> Base(TermListPage(emptyList(), 0), f, s, p, size) }
        .flatMapLatest { base -> terms.observeList(base.filter, base.sort, base.page * base.pageSize, base.pageSize).map { base.copy(page_ = it) } }

    /** The overview's counts: of the language's words, or of the words given (a lesson's) when there are some. */
    @OptIn(ExperimentalCoroutinesApi::class)
    private fun count(min: TermStatus, max: TermStatus) = filter
        .map { it.languageId to it.termIds }
        .distinctUntilChanged()
        .flatMapLatest { (languageId, termIds) -> terms.observeList(TermListFilter(languageId = languageId, minStatus = min, maxStatus = max, termIds = termIds), TermListSort(), 0, 1) }
        .map { it.totalCount }

    private val counts = combine(
        count(TermStatus.NEW_1, TermStatus.WELL_KNOWN),
        count(TermStatus.NEW_1, TermStatus.LEARNING_4),
        count(TermStatus.WELL_KNOWN, TermStatus.WELL_KNOWN),
    ) { total, learning, known -> Counts(total, learning, known) }

    val state: StateFlow<TermsListUiState> = combine(
        pageFlow,
        languages.observeAll(),
        selected,
        combine(message, filtersVisible, exporting, sendingToAnki) { m, v, e, s -> Triple(m, v, e?.let { it to s }) },
        counts,
    ) { base, languageList, sel, (msg, visible, export), c ->
        TermsListUiState(
            loading = false,
            filter = base.filter,
            sort = base.sort,
            page = base.page,
            pageSize = base.pageSize,
            terms = base.page_.items,
            totalCount = base.page_.totalCount,
            languages = languageList,
            selected = sel,
            message = msg,
            exporting = export?.first,
            sendingToAnki = export?.second == true,
            filtersVisible = visible,
            totalTerms = c.total,
            learningCount = c.learning,
            knownCount = c.known,
        )
    }.stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), TermsListUiState())

    private data class Base(val page_: TermListPage, val filter: TermListFilter, val sort: TermListSort, val page: Int, val pageSize: Int)

    private data class Counts(val total: Int, val learning: Int, val known: Int)

    fun updateFilter(transform: (TermListFilter) -> TermListFilter) {
        filter.value = transform(filter.value)
        page.value = 0
        selected.value = emptySet()
    }

    /** Takes every filter off: the list shows the words being learned and the known ones. */
    fun clearFilters() = updateFilter { TermListFilter(languageId = it.languageId, minStatus = TermStatus.NEW_1, termIds = it.termIds) }

    fun toggleFilters() { filtersVisible.value = !filtersVisible.value }

    /** Ticks or unticks a status; with none ticked the list shows every status but ignored. */
    /** Unticks all four learning statuses, from their one chip. */
    fun removeLearning() = updateFilter { filter -> filter.copy(statuses = filter.statuses.orEmpty().filterNot { it.isLearning }.toSet().ifEmpty { null }) }

    /** Shows the words being learned, at any level, or stops showing them: Learning's filter without the levels. */
    fun toggleLearning() = updateFilter { filter ->
        val chosen = filter.statuses.orEmpty()
        filter.copy(statuses = (if (chosen.any { it.isLearning }) chosen.filterNot { it.isLearning }.toSet() else chosen + LEARNING_STATUSES).ifEmpty { null })
    }

    fun toggleStatus(status: TermStatus) = updateFilter {
        val chosen = it.statuses.orEmpty().let { set -> if (status in set) set - status else set + status }
        it.copy(statuses = chosen.ifEmpty { null })
    }

    /** Terms added between [fromDays] and [toDays] days ago; null leaves that end open. */
    fun setAddedRange(fromDays: Int?, toDays: Int?) = updateFilter { it.copy(minAgeDays = fromDays, maxAgeDays = toDays) }

    fun setSort(value: TermListSort) {
        sort.value = value
        page.value = 0
    }

    fun setPageSize(size: Int) {
        pageSize.value = size
        page.value = 0
    }

    fun delete(termId: Long) = viewModelScope.launch {
        termService.deleteAll(setOf(termId))
        selected.value = selected.value - termId
    }

    fun sortBy(field: TermSortField) {
        val current = sort.value
        sort.value = if (current.field == field) current.copy(ascending = !current.ascending) else TermListSort(field, ascending = true)
        page.value = 0
    }

    fun goToPage(index: Int) {
        page.value = index.coerceIn(0, state.value.pageCount - 1)
    }

    fun toggleSelected(id: Long) {
        selected.value = if (id in selected.value) selected.value - id else selected.value + id
    }

    fun selectAllVisible(select: Boolean) {
        selected.value = if (select) state.value.terms.map { it.id }.toSet() else emptySet()
    }

    /** Ticks every term the filters list, not only those loaded yet (a phone loads them as the list scrolls), or none. */
    fun selectAllListed(select: Boolean) {
        if (!select) return selectAllVisible(false)
        viewModelScope.launch { selected.value = terms.list(filter.value, sort.value, 0, 1_000_000).items.map { it.id }.toSet() }
    }

    fun dismissMessage() { message.value = null }

    fun setStatus(termId: Long, status: TermStatus) = viewModelScope.launch { termService.setStatus(listOf(termId), status) }

    fun deleteSelected() = viewModelScope.launch {
        termService.deleteAll(selected.value)
        selected.value = emptySet()
    }

    /**
     * Applies [update] to the selected terms. With [keepLearningLevels], as when the levels are not shown,
     * setting Learning leaves the words already being learned at their level and changes the rest.
     */
    fun applyBulkUpdate(update: BulkTermUpdate, keepLearningLevels: Boolean = false) = viewModelScope.launch {
        try {
            val ids = selected.value.toList()
            val learning = if (keepLearningLevels && update.status?.isLearning == true) terms.getByIds(ids).filter { it.status.isLearning }.map { it.id }.toSet() else emptySet()
            if (ids.size > learning.size) termService.applyBulkUpdate(update.copy(termIds = ids.filterNot { it in learning }))
            if (learning.isNotEmpty()) termService.applyBulkUpdate(update.copy(termIds = learning.toList(), status = null))
            selected.value = emptySet()
            message.value = trPlural(ids.size, "Updated {0} term", "Updated {0} terms")
        } catch (e: TermValidationException) {
            message.value = tr("Error: {0}", tr(e.message.orEmpty()))
        }
    }

    /**
     * Puts the selected terms, or every listed term when none is selected, into Anki: straight into
     * a running Anki when there is one, or else as a package for the reader to save and import.
     */
    fun exportAnki() = viewModelScope.launch {
        if (exporting.value != null) return@launch
        val ids = selected.value.toList().ifEmpty { terms.list(filter.value, sort.value, 0, 1_000_000).items.map { it.id } }
        if (ids.isEmpty()) {
            message.value = tr("Nothing to export")
            return@launch
        }
        try {
            when (val outcome = putIntoAnki(ids, anki, ankiConnection) { exporting.value = it.done; sendingToAnki.value = it.sending }) {
                is AnkiOutcome.Done -> message.value = outcome.message
                is AnkiOutcome.File -> events.send(TermsListEvent.AnkiReady(outcome.export))
            }
        } finally {
            exporting.value = null
            sendingToAnki.value = false
        }
    }

    /** The package was saved: its words are not exported again. */
    fun ankiSaved(export: AnkiExportService.Export) = viewModelScope.launch {
        message.value = ankiSaved(anki, export)
    }

    companion object {
        const val PAGE_SIZE = 50

        /** The statuses ticked when the vocabulary opens: the words being learned. */
        val LEARNING_STATUSES: Set<TermStatus> = TermStatus.selectable.filter { it.isLearning }.toSet()
    }
}
