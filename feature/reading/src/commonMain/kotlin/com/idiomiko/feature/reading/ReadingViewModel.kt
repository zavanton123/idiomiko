package com.idiomiko.feature.reading

import com.idiomiko.core.domain.analytics.NoAnalytics
import com.idiomiko.core.domain.analytics.Analytics
import kotlinx.coroutines.flow.first
import com.idiomiko.core.domain.service.SetupStatus
import com.idiomiko.core.domain.service.SetupState
import com.idiomiko.core.domain.service.SetupKind
import com.idiomiko.core.domain.service.SetupItem
import com.idiomiko.core.domain.service.LanguageSetupService
import com.idiomiko.core.domain.courses.LessonSummaries
import com.idiomiko.core.domain.courses.LessonSummary
import com.idiomiko.core.domain.model.ReadingStage
import com.idiomiko.core.domain.courses.LessonReading
import com.idiomiko.core.domain.stats.BookStatsCalculator
import kotlin.coroutines.cancellation.CancellationException
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import co.touchlab.kermit.Logger
import com.idiomiko.core.domain.language.LanguageCatalog
import com.idiomiko.core.domain.language.LanguageCodes
import com.idiomiko.core.domain.model.Book
import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.model.TermStatus
import com.idiomiko.core.domain.model.ZWS_STRING
import com.idiomiko.core.ui.i18n.tr
import com.idiomiko.core.ui.i18n.trPlural
import com.idiomiko.core.domain.render.RenderedPage
import com.idiomiko.core.domain.render.TextItem
import com.idiomiko.core.domain.render.RenderedSentence
import com.idiomiko.core.domain.repository.BookRepository
import com.idiomiko.core.domain.service.BookStatsService
import com.idiomiko.core.domain.service.BulkTermUpdate
import com.idiomiko.core.domain.service.LocalTranslationProblem
import com.idiomiko.core.domain.service.LocalSpeech
import com.idiomiko.core.domain.service.LocalTranslation
import com.idiomiko.core.domain.service.SpeechEngine
import com.idiomiko.core.domain.service.SpeechVoice
import com.idiomiko.core.domain.service.ReadingService
import com.idiomiko.core.domain.service.SentenceTranslation
import com.idiomiko.core.domain.service.SentenceTranslator
import com.idiomiko.core.domain.service.TermPopup
import com.idiomiko.core.domain.service.TermPopupBuilder
import com.idiomiko.core.domain.service.TermService
import com.idiomiko.core.domain.service.WordTranslationService
import com.idiomiko.core.domain.service.WordReadings
import com.idiomiko.core.domain.morphology.Furigana
import com.idiomiko.core.domain.service.TranslationEngine
import com.idiomiko.core.domain.service.engineFor
import com.idiomiko.core.domain.settings.SettingsRepository
import com.idiomiko.core.domain.settings.UserSettings
import com.idiomiko.core.ui.state.UiEvents
import com.idiomiko.core.ui.theme.AppThemes
import io.ktor.http.encodeURLParameter
import kotlinx.coroutines.Job
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.ExperimentalCoroutinesApi
import com.idiomiko.core.domain.practice.PracticeSource
import com.idiomiko.core.domain.practice.PracticeCompletions
import kotlinx.coroutines.flow.drop
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import com.idiomiko.core.domain.service.SentenceAudioState
import com.idiomiko.core.domain.service.SentenceAudio
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import com.idiomiko.core.domain.service.ChineseScriptService
import com.idiomiko.core.domain.morphology.ChineseScript
import kotlin.math.roundToInt
import com.idiomiko.feature.terms.anki.putIntoAnki
import com.idiomiko.feature.terms.anki.ankiSaved
import com.idiomiko.feature.terms.anki.AnkiProgress
import com.idiomiko.feature.terms.anki.AnkiOutcome
import com.idiomiko.core.domain.export.AnkiExportService
import com.idiomiko.core.domain.export.AnkiConnection

/** What is shown in the side panel / bottom sheet. */
sealed interface ReadingPanel {
    data object None : ReadingPanel
    data class EditTerm(val termId: Long, val version: Int = 0, val sentence: String? = null) : ReadingPanel
    data class NewTerm(val languageId: Long, val text: String, val sentence: String? = null) : ReadingPanel
    data class BulkEdit(val termIds: List<Long>) : ReadingPanel
}

enum class TextScope { SENTENCE, PARAGRAPH, PAGE }

/** [COLORED_WORD] is a word shown with a colour: unknown or being learned, not known or ignored. */
enum class CursorTarget { WORD, UNKNOWN_WORD, COLORED_WORD, SENTENCE_START }

data class PopupState(val itemIndex: Int, val popup: TermPopup)

/** A book's [page] with every stage checked; [pagesDone] of its [pageCount] are, and the [last] page finishes the book. */
data class PageDone(val page: Int, val pageCount: Int, val pagesDone: Int, val last: Boolean)

data class ReadingUiState(
    /** Whether the page's practice has reached its result, which the Quiz stage waits for before it can be checked. */
    val quizFinished: Boolean = true,
    /** The page whose words being learned had their flashcards all answered, which the Flashcards stage waits for. */
    val lessonCardsDonePage: Int? = null,
    val loading: Boolean = true,
    /** Set while the text's words go into Anki. */
    val ankiProgress: AnkiProgress? = null,
    val book: Book? = null,
    /** Set when the text is a course lesson, which is shown as part of its course rather than as a book. */
    val lesson: LessonReading? = null,
    /** Set when the text is a news article, which is shown as part of the news rather than as a book. */
    val news: Boolean = false,
    val language: Language? = null,
    val pageNumber: Int = 1,
    val pageCount: Int = 1,
    val page: RenderedPage = RenderedPage.EMPTY,
    /** Indexes (into [RenderedPage.items]) of clicked words. */
    val marked: Set<Int> = emptySet(),
    val hovered: Int? = null,
    /** Token index range of a multi-word selection; kept highlighted while its term form is open. */
    val selection: IntRange? = null,
    /** True while the user is still extending the selection (dragging, or between long-presses). */
    val selecting: Boolean = false,
    val panel: ReadingPanel = ReadingPanel.None,
    val popup: PopupState? = null,
    val settings: UserSettings = UserSettings(),
    val error: String? = null,
    val flash: String? = null,
    /** Sentence translations for the page, keyed by the sentence's display text. */
    val translations: Map<String, SentenceTranslation> = emptyMap(),
    /** Why offline translations are failing right now, shown above the text; null when they work or are off. */
    val translationError: LocalTranslationProblem? = null,
    /** What the offline translator is installing right now, shown above the text. */
    val translationProgress: String? = null,
    /** Readings shown above the page's Japanese and Chinese words, by word. */
    val readings: Map<String, List<Furigana>> = emptyMap(),
    /** The stages checked on this page. */
    val stages: Set<ReadingStage> = emptySet(),
    /** The stage being worked on, which decides what the page shows. */
    val stage: ReadingStage = ReadingStage.READ_ALOUD,
    /** Counts the stages reached by checking the one before, whose dialog then opens by itself. */
    val stagesReached: Int = 0,
    /** Set once the lesson's last stage is checked, until its summary is put away. */
    val lessonSummary: LessonSummary? = null,
    /** A book page whose stages were all just checked: its end, shown over it. */
    val pageDone: PageDone? = null,
    /** The page's own text, rendered; [page] shows it, except while the lesson's questions are worked. */
    val storyPage: RenderedPage = RenderedPage.EMPTY,
    /** The lesson's questions, a paragraph each and each answer in the one after its question; null when the page has none. */
    val questionsPage: RenderedPage? = null,
    /** The sentences of [questionsPage] (counted through it) that are answers, blurred until looked at. */
    val answerSentences: Set<Int> = emptySet(),
) {
    /** The page's stages, in order: the questions only on a lesson's last page, when the lesson has them. */
    val pageStages: List<ReadingStage> get() = ReadingStage.of(hasQuestions = questionsPage != null)

    /** Every stage of the page has been checked. */
    val allStagesDone: Boolean get() = pageStages.all { it in stages }

    val items: List<TextItem> get() = page.items

    /** The page's own words, whatever [page] shows: its story while the lesson's questions are worked. */
    val storyItems: List<TextItem> get() = (storyPage.takeIf { it !== RenderedPage.EMPTY } ?: page).items
    val isLastPage: Boolean get() = pageNumber >= pageCount
    val isFirstPage: Boolean get() = pageNumber <= 1

    /** The words that status hotkeys act on: clicked words, or the hovered word. */
    val activeWordIndexes: List<Int>
        get() = if (marked.isNotEmpty()) marked.sorted() else listOfNotNull(hovered)

    fun itemsInSelection(): List<TextItem> {
        val range = selection ?: return emptyList()
        return items.filter { it.index in range }
    }
}

sealed interface ReadingEvent {
    data class CopyText(val text: String) : ReadingEvent
    data class OpenUrl(val url: String) : ReadingEvent
    data class Navigate(val bookId: Long, val page: Int) : ReadingEvent
    data object BookFinished : ReadingEvent
    /** A short message; [undoable] offers to undo the words just marked known. */
    data class Toast(val message: String, val undoable: Boolean = false) : ReadingEvent
    /** An Anki package of the text's words, for the reader to save and import. */
    class AnkiFile(val export: AnkiExportService.Export) : ReadingEvent
}

class ReadingViewModel(
    private val bookId: Long,
    initialPage: Int?,
    private val readingService: ReadingService,
    private val books: BookRepository,
    private val termService: TermService,
    private val popupBuilder: TermPopupBuilder,
    private val bookStats: BookStatsService,
    private val settingsRepository: SettingsRepository,
    private val translator: SentenceTranslator,
    localTranslation: LocalTranslation,
    private val localSpeech: LocalSpeech,
    private val wordTranslations: WordTranslationService,
    private val sentenceAudio: SentenceAudio,
    private val lessonOf: suspend (Long) -> LessonReading? = { null },
    /** What a finished lesson came to; without it a lesson ends as a book does. */
    private val lessonSummaries: LessonSummaries? = null,
    /** The text to read for a course's lesson, made on first use: the course's id, then the lesson's. */
    private val openLesson: suspend (String, String) -> Long? = { _, _ -> null },
    private val isNews: suspend (Long) -> Boolean = { false },
    private val wordReadings: WordReadings? = null,
    /** Changes the script a Chinese language is read in, rewriting its saved words. */
    private val chineseScripts: ChineseScriptService? = null,
    /** Puts the text's words into Anki; without it the reader offers no Anki export. */
    private val anki: AnkiExportService? = null,
    /** A running Anki to add the words to directly; only the desktop has one. */
    private val ankiConnection: AnkiConnection? = null,
    /** The pages whose practice reached its result: a lesson's Quiz stage waits for its page's. None lets it be checked at once. */
    private val practiceCompletions: PracticeCompletions? = null,
    /** Downloads a voice for the book's language when the chosen engine has none; without it none is offered. */
    private val languageSetup: LanguageSetupService? = null,
    /** Anonymous usage counts: the stages checked and the pages and lessons done. */
    private val analytics: Analytics = NoAnalytics,
) : ViewModel() {

    val canExportToAnki: Boolean get() = anki != null

    private val local = localTranslation.translator

    /** Whether the engine switch in the drawer has anything to switch to (Argos on desktop, ML Kit on phones). */
    val hasLocalTranslator: Boolean = local != null

    /** The on-device translator's name for the page caption. */
    val localTranslatorName: String? = local?.displayName

    private val _state = MutableStateFlow(ReadingUiState())

    /** Whether the page's practice has reached its result, followed as the page changes. */
    @OptIn(ExperimentalCoroutinesApi::class)
    private val quizFinished: Flow<Boolean> = practiceCompletions?.let { completions ->
        _state.map { it.pageNumber }.distinctUntilChanged().flatMapLatest { page -> completions.observe(PracticeSource.Page(bookId, page)) }
    } ?: flowOf(true)

    val state: StateFlow<ReadingUiState> = combine(
        _state,
        settingsRepository.settings,
        local?.lastError ?: MutableStateFlow(null),
        local?.progress ?: MutableStateFlow(null),
        quizFinished,
    ) { s, prefs, localError, localProgress, quizDone ->
        val offline = prefs.showTranslations && s.language?.let { prefs.engineFor(it, local) } == TranslationEngine.ARGOS
        s.copy(settings = prefs, translationError = localError.takeIf { offline }, translationProgress = localProgress.takeIf { offline }, quizFinished = quizDone)
    }.stateIn(viewModelScope, SharingStarted.Eagerly, ReadingUiState())
    val events = UiEvents<ReadingEvent>()

    private var popupJob: Job? = null
    private var translationJob: Job? = null
    private var speechJob: Job? = null
    private var lastTranslation: Pair<String, Int>? = null

    /**
     * Status changes run one at a time, each after the page has reloaded from the one before, so
     * they read the words' stored statuses: a right click just after a word was made well known
     * would otherwise see it still being learned, and overlapping reloads could land out of order.
     */
    private val statusChanges = Channel<suspend () -> Unit>(Channel.UNLIMITED)

    /** The page's sentences by how far their audio has got, for the play buttons. */
    val sentenceAudioStates: StateFlow<Map<String, SentenceAudioState>> = sentenceAudio.states

    init {
        viewModelScope.launch {
            for (change in statusChanges) {
                try {
                    change()
                } catch (e: CancellationException) {
                    throw e
                } catch (e: Exception) {
                    Logger.e(e) { "Could not change the status" }
                }
            }
        }
        // A new engine, voice or speed makes different audio, so the page is prepared again.
        viewModelScope.launch {
            settingsRepository.settings
                .map { listOf(it.showSentencePlay, it.speechEngine, it.speechVoices, it.speechSpeed) }
                .distinctUntilChanged()
                .drop(1)
                .collect { prepareSpeech() }
        }
        viewModelScope.launch {
            val book = books.getBook(bookId)
            if (book == null) {
                _state.update { it.copy(loading = false, error = tr("Book not found")) }
                return@launch
            }
            _state.update { it.copy(lesson = lessonOf(bookId), news = isNews(bookId)) }
            val page = initialPage ?: readingService.currentPageNumber(book)
            load(page, trackOpen = true)
        }
    }

    private suspend fun load(pageNumber: Int, trackOpen: Boolean, keepMarked: Boolean = false) {
        try {
            val reading = readingService.openPage(bookId, pageNumber, trackOpen)
            val questions = _state.value.lesson?.lesson?.questions.orEmpty().takeIf { reading.page.order == reading.pageCount }.orEmpty()
            val questionsPage = if (questions.isEmpty()) null else readingService.renderPage(questions.joinToString("\n") { it.question + "\n" + it.answer }, reading.language)
            val stages = ReadingStage.of(hasQuestions = questionsPage != null)
            _state.update {
                // Another page starts at its first stage not yet checked; the same page stays where it was.
                val stage = if (keepMarked || it.pageNumber == reading.page.order && it.page !== RenderedPage.EMPTY) it.stage.takeIf { stage -> stage in stages } ?: firstOpen(reading.page.stages, stages)
                    else firstOpen(reading.page.stages, stages)
                it.copy(
                    loading = false,
                    book = reading.book,
                    language = reading.language,
                    pageNumber = reading.page.order,
                    pageCount = reading.pageCount,
                    page = if (stage == ReadingStage.QUESTIONS && questionsPage != null) questionsPage else reading.rendered,
                    storyPage = reading.rendered,
                    questionsPage = questionsPage,
                    answerSentences = questionsPage?.answerSentences().orEmpty(),
                    marked = if (keepMarked) it.marked.filter { i -> i < reading.rendered.items.size }.toSet() else emptySet(),
                    hovered = if (keepMarked) it.hovered else null,
                    selection = null,
                    selecting = false,
                    popup = null,
                    panel = if (keepMarked) it.panel else ReadingPanel.None,
                    error = null,
                    translations = if (keepMarked) it.translations else emptyMap(),
                    readings = if (keepMarked) it.readings else emptyMap(),
                    stages = reading.page.stages,
                    stage = stage,
                )
            }
            translateSentences()
            prepareSpeech()
            prepareReadings()
        } catch (e: Exception) {
            Logger.e(e) { "Could not load page" }
            _state.update { it.copy(loading = false, error = e.message ?: tr("Could not load page")) }
        }
    }

    fun goToPage(pageNumber: Int) {
        viewModelScope.launch { load(pageNumber.coerceIn(1, _state.value.pageCount), trackOpen = true) }
    }

    /** Whether the language can be read in one script of Chinese: Mandarin, whose parser converts its texts. */
    val canChooseChineseScript: Boolean get() = chineseScripts != null && _state.value.language?.parserType == "mandarin"

    /**
     * Reads the language in [script] from now on (as written when null): its saved words are
     * rewritten in that script, and the page is shown again in it.
     */
    fun setChineseScript(script: ChineseScript?) {
        val service = chineseScripts ?: return
        val language = _state.value.language ?: return
        viewModelScope.launch {
            val change = service.setScript(language.id, script)
            load(_state.value.pageNumber, trackOpen = false, keepMarked = true)
            val done = change.converted + change.merged
            if (done > 0) _state.update { it.copy(flash = trPlural(done, "{0} saved word rewritten", "{0} saved words rewritten")) }
        }
    }

    /** Re-renders the current page after term changes, keeping the cursor. */
    fun refresh() {
        viewModelScope.launch { load(_state.value.pageNumber, trackOpen = false, keepMarked = true) }
    }

    private var shown = false

    /**
     * The screen came to the front. Terms may have changed on a screen opened from here (the
     * examples, a term's page), so the page is rendered again; the translations and audio are
     * kept. The first time, the page is still loading.
     */
    fun onResumed() {
        if (shown && !_state.value.loading) refresh()
        shown = true
    }

    /** Works on [stage]: what the page shows follows it. */
    fun selectStage(stage: ReadingStage) {
        if (stage !in _state.value.pageStages) return
        showStage(stage)
        // The translation is what is turned back into the original or retold from, so it shows even when translations are off.
        if (stage.needsTranslation) translateSentences(enabled = true)
    }

    /**
     * Moves to [stage], with the page showing what it works on: the lesson's questions for theirs,
     * the page's own text for every other. Words picked in the stage before are let go, so the new
     * one opens at the top of the text rather than at them, and the audio, translations and readings
     * are got for the text shown now.
     */
    private fun showStage(stage: ReadingStage, update: (ReadingUiState) -> ReadingUiState = { it }) {
        val before = _state.value.page
        _state.update { s ->
            val page = if (stage == ReadingStage.QUESTIONS && s.questionsPage != null) s.questionsPage else s.storyPage.takeIf { it !== RenderedPage.EMPTY } ?: s.page
            update(s).copy(stage = stage, page = page, marked = emptySet(), hovered = null, selection = null, selecting = false, popup = null)
        }
        if (_state.value.page !== before) {
            translateSentences()
            prepareSpeech()
            prepareReadings()
        }
    }

    /**
     * Checks the stage being worked on and moves to the next one not checked. Checking the reading
     * marks the page read, its words left unmarked known. The check that completes the page goes on
     * to the next page, or at the text's end leaves it, as finishing it did before. On a page done before, checking
     * goes on to the stage after the one checked, and checking its last stage ends the page again.
     */
    fun checkStage() {
        viewModelScope.launch {
            val s = _state.value
            val stage = s.stage
            if (stage == ReadingStage.READ_ALOUD) {
                val unknowns = BookStatsCalculator.calculate(s.items).distinctUnknowns
                lastMarkedKnown = readingService.markPageRead(bookId, s.pageNumber, markRestAsKnown = true)
                bookStats.markStale(bookId)
                if (unknowns > 0) events.send(ReadingEvent.Toast(trPlural(unknowns, "{0} word marked as known", "{0} words marked as known"), undoable = lastMarkedKnown.isNotEmpty()))
            }
            val stages = readingService.checkStage(bookId, s.pageNumber, stage)
            val kind = when {
                s.lesson != null -> "lesson"
                s.news -> "article"
                else -> "book"
            }
            if (stage !in s.stages) analytics.event("stage_checked", mapOf("stage" to stage.name.lowercase(), "text" to kind))
            // The check that completes the page moves on, and so does checking its last stage again on a page done before;
            // another stage checked again goes on to the stage after it.
            if (s.pageStages.all { it in stages } && (!s.allStagesDone || stage == s.pageStages.last())) {
                if (!s.allStagesDone) {
                    if (s.lesson != null && s.isLastPage) analytics.event("course_lesson_done") else analytics.event("page_done", mapOf("text" to kind, "last" to s.isLastPage))
                }
                when {
                    // A book's page is a lesson of its own: its end shows over it, and the book goes on at the next page.
                    s.lesson == null && s.pageCount > 1 -> {
                        if (!s.isLastPage) books.getPage(bookId, s.pageNumber + 1)?.let { books.setCurrentPage(bookId, it.id) }
                        val pagesDone = books.getPages(bookId).count { page -> s.pageStages.all { it in page.stages } }
                        return@launch _state.update { it.copy(stages = stages, pageDone = PageDone(s.pageNumber, s.pageCount, pagesDone, s.isLastPage)) }
                    }
                    !s.isLastPage -> return@launch load(s.pageNumber + 1, trackOpen = true)
                    s.lesson != null && lessonSummaries != null -> {
                        val words = _state.value.storyPage.words
                        val stats = BookStatsCalculator.calculate(_state.value.items)
                        val summary = lessonSummaries.summary(s.lesson, words.mapNotNull { it.termId }, stats.statusDistribution[TermStatus.WELL_KNOWN] ?: 0, stats.distinctTerms - (stats.statusDistribution[TermStatus.IGNORED] ?: 0))
                        return@launch _state.update { it.copy(stages = stages, lessonSummary = summary) }
                    }
                    else -> {
                        if (s.lesson != null) events.send(ReadingEvent.Toast(tr("Lesson complete")))
                        return@launch events.send(ReadingEvent.BookFinished)
                    }
                }
            }
            // On a page done before, a check goes on to the stage after it.
            val next = if (s.allStagesDone) s.pageStages.getOrNull(s.pageStages.indexOf(stage) + 1) ?: stage else nextOpen(stage, stages, s.pageStages)
            showStage(next) { it.copy(stages = stages, stagesReached = if (next == stage) it.stagesReached else it.stagesReached + 1) }
            if (stage == ReadingStage.READ_ALOUD) load(s.pageNumber, trackOpen = false, keepMarked = true)
            if (_state.value.stage.needsTranslation) translateSentences(enabled = true)
        }
    }

    fun lessonSummarySeen() = _state.update { it.copy(lessonSummary = null) }

    fun pageDoneSeen() = _state.update { it.copy(pageDone = null) }

    /** Opens the lesson of the page after the one just done. */
    fun openNextPage() {
        val done = _state.value.pageDone ?: return
        _state.update { it.copy(pageDone = null) }
        if (!done.last) goToPage(done.page + 1)
    }

    /** Opens the lesson after this one in the course. */
    fun openNextLesson() {
        val reading = _state.value.lesson ?: return
        val next = _state.value.lessonSummary?.next ?: return
        viewModelScope.launch {
            val book = openLesson(reading.course.id, next.id) ?: return@launch
            _state.update { it.copy(lessonSummary = null) }
            events.send(ReadingEvent.Navigate(book, 1))
        }
    }

    fun markPageRead(markRestAsKnown: Boolean, thenGoToRelative: Int) {
        viewModelScope.launch {
            val s = _state.value
            val unknowns = if (markRestAsKnown) BookStatsCalculator.calculate(s.items).distinctUnknowns else 0
            lastMarkedKnown = readingService.markPageRead(bookId, s.pageNumber, markRestAsKnown)
            bookStats.markStale(bookId)
            if (unknowns > 0) events.send(ReadingEvent.Toast(trPlural(unknowns, "{0} word marked as known", "{0} words marked as known"), undoable = lastMarkedKnown.isNotEmpty()))
            load(s.pageNumber + thenGoToRelative, trackOpen = true)
        }
    }

    /** The terms the last "mark the rest known" set, for its Undo. */
    private var lastMarkedKnown: List<Long> = emptyList()

    /** Whether there is a "mark the rest known" to undo. */
    val canUndoMarkKnown: Boolean get() = lastMarkedKnown.isNotEmpty()

    /** Puts the words the last "mark the rest known" set back to unknown, and shows the page again with them. */
    fun undoMarkKnown() {
        val ids = lastMarkedKnown.takeIf { it.isNotEmpty() } ?: return
        lastMarkedKnown = emptyList()
        viewModelScope.launch {
            readingService.restoreUnknown(ids)
            bookStats.markStale(bookId)
            load(_state.value.pageNumber, trackOpen = false)
        }
    }

    /**
     * Puts the words being learned in the whole book (or lesson) into Anki: straight into a running
     * Anki when there is one, or else as a package to save and import.
     */
    fun exportToAnki() {
        val anki = anki ?: return
        if (_state.value.ankiProgress != null) return
        _state.update { it.copy(ankiProgress = AnkiProgress("", sending = false)) }
        viewModelScope.launch {
            try {
                val ids = bookLearningTerms()
                if (ids.isEmpty()) {
                    events.send(ReadingEvent.Toast(tr("Nothing to export")))
                    return@launch
                }
                when (val outcome = putIntoAnki(ids, anki, ankiConnection) { progress -> _state.update { it.copy(ankiProgress = progress) } }) {
                    is AnkiOutcome.Done -> events.send(ReadingEvent.Toast(outcome.message))
                    is AnkiOutcome.File -> events.send(ReadingEvent.AnkiFile(outcome.export))
                }
            } finally {
                _state.update { it.copy(ankiProgress = null) }
            }
        }
    }

    /** The package of the text's words was saved: they are not exported again. */
    fun ankiSaved(export: AnkiExportService.Export) {
        val anki = anki ?: return
        viewModelScope.launch { events.send(ReadingEvent.Toast(ankiSaved(anki, export))) }
    }

    /** The words being learned on every page of the book (or lesson), each once. */
    private suspend fun bookLearningTerms(): List<Long> {
        val language = _state.value.language ?: return emptyList()
        return (1..books.pageCount(bookId)).mapNotNull { books.getPage(bookId, it) }
            .flatMap { page -> readingService.renderPage(page.text, language).paragraphs.flatMap { it.sentences }.flatMap { it.items } }
            .filter { it.isWord && it.status.isLearning }
            .mapNotNull { it.termId }
            .distinct()
    }

    /** How many different words being learned the whole book (or lesson) holds, for practising them all. */
    suspend fun bookPracticeCount(): Int {
        val language = _state.value.language ?: return 0
        return (1..books.pageCount(bookId)).mapNotNull { books.getPage(bookId, it) }
            .flatMap { page -> readingService.renderPage(page.text, language).paragraphs.flatMap { it.sentences }.flatMap { it.items } }
            .filter { it.isWord && it.status.isLearning }
            .map { it.renderText.lowercase() }
            .toSet().size
    }

    // ---- cursor / selection

    fun onWordClick(itemIndex: Int, shift: Boolean) {
        val s = _state.value
        val item = s.items.getOrNull(itemIndex) ?: return
        if (!item.isWord) return
        hidePopup()
        if (!shift) {
            // The pane goes only when it is closed; a click on the word it shows changes nothing.
            if (s.marked == setOf(itemIndex) && s.panel != ReadingPanel.None) return
            _state.update { it.copy(marked = setOf(itemIndex), hovered = null, selection = null) }
            openTerm(item)
            return
        }
        val marked = if (itemIndex in s.marked) s.marked - itemIndex else s.marked + itemIndex
        _state.update { it.copy(marked = marked, hovered = if (marked.isEmpty()) itemIndex else null, selection = null) }
        if (marked.isEmpty()) closePanel() else showBulkPanel(marked)
    }

    /** Mobile: tap on a word. */
    fun onWordTap(itemIndex: Int) {
        val s = _state.value
        val item = s.items.getOrNull(itemIndex) ?: return
        if (!item.isWord) return
        if (s.selecting) {
            endSelection(item.index, copy = false)
            return
        }
        hidePopup()
        _state.update { it.copy(marked = setOf(itemIndex), hovered = null, selection = null) }
        openTerm(item)
    }

    /**
     * Sets one word's status. Unknown words have no stored term yet (their id is 0), so those
     * are created through the reading service instead of updated by id.
     */
    private suspend fun setStatusForItem(item: TextItem, status: TermStatus) {
        val language = _state.value.language ?: return
        val sentence = sentenceOf(item)
        val id = item.termId
        if (id != null) termService.setStatus(listOf(id), status, sentence?.let { mapOf(id to it) }.orEmpty()) else readingService.setStatusForTexts(language, listOf(item.text), status, sentence)
        afterTermChange()
    }

    /**
     * Queues a status change to the words at [indexes], picked now; they are read once the
     * changes before it have landed, and left alone if the page has been turned meanwhile.
     */
    private fun changeStatus(indexes: List<Int>, change: suspend (List<TextItem>) -> Unit) {
        if (indexes.isEmpty()) return
        val page = _state.value.pageNumber
        statusChanges.trySend {
            val s = _state.value
            if (s.pageNumber == page) change(indexes.mapNotNull { s.items.getOrNull(it) })
        }
    }

    /** The sentence [item] is read in, as shown on screen; stored with a word that starts being learned. */
    private fun sentenceOf(item: TextItem): String? = sentenceOf(listOf(item))

    /**
     * The sentence [items] are read in, as shown on screen. Words running past a full stop are
     * read in every sentence they span, and so is a sentence whose start a phrase from the one
     * before covers, since it is shown without its first words.
     */
    private fun sentenceOf(items: List<TextItem>): String? {
        val words = items.filter { it.isWord }.ifEmpty { items }
        val first = words.firstOrNull() ?: return null
        val sentences = _state.value.page.paragraphs.flatMap { p -> p.sentences.map { p.number to it } }
        var start = sentences.indexOfFirst { (_, s) -> s.items.any { it === first } }.takeIf { it >= 0 } ?: return null
        while (start > 0 && sentences[start - 1].second.items.any { it.lastSentenceNumber >= sentences[start].second.number }) start--
        val last = words.maxOf { it.lastSentenceNumber }
        var end = start
        while (end + 1 < sentences.size && sentences[end + 1].second.number <= last) end++
        return sentences.subList(start, end + 1).groupBy({ it.first }, { it.second }).values
            .joinToString(" ") { paragraph -> RenderedSentence(paragraph.first().number, paragraph.flatMap { it.items }).displayText }
            .takeIf { it.isNotBlank() }
    }

    /** The sentences [items] are read in, by term id. */
    private fun sentencesOf(items: List<TextItem>): Map<Long, String> =
        items.mapNotNull { item -> item.termId?.let { id -> sentenceOf(item)?.let { id to it } } }.toMap()

    /**
     * Right click, without opening the panel: an unknown word starts at status 1, a word being
     * learned (1 to 5) becomes well known, and a well-known or ignored word goes back to 1.
     */
    fun markToLearn(itemIndex: Int) {
        val s = _state.value
        val item = s.items.getOrNull(itemIndex) ?: return
        if (!item.isWord) return
        hidePopup()
        _state.update { it.copy(marked = setOf(itemIndex), hovered = null, selection = null, selecting = false) }
        changeStatus(listOf(itemIndex)) { (word) ->
            setStatusForItem(word, if (word.status.isLearning) TermStatus.WELL_KNOWN else TermStatus.NEW_1)
        }
    }

    private fun openTerm(item: TextItem) {
        val termId = item.termId
        val sentence = sentenceOf(item)
        val panel = if (termId != null) ReadingPanel.EditTerm(termId, sentence = sentence) else ReadingPanel.NewTerm(item.term?.languageId ?: return, item.text, sentence)
        _state.update { it.copy(panel = panel) }
    }

    private fun showBulkPanel(marked: Set<Int>) {
        val ids = marked.mapNotNull { _state.value.items.getOrNull(it)?.termId }.distinct()
        _state.update { it.copy(panel = ReadingPanel.BulkEdit(ids)) }
    }

    /**
     * Mouse over a word: its translation card follows after a short pause, also while another
     * word's pane is open. Nothing shows during a drag selection, or for a word whose pane is open.
     */
    fun onHover(itemIndex: Int?) {
        val s = _state.value
        if (s.selecting) {
            if (itemIndex == null) hidePopup()
            return
        }
        val item = itemIndex?.let { s.items.getOrNull(it) }?.takeIf { it.isWord }
        val index = item?.let { itemIndex }?.takeIf { it !in s.marked }
        if (index == s.hovered) return
        _state.update { it.copy(hovered = index) }
        schedulePopup(index)
    }

    private fun schedulePopup(itemIndex: Int?) {
        popupJob?.cancel()
        if (itemIndex == null) {
            _state.update { it.copy(popup = null) }
            return
        }
        val item = _state.value.items.getOrNull(itemIndex) ?: return
        popupJob = viewModelScope.launch {
            delay(350)
            val popup = popupFor(item)
            _state.update { s ->
                if (s.hovered == itemIndex && popup != null) s.copy(popup = PopupState(itemIndex, popup)) else s.copy(popup = null)
            }
        }
    }

    fun showPopupFor(itemIndex: Int) {
        val item = _state.value.items.getOrNull(itemIndex) ?: return
        viewModelScope.launch {
            val popup = popupFor(item)
            _state.update { it.copy(popup = popup?.let { p -> PopupState(itemIndex, p) }) }
        }
    }

    /** The saved term's card, or, for a word nobody has translated yet, a card with a looked-up translation. */
    private suspend fun popupFor(item: TextItem): TermPopup? {
        item.termId?.let { id -> popupBuilder.build(id) }?.let { return it }
        val language = _state.value.language ?: return null
        val translation = wordTranslations.translate(language, item.renderText) ?: return null
        return TermPopup(termText = item.renderText, parentsText = "", translation = translation, romanization = "", flashMessage = "")
    }

    fun hidePopup() {
        popupJob?.cancel()
        if (_state.value.popup != null) _state.update { it.copy(popup = null) }
    }

    fun startSelection(tokenIndex: Int) {
        hidePopup()
        _state.update { it.copy(selection = tokenIndex..tokenIndex, selecting = true, hovered = null, marked = emptySet()) }
    }

    fun updateSelection(tokenIndex: Int) {
        if (!_state.value.selecting) return
        val start = _state.value.selection?.first ?: return
        val range = if (tokenIndex >= start) start..tokenIndex else tokenIndex..start
        _state.update { it.copy(selection = range) }
    }

    /**
     * Ends a multi-word selection: copies the text, or opens a new term form. The selection
     * stays highlighted while the form is open.
     */
    fun endSelection(tokenIndex: Int, copy: Boolean) {
        val s = _state.value
        val start = s.selection?.first ?: return
        val range = if (tokenIndex >= start) start..tokenIndex else tokenIndex..start
        val items = s.items.filter { it.index in range }
        val text = items.joinToString("") { it.renderText }.trim()
        val language = s.language
        if (text.isEmpty() || language == null || copy) {
            _state.update { it.copy(selection = null, selecting = false, marked = emptySet()) }
            if (copy && text.isNotEmpty()) copyText(text)
            return
        }
        _state.update { it.copy(selection = range, selecting = false, marked = emptySet(), panel = ReadingPanel.NewTerm(language.id, text, sentenceOf(items))) }
    }

    fun cancelSelection() = _state.update { it.copy(selection = null, selecting = false) }

    fun startHoverMode() {
        hidePopup()
        _state.update { it.copy(marked = emptySet(), selection = null, selecting = false, panel = ReadingPanel.None) }
    }

    fun closePanel() = _state.update { it.copy(panel = ReadingPanel.None, selection = null, selecting = false) }

    /**
     * Hides the term pane, keeping the word selected, or shows it again for the selected word (or
     * words). With nothing selected it opens empty, to look a word up.
     */
    fun toggleTermPane() {
        val s = _state.value
        if (s.panel != ReadingPanel.None) {
            closePanel()
            return
        }
        when {
            s.marked.size > 1 -> showBulkPanel(s.marked)
            s.marked.size == 1 -> s.items.getOrNull(s.marked.single())?.takeIf { it.isWord }?.let(::openTerm)
            else -> s.language?.let { language -> _state.update { it.copy(panel = ReadingPanel.NewTerm(language.id, "")) } }
        }
    }

    fun moveCursor(direction: Int, target: CursorTarget) {
        val s = _state.value
        val words = s.items.withIndex().filter { (_, item) ->
            item.isWord && when (target) {
                CursorTarget.WORD -> true
                CursorTarget.UNKNOWN_WORD -> item.status == TermStatus.UNKNOWN
                CursorTarget.COLORED_WORD -> item.status != TermStatus.WELL_KNOWN && item.status != TermStatus.IGNORED
                CursorTarget.SENTENCE_START -> item.isSentenceStart
            }
        }
        if (words.isEmpty()) return
        val current = s.activeWordIndexes.firstOrNull()
        val next = if (direction > 0) {
            words.firstOrNull { current == null || it.index > current } ?: return
        } else {
            words.lastOrNull { current == null || it.index < current } ?: return
        }
        hidePopup()
        _state.update { it.copy(marked = setOf(next.index), hovered = null, selection = null) }
        openTerm(next.value)
    }

    // ---- term changes

    /** Gives the words Learning, at level 1, leaving any already being learned at their level. */
    fun setLearning() = changeStatus(_state.value.activeWordIndexes) { words ->
        val ids = words.filter { !it.status.isLearning }.mapNotNull { it.termId }.distinct()
        if (ids.isEmpty()) return@changeStatus
        termService.setStatus(ids, TermStatus.NEW_1, sentencesOf(words))
        afterTermChange()
    }

    fun setStatus(status: TermStatus) = changeStatus(_state.value.activeWordIndexes) { words ->
        val ids = words.mapNotNull { it.termId }.distinct()
        if (ids.isEmpty()) return@changeStatus
        termService.setStatus(ids, status, sentencesOf(words))
        afterTermChange()
    }

    fun shiftStatus(delta: Int) = changeStatus(_state.value.activeWordIndexes) { words ->
        val ids = words.mapNotNull { it.termId }.distinct()
        if (ids.isEmpty()) return@changeStatus
        termService.shiftStatus(ids, delta, sentencesOf(words))
        afterTermChange()
    }

    fun applyBulkUpdate(update: BulkTermUpdate) {
        val s = _state.value
        val panel = s.panel as? ReadingPanel.BulkEdit ?: return
        val sentences = sentencesOf(s.marked.sorted().mapNotNull { s.items.getOrNull(it) })
        viewModelScope.launch {
            try {
                termService.applyBulkUpdate(update.copy(termIds = panel.termIds), sentences)
                _state.update { it.copy(panel = ReadingPanel.None, marked = emptySet()) }
                afterTermChange()
            } catch (e: Exception) {
                _state.update { it.copy(flash = e.message) }
            }
        }
    }

    /** Called when the embedded term form saved a term but stays open: re-render, keep the panel. */
    fun onTermChanged() {
        viewModelScope.launch {
            bookStats.markStale(bookId)
            load(_state.value.pageNumber, trackOpen = false, keepMarked = true)
        }
    }

    /** Called when the embedded term form saved or deleted a term. */
    fun onTermFormDone() {
        _state.update { it.copy(panel = ReadingPanel.None, selection = null, selecting = false) }
        viewModelScope.launch { afterTermChange() }
    }

    /** Opens a parent from the term pane; the family was met in the pane's sentence, so it goes along. */
    fun openParentTerm(languageId: Long, text: String) {
        _state.update {
            val sentence = when (val panel = it.panel) {
                is ReadingPanel.EditTerm -> panel.sentence
                is ReadingPanel.NewTerm -> panel.sentence
                else -> null
            }
            it.copy(panel = ReadingPanel.NewTerm(languageId, text, sentence))
        }
    }

    /** Opens a word or phrase picked in one of the term pane's examples; that example is its sentence. */
    fun openTermFromExample(languageId: Long, text: String, sentence: String?) {
        _state.update { it.copy(panel = ReadingPanel.NewTerm(languageId, text, sentence)) }
    }

    private suspend fun afterTermChange() {
        bookStats.markStale(bookId)
        load(_state.value.pageNumber, trackOpen = false, keepMarked = true)
        val panel = _state.value.panel
        if (panel is ReadingPanel.EditTerm) _state.update { it.copy(panel = panel.copy(version = panel.version + 1)) }
    }

    // ---- text of the current scope

    fun textFor(scope: TextScope): String {
        val s = _state.value
        val anchor = s.activeWordIndexes.firstOrNull()?.let { s.items.getOrNull(it) }
        val items = when (scope) {
            TextScope.PAGE -> s.items
            TextScope.SENTENCE -> anchor?.let { a -> s.items.filter { it.sentenceNumber == a.sentenceNumber } } ?: emptyList()
            TextScope.PARAGRAPH -> anchor?.let { a -> s.items.filter { it.paragraphNumber == a.paragraphNumber } } ?: emptyList()
        }
        return items.groupBy { it.paragraphNumber }.values
            .joinToString("\n") { para -> para.filterNot { it.isParagraphMark }.joinToString("") { it.renderText } }
            .trim()
    }

    fun copy(scope: TextScope) {
        val text = textFor(scope)
        if (text.isNotEmpty()) copyText(text)
    }

    private fun copyText(text: String) {
        viewModelScope.launch {
            events.send(ReadingEvent.CopyText(text))
            val copied = tr("Copied to clipboard")
            _state.update { it.copy(flash = copied) }
            delay(1500)
            _state.update { if (it.flash == copied) it.copy(flash = null) else it }
        }
    }

    /** Opens the next sentence dictionary for the text; repeated calls on the same text cycle dictionaries. */
    fun translate(scope: TextScope) {
        val text = textFor(scope)
        val dictionaries = _state.value.language?.sentenceDictionaries ?: return
        if (text.isEmpty() || dictionaries.isEmpty()) return
        val last = lastTranslation
        val index = if (last?.first == text) (last.second + 1) % dictionaries.size else 0
        lastTranslation = text to index
        val dictionary = dictionaries[index]
        viewModelScope.launch { events.send(ReadingEvent.OpenUrl(dictionary.lookupUrl(text.encodeURLParameter()))) }
    }

    /**
     * Fetches a translation for every sentence on the page, one request at a time, skipping
     * sentences already translated. Restarted whenever the page or the setting changes. Besides when
     * they are shown, the translations are made ahead while the page's reverse translation or retelling
     * is still to do, so the stage opens with them ready: always by the offline translator once it is
     * set up, by an online one only for a course's lesson, which spends its day's quota.
     */
    private fun translateSentences(enabled: Boolean = state.value.settings.showTranslations || _state.value.stage.needsTranslation) {
        translationJob?.cancel()
        val s = _state.value
        val ahead = !enabled && s.pageStages.any { it.needsTranslation && it !in s.stages }
        if (!enabled && !ahead) return
        val language = s.language ?: return
        val sentences = s.page.paragraphs.flatMap { it.sentences }.map { it.displayText }
            .filter { it.any { c -> c.isLetter() } }.distinct()
        val pending = sentences.filter { _state.value.translations[it] !is SentenceTranslation.Done }
        if (pending.isEmpty()) return
        if (!ahead) _state.update { it.copy(translations = it.translations + pending.associateWith { SentenceTranslation.Loading }) }
        // _state carries default settings; the live ones come from the repository.
        val prefs = settingsRepository.current
        translationJob = viewModelScope.launch {
            val engine = prefs.engineFor(language, local)
            if (engine == TranslationEngine.ARGOS && local != null) {
                val source = LanguageCodes.codeFor(language.name)
                val target = LanguageCatalog.nativeOption(prefs.nativeLanguage)
                // Ahead of time nothing is installed and no problem is shown: the stage itself asks for that.
                if (ahead && (source == null || !local.canTranslate(source, target.code))) return@launch
                val ready = source != null && try {
                    local.prepare(source, target.code, language.name, target.name); true
                } catch (e: CancellationException) {
                    throw e
                } catch (e: Exception) {
                    false
                }
                if (!ready) {
                    if (!ahead) _state.update { it.copy(translations = it.translations + pending.associateWith { SentenceTranslation.Unavailable }) }
                    return@launch
                }
            } else if (ahead && s.lesson == null) {
                return@launch
            }
            for (sentence in pending) {
                val result = translator.translate(sentence, language)
                // Made ahead, a sentence the translator had nothing for is asked again when shown.
                if (ahead && result == null) continue
                _state.update {
                    it.copy(translations = it.translations + (sentence to (result?.let { t -> SentenceTranslation.Done(t, engine) } ?: SentenceTranslation.Unavailable)))
                }
            }
        }
    }

    private var readingsJob: Job? = null

    /** Looks up the readings of the page's words for furigana or pinyin, when the language has them and they are on. */
    private fun prepareReadings(enabled: Boolean = settingsRepository.current.showReadings) {
        readingsJob?.cancel()
        val s = _state.value
        val language = s.language
        val service = wordReadings
        if (language == null || service == null || !enabled) {
            _state.update { it.copy(readings = emptyMap()) }
            return
        }
        val words = s.page.items.filter { it.isWord }.map { it.renderText }
        readingsJob = viewModelScope.launch {
            val readings = service.of(language, words)
            _state.update { if (it.page == s.page) it.copy(readings = readings) else it }
        }
    }

    /**
     * Makes the audio of every sentence on the page ahead of time when the play buttons are on and
     * a local speech engine reads them, then the next page's, so turning to it is instant too;
     * restarted whenever the page or the speech settings change.
     */
    private fun prepareSpeech() {
        speechJob?.cancel()
        val s = _state.value
        val prefs = settingsRepository.current
        val code = s.language?.let { LanguageCodes.codeFor(it.name) }
        val sentences = if (prefs.showSentencePlay) s.page.paragraphs.flatMap { it.sentences }.map { it.displayText } else emptyList()
        speechJob = viewModelScope.launch {
            sentenceAudio.prepare(sentences, code)
            if (prefs.showSentencePlay) readingService.sentenceTexts(bookId, s.pageNumber + 1)?.let { sentenceAudio.prepare(it, code) }
        }
    }

    // ---- settings

    fun toggleSplitSentences() = updateSettings { it.copy(splitSentences = !it.splitSentences) }
    fun toggleSideBySideTranslations() = updateSettings { it.copy(sideBySideTranslations = !it.sideBySideTranslations) }
    fun toggleSentencePlay() = updateSettings { it.copy(showSentencePlay = !it.showSentencePlay) }
    fun toggleReadings() {
        val show = !settingsRepository.current.showReadings
        updateSettings { it.copy(showReadings = show) }
        prepareReadings(show)
    }
    fun toggleToneColors() = updateSettings { it.copy(toneColors = !it.toneColors) }
    fun toggleZhuyin() = updateSettings { it.copy(zhuyin = !it.zhuyin) }
    fun toggleAutoPause() = updateSettings { it.copy(autoPause = !it.autoPause) }
    fun toggleSpeakWordOnClick() = updateSettings { it.copy(speakWordOnClick = !it.speakWordOnClick) }

    /** Steps the text size by [steps] tenths, within the range the reader's slider allows. */
    fun stepFontSize(steps: Int) = updateSettings {
        it.copy(readingFontScale = ((it.readingFontScale * 10).roundToInt() + steps).coerceIn(6, 25) / 10f)
    }

    fun setReadingFont(id: String) = updateSettings { it.copy(readingFont = id) }
    fun resetFontSize() = updateSettings { it.copy(readingFontScale = UserSettings().readingFontScale) }

    fun resetLineHeight() = updateSettings { it.copy(readingLineHeight = UserSettings().readingLineHeight) }

    /** Steps the line height by [steps] tenths, within the range the reader's slider allows. */
    fun stepLineHeight(steps: Int) = updateSettings {
        it.copy(readingLineHeight = ((it.readingLineHeight * 10).roundToInt() + steps).coerceIn(10, 30) / 10f)
    }

    /** The word at [itemIndex] when a click on it should read it aloud. */
    fun wordToSpeak(itemIndex: Int): String? {
        val s = _state.value
        val item = s.items.getOrNull(itemIndex)?.takeIf { it.isWord } ?: return null
        if (s.selecting || !settingsRepository.current.speakWordOnClick) return null
        return item.text.replace(ZWS_STRING, "").takeIf { it.isNotBlank() }
    }

    /** Speech engines the drawer can offer here. */
    val speechEngines: List<SpeechEngine> = localSpeech.available

    /** Whether the chosen engine reads faster or slower on request. */
    fun speechSpeedAdjustable(): Boolean = localSpeech.find(settingsRepository.current.speechEngine)?.supportsSpeed != false

    private val _speechVoices = MutableStateFlow<List<SpeechVoice>>(emptyList())

    /** The chosen engine's usable voices for the book's language. */
    val speechVoices: StateFlow<List<SpeechVoice>> = _speechVoices.asStateFlow()

    /** The book's language code, as the speech engines name languages. */
    val speechLanguage: String? get() = state.value.language?.name?.let { LanguageCodes.codeFor(it) }

    fun loadSpeechVoices() {
        val code = speechLanguage
        val engine = localSpeech.find(settingsRepository.current.speechEngine)
        viewModelScope.launch {
            _speechVoices.value = if (code == null || engine == null) emptyList() else runCatching { engine.voices(code) }.getOrDefault(emptyList())
            _voiceDownload.value = if (engine != null && _speechVoices.value.isEmpty()) voiceToDownload(engine.displayName) else null
        }
    }

    private val _voiceDownload = MutableStateFlow<SetupItem?>(null)

    /** A voice of the chosen engine for the book's language, to download when the engine has none for it. */
    val voiceDownload: StateFlow<SetupItem?> = _voiceDownload.asStateFlow()

    /** Where the downloads started here are, by item id. */
    val setupStates: StateFlow<Map<String, SetupState>> = languageSetup?.states ?: MutableStateFlow(emptyMap())

    private suspend fun voiceToDownload(engineName: String): SetupItem? {
        val setup = languageSetup ?: return null
        val languageId = state.value.language?.id ?: return null
        val missing = runCatching { setup.overview(languageId) }.getOrDefault(emptyList())
            .filter { it.kind == SetupKind.VOICE && it.status == SetupStatus.MISSING && it.engine == engineName }
        return missing.firstOrNull { it.recommended } ?: missing.firstOrNull()
    }

    /** Downloads [voiceDownload], then offers the voices again. */
    fun downloadVoice() {
        val item = _voiceDownload.value ?: return
        val setup = languageSetup ?: return
        setup.install(listOf(item))
        viewModelScope.launch {
            setup.states.first { it[item.id] is SetupState.Done || it[item.id] is SetupState.Failed }
            if (setup.states.value[item.id] is SetupState.Done) loadSpeechVoices()
        }
    }

    fun setSpeechEngine(engine: SpeechEngine) {
        viewModelScope.launch {
            settingsRepository.update { it.copy(speechEngine = engine) }
            loadSpeechVoices()
        }
    }

    fun setSpeechVoice(voiceId: String) {
        val code = speechLanguage ?: return
        updateSettings { it.copy(speechVoices = it.speechVoices + ("${it.speechEngine.name}:$code" to voiceId)) }
    }

    /** Steps the local engines' speed by [delta], kept on the Speech screen's 5 % grid between 50 % and 150 %. */
    fun adjustSpeechSpeed(delta: Float) =
        updateSettings { it.copy(speechSpeed = ((it.speechSpeed + delta).coerceIn(0.5f, 1.5f) * 20).roundToInt() / 20f) }
    fun toggleShowTranslations() {
        val enabling = !state.value.settings.showTranslations
        viewModelScope.launch {
            settingsRepository.update { it.copy(showTranslations = enabling) }
            // The combined state may not carry the new value yet, so pass it along.
            translateSentences(enabled = enabling || _state.value.stage.needsTranslation)
        }
    }

    /** Blurring the translations needs them on screen, so turning it on turns them on too. */
    fun toggleBlurTranslations() {
        val enabling = !state.value.settings.blurTranslations
        val needsTranslations = enabling && !state.value.settings.showTranslations
        viewModelScope.launch {
            settingsRepository.update { it.copy(blurTranslations = enabling, showTranslations = it.showTranslations || enabling) }
            if (needsTranslations) translateSentences(enabled = true)
        }
    }
    /** Downloads the models the offline translator reported missing, then translates the page. */
    fun installOfflineModels() {
        val problem = state.value.translationError as? LocalTranslationProblem.ModelMissing ?: return
        val translator = local ?: return
        viewModelScope.launch {
            if (runCatching { translator.installModels(problem.fromCode, problem.toCode) }.isSuccess) retryOfflineTranslation()
        }
    }

    /** Asks the offline translator again after a failure, for example once the network is back. */
    fun retryOfflineTranslation() {
        _state.update { it.copy(translations = it.translations.filterValues { t -> t !is SentenceTranslation.Unavailable }) }
        translateSentences()
    }

    /** Engines the drawer can offer here: Argos only where it exists. */
    val availableEngines: List<TranslationEngine> =
        TranslationEngine.entries.filter { it != TranslationEngine.ARGOS || hasLocalTranslator }

    /** Switches engines; the page is translated again because each engine is cached apart. */
    fun setTranslationEngine(next: TranslationEngine) {
        if (next == state.value.settings.translationEngine) return
        viewModelScope.launch {
            translationJob?.cancel()
            settingsRepository.update { it.copy(translationEngine = next) }
            _state.update { it.copy(translations = emptyMap()) }
            translateSentences()
        }
    }
    fun nextTheme() = updateSettings { it.copy(themeId = AppThemes.next(it.themeId).id) }
    fun adjustFontScale(delta: Float) = updateSettings { it.copy(readingFontScale = (it.readingFontScale + delta).coerceIn(0.6f, 2.5f)) }
    fun adjustLineHeight(delta: Float) = updateSettings { it.copy(readingLineHeight = (it.readingLineHeight + delta).coerceIn(1.0f, 3.0f)) }

    private fun updateSettings(transform: (UserSettings) -> UserSettings) {
        viewModelScope.launch { settingsRepository.update(transform) }
    }

    // ---- the reader settings pane

    fun setSplitSentences(on: Boolean) = updateSettings { it.copy(splitSentences = on) }
    fun setJustifyText(on: Boolean) = updateSettings { it.copy(justifyText = on) }
    fun setSideBySideTranslations(on: Boolean) = updateSettings { it.copy(sideBySideTranslations = on) }
    fun setFontScale(scale: Float) = updateSettings { it.copy(readingFontScale = ((scale * 10).roundToInt() / 10f).coerceIn(0.6f, 2.5f)) }
    fun setLineHeight(height: Float) = updateSettings { it.copy(readingLineHeight = ((height * 10).roundToInt() / 10f).coerceIn(1.0f, 3.0f)) }
    fun setSpeechSpeed(speed: Float) = updateSettings { it.copy(speechSpeed = ((speed.coerceIn(0.5f, 1.5f) * 20).roundToInt() / 20f)) }

    /** Puts the settings of one tab of the reader's settings back to their defaults; the engines and voices stay. */
    internal fun resetReaderSettings(tab: PaneTab) = updateSettings {
        val defaults = UserSettings()
        when (tab) {
            PaneTab.TRANSLATION -> it.copy(
                showTranslations = defaults.showTranslations,
                sideBySideTranslations = defaults.sideBySideTranslations,
                blurTranslations = defaults.blurTranslations,
            )
            PaneTab.AUDIO -> it.copy(
                showSentencePlay = defaults.showSentencePlay,
                speakWordOnClick = defaults.speakWordOnClick,
                autoPause = defaults.autoPause,
                speechSpeed = defaults.speechSpeed,
            )
            PaneTab.APPEARANCE -> it.copy(
                readingFont = defaults.readingFont,
                readingFontScale = defaults.readingFontScale,
                readingLineHeight = defaults.readingLineHeight,
                splitSentences = defaults.splitSentences,
                justifyText = defaults.justifyText,
                showReadings = defaults.showReadings,
                toneColors = defaults.toneColors,
                zhuyin = defaults.zhuyin,
            )
        }
    }

    // ---- pages, book


    fun pageTermIds(): List<Long> = _state.value.page.words.mapNotNull { it.termId }.distinct()

    /** The saved terms on every page of the text. */
    suspend fun textTermIds(): List<Long> {
        val language = _state.value.language ?: return emptyList()
        return (1..books.pageCount(bookId)).mapNotNull { books.getPage(bookId, it) }
            .flatMap { page -> readingService.renderPage(page.text, language).words.mapNotNull { it.termId } }
            .distinct()
    }

    fun clearFlash() = _state.update { it.copy(flash = null) }

    /** Shows [message] briefly over the text. */
    fun notice(message: String) {
        viewModelScope.launch { events.send(ReadingEvent.Toast(message)) }
    }

    /** The page's words being learned, for its quiz and flashcards. */
    /** Every flashcard of the page's words being learned was answered. */
    fun lessonCardsDone() = _state.update { it.copy(lessonCardsDonePage = it.pageNumber) }

    fun pageLearningTermIds(): List<Long> = _state.value.page.words.filter { it.status.isLearning }.mapNotNull { it.termId }.distinct()
}

/** The stages worked from the page's translation. */
private val ReadingStage.needsTranslation: Boolean get() = this == ReadingStage.REVERSE || this == ReadingStage.RETELL

/** The first of the page's [stages] not checked, in order; a page with every stage checked opens at the first. */
internal fun firstOpen(done: Set<ReadingStage>, stages: List<ReadingStage> = ReadingStage.of(hasQuestions = false)): ReadingStage =
    stages.firstOrNull { it !in done } ?: stages.first()

/** The one of the page's [stages] after [stage] not checked yet, going round to the start; [stage] itself when every other is checked. */
internal fun nextOpen(stage: ReadingStage, done: Set<ReadingStage>, stages: List<ReadingStage> = ReadingStage.of(hasQuestions = false)): ReadingStage {
    val from = stages.indexOf(stage)
    return (1..stages.size).map { stages[(from + it).mod(stages.size)] }.firstOrNull { it !in done } ?: stage
}

/** The sentences, counted through the page, of its answer paragraphs: every second one with words, after its question's. */
internal fun RenderedPage.answerSentences(): Set<Int> = buildSet {
    var sentence = 0
    var written = 0
    for (paragraph in paragraphs) {
        val blank = paragraph.sentences.none { it.displayText.isNotBlank() }
        if (!blank && written++ % 2 == 1) addAll(sentence until sentence + paragraph.sentences.size)
        sentence += paragraph.sentences.size
    }
}
