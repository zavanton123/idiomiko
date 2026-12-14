package com.idiomiko.feature.flashcards

import com.idiomiko.core.domain.analytics.NoAnalytics
import com.idiomiko.core.domain.analytics.Analytics
import kotlinx.coroutines.flow.first
import com.idiomiko.core.domain.repository.BookRepository
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.idiomiko.core.domain.dictionary.DictionaryPacks
import com.idiomiko.core.domain.dictionary.OfflineDictionary
import com.idiomiko.core.domain.flashcards.AnswerMode
import com.idiomiko.core.domain.flashcards.AutoAnswer
import com.idiomiko.core.domain.flashcards.CardState
import com.idiomiko.core.domain.flashcards.DueCounts
import com.idiomiko.core.domain.flashcards.ExtraStudy
import com.idiomiko.core.domain.flashcards.Flashcard
import com.idiomiko.core.domain.flashcards.FlashcardService
import com.idiomiko.core.domain.flashcards.Rating
import com.idiomiko.core.domain.flashcards.SentenceTranslations
import com.idiomiko.core.domain.language.LanguageCodes
import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.practice.PracticeChecker
import com.idiomiko.core.domain.practice.SpeechRecognition
import com.idiomiko.core.domain.practice.SpeechRetry
import com.idiomiko.core.domain.practice.SpokenAnswer
import com.idiomiko.core.domain.practice.listenForAnswer
import com.idiomiko.core.domain.practice.TypedResult
import com.idiomiko.core.domain.model.Term
import com.idiomiko.core.domain.repository.LanguageRepository
import com.idiomiko.core.domain.service.SentenceAudio
import com.idiomiko.core.domain.service.SentenceAudioState
import com.idiomiko.core.domain.service.SentenceTranslator
import com.idiomiko.core.domain.service.WordTranslationService
import com.idiomiko.core.domain.settings.Hotkey
import com.idiomiko.core.domain.settings.HotkeyAction
import com.idiomiko.core.domain.settings.SettingsRepository
import com.idiomiko.core.ui.state.UiEvents
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.drop
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import com.idiomiko.feature.terms.form.TermFormKey
import com.idiomiko.core.domain.service.ReadingService
import kotlin.coroutines.cancellation.CancellationException
import kotlin.time.Duration.Companion.seconds
import kotlin.time.Duration
import kotlin.time.Instant
import kotlin.time.TimeSource
import kotlin.time.Clock

/** What a card shows: the same content as the cards exported to Anki. */
data class CardContent(
    val termId: Long,
    val languageId: Long = 0,
    val word: String,
    /** The sentence the word was read in; null for a word saved without one. */
    val sentence: String? = null,
    /** Where the word stands in [sentence], to blank it out on the front. */
    val wordRange: IntRange? = null,
    val sentenceTranslation: String? = null,
    /** The sentence's translation is still being looked up; its place on the card is kept meanwhile. */
    val translating: Boolean = false,
    val translation: String = "",
    val partOfSpeech: String = "",
    val romanization: String = "",
    val languageCode: String? = null,
    val rightToLeft: Boolean = false,
    val state: CardState = CardState.NEW,
) {
    /** What is read aloud when the answer is shown. */
    val spoken: String get() = sentence ?: word

    /** What fills the blank, as the sentence has it; null for a card without a sentence, whose front shows the word itself. */
    val hidden: String? get() = sentence?.let { s -> wordRange?.let { s.substring(it) } ?: word }
}

/** A word of the card's sentence, where it stands there, and the word saved for it; null for one not saved. */
data class CardWord(val range: IntRange, val text: String, val termId: Long?)

data class FlashcardsUiState(
    val loading: Boolean = true,
    /** The words of the card's sentence, each to be looked up in the word pane. */
    val words: List<CardWord> = emptyList(),
    /** The word open in the word pane; null while it is closed. */
    val term: TermFormKey? = null,
    /** Which opening of the pane [term] is, so a new word gets a form of its own. */
    val termKey: String = "",
    /** The word of [words] open in the pane, marked on the card. */
    val pickedWord: Int? = null,
    /** Whether a card is read aloud when its answer is shown (the "Read aloud" setting). */
    val autoplay: Boolean = true,
    val languageName: String = "",
    val card: CardContent? = null,
    val revealed: Boolean = false,
    val counts: DueCounts = DueCounts(),
    /** With no card to show: when the next card being learned comes back today. */
    val nextLearningAt: Instant? = null,
    /** Whether an answered card lies behind the one on show, to go back to. */
    val canUndo: Boolean = false,
    /** Cards answered since the screen opened. */
    val answered: Int = 0,
    /** The day's cards as the session opened, kept while they are answered; it grows only when more turn up than that. */
    val sessionTotal: Int = 0,
    /** Only Again and Good are offered, as the settings ask or an extra pass has it. */
    val twoButtons: Boolean = false,
    /** How long each answer would put the card away for, shown on its button. */
    val waits: Map<Rating, CardWait> = emptyMap(),
    /** With no card to show: the text read last and not finished, a book or a lesson, to go back to. */
    val reading: ReadingToContinue? = null,
    /** The session's speech still being made before its first card, so that no card waits for its sound; null once it may start. */
    val preparingAudio: Boolean = false,
    /** How cards are answered, as the settings ask. */
    val answerMode: AnswerMode = AnswerMode.SHOW,
    /** The ways of answering this device offers: speaking where it can hear speech at all. */
    val modes: List<AnswerMode> = listOf(AnswerMode.SHOW, AnswerMode.TYPE),
    /** Whether speech in the card's language can be heard now; null until that is known. */
    val speakReady: Boolean? = null,
    /** The microphone could not be used this session: words are typed. */
    val speakingRefused: Boolean = false,
    val listening: Boolean = false,
    /** What was said is being made out. */
    val recognising: Boolean = false,
    /** Why the sentence is to be said again, when nothing came of the last try. */
    val retry: SpeechRetry? = null,
    /** What was heard for the card on show. */
    val heard: String = "",
    /** Whether the hidden word was heard; null until something was. */
    val spokenResult: TypedResult? = null,
    /** What was typed for the card on show. */
    val typed: String = "",
    /** How what was typed compares with the hidden word; null until it is checked. */
    val typedResult: TypedResult? = null,
    /** The answer the check suggests, which Enter gives; null when the answer was only shown. */
    val suggested: Rating? = null,
    /** The extra pass being gone through past the day's limits; null for the day's own cards. */
    val pass: ExtraPass? = null,
    /** The card the last answer made a leech; null when it made none. */
    val leech: LeechNote? = null,
    /** When the card on show came up, for the timer the settings may show; null without a card. */
    val shownAt: TimeSource.Monotonic.ValueTimeMark? = null,
    val showTimer: Boolean = false,
    /** The cards a quick session stops after; null goes on to the end of the day's cards. */
    val limit: Int? = null,
    /** The quick session has had its [limit] of answers: no card shows until it is asked to go on. */
    val limitReached: Boolean = false,
    /** A lesson's cards are gone over, every one answered. */
    val lessonDone: Boolean = false,
) {
    /**
     * How the card on show is answered: by showing it when it has no blank to fill, and by typing
     * the word when it is to be said but cannot be heard.
     */
    val cardMode: AnswerMode
        get() = when {
            card?.hidden == null -> AnswerMode.SHOW
            answerMode == AnswerMode.SPEAK && (speakReady == false || speakingRefused) -> AnswerMode.TYPE
            else -> answerMode
        }

    /** The card's word is to be said and has not been yet. */
    val speaking: Boolean get() = cardMode == AnswerMode.SPEAK && !revealed && card != null && !preparingAudio

    /** The hidden word is being typed: the keys are the field's. */
    val typing: Boolean get() = cardMode == AnswerMode.TYPE && !revealed && card != null && !preparingAudio

    /** What was typed or said was wrong, and the card can be tried once more before it is answered. */
    val canTryAgain: Boolean get() = revealed && (typedResult == TypedResult.WRONG || spokenResult == TypedResult.WRONG)
}

/** A card that just became a leech: its word, the times it was forgotten, and whether it was suspended for it. */
data class LeechNote(val word: String, val lapses: Int, val suspended: Boolean)

/**
 * An extra pass past the day's limits: what it goes over, its cards in order, and how many are
 * behind. Its answers are saved nowhere, so its cards stay as they were.
 */
data class ExtraPass(val study: ExtraStudy, val termIds: List<Long>, val done: Int = 0) {
    val current: Long? get() = termIds.getOrNull(done)

    /** The pass past the card on show; answered Again, that card comes back at the end. */
    fun answered(rating: Rating): ExtraPass =
        copy(termIds = if (rating == Rating.AGAIN) termIds + termIds[done] else termIds, done = done + 1)
}

/** A step to go back over: the pass and a lesson's cards left as they stood, and the answer to take back when one was saved. */
private class SessionStep(val pass: ExtraPass?, val answered: FlashcardService.Answered? = null, val lessonLeft: List<Long>? = null)

/** A text to go back to after the cards, by its id. */
data class ReadingToContinue(val bookId: Long)

/** How long until a card comes back: in [days] once it is a review, else as a [duration] in its steps. */
data class CardWait(val days: Int?, val duration: Duration)

sealed interface FlashcardsEvent {
    /** Read [text] aloud; the answer was just shown. */
    data class Speak(val text: String, val languageCode: String?) : FlashcardsEvent

    /** The card on show is going away: whatever is being read aloud stops. */
    data object StopSpeaking : FlashcardsEvent
}

class FlashcardsViewModel(
    private val service: FlashcardService,
    private val languages: LanguageRepository,
    private val settings: SettingsRepository,
    private val translator: SentenceTranslator,
    private val dictionary: OfflineDictionary,
    private val words: WordTranslationService,
    /** Speech made ahead of time; null where there is none to make, as in tests. */
    private val audio: SentenceAudio? = null,
    /** The texts, for the one to go on reading once the cards are done; null leaves that out. */
    private val books: BookRepository? = null,
    /** Keeps the sentences' translations with their words; null translates them each time, as in tests. */
    private val sentences: SentenceTranslations? = null,
    /** Hears the sentence said aloud; null where nothing can, and the cards cannot be answered by speaking. */
    private val speech: SpeechRecognition? = null,
    /**
     * A lesson's words being learned: their cards alone are gone over, each once whether due or not, one answered
     * Again coming back at the end; the answers are reviews all the same. Null for the day's cards.
     */
    private val lesson: List<Long>? = null,
    /** Anonymous usage counts: each session done, how many cards it took and how they were answered. */
    private val analytics: Analytics = NoAnalytics,
    /** Splits the card's sentence into its words, as the reader does; null leaves them unclickable. */
    private val reading: ReadingService? = null,
) : ViewModel(), StudyMoreCounts {
    /** The session done was counted; a card coming up again starts another. */
    private var sessionCounted = false

    /** How loud the microphone is while the sentence is heard; null where none can be. */
    val microphoneLevel: StateFlow<Float>? = speech?.level
    val microphoneReady: StateFlow<Boolean>? = speech?.ready

    private val _state = MutableStateFlow(FlashcardsUiState())
    val state: StateFlow<FlashcardsUiState> = _state.asStateFlow()
    val events = UiEvents<FlashcardsEvent>()

    init {
        // Each card's sentence is split into its words as it comes, and the word pane closes on another card.
        viewModelScope.launch {
            _state.map { it.card?.let { card -> Triple(card.termId, card.languageId, card.sentence) } }.distinctUntilChanged().collect { shown ->
                _state.update { it.copy(words = emptyList(), term = null, pickedWord = null) }
                if (shown != null) splitSentence()
            }
        }
    }

    /** Finds the words of the card's sentence and the word saved for each, as the reader would show them. */
    private suspend fun splitSentence() {
        val card = _state.value.card ?: return
        val sentence = card.sentence ?: return
        val service = reading ?: return
        val language = languages.getById(card.languageId) ?: return
        val words = try {
            // Without saving the words a card shows, as opening a page would.
            val items = service.renderItems(sentence, language)
            var at = 0
            items.filter { it.isWord }.mapNotNull { item ->
                val text = item.renderText.takeIf { it.isNotBlank() } ?: return@mapNotNull null
                val start = sentence.indexOf(text, at).takeIf { it >= 0 } ?: sentence.indexOf(text, at, ignoreCase = true).takeIf { it >= 0 } ?: return@mapNotNull null
                at = start + text.length
                CardWord(start until at, text, item.term?.id?.takeIf { it > 0 })
            }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            emptyList()
        }
        _state.update { if (it.card?.termId == card.termId && it.card.sentence == sentence) it.copy(words = words) else it }
    }

    /** Opens the card's word [index] in the word pane. */
    fun pickWord(index: Int) {
        val s = _state.value
        val card = s.card ?: return
        val word = s.words.getOrNull(index) ?: return
        val key = word.termId?.let { TermFormKey.ById(it, card.sentence) } ?: TermFormKey.ByText(card.languageId, word.text, card.sentence)
        _state.update { it.copy(term = key, termKey = "${card.termId}-$index-${word.text}", pickedWord = index) }
    }

    /** Opens another word in the pane, as its parent, or one looked up there. */
    fun openTerm(languageId: Long, text: String, sentence: String?) {
        _state.update { it.copy(term = TermFormKey.ByText(languageId, text, sentence), termKey = "text-$text", pickedWord = null) }
    }

    fun closeTerm() = _state.update { it.copy(term = null, pickedWord = null) }

    /** A word was saved or deleted in the pane: the card shows its own word as it is now, and the words their saved ones. */
    fun onTermChanged(close: Boolean) {
        if (close) closeTerm()
        reloadCard()
        viewModelScope.launch { splitSentence() }
    }

    private var current: Flashcard? = null
    /** When the card on show came up, to time the answer to it. */
    private var shownAt: TimeSource.Monotonic.ValueTimeMark? = null

    /** The extra pass under way, kept here as well as in the state so a load reads the one it acts on. */
    private var pass: ExtraPass? = null

    /** The [lesson]'s cards still to answer, the one on show first; null until they are looked up. */
    private var lessonLeft: List<Long>? = null

    /** The answers a quick session stops after; null for none. */
    private var limit: Int? = null

    /** The answers given this session, the latest last; going back takes them back one at a time. */
    private val steps = ArrayDeque<SessionStep>()
    private var extrasJob: Job? = null
    private var waitingJob: Job? = null
    private var speechJob: Job? = null
    private var listenJob: Job? = null
    /** Shows the answer, or answers, once the card has been left long enough, as the settings ask. */
    private var autoJob: Job? = null
    /** Something is open over the cards: nothing moves on by itself meanwhile. */
    private var autoPaused = false
    /** Whether each language can be heard, found out once a session, as finding out can take a moment. */
    private val hearable = mutableMapOf<String, Boolean>()

    private val languageId: Long? get() = settings.current.currentLanguageId.takeIf { it != 0L }

    val hotkeys: Map<HotkeyAction, Hotkey?> get() = settings.current.hotkeys

    init {
        // Until it is known whether any speech is missing, no card shows, so none flashes up before the wait.
        if (audio != null) _state.update { it.copy(preparingAudio = true) }
        if (speech != null) _state.update { it.copy(modes = AnswerMode.entries) }
        load()
        prepareSpeech()
        viewModelScope.launch { settings.settings.map { it.flashcardAutoplay }.distinctUntilChanged().collect { on -> _state.update { it.copy(autoplay = on) } } }
        // The cards follow the language chosen in the top bar.
        viewModelScope.launch {
            settings.settings.map { it.currentLanguageId }.distinctUntilChanged().drop(1).collect {
                steps.clear()
                pass = null
                _state.update { it.copy(canUndo = false, preparingAudio = audio != null) }
                load()
                prepareSpeech()
            }
        }
    }

    /**
     * Has the local speech engine make the audio of every card in the session, one after another in
     * the order they come up: the sentences read when an answer is shown first, then the words. The
     * session waits only for the first of them, the first card's sound, and the rest are made while
     * the cards are reviewed; a card reached before its sound is made has it made next, as the
     * engine takes its requests in turn. Nothing is made for the system voice.
     */
    private fun prepareSpeech() {
        val audio = audio ?: return
        speechJob?.cancel()
        speechJob = viewModelScope.launch {
            val terms = sessionTerms()
            val groups = terms.groupBy { it.languageId }.mapNotNull { (id, group) ->
                val code = languages.getById(id)?.let { LanguageCodes.codeFor(it.name) } ?: return@mapNotNull null
                val spoken = group.map { term -> term.sentence?.trim()?.takeIf { it.isNotEmpty() } ?: term.displayText }
                code to spoken + group.map { it.displayText }
            }
            val missing = groups.flatMap { (code, texts) -> audio.missing(texts, code) }.toSet()
            if (groups.firstOrNull()?.second?.firstOrNull() !in missing) startWithoutWaiting()
            val firstReady = launch {
                audio.states.first { states -> missing.any { states[it] == SentenceAudioState.READY } }
                startWithoutWaiting()
            }
            try {
                groups.forEach { (code, texts) -> audio.prepare(texts, code) }
            } finally {
                firstReady.cancel()
                // Replaced by another language's speech, the wait is that one's to end.
                if (isActive) startWithoutWaiting()
            }
        }
    }

    /** Starts the session, if it is still waiting; the speech goes on being made while the cards are reviewed. */
    fun startWithoutWaiting() {
        if (!_state.value.preparingAudio) return
        _state.update { it.copy(preparingAudio = false) }
        scheduleAuto()
    }

    /**
     * Shows the answer once the card has been on show the seconds the settings ask, and answers it
     * once its answer has; a card answered by typing or speaking shows its answer only when checked.
     */
    private fun scheduleAuto() {
        autoJob?.cancel()
        val s = settings.current
        val state = _state.value
        val termId = state.card?.termId ?: return
        if (autoPaused || state.preparingAudio) return
        val seconds = if (state.revealed) s.flashcardAutoAnswer else s.flashcardAutoReveal.takeIf { state.cardMode == AnswerMode.SHOW } ?: 0
        if (seconds <= 0) return
        autoJob = viewModelScope.launch {
            delay(seconds.seconds)
            val now = _state.value
            if (now.card?.termId != termId || autoPaused) return@launch
            if (!now.revealed) return@launch reveal()
            when (val action = s.flashcardAutoAnswerAction) {
                AutoAnswer.SKIP -> if (now.suggested == null) skipCard() else answer(now.suggested)
                else -> answer(now.suggested ?: Rating.valueOf(action.name))
            }
        }
    }

    /** Stops the card moving on by itself while something is open over it, [paused], and starts it afresh after. */
    fun pauseAuto(paused: Boolean) {
        if (autoPaused == paused) return
        autoPaused = paused
        if (paused) autoJob?.cancel() else scheduleAuto()
    }

    /** Shows the card on screen again as it is now, its answer still showing if it was: after its details were changed. */
    fun reloadCard() {
        val shown = _state.value.card?.termId
        load(prefer = shown, keepAnswer = _state.value.revealed)
    }

    /**
     * Shows the next card, or that there is none; [prefer] names a term whose card comes first, and
     * [keepAnswer] leaves its answer showing when it is the card already on screen.
     */
    fun load(prefer: Long? = null, keepAnswer: Boolean = false) {
        extrasJob?.cancel()
        waitingJob?.cancel()
        autoJob?.cancel()
        stopHearing()
        val shownBefore = _state.value.card?.termId
        viewModelScope.launch {
            val mode = settings.current.flashcardAnswerMode.takeIf { it in _state.value.modes } ?: AnswerMode.SHOW
            val found = nextSession(prefer)
            // A quick session stops at its limit, unless a pass of extra cards was started from there.
            val limit = this@FlashcardsViewModel.limit
            val limitReached = limit != null && pass == null && _state.value.answered >= limit && found.card != null
            val session = if (limitReached) found.copy(card = null, term = null) else found
            val language = languageId?.let { languages.getById(it) } ?: session.term?.let { languages.getById(it.languageId) }
            current = session.card
            val term = session.term
            val wordRange = term?.let { service.clozeRange(it) }
            val reading = if (session.card == null) lastReading() else null
            val same = keepAnswer && session.card != null && session.card!!.termId == shownBefore
            if (!same) shownAt = session.card?.let { TimeSource.Monotonic.markNow() }
            _state.update {
                it.copy(
                    loading = false,
                    answerMode = mode,
                    // What was typed stays with the card it was typed for.
                    typed = if (same) it.typed else "",
                    typedResult = if (same) it.typedResult else null,
                    suggested = if (same) it.suggested else null,
                    heard = if (same) it.heard else "",
                    spokenResult = if (same) it.spokenResult else null,
                    retry = null,
                    languageName = language?.name.orEmpty(),
                    card = if (session.card != null && term != null) content(term, language, wordRange, session.card!!.schedule.state) else null,
                    revealed = same && it.revealed,
                    counts = session.counts,
                    sessionTotal = maxOf(it.sessionTotal, session.counts.total),
                    nextLearningAt = session.nextLearningAt,
                    canUndo = steps.isNotEmpty(),
                    twoButtons = pass != null || settings.current.flashcardTwoButtons,
                    waits = if (pass != null) emptyMap() else session.outcomes.mapValues { (_, after) -> CardWait(after.intervalDays.takeIf { after.state.isReview }, after.due - session.shownAt) },
                    reading = reading,
                    pass = pass,
                    shownAt = shownAt,
                    showTimer = settings.current.flashcardShowTimer,
                    limit = limit,
                    limitReached = limitReached,
                    lessonDone = lesson != null && session.card == null,
                )
            }
            scheduleAuto()
            countSession(session.card == null && session.nextLearningAt == null && !limitReached, mode)
            if (term != null && language != null) loadExtras(term, language)
            findOutHearing(_state.value.card?.languageCode)
            // Nothing to show while a card being learned waits: look again as its time nears.
            if (session.card == null && session.nextLearningAt != null && !limitReached) {
                waitingJob = viewModelScope.launch {
                    delay(15.seconds)
                    load()
                }
            }
        }
    }

    /**
     * The card to show: [prefer]'s, else the extra pass's next, skipping its cards suspended or
     * deleted meanwhile, else the day's next once the pass is over.
     */
    private suspend fun nextSession(prefer: Long?): FlashcardService.Session {
        if (lesson != null) return nextOfLesson(lesson, prefer)
        if (prefer != null) return service.next(languageId, prefer)
        while (true) {
            val going = pass ?: return service.next(languageId)
            val id = going.current ?: run { pass = null; return service.next(languageId) }
            val session = service.next(languageId, id)
            if (session.card?.termId == id) return session
            pass = going.copy(done = going.done + 1)
        }
    }

    /** The cards' terms in the order they come up: the lesson's left, or the day's. */
    private suspend fun sessionTerms(): List<Term> = if (lesson != null) service.termsOf(lessonLeft ?: lesson) else service.sessionTerms(languageId)

    /** The lesson's next card, [prefer]'s when given, with the counts of the lesson's cards left; none once all are answered. */
    private suspend fun nextOfLesson(termIds: List<Long>, prefer: Long?): FlashcardService.Session {
        var left = lessonLeft ?: service.cardsOf(termIds).map { it.termId }
        while (true) {
            val id = prefer ?: left.firstOrNull()
            val session = id?.let { service.next(languageId, it) }
            if (id != null && session?.card?.termId != id) {
                // Suspended or deleted meanwhile: passed over.
                left = left.filter { it != id }
                if (prefer == null) continue
            }
            lessonLeft = left
            val states = service.cardsOf(left).map { it.schedule.state }
            val counts = DueCounts(
                new = states.count { it == CardState.NEW },
                learning = states.count { it == CardState.LEARNING || it == CardState.RELEARNING },
                review = states.count { it == CardState.REVIEW },
            )
            val shown = session?.takeIf { it.card?.termId == id }
            return (shown ?: FlashcardService.Session(null, null, emptyMap(), counts, null, Clock.System.now())).copy(counts = counts, nextLearningAt = null, backlog = null)
        }
    }

    private fun content(term: Term, language: Language?, wordRange: IntRange?, state: CardState): CardContent {
        val word = term.displayText
        val sentence = term.sentence?.trim()?.takeIf { it.isNotEmpty() }
        return CardContent(
            termId = term.id,
            languageId = term.languageId,
            word = word,
            sentence = sentence,
            sentenceTranslation = term.sentenceTranslation?.takeIf { sentence != null && it.isNotBlank() },
            translating = sentence != null && term.sentenceTranslation.isNullOrBlank(),
            wordRange = wordRange,
            translation = term.translation.orEmpty().trim(),
            romanization = term.romanization.orEmpty().trim(),
            languageCode = language?.let { LanguageCodes.codeFor(it.name) },
            rightToLeft = language?.rightToLeft == true,
            state = state,
        )
    }

    /**
     * The sentence's translation, the part of speech and, for a term saved without
     * one, a translation: looked up after the card is on screen, which never waits for them.
     */
    /** The text of the language read most recently and not finished: a book of the library or a course lesson. */
    private suspend fun lastReading(): ReadingToContinue? {
        val repository = books ?: return null
        val id = languageId ?: return null
        val library = repository.observeBooks(archived = false).first()
            .filter { it.languageId == id && it.lastOpened != null && !it.isCompleted }
            .map { it.id to it.lastOpened!! }
        // Lesson texts are kept out of the library list; their language is their book's.
        val lessons = repository.observeLessonBooks().first().values
            .filter { it.lastOpened != null && !it.isCompleted }
            .mapNotNull { lesson -> repository.getBook(lesson.bookId)?.takeIf { it.languageId == id }?.let { lesson.bookId to lesson.lastOpened!! } }
        return (library + lessons).maxByOrNull { it.second }?.let { ReadingToContinue(it.first) }
    }

    private fun loadExtras(term: Term, language: Language) {
        val sentence = term.sentence?.trim()?.takeIf { it.isNotEmpty() }
        val code = LanguageCodes.codeFor(language.name)
        fun updateCard(change: (CardContent) -> CardContent) = _state.update { s -> if (s.card?.termId == term.id) s.copy(card = change(s.card)) else s }
        extrasJob = viewModelScope.launch {
            launch {
                // A translation kept with the word is shown as it is; one made now is kept for the next time.
                val translated = if (!term.sentenceTranslation.isNullOrBlank()) term.sentenceTranslation else sentence?.let { translate(term.id, it, language) }
                // An example chosen for the card meanwhile has a translation of its own.
                updateCard { if (it.sentence == sentence) it.copy(sentenceTranslation = translated?.takeIf(String::isNotBlank), translating = false) else it }
                translateAhead(term, language)
            }
            launch {
                val native = settings.current.nativeLanguage.trim().lowercase().ifEmpty { "en" }
                val pos = attempt {
                    val pack = DictionaryPacks.find(code, native)?.id ?: return@attempt null
                    if (!dictionary.isAvailable(pack)) return@attempt null
                    dictionary.lookup(pack, term.displayText).entries.firstOrNull()?.pos
                }
                if (!pos.isNullOrBlank()) updateCard { it.copy(partOfSpeech = pos.replaceFirstChar { c -> c.uppercase() }) }
            }
            if (term.translation.isNullOrBlank()) launch {
                val found = attempt { words.translate(language, term.displayText) }
                if (!found.isNullOrBlank()) updateCard { it.copy(translation = found) }
            }
        }
    }

    /**
     * Looks up the translations of the sentences of the cards coming up after [term]'s, a few at a
     * time, so that theirs are at hand when they come; the translator keeps them.
     */
    private suspend fun translateAhead(term: Term, language: Language) {
        val session = sessionTerms()
        val after = session.indexOfFirst { it.id == term.id }.takeIf { it >= 0 } ?: return
        session.drop(after + 1).filter { it.languageId == language.id && it.sentenceTranslation.isNullOrBlank() }
            .mapNotNull { next -> next.sentence?.takeIf(String::isNotBlank)?.let { next.id to it } }
            .take(TRANSLATE_AHEAD)
            .forEach { (termId, sentence) -> translate(termId, sentence, language) }
    }

    /** Translates [termId]'s [sentence], keeping the translation with the word where it can be kept. */
    private suspend fun translate(termId: Long, sentence: String, language: Language): String? =
        attempt { sentences?.make(termId, sentence, language) ?: translator.translate(sentence.trim(), language) }

    private suspend fun <T> attempt(block: suspend () -> T?): T? = try {
        block()
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        null
    }

    /**
     * Turns reading aloud on, reading the card now if its answer is showing (before that the sound would give the
     * word away; it is read once the answer is shown), or off, stopping what is being read.
     */
    fun toggleAutoplay() {
        val on = !settings.current.flashcardAutoplay
        _state.update { it.copy(autoplay = on) }
        viewModelScope.launch { settings.update { it.copy(flashcardAutoplay = on) } }
        val card = _state.value.card
        if (!on) events.trySend(FlashcardsEvent.StopSpeaking)
        else if (card != null && _state.value.revealed) events.trySend(FlashcardsEvent.Speak(card.spoken, card.languageCode))
    }

    private fun countSession(done: Boolean, mode: AnswerMode) {
        if (!done) {
            sessionCounted = false
            return
        }
        val answered = _state.value.answered
        if (sessionCounted || answered == 0) return
        sessionCounted = true
        analytics.event("flashcards_session_done", mapOf("cards" to answered, "lesson" to (lesson != null), "mode" to mode.name.lowercase()))
    }

    fun reveal() {
        val card = _state.value.card ?: return
        if (_state.value.revealed) return
        if (_state.value.listening) stopHearing()
        // Shown without an answer given, the card was not known.
        _state.update { it.copy(revealed = true, suggested = it.suggested ?: if (it.cardMode != AnswerMode.SHOW) Rating.AGAIN else null) }
        if (settings.current.flashcardAutoplay) events.trySend(FlashcardsEvent.Speak(card.spoken, card.languageCode))
        scheduleAuto()
    }

    fun answer(rating: Rating) {
        val card = current ?: return
        if (!_state.value.revealed) return
        current = null
        autoJob?.cancel()
        val word = _state.value.card?.word.orEmpty()
        events.trySend(FlashcardsEvent.StopSpeaking)
        val going = pass
        if (going?.current == card.termId) {
            steps.addLast(SessionStep(going))
            pass = going.answered(rating)
            _state.update { it.copy(leech = null) }
            load()
            return
        }
        viewModelScope.launch {
            val answeredBy = when {
                _state.value.spokenResult != null -> AnswerMode.SPEAK
                _state.value.typedResult != null -> AnswerMode.TYPE
                else -> AnswerMode.SHOW
            }
            val before = lessonLeft
            lessonLeft = before?.let { left -> if (left.firstOrNull() == card.termId) left.drop(1) + listOfNotNull(card.termId.takeIf { rating == Rating.AGAIN }) else left }
            val answered = service.answer(card, rating, answeredBy, shownAt?.elapsedNow())?.also { steps.addLast(SessionStep(going, it, before)) }
            val leech = answered?.takeIf { it.leech }?.let { LeechNote(word, it.lapses, it.suspended) }
            _state.update { it.copy(answered = it.answered + 1, leech = leech) }
            load()
        }
    }

    /** The pass moves past [termId]'s card when it was the one it had on show. */
    private fun passOn(termId: Long) {
        pass?.let { going -> if (going.current == termId) pass = going.copy(done = going.done + 1) }
        lessonLeft = lessonLeft?.filter { it != termId }
    }

    /** Adds [count] new cards to today's limit and shows the next card. */
    fun addNewToday(count: Int) {
        viewModelScope.launch {
            service.addNewToday(languageId, count)
            load()
        }
    }

    /** Goes over [study]'s cards before the day's own; a pass with none leaves the session as it was. */
    fun startPass(study: ExtraStudy) {
        viewModelScope.launch {
            val ids = service.extraCards(languageId, study)
            if (ids.isEmpty()) return@launch
            pass = ExtraPass(study, ids)
            load()
        }
    }

    /** Stops the session after [limit] answers, as a quick session from Home; null reviews every card due. */
    fun limitTo(limit: Int?) {
        this.limit = limit?.takeIf { it > 0 }
    }

    /** Goes on past the quick session's limit, to the rest of the cards due. */
    fun keepGoing() {
        if (limit == null) return
        limit = null
        load()
    }

    /** Leaves the extra pass for the day's own cards. */
    fun endPass() {
        if (pass == null) return
        pass = null
        steps.removeAll { it.answered == null }
        load()
    }

    /** How many cards [study] would go over now. */
    override suspend fun extraCount(study: ExtraStudy): Int = service.extraCards(languageId, study).size

    /** How many new cards wait beyond today's limit. */
    override suspend fun newBeyondToday(): Int = service.newBeyondToday(languageId)

    /** Answers cards [mode]'s way from now on, here and in the settings; a card being answered another way starts afresh. */
    fun setAnswerMode(mode: AnswerMode) {
        if (mode !in _state.value.modes) return
        stopHearing()
        viewModelScope.launch { settings.update { it.copy(flashcardAnswerMode = mode) } }
        _state.update { if (it.revealed) it.copy(answerMode = mode) else it.copy(answerMode = mode, typed = "", typedResult = null, suggested = null) }
    }

    /** Finds out whether speech in the language with [code] can be heard, unless it is known already or not wanted. */
    private fun findOutHearing(code: String?) {
        val recogniser = speech ?: return
        if (code == null) return _state.update { it.copy(speakReady = false) }
        hearable[code]?.let { known -> return _state.update { it.copy(speakReady = known) } }
        _state.update { it.copy(speakReady = null) }
        viewModelScope.launch {
            val known = attempt { recogniser.isAvailable(code) } == true
            hearable[code] = known
            _state.update { if (it.card?.languageCode == code) it.copy(speakReady = known) else it }
        }
    }

    /**
     * Listens to the card's sentence said aloud, its word filled in, and shows the answer once
     * something was heard; whether the word was heard suggests the rating. Nothing made out leaves
     * the card to say again.
     */
    fun listen() {
        val s = _state.value
        val card = s.card ?: return
        val hidden = card.hidden ?: return
        val code = card.languageCode ?: return
        if (!s.speaking || s.listening || s.speakReady == false) return
        val mutedBefore = s.retry == SpeechRetry.MUTED
        events.trySend(FlashcardsEvent.StopSpeaking)
        _state.update { it.copy(listening = true, retry = null) }
        listenJob = viewModelScope.launch {
            val said = listenForAnswer(speech, code, card.sentence, mutedBefore, longPauses = true) {
                _state.update { if (it.card?.termId == card.termId) it.copy(recognising = true) else it }
            }
            if (_state.value.card?.termId != card.termId) return@launch
            _state.update { it.copy(listening = false, recognising = false) }
            when (said) {
                is SpokenAnswer.Said -> {
                    // Only the hidden word counts; the rest of the sentence is shown word by word, as it was heard.
                    val result = PracticeChecker.checkSpoken(said.text, hidden)
                    _state.update { it.copy(heard = said.text, spokenResult = result, suggested = suggestion(result, it.twoButtons)) }
                    reveal()
                }
                is SpokenAnswer.Again -> _state.update { it.copy(retry = said.why) }
                SpokenAnswer.GivenUp -> refuseSpeaking()
            }
        }
    }

    /** Stops listening; what was heard so far is checked. */
    fun stopListening() {
        if (_state.value.listening) speech?.stop()
    }

    /** The microphone may not be used: asked again it would be refused again, so the words are typed for the rest of the session. */
    fun refuseSpeaking() {
        stopHearing()
        _state.update { it.copy(speakingRefused = true) }
    }

    private fun stopHearing() {
        if (listenJob?.isActive == true) {
            listenJob?.cancel()
            speech?.stop()
        }
        _state.update { it.copy(listening = false, recognising = false, retry = null) }
    }

    fun type(text: String) {
        if (!_state.value.revealed) _state.update { it.copy(typed = text) }
    }

    /** Checks what was typed against the hidden word and shows the answer, with the rating it earns suggested; nothing typed only shows it. */
    fun check() {
        val s = _state.value
        val hidden = s.card?.hidden ?: return
        if (s.revealed) return
        if (s.typed.isNotBlank()) {
            val result = PracticeChecker.check(hidden, s.typed)
            _state.update { it.copy(typedResult = result, suggested = suggestion(result, it.twoButtons)) }
        }
        reveal()
    }

    /** Puts a card typed or said wrongly back to its question; it was not answered yet, so nothing is taken back. */
    fun tryAgain() {
        if (!_state.value.canTryAgain) return
        events.trySend(FlashcardsEvent.StopSpeaking)
        _state.update { it.copy(revealed = false, typed = "", typedResult = null, heard = "", spokenResult = null, suggested = null, retry = null) }
        scheduleAuto()
    }

    /**
     * Gives the card on show [sentence], an example chosen for it, with its [translation], or a
     * machine one when it has none; the card stays answered and its schedule as it was.
     */
    fun replaceSentence(sentence: String, translation: String?) {
        val card = _state.value.card ?: return
        val text = sentence.trim()
        if (text.isEmpty() || text == card.sentence) return
        fun updateCard(change: (CardContent) -> CardContent) = _state.update { s -> if (s.card?.termId == card.termId) s.copy(card = change(s.card)) else s }
        viewModelScope.launch {
            val given = translation?.takeIf(String::isNotBlank)
            val range = service.replaceSentence(card.termId, text, given)
            updateCard { it.copy(sentence = text, wordRange = range, sentenceTranslation = given, translating = given == null) }
            audio?.let { launch { attempt { it.prepare(listOf(text), card.languageCode) } } }
            if (translation.isNullOrBlank()) {
                val translated = languages.getById(card.languageId)?.let { language -> translate(card.termId, text, language) }
                updateCard { if (it.sentence == text) it.copy(sentenceTranslation = translated?.takeIf(String::isNotBlank), translating = false) else it }
            }
        }
    }

    /** Goes back to the previous card: its answer is taken back and it is shown again, to answer anew. */
    fun undo() {
        val step = steps.removeLastOrNull() ?: return
        events.trySend(FlashcardsEvent.StopSpeaking)
        viewModelScope.launch {
            val answered = step.answered
            if (answered != null) service.undo(answered)
            pass = step.pass
            if (lesson != null) lessonLeft = step.lessonLeft
            _state.update { it.copy(answered = if (answered != null) (it.answered - 1).coerceAtLeast(0) else it.answered, leech = null) }
            load(prefer = answered?.before?.termId)
        }
    }

    /** Deletes the card on show with its word; answers given to it this session can no longer be taken back. */
    fun deleteCard() {
        val card = current ?: return
        current = null
        events.trySend(FlashcardsEvent.StopSpeaking)
        steps.removeAll { it.answered?.before?.termId == card.termId }
        passOn(card.termId)
        viewModelScope.launch {
            service.delete(listOf(card.termId))
            load()
        }
    }

    /** Leaves the card on show until the next study day, its schedule as it is; an extra pass only moves past it. */
    fun skipCard() {
        val card = current ?: return
        current = null
        events.trySend(FlashcardsEvent.StopSpeaking)
        val inPass = pass?.current == card.termId || lesson != null
        passOn(card.termId)
        viewModelScope.launch {
            if (!inPass) service.skip(listOf(card.termId))
            load()
        }
    }

    /** Puts the card on show aside until it is resumed from its term. */
    fun suspendCard() {
        val card = current ?: return
        current = null
        events.trySend(FlashcardsEvent.StopSpeaking)
        passOn(card.termId)
        viewModelScope.launch {
            service.setSuspended(card.termId, true)
            load()
        }
    }
}

/** The answer a checked one earns: right is Good, right but for an accent or a slip Hard (Good with two buttons), wrong Again. */
internal fun suggestion(result: TypedResult, twoButtons: Boolean): Rating = when (result) {
    TypedResult.CORRECT -> Rating.GOOD
    TypedResult.ALMOST, TypedResult.TYPO -> if (twoButtons) Rating.GOOD else Rating.HARD
    TypedResult.WRONG -> Rating.AGAIN
}

/** How many cards ahead have their sentences translated before they come. */
private const val TRANSLATE_AHEAD = 3
