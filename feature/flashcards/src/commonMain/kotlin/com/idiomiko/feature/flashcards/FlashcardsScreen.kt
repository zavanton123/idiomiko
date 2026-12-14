package com.idiomiko.feature.flashcards

import kotlin.random.Random
import com.idiomiko.feature.terms.form.TermFormViewModel
import com.idiomiko.feature.terms.form.TermFormPanel
import com.idiomiko.feature.terms.form.TermFormEvent
import com.idiomiko.core.ui.components.SidePanel
import com.idiomiko.core.ui.components.AppBottomSheet
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.withLink
import androidx.compose.ui.text.TextLinkStyles
import androidx.compose.ui.text.LinkAnnotation
import androidx.compose.animation.animateContentSize
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.focusable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.material3.ScaffoldDefaults
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusProperties
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.input.key.KeyEventType
import androidx.compose.ui.input.key.key
import androidx.compose.ui.input.key.onPreviewKeyEvent
import androidx.compose.ui.input.key.type
import androidx.compose.ui.layout.LayoutCoordinates
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextDirection
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.idiomiko.core.domain.account.SyncRunner
import com.idiomiko.core.domain.flashcards.AnswerMode
import com.idiomiko.core.domain.flashcards.ExtraStudy
import com.idiomiko.core.domain.flashcards.FlashcardService
import com.idiomiko.core.domain.flashcards.Rating
import com.idiomiko.core.domain.practice.TypedResult
import com.idiomiko.core.domain.service.SentenceAudio
import com.idiomiko.core.domain.settings.Hotkey
import com.idiomiko.core.domain.settings.HotkeyAction
import com.idiomiko.core.ui.audio.SpeakButton
import com.idiomiko.core.ui.audio.Speaker
import com.idiomiko.core.ui.audio.rememberMicrophoneAccess
import com.idiomiko.core.ui.audio.rememberSpeaker
import com.idiomiko.core.ui.components.AnswerModeToggle
import com.idiomiko.core.ui.components.AppDialogSurface
import com.idiomiko.core.ui.components.AppIconButton
import com.idiomiko.core.ui.components.AppIcons
import com.idiomiko.core.ui.components.AppMenu
import com.idiomiko.core.ui.components.AppMenuItem
import com.idiomiko.core.ui.components.AppTextField
import com.idiomiko.core.ui.components.AppTooltip
import com.idiomiko.core.ui.components.AppTopBar
import com.idiomiko.core.ui.components.Appear
import com.idiomiko.core.ui.components.ButtonSize
import com.idiomiko.core.ui.components.ButtonTone
import com.idiomiko.core.ui.components.Confetti
import com.idiomiko.core.ui.components.ConfirmDialog
import com.idiomiko.core.ui.components.EdgeScrollbar
import com.idiomiko.core.ui.components.EmptyStateIllustration
import com.idiomiko.core.ui.components.FreshViewModels
import com.idiomiko.core.ui.components.IconButtonSize
import com.idiomiko.core.ui.components.IconButtonStyle
import com.idiomiko.core.ui.components.LearningLanguageSelector
import com.idiomiko.core.ui.components.LoadingIndicator
import com.idiomiko.core.ui.components.LocalWindowWidth
import com.idiomiko.core.ui.components.MarkedText
import com.idiomiko.core.ui.components.NavSection
import com.idiomiko.core.ui.components.PrimaryButton
import com.idiomiko.core.ui.components.ProgressTrack
import com.idiomiko.core.ui.components.QuietButton
import com.idiomiko.core.ui.components.ScreenHeader
import com.idiomiko.core.ui.components.ScrollColumn
import com.idiomiko.core.ui.components.SecondaryButton
import com.idiomiko.core.ui.components.SentenceCheck
import com.idiomiko.core.ui.components.SpeakAnswer
import com.idiomiko.core.ui.components.StatusPill
import com.idiomiko.core.ui.components.TagSize
import com.idiomiko.core.ui.components.animatedCount
import com.idiomiko.core.ui.components.cardSurface
import com.idiomiko.core.ui.components.pushFill
import com.idiomiko.core.ui.hotkeys.HotkeyMatcher
import com.idiomiko.core.ui.i18n.tr
import com.idiomiko.core.ui.i18n.trPlural
import com.idiomiko.core.ui.navigation.LocalStageCheck
import com.idiomiko.core.ui.navigation.Route
import com.idiomiko.core.ui.state.CollectEvents
import com.idiomiko.core.ui.theme.AppAccents
import com.idiomiko.core.ui.theme.AppAlpha
import com.idiomiko.core.ui.theme.AppBorders
import com.idiomiko.core.ui.theme.AppMotion
import com.idiomiko.core.ui.theme.AppShapes
import com.idiomiko.core.ui.theme.AppSizes
import com.idiomiko.core.ui.theme.AppSpacing
import com.idiomiko.core.ui.theme.AppText
import com.idiomiko.core.ui.theme.RatingColors
import com.idiomiko.feature.terms.examples.ChooseExampleDialog
import kotlin.math.roundToInt
import kotlin.time.Duration.Companion.days
import kotlin.time.Duration.Companion.hours
import kotlin.time.Duration.Companion.milliseconds
import kotlin.time.Duration.Companion.minutes
import kotlin.time.Instant
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.drop
import kotlinx.coroutines.flow.filter
import kotlinx.coroutines.flow.map
import kotlinx.datetime.TimeZone
import kotlinx.datetime.toLocalDateTime
import org.koin.compose.koinInject
import org.koin.compose.viewmodel.koinViewModel
import androidx.compose.runtime.rememberUpdatedState
import org.koin.core.parameter.parametersOf
import com.idiomiko.core.ui.navigation.LessonCards

/** A lesson's flashcards in a dialog over its text, which is not left. */
@Composable
fun FlashcardsDialog(lesson: LessonCards, onNavigate: (Route) -> Unit, onClose: () -> Unit) {
    AppDialogSurface(
        onDismissRequest = onClose,
        modifier = Modifier.fillMaxHeight().testTag("flashcards-dialog"),
        maxWidth = FLASHCARDS_DIALOG_WIDTH,
        color = MaterialTheme.colorScheme.surfaceContainerLow,
    ) {
        FreshViewModels { FlashcardsScreen(onNavigate = { onClose(); onNavigate(it) }, onClose = onClose, lesson = lesson) }
    }
}

/**
 * Reviewing the flashcards of the language being learned, one card at a time; with [onClose], in a dialog.
 * A [limit] makes it a quick session, which stops after that many answers unless asked to go on. [inline] puts it
 * inside another screen, such as a phone's lesson, whose bars give the way out: a title, and nothing to close.
 * A [lesson] goes over its own words' cards instead of the day's.
 */
@Composable
fun FlashcardsScreen(
    onNavigate: (Route) -> Unit,
    lesson: LessonCards? = null,
    viewModel: FlashcardsViewModel = if (lesson == null) koinViewModel() else koinViewModel(key = "lesson-cards-${lesson.termIds.hashCode()}") { parametersOf(lesson.termIds) },
    onClose: (() -> Unit)? = null,
    onBack: (() -> Unit)? = null,
    limit: Int? = null,
    inline: Boolean = false,
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val done by rememberUpdatedState(lesson?.onDone)
    LaunchedEffect(state.lessonDone) { if (state.lessonDone) done?.invoke() }
    val speaker = rememberSpeaker(koinInject(), koinInject(), koinInject<SentenceAudio>())
    CollectEvents(viewModel.events) { event ->
        when (event) {
            is FlashcardsEvent.Speak -> speaker.speak(event.text, event.languageCode)
            FlashcardsEvent.StopSpeaking -> speaker.stop()
        }
    }
    // Leaving the screen stops the reading too.
    DisposableEffect(speaker) { onDispose { speaker.stop() } }
    // Coming back from editing a term or the settings shows the card as it is now.
    LaunchedEffect(Unit) {
        viewModel.limitTo(limit)
        viewModel.load()
    }
    // A sync may bring answers given on another device: the cards are read again, the one on show kept.
    val sync = koinInject<SyncRunner>()
    LaunchedEffect(sync) {
        sync.status.map { it.running }.distinctUntilChanged().drop(1).filter { !it }
            .collect { viewModel.load(prefer = viewModel.state.value.card?.termId, keepAnswer = true) }
    }
    val compact = LocalWindowWidth.current.isCompact
    val microphone = rememberMicrophoneAccess()
    var confirmDelete by remember { mutableStateOf<CardContent?>(null) }
    var choosingExample by remember { mutableStateOf<CardContent?>(null) }
    // The card's details open over the review, which shows the card as it is now once they close, its answer still showing if it was.
    var details by remember { mutableStateOf<Long?>(null) }
    var studyingMore by remember { mutableStateOf(false) }
    // The word pane counts too: nothing moves on while a word of the card is looked up.
    val overlay = choosingExample != null || details != null || confirmDelete != null || studyingMore || state.term != null
    // A word of the card opens beside it where there is room, in a sheet on a phone or in a lesson's panel.
    val paneBeside = !compact && !inline
    // Nothing moves on by itself while something is open over the card.
    LaunchedEffect(overlay) { viewModel.pauseAuto(overlay) }
    // Over a lesson, the lesson's stages are the way on once the cards are done.
    val overLesson = lesson != null || inline || LocalStageCheck.current != null
    CompositionLocalProvider(LocalOverLesson provides overLesson) {
    Scaffold(
        topBar = {
            if (onClose != null) {
                Row(Modifier.fillMaxWidth().padding(start = AppSpacing.xl, end = AppSpacing.m, top = AppSpacing.m), verticalAlignment = Alignment.CenterVertically) {
                    Text(tr("Flashcards"), style = MaterialTheme.typography.titleLarge, modifier = Modifier.weight(1f))
                    if (!inline) AppIconButton(Icons.Default.Close, tr("Close"), onClick = onClose, modifier = Modifier.testTag("close-flashcards-dialog"), style = IconButtonStyle.Tonal)
                }
            } else {
                // A phone reviews full screen, without the tabs, so its bar has the way out.
                AppTopBar(title = tr("Flashcards"), onNavigate = onNavigate, onBack = onBack.takeIf { compact }, section = NavSection.FLASHCARDS)
            }
        },
        // Once the day's cards are done, the reader's stage is checked from the dialog's lower right corner.
        floatingActionButton = {
            if (onClose != null && !inline && !state.loading && !state.preparingAudio && state.card == null) LocalStageCheck.current?.invoke(onClose)
        },
        // Inside another screen, which already keeps clear of the system's bars.
        contentWindowInsets = if (inline) WindowInsets(0) else ScaffoldDefaults.contentWindowInsets,
        containerColor = MaterialTheme.colorScheme.surfaceContainerLow,
    ) { padding ->
        if (state.loading) {
            LoadingIndicator(Modifier.padding(padding))
            return@Scaffold
        }
        Row(Modifier.padding(padding).fillMaxSize()) {
        CompositionLocalProvider(LocalCardWords provides CardWords(state.words, state.pickedWord, viewModel::pickWord)) {
        FlashcardsContent(
            state = state,
            speaker = speaker,
            // A lesson's dialog has its own fireworks, once the lesson is done.
            celebrate = onClose == null,
            hotkeys = viewModel.hotkeys,
            actions = FlashcardActions(
                onReveal = viewModel::reveal,
                onAnswer = viewModel::answer,
                onUndo = viewModel::undo,
                onSuspend = viewModel::suspendCard,
                onSkip = viewModel::skipCard,
                onDelete = { confirmDelete = state.card },
                onEdit = { details = it },
                onRead = { onNavigate(Route.Read(it)) },
                onBrowse = { onNavigate(Route.BrowseFlashcards()) },
                onChooseExample = { choosingExample = it },
                onStartWithoutWaiting = viewModel::startWithoutWaiting,
                onType = viewModel::type,
                onCheck = viewModel::check,
                onAnswerMode = viewModel::setAnswerMode,
                onToggleAutoplay = viewModel::toggleAutoplay,
                onListen = { microphone { allowed -> if (allowed) viewModel.listen() else viewModel.refuseSpeaking() } },
                onStopListening = viewModel::stopListening,
                microphoneLevel = viewModel.microphoneLevel,
                microphoneReady = viewModel.microphoneReady,
                onTryAgain = viewModel::tryAgain,
                onStudyMore = { studyingMore = true },
                onEndPass = viewModel::endPass,
                onKeepGoing = viewModel::keepGoing,
            ),
            modifier = Modifier.weight(1f),
            overlay = overlay,
        )
        }
        // Beside the card and its keys, not in them: what is typed in the pane answers no card.
        if (paneBeside && state.term != null) {
            SidePanel(CARD_TERM_PANE_WIDTH, Modifier.fillMaxHeight()) { CardTermPane(state, viewModel, onNavigate) }
        }
        }
    }
    }
    if (!paneBeside && state.term != null) {
        AppBottomSheet(onDismissRequest = viewModel::closeTerm) {
            Box(Modifier.fillMaxWidth().fillMaxHeight(CARD_TERM_SHEET_HEIGHT)) { CardTermPane(state, viewModel, onNavigate) }
        }
    }
    if (studyingMore) StudyMoreDialog(viewModel, onAddNew = viewModel::addNewToday, onStart = viewModel::startPass, onDismiss = { studyingMore = false })
    details?.let { termId -> FlashcardDetails(termId, onNavigate, onClose = { details = null; viewModel.reloadCard() }) }
    choosingExample?.let { card ->
        ChooseExampleDialog(
            termId = card.termId,
            languageId = card.languageId,
            word = card.word,
            sentence = card.sentence,
            translation = card.sentenceTranslation,
            onReplace = { sentence, translation -> choosingExample = null; viewModel.replaceSentence(sentence, translation) },
            onDismiss = { choosingExample = null },
        )
    }
    confirmDelete?.let { card ->
        ConfirmDialog(
            title = tr("Delete the flashcard of \"{0}\"?", card.word),
            text = trPlural(1, "Its word is deleted from your vocabulary too, with the card's review history. This cannot be undone.", "Their words are deleted from your vocabulary too, with the cards' review history. This cannot be undone."),
            confirmLabel = tr("Delete"),
            destructive = true,
            onConfirm = { confirmDelete = null; viewModel.deleteCard() },
            onDismiss = { confirmDelete = null },
        )
    }
}

internal class FlashcardActions(
    val onReveal: () -> Unit = {},
    val onAnswer: (Rating) -> Unit = {},
    /** Back to the previous card, its answer taken back. */
    val onUndo: () -> Unit = {},
    val onSuspend: () -> Unit = {},
    /** Leaves the card until tomorrow, or in an extra pass, moves past it. */
    val onSkip: () -> Unit = {},
    /** Asks before the card is deleted with its word. */
    val onDelete: () -> Unit = {},
    /** Opens the card in the browser, where its sentence, schedule and state are changed. */
    val onEdit: (termId: Long) -> Unit = {},
    /** Back to the text with this id, read last before the cards. */
    val onRead: (Long) -> Unit = {},
    /** Every card in a list, to search and manage. */
    val onBrowse: () -> Unit = {},
    /** Offers other example sentences for the card, to replace its own with. */
    val onChooseExample: (CardContent) -> Unit = {},
    /** Starts the session before its speech is all made. */
    val onStartWithoutWaiting: () -> Unit = {},
    val onType: (String) -> Unit = {},
    /** Checks what was typed and shows the answer; with nothing typed, only shows it. */
    val onCheck: () -> Unit = {},
    /** Answers cards another way: shown, or typed or said first. */
    val onAnswerMode: (AnswerMode) -> Unit = {},
    /** Turns reading the card aloud on or off. */
    val onToggleAutoplay: () -> Unit = {},
    /** Listens to the sentence said aloud, the microphone allowed. */
    val onListen: () -> Unit = {},
    val onStopListening: () -> Unit = {},
    /** How loud the microphone is while the sentence is heard. */
    val microphoneLevel: StateFlow<Float>? = null,
    val microphoneReady: StateFlow<Boolean>? = null,
    /** Types the card's word instead of saying it. */
    /** Asks a card typed or said wrongly again. */
    val onTryAgain: () -> Unit = {},
    /** Offers cards past the day's limits. */
    val onStudyMore: () -> Unit = {},
    /** Leaves an extra pass for the day's own cards. */
    val onEndPass: () -> Unit = {},
    /** Goes on past a quick session's limit. */
    val onKeepGoing: () -> Unit = {},
)

private val AnswerMode.shortcut: HotkeyAction
    get() = when (this) {
        AnswerMode.SHOW -> HotkeyAction.FLASHCARDS_MODE_SHOW
        AnswerMode.TYPE -> HotkeyAction.FLASHCARDS_MODE_TYPE
        AnswerMode.SPEAK -> HotkeyAction.FLASHCARDS_MODE_SPEAK
    }

internal val Rating.tint: Color
    get() = when (this) {
        Rating.AGAIN -> RatingColors.again
        Rating.HARD -> RatingColors.hard
        Rating.GOOD -> RatingColors.good
        Rating.EASY -> RatingColors.easy
    }

/**
 * The page under the top bar. [speaker] reads the card aloud; without one there are no listen buttons. [hotkeys] holds the
 * shortcuts back to the previous card and to the card's sound. [overlay] says a dialog over the page has the keys.
 */
@Composable
internal fun FlashcardsContent(
    state: FlashcardsUiState,
    speaker: Speaker?,
    actions: FlashcardActions,
    modifier: Modifier = Modifier,
    hotkeys: Map<HotkeyAction, Hotkey?> = HotkeyAction.defaults,
    overlay: Boolean = false,
    /** Fireworks once the day's cards are all answered. */
    celebrate: Boolean = true,
) {
    val compact = LocalWindowWidth.current.isCompact
    val finished = state.card == null && state.nextLearningAt == null && state.answered > 0 && state.pass == null
    if (celebrate && finished) Confetti()
    val focus = remember { FocusRequester() }
    // The page holds the keys: it takes them with each card and answer, back when the window or the screen returns to the front, and when a dialog over it closes.
    // While the word is typed, its field has them instead.
    LaunchedEffect(state.card?.termId, state.revealed, state.canUndo, overlay, state.typing) { if (!overlay && !state.typing) runCatching { focus.requestFocus() } }
    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) { if (!state.typing) runCatching { focus.requestFocus() } }
    val scroll = rememberScrollState()
    Box(modifier.fillMaxSize()) {
        Box(
            // A phone scrolls the card alone, under buttons that stay put; so does a wide screen while a card is on it.
            Modifier.fillMaxSize()
                .focusRequester(focus).focusable().testTag("flashcards-keys")
                .onPreviewKeyEvent { event ->
                    if (event.type != KeyEventType.KeyDown) return@onPreviewKeyEvent false
                    val pressed = HotkeyMatcher.fromEvent(event)
                    // While the word is typed, only a key that types nothing changes the way of answering.
                    if (pressed != null && (!state.typing || pressed.ctrl || pressed.alt)) {
                        state.modes.firstOrNull { hotkeys[it.shortcut] == pressed }?.let { mode ->
                            if (mode != state.answerMode) actions.onAnswerMode(mode)
                            return@onPreviewKeyEvent true
                        }
                    }
                    // The keys typed are the word's, but Enter, which checks it.
                    if (state.typing) {
                        if (event.key != Key.Enter && event.key != Key.NumPadEnter) return@onPreviewKeyEvent false
                        actions.onCheck()
                        return@onPreviewKeyEvent true
                    }
                    if (pressed == null) return@onPreviewKeyEvent false
                    fun isKey(vararg shortcuts: HotkeyAction) = shortcuts.any { hotkeys[it] == pressed }
                    // Every card is a key away, with one on show or none.
                    if (isKey(HotkeyAction.FLASHCARDS_BROWSE)) {
                        actions.onBrowse()
                        return@onPreviewKeyEvent true
                    }
                    // Nothing is answered until the first card's sound is made.
                    if (state.card == null || state.preparingAudio) return@onPreviewKeyEvent false
                    when {
                        isKey(HotkeyAction.FLASHCARDS_PREVIOUS, HotkeyAction.FLASHCARDS_PREVIOUS_ARROW) -> if (state.canUndo) actions.onUndo()
                        isKey(HotkeyAction.FLASHCARDS_LISTEN) && speaker != null -> state.card?.let { speaker.toggle(it.spoken, it.languageCode) }
                        isKey(HotkeyAction.FLASHCARDS_EDIT) -> state.card?.let { actions.onEdit(it.termId) }
                        isKey(HotkeyAction.FLASHCARDS_SUSPEND) -> actions.onSuspend()
                        isKey(HotkeyAction.FLASHCARDS_SKIP) -> actions.onSkip()
                        // Asks first, as from the menu.
                        isKey(HotkeyAction.FLASHCARDS_DELETE) -> actions.onDelete()
                        // Space starts and stops listening while the sentence is to be said; Enter still shows the answer.
                        state.speaking && isKey(HotkeyAction.FLASHCARDS_SHOW_ANSWER) -> if (state.listening) actions.onStopListening() else actions.onListen()
                        isKey(HotkeyAction.FLASHCARDS_SHOW_ANSWER, HotkeyAction.FLASHCARDS_SHOW_ANSWER_ENTER) -> if (state.revealed) actions.onAnswer(state.suggested ?: Rating.GOOD) else actions.onReveal()
                        isKey(HotkeyAction.FLASHCARDS_TRY_AGAIN) && state.canTryAgain -> actions.onTryAgain()
                        !state.revealed -> return@onPreviewKeyEvent false
                        isKey(HotkeyAction.FLASHCARDS_AGAIN) -> actions.onAnswer(Rating.AGAIN)
                        // With two buttons the hidden answers have no keys either, so none is given by accident.
                        isKey(HotkeyAction.FLASHCARDS_HARD) && !state.twoButtons -> actions.onAnswer(Rating.HARD)
                        isKey(HotkeyAction.FLASHCARDS_GOOD) -> actions.onAnswer(Rating.GOOD)
                        isKey(HotkeyAction.FLASHCARDS_EASY) && !state.twoButtons -> actions.onAnswer(Rating.EASY)
                        else -> return@onPreviewKeyEvent false
                    }
                    true
                },
            contentAlignment = Alignment.TopCenter,
        ) {
            if (compact) {
                PhoneReview(state, speaker, actions)
            } else {
                val reviewing = state.card != null && !state.preparingAudio
                Column(
                    // The card takes the height between the progress and the answers at the foot; with no card, the page scrolls.
                    Modifier.widthIn(max = REVIEW_WIDTH).fillMaxWidth().then(if (reviewing) Modifier.fillMaxHeight() else Modifier.verticalScroll(scroll))
                        // As far below the bar as the blocks are from each other.
                        .padding(start = AppSpacing.xxxl, end = AppSpacing.xxxl, top = AppSpacing.xxl, bottom = AppSpacing.xxxl),
                    verticalArrangement = Arrangement.spacedBy(AppSpacing.xxl),
                ) {
                    ScreenHeader(
                        tr("Flashcards"),
                        subtitle = null,
                    ) {
                        // Browsing is in the bar's Flashcards menu, on its key (B), and in a phone's More.
                        AnswerModeToggle(state.answerMode, actions.onAnswerMode, NoFocus, modes = state.modes)
                    }
                    Progress(state, compact, onEndPass = actions.onEndPass)
                    val card = state.card
                    if (state.preparingAudio) {
                        PreparingAudio(actions.onStartWithoutWaiting, compact = false)
                    } else if (card == null) {
                        Finished(state, actions)
                    } else {
                        // Each card fades in as it comes up, filling the height left to it.
                        key(card.termId) { Appear(Modifier.weight(1f), grow = true) { WideCard(card, state.revealed, state.canUndo, state.pass != null, speaker, actions, autoplay = state.autoplay, timer = { AnswerTimer(state) }) { AnswerGiven(state, actions, compact = false) } } }
                        // Show answer and the answers share one place at the foot; the answers fade in as the card turns over.
                        if (state.revealed) {
                            Appear { Answers(actions, compact = false, state.twoButtons, state.waits, state.suggested) }
                        } else {
                            RevealButton(state, actions, Modifier.fillMaxWidth().height(ANSWER_SLOT))
                        }
                    }
                }
            }
        }
        EdgeScrollbar(scroll)
    }
}

/**
 * The review on a phone: the card scrolls, and under it one place the thumb finds each time,
 * holding Show answer and then the answers, above the card's actions.
 */
@Composable
private fun PhoneReview(state: FlashcardsUiState, speaker: Speaker?, actions: FlashcardActions) {
    val scroll = rememberScrollState()
    // The answer opens under the sentence, below the fold on a small phone: the card follows it down
    // as it grows, so the answer is in view before it is rated.
    LaunchedEffect(state.card?.termId, state.revealed) {
        if (state.revealed) snapshotFlow { scroll.maxValue }.collect { scroll.scrollTo(it) }
    }
    Column(Modifier.fillMaxSize()) {
        // The card reaches down to Show answer, as on a wide screen: at least the height left under what is above it.
        BoxWithConstraints(Modifier.weight(1f).fillMaxWidth()) {
            val viewport = maxHeight
            val density = LocalDensity.current
            var frame by remember { mutableStateOf<LayoutCoordinates?>(null) }
            var cardTop by remember { mutableStateOf(0f) }
            ScrollColumn(
                Modifier.fillMaxSize().onGloballyPositioned { frame = it },
                state = scroll,
                // The phone's bar already leaves room under its title, so the progress starts close below it.
                contentModifier = Modifier.padding(start = AppSpacing.l, end = AppSpacing.l, top = AppSpacing.xs, bottom = AppSpacing.l),
                verticalArrangement = Arrangement.spacedBy(AppSpacing.l),
            ) {
                // The phone's bar holds the title, so the progress comes first.
                Progress(state, compact = true, onEndPass = actions.onEndPass)
                val card = state.card
                if (state.preparingAudio) PreparingAudio(actions.onStartWithoutWaiting, compact = true)
                else if (card == null) Finished(state, actions)
                else key(card.termId) { Appear(grow = true) { Card(card, state.revealed, speaker, compact = true, onChooseExample = { actions.onChooseExample(card) }, autoplay = state.autoplay, onToggleAutoplay = actions.onToggleAutoplay, timer = { AnswerTimer(state) },
                    minHeight = maxOf(Dp.Hairline, viewport - with(density) { cardTop.toDp() } - AppSpacing.l),
                    modifier = Modifier.onGloballyPositioned { c -> frame?.takeIf { it.isAttached }?.let { cardTop = it.localPositionOf(c, Offset.Zero).y + scroll.value } },
                    previous = { CardButton(Icons.AutoMirrored.Filled.ArrowBack, tr("Previous card"), actions.onUndo, enabled = state.canUndo, tag = "previous-card") },
                    // The ways of answering ride in the card, so the other examples go into its menu to leave them room.
                    modes = { AnswerModeToggle(state.answerMode, actions.onAnswerMode, NoFocus, modes = state.modes, iconsOnly = true, dense = true) },
                    menu = { CardMenu(card, state.pass != null, actions, onChooseExample = { actions.onChooseExample(card) }) }) { AnswerGiven(state, actions, compact = true) } } }
            }
        }
        if (state.card == null || state.preparingAudio) return@Column
        Column(Modifier.fillMaxWidth().padding(start = AppSpacing.l, end = AppSpacing.l, bottom = AppSpacing.l), verticalArrangement = Arrangement.spacedBy(AppSpacing.m)) {
            // Show answer and the answers share one slot, so the thumb finds them in the same place.
            if (state.revealed) {
                Appear { Answers(actions, compact = true, state.twoButtons, state.waits, state.suggested) }
            } else {
                RevealButton(state, actions, Modifier.fillMaxWidth().heightIn(min = ANSWER_SLOT_COMPACT))
            }
        }
    }
}

/** How far through today's cards the session is, with the new, learning and review cards still waiting, as under Anki's cards. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Progress(state: FlashcardsUiState, compact: Boolean, onEndPass: () -> Unit = {}) {
    val colors = MaterialTheme.colorScheme
    val counts = state.counts
    val pass = state.pass
    // The day's cards stay one number through the session; an extra pass counts its own cards. A card
    // in its steps still waits, so the bar goes by the answers given against those still to give.
    // A quick session counts up to its limit, or to the cards due when fewer are.
    val limit = state.limit?.takeIf { pass == null }
    val total = pass?.termIds?.size ?: limit?.let { minOf(it, state.answered + counts.total) } ?: state.sessionTotal
    val progress = when {
        total == 0 -> 0f
        pass != null -> pass.done.toFloat() / total
        limit != null -> (state.answered.toFloat() / total).coerceAtMost(1f)
        else -> state.answered.toFloat() / (state.answered + counts.total).coerceAtLeast(1)
    }
    // The card on show is still to do.
    val behind = pass?.done ?: (progress * total).roundToInt().coerceAtMost(if (state.card != null) total - 1 else total).coerceAtLeast(0)
    val current = if (state.card != null) (behind + 1).coerceAtMost(total.coerceAtLeast(1)) else behind
    val pills: @Composable () -> Unit = {
        // Large text may not fit the three in a row; they wrap.
        FlowRow(
            if (compact) Modifier.fillMaxWidth() else Modifier,
            itemVerticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(AppSpacing.m, Alignment.CenterHorizontally),
            verticalArrangement = Arrangement.spacedBy(AppSpacing.s),
        ) {
            // Scheduling words, apart from a word's New, Learning and Known: a card seen for the first time, one in its learning steps, one due.
            CountPill("New", counts.new, trPlural(counts.new, "first time", "first time"), AppAccents.blue, compact)
            CountPill("Learning", counts.learning, trPlural(counts.learning, "in steps", "in steps"), AppAccents.orange, compact)
            CountPill("To review", counts.review, trPlural(counts.review, "due", "due"), AppAccents.green, compact)
        }
    }
    val bar: @Composable (Modifier) -> Unit = { m ->
        // Filled by the cards answered: the first card of one shows an empty bar, not a full one.
        ProgressTrack(progress, if (pass != null) AppAccents.purple else AppAccents.blue, m.testTag("flashcard-progress-bar"), height = 10.dp, trackColor = colors.onSurface.copy(alpha = AppAlpha.tint))
    }
    val label: @Composable () -> Unit = {
        Text(
            when {
                pass != null -> tr("{0} · card {1} of {2}", pass.study.title(), current, total)
                limit != null && total > 0 && state.card != null -> tr("{0} · card {1} of {2}", tr("Quick session"), current, total)
                total == 0 -> tr("No cards today")
                state.card == null -> tr("{0} of {1} answered", current, total)
                // The cards really left, as the counts below say; the bar moves with the answers instead.
                else -> tr("{0} of {1}", counts.total.coerceAtMost(total), total)
            },
            style = MaterialTheme.typography.bodyLarge,
            color = colors.onSurfaceVariant,
            softWrap = false,
            modifier = Modifier.testTag("flashcard-progress"),
        )
    }
    val box = Modifier.fillMaxWidth().cardSurface(AppShapes.card)
    if (compact) {
        Column(box.padding(horizontal = AppSpacing.l, vertical = AppSpacing.l), verticalArrangement = Arrangement.spacedBy(AppSpacing.l)) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.l)) {
                label()
                bar(Modifier.weight(1f))
            }
            if (pass != null) EndPass(onEndPass, Modifier.align(Alignment.CenterHorizontally)) else pills()
            state.leech?.let { LeechNotice(it) }
        }
    } else {
        Row(box.padding(horizontal = AppSpacing.xl, vertical = AppSpacing.l), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.xxl)) {
            label()
            bar(Modifier.weight(1f))
            if (pass != null) EndPass(onEndPass) else pills()
        }
        state.leech?.let { Box(Modifier.fillMaxWidth().padding(top = AppSpacing.s), contentAlignment = Alignment.Center) { LeechNotice(it) } }
    }
}

/** The card answered last became a leech: said under the counts until the next answer. */
@Composable
private fun LeechNotice(note: LeechNote) {
    Text(
        if (note.suspended) {
            trPlural(note.lapses, "\"{1}\" was forgotten {0} time and is a leech, so it was suspended. Give it a better sentence or a note, then resume it in Browse.", "\"{1}\" was forgotten {0} times and is a leech, so it was suspended. Give it a better sentence or a note, then resume it in Browse.", note.word)
        } else {
            trPlural(note.lapses, "\"{1}\" was forgotten {0} time and is a leech. A better sentence or a note may help it stick.", "\"{1}\" was forgotten {0} times and is a leech. A better sentence or a note may help it stick.", note.word)
        },
        style = MaterialTheme.typography.bodyMedium,
        color = MaterialTheme.colorScheme.error,
        modifier = Modifier.testTag("leech-note"),
    )
}

/** The way back from an extra pass to the day's own cards. */
@Composable
private fun EndPass(onEndPass: () -> Unit, modifier: Modifier = Modifier) {
    QuietButton(tr("Back to today's cards"), onClick = onEndPass, modifier = modifier.then(NoFocus).testTag("end-pass"), size = ButtonSize.Compact)
}

/** The name of an extra pass, as its progress shows it. */
@Composable
private fun ExtraStudy.title(): String = when (this) {
    is ExtraStudy.Ahead -> tr("Review ahead")
    is ExtraStudy.Forgotten -> tr("Forgotten cards again")
    is ExtraStudy.Practise -> tr("Practise words")
}

@Composable
private fun CountPill(tag: String, count: Int, label: String, tint: Color, large: Boolean = false) {
    StatusPill(label, tint, Modifier.testTag("count-$tag"), value = "${animatedCount(count)}", size = if (large) TagSize.Large else TagSize.Medium)
}

/**
 * The card, with the content of the cards exported to Anki. Its front is the sentence the word
 * was read in with the word blanked out, over the sentence's translation; the answer puts the
 * word back and adds the word with its part of speech, translation and romanization. A word
 * saved without a sentence is shown on its own. An answered card with a sentence offers other
 * examples for it, beside its sound.
 */
@Composable
private fun Card(
    card: CardContent, answered: Boolean, speaker: Speaker?, compact: Boolean, onChooseExample: () -> Unit = {},
    autoplay: Boolean = true, onToggleAutoplay: () -> Unit = {}, timer: @Composable () -> Unit = {}, previous: (@Composable () -> Unit)? = null, menu: (@Composable () -> Unit)? = null,
    modes: (@Composable () -> Unit)? = null, minHeight: Dp = Dp.Unspecified, modifier: Modifier = Modifier, given: @Composable () -> Unit = {}) {
    val colors = MaterialTheme.colorScheme
    val direction = if (card.rightToLeft) TextDirection.Rtl else TextDirection.Ltr
    val inset = if (compact) AppSpacing.xl else AppSpacing.xxxl
    // The answer opens under the sentence in place, the card growing to hold it.
    val revealed = answered
    // With room to spare the buttons stay at the top and the rest sits in the middle of the space under them.
    Column(
        modifier.fillMaxWidth()
            .animateContentSize(AppMotion.spec(AppMotion.medium))
            .heightIn(min = minHeight)
            .cardSurface(AppShapes.large)
            .padding(horizontal = inset, vertical = if (compact) AppSpacing.xl else AppSpacing.xxl).testTag("flashcard"),
        verticalArrangement = Arrangement.SpaceBetween,
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Row(Modifier.fillMaxWidth().heightIn(min = AppSizes.tileLarge), verticalAlignment = Alignment.CenterVertically) {
            // No state tag: the counters above say how many cards are new, learning and due, and a tag named
            // Learning would read as the word's status.
            if (previous != null) {
                previous()
                if (modes == null) Spacer(Modifier.width(AppSpacing.m))
            }
            timer()
            if (modes != null) {
                // Beside the sound, like the round buttons, and clear of the way back.
                Box(Modifier.weight(1f).padding(start = AppSpacing.s, end = AppSpacing.s), contentAlignment = Alignment.CenterEnd) { modes() }
            } else {
                Spacer(Modifier.weight(1f))
            }
            // Round buttons in the corner, each named by a tooltip: other examples once answered, the sentence's sound and the card's menu.
            if (modes == null) {
                val label = tr("Choose another example")
                AppTooltip(label) {
                    AppIconButton(
                        AppIcons.FindExample,
                        contentDescription = label,
                        onClick = onChooseExample,
                        modifier = NoFocus.testTag("choose-example"),
                        size = IconButtonSize.Large,
                        style = IconButtonStyle.Outlined,
                        tint = colors.primary,
                        shape = AppShapes.circle,
                    )
                }
                if (speaker != null) Spacer(Modifier.width(AppSpacing.m))
            }
            if (speaker != null) AutoplayButton(autoplay, onToggleAutoplay)
            if (menu != null) {
                Spacer(Modifier.width(if (modes != null) AppSpacing.s else AppSpacing.m))
                menu()
            }
        }
        Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
        CardText(card, revealed, compact)
        given()
        if (revealed) {
            Column(
                Modifier.fillMaxWidth().padding(top = AppSpacing.xxl, bottom = AppSpacing.xs).testTag("flashcard-answer"),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(AppSpacing.s),
            ) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.m, Alignment.CenterHorizontally)) {
                    // Ringed as the sentence's button is, so it reads as a button beside the word.
                    if (speaker != null) SpeakButton(card.word, card.languageCode, speaker, NoFocus, style = IconButtonStyle.Outlined, size = IconButtonSize.Large, shape = AppShapes.circle)
                    Text(card.word, style = AppText.cardWord(compact).copy(color = colors.onSurface, textDirection = direction))
                    if (card.partOfSpeech.isNotEmpty()) PartOfSpeech(card.partOfSpeech)
                }
                Text(
                    card.translation.ifEmpty { tr("No translation saved yet") },
                    style = AppText.cardBack(compact).copy(color = if (card.translation.isEmpty()) colors.outline else colors.onSurfaceVariant, textAlign = TextAlign.Center),
                )
                if (card.romanization.isNotEmpty()) Text(card.romanization, style = MaterialTheme.typography.bodyLarge, color = colors.outline)
            }
        }
        }
        Spacer(Modifier)
    }
}

/** The words of the card's sentence, the one open in the word pane, and how a word is opened there. */
internal class CardWords(val words: List<CardWord> = emptyList(), val picked: Int? = null, val onWord: (Int) -> Unit = {})

internal val LocalCardWords = staticCompositionLocalOf { CardWords() }

/** The word pane, as the reader and videos have it, for a word of the card's sentence. */
@Composable
private fun CardTermPane(state: FlashcardsUiState, viewModel: FlashcardsViewModel, onNavigate: (Route) -> Unit) {
    val key = state.term ?: return
    // Each opening gets a new form, since a form may have moved on to a looked-up word.
    val opening = remember(state.termKey) { Random.nextLong() }
    val form = koinViewModel<TermFormViewModel>(key = "card-term-${state.termKey}-$opening") { parametersOf(key) }
    CollectEvents(form.events) { event ->
        when (event) {
            is TermFormEvent.Saved -> viewModel.onTermChanged(close = !event.keepOpen)
            TermFormEvent.Deleted -> viewModel.onTermChanged(close = true)
            is TermFormEvent.OpenParent -> viewModel.openTerm(event.languageId, event.text, key.sentence)
            is TermFormEvent.OpenTerm -> viewModel.openTerm(event.languageId, event.text, event.sentence)
        }
    }
    TermFormPanel(
        viewModel = form,
        modifier = Modifier.fillMaxSize().testTag("card-term-pane"),
        embedded = true,
        onClose = { form.flush(); viewModel.closeTerm() },
        onDuplicateClick = { onNavigate(Route.EditTerm(it)) },
        onOpenExamples = { languageId, text -> onNavigate(Route.Examples(languageId, text)) },
        onManageDictionaries = { languageId -> onNavigate(Route.ManageDictionaries(languageId)) },
    )
}

private val CARD_TERM_PANE_WIDTH = 420.dp
private const val CARD_TERM_SHEET_HEIGHT = 0.7f

/** The card's sentence with its word blanked out, or put back once answered, over the sentence's translation. */
@Composable
private fun CardText(card: CardContent, revealed: Boolean, compact: Boolean) {
    val colors = MaterialTheme.colorScheme
    val direction = if (card.rightToLeft) TextDirection.Rtl else TextDirection.Ltr
    val fill = AppAccents.highlight.copy(alpha = AppAlpha.half)
    val highlight = SpanStyle(fontWeight = AppText.labelStrong.fontWeight)
    fun AnnotatedString.Builder.marked(word: String) {
        pushFill(fill)
        withStyle(highlight) { append(word) }
        pop()
    }
    val sentence = card.sentence
    val range = card.wordRange
    val words = LocalCardWords.current
    val picked = SpanStyle(textDecoration = TextDecoration.Underline)
    val links = TextLinkStyles(hoveredStyle = SpanStyle(textDecoration = TextDecoration.Underline))
    // Each word of the sentence opens in the word pane: before the answer, not the card's own word, which would give it away.
    fun clickable(word: CardWord): Boolean = revealed || word.termId != card.termId
    fun AnnotatedString.Builder.linked(index: Int, text: String) {
        withLink(LinkAnnotation.Clickable("word-$index", links) { words.onWord(index) }) {
            if (index == words.picked) withStyle(picked) { append(text) } else append(text)
        }
    }
    /** The sentence from [from] up to [to], its words clickable. */
    fun AnnotatedString.Builder.sentencePart(from: Int, to: Int) {
        var at = from
        words.words.forEachIndexed { i, w ->
            if (w.range.first < at || w.range.last >= to || !clickable(w)) return@forEachIndexed
            append(sentence!!.substring(at, w.range.first))
            linked(i, sentence.substring(w.range))
            at = w.range.last + 1
        }
        append(sentence!!.substring(at, to))
    }
    val front = when {
        sentence == null -> buildAnnotatedString { marked(card.word) }
        range == null -> buildAnnotatedString {
            // The word is not in the sentence as written: it leads, as on the exported card.
            marked(if (revealed) card.word else BLANK)
            append("\n")
            sentencePart(0, sentence.length)
        }
        else -> buildAnnotatedString {
            sentencePart(0, range.first)
            // The hidden word opens too once it is shown.
            val own = words.words.indexOfFirst { it.range.first == range.first }.takeIf { revealed && it >= 0 }
            if (own != null) {
                withLink(LinkAnnotation.Clickable("word-$own", links) { words.onWord(own) }) { marked(sentence.substring(range)) }
            } else marked(if (revealed) sentence.substring(range) else BLANK)
            sentencePart(range.last + 1, sentence.length)
        }
    }
    MarkedText(
        front,
        style = AppText.cardSentence(if (compact) 26f else 30f).copy(color = colors.onSurface, textAlign = TextAlign.Center, textDirection = direction),
        modifier = Modifier.padding(top = if (compact) AppSpacing.s else AppSpacing.m, bottom = if (compact) AppSpacing.l else AppSpacing.xxl).testTag("flashcard-front"),
    )
    // A sentence keeps its translation's place from the start, in the same type, so nothing moves when it comes.
    if (sentence != null || card.sentenceTranslation != null) {
        val translation = card.sentenceTranslation
        Text(
            translation ?: if (card.translating) tr("Translating…") else tr("No translation available"),
            Modifier.fillMaxWidth().clip(AppShapes.control).background(colors.primary.copy(alpha = AppAlpha.wash))
                .padding(horizontal = if (compact) AppSpacing.l else AppSpacing.huge, vertical = AppSpacing.l).testTag("flashcard-translation"),
            style = AppText.cardTranslation(compact).copy(color = if (translation != null) colors.onSurfaceVariant else colors.outline, textAlign = TextAlign.Center),
        )
    }
}

/**
 * The card on a wide screen, as tall as the room it is given: its buttons along the top (back to
 * the previous card on the left; the sentence's sound, other examples once answered and the rest
 * on the right) and its content in the middle, scrolling should it not fit. The answer puts the
 * word under the sentence, its sound above it.
 */
@Composable
private fun WideCard(
    card: CardContent, revealed: Boolean, canUndo: Boolean, inPass: Boolean, speaker: Speaker?, actions: FlashcardActions, modifier: Modifier = Modifier,
    autoplay: Boolean = true, timer: @Composable () -> Unit = {}, given: @Composable () -> Unit = {}) {
    val colors = MaterialTheme.colorScheme
    val direction = if (card.rightToLeft) TextDirection.Rtl else TextDirection.Ltr
    Column(modifier.fillMaxSize().cardSurface(AppShapes.large).padding(horizontal = AppSpacing.xxl, vertical = AppSpacing.xl).testTag("flashcard")) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.m)) {
            CardButton(Icons.AutoMirrored.Filled.ArrowBack, tr("Previous card"), actions.onUndo, enabled = canUndo, tag = "previous-card")
            timer()
            Spacer(Modifier.weight(1f))
            if (speaker != null) AutoplayButton(autoplay, actions.onToggleAutoplay)
            // Other examples are offered on either side of every card, one without a sentence too.
            CardButton(AppIcons.FindExample, tr("Choose another example"), { actions.onChooseExample(card) }, tag = "choose-example")
            CardMenu(card, inPass, actions)
        }
        BoxWithConstraints(Modifier.weight(1f).fillMaxWidth()) {
            val scroll = rememberScrollState()
            Column(
                Modifier.fillMaxWidth().verticalScroll(scroll).heightIn(min = maxHeight).padding(horizontal = AppSpacing.l, vertical = AppSpacing.l),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.Center,
            ) {
                CardText(card, revealed, compact = false)
                given()
                if (revealed) {
                    Column(
                        Modifier.fillMaxWidth().padding(top = AppSpacing.xxl).testTag("flashcard-answer"),
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(AppSpacing.s),
                    ) {
                        if (speaker != null) SpeakButton(card.word, card.languageCode, speaker, NoFocus, style = IconButtonStyle.Outlined, size = IconButtonSize.Large, shape = AppShapes.circle)
                        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.m)) {
                            Text(card.word, style = AppText.cardWord(compact = false).copy(color = colors.onSurface, textDirection = direction))
                            if (card.partOfSpeech.isNotEmpty()) PartOfSpeech(card.partOfSpeech)
                        }
                        Text(
                            card.translation.ifEmpty { tr("No translation saved yet") },
                            style = AppText.cardBack(compact = false).copy(color = if (card.translation.isEmpty()) colors.outline else colors.onSurfaceVariant, textAlign = TextAlign.Center),
                        )
                        if (card.romanization.isNotEmpty()) Text(card.romanization, style = MaterialTheme.typography.bodyLarge, color = colors.outline)
                    }
                }
            }
            // Shown when the card's content is taller than the card, as a long sentence and its answer may be.
            EdgeScrollbar(scroll)
        }
    }
}

/** Reading the card aloud on or off: lit while on, when the answer's sound plays by itself. */
@Composable
private fun AutoplayButton(on: Boolean, onToggle: () -> Unit) {
    val label = tr("Read aloud")
    AppTooltip(label) {
        AppIconButton(
            if (on) AppIcons.VolumeUp else AppIcons.VolumeOff,
            contentDescription = label,
            onClick = onToggle,
            modifier = NoFocus.testTag("autoplay-toggle").semantics { selected = on },
            size = IconButtonSize.Large,
            style = IconButtonStyle.Outlined,
            tint = if (on) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant,
            shape = AppShapes.circle,
            selected = on,
        )
    }
}

/** A round button along the card's top, named by its tooltip. */
@Composable
private fun CardButton(icon: ImageVector, label: String, onClick: () -> Unit, enabled: Boolean = true, tag: String) {
    AppTooltip(label) {
        AppIconButton(
            icon,
            contentDescription = label,
            onClick = onClick,
            modifier = NoFocus.testTag(tag),
            enabled = enabled,
            size = IconButtonSize.Large,
            style = IconButtonStyle.Outlined,
            tint = if (enabled) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant,
            shape = AppShapes.circle,
        )
    }
}

/**
 * How long the card has been on show, as Anki's timer shows it, when the settings ask for it: red
 * once it reaches the most an answer is taken to take.
 */
@Composable
private fun AnswerTimer(state: FlashcardsUiState) {
    val shown = state.shownAt?.takeIf { state.showTimer } ?: return
    val most = FlashcardService.MAX_ANSWER_TIME.inWholeSeconds
    var seconds by remember(shown) { mutableStateOf(shown.elapsedNow().inWholeSeconds.coerceAtMost(most)) }
    LaunchedEffect(shown) {
        while (seconds < most) {
            delay(TIMER_TICK)
            seconds = shown.elapsedNow().inWholeSeconds.coerceAtMost(most)
        }
    }
    Text(
        "${seconds / 60}:${(seconds % 60).toString().padStart(2, '0')}",
        style = MaterialTheme.typography.titleMedium,
        color = if (seconds >= most) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant,
        modifier = Modifier.padding(horizontal = AppSpacing.s).testTag("answer-timer"),
    )
}

private val TIMER_TICK = 250.milliseconds

/** The card's other actions behind one round button: its details, suspending or deleting it, and on a phone its other examples ([onChooseExample]), on either side. */
@Composable
private fun CardMenu(card: CardContent, inPass: Boolean, actions: FlashcardActions, onChooseExample: (() -> Unit)? = null) {
    var open by remember { mutableStateOf(false) }
    Box {
        CardButton(AppIcons.MoreHoriz, tr("More actions"), { open = true }, tag = "card-menu")
        AppMenu(expanded = open, onDismissRequest = { open = false }) {
            if (onChooseExample != null) MenuAction(AppIcons.FindExample, tr("Choose another example")) { open = false; onChooseExample() }
            MenuAction(Icons.Default.Edit, tr("Edit flashcard")) { open = false; actions.onEdit(card.termId) }
            MenuAction(Icons.Default.Add, tr("Study more")) { open = false; actions.onStudyMore() }
            MenuAction(AppIcons.SkipNext, if (inPass) tr("Skip card") else tr("Skip until tomorrow")) { open = false; actions.onSkip() }
            MenuAction(AppIcons.Pause, tr("Suspend card")) { open = false; actions.onSuspend() }
            MenuAction(Icons.Default.Delete, tr("Delete card"), destructive = true) { open = false; actions.onDelete() }
        }
    }
}

@Composable
private fun MenuAction(icon: ImageVector, label: String, destructive: Boolean = false, onClick: () -> Unit) {
    val tint = if (destructive) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant
    AppMenuItem(text = {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.m)) {
            Icon(icon, contentDescription = null, tint = tint, modifier = Modifier.size(AppSizes.icon))
            Text(label, color = if (destructive) MaterialTheme.colorScheme.error else Color.Unspecified)
        }
    }, onClick = onClick)
}

/** The word's part of speech, as a small tag beside it. */
@Composable
private fun PartOfSpeech(pos: String) {
    Text(
        pos.uppercase(),
        Modifier.clip(AppShapes.small).background(AppAccents.highlightSoft).padding(horizontal = AppSpacing.s, vertical = AppSpacing.xs),
        style = AppText.overline.copy(color = AppAccents.onHighlight),
    )
}

/** Show answer, or, while the word is typed, Check; with nothing typed it only shows the answer. */
@Composable
private fun RevealButton(state: FlashcardsUiState, actions: FlashcardActions, modifier: Modifier) {
    val checking = state.cardMode == AnswerMode.TYPE && state.typed.isNotBlank()
    PrimaryButton(onClick = if (state.cardMode == AnswerMode.TYPE) actions.onCheck else actions.onReveal, modifier = modifier.then(NoFocus).testTag("reveal")) {
        Text(if (checking) tr("Check") else tr("Show answer"), style = AppText.itemTitle)
    }
}

/** The word typed for the blank, as it is typed and, once checked, against the word. */
@Composable
private fun AnswerGiven(state: FlashcardsUiState, actions: FlashcardActions, compact: Boolean) {
    val card = state.card ?: return
    val hidden = card.hidden ?: return
    val direction = if (card.rightToLeft) TextDirection.Rtl else TextDirection.Ltr
    // Speaking was asked for, but the word is typed: why.
    if (state.answerMode == AnswerMode.SPEAK && state.typing) {
        Text(
            if (state.speakingRefused) tr("The microphone could not be used, so type the word.") else tr("Speech in this language cannot be recognised here, so type the word."),
            Modifier.padding(top = if (compact) AppSpacing.l else AppSpacing.xl).testTag("flashcard-speak-unavailable"),
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            textAlign = TextAlign.Center,
        )
    }
    when {
        state.speaking -> SpeakAnswer(
            listening = state.listening,
            recognising = state.recognising,
            heard = "",
            retry = state.retry,
            answered = false,
            onListen = actions.onListen,
            onStop = actions.onStopListening,
            // The card's own switch between the ways of answering types instead.
            onTypeInstead = null,
            tag = "flashcard",
            modifier = Modifier.padding(top = if (compact) AppSpacing.l else AppSpacing.xl),
            rightToLeft = card.rightToLeft,
            buttonModifier = NoFocus,
            level = actions.microphoneLevel,
            ready = actions.microphoneReady,
        )
        state.revealed && state.spokenResult != null -> SpokenVerdict(card.sentence ?: hidden, state.heard, state.spokenResult, compact)
        state.typing -> {
            val focus = remember { FocusRequester() }
            LaunchedEffect(card.termId) { runCatching { focus.requestFocus() } }
            AppTextField(
                value = state.typed,
                onValueChange = actions.onType,
                singleLine = true,
                placeholder = { Text(tr("Type the word"), Modifier.fillMaxWidth(), textAlign = TextAlign.Center) },
                textStyle = MaterialTheme.typography.titleMedium.copy(textDirection = direction, textAlign = TextAlign.Center),
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done, autoCorrectEnabled = false),
                keyboardActions = KeyboardActions(onDone = { actions.onCheck() }),
                modifier = Modifier.widthIn(max = ANSWER_FIELD_WIDTH).fillMaxWidth().padding(top = if (compact) AppSpacing.l else AppSpacing.xl)
                    .focusRequester(focus).testTag("flashcard-typed"),
            )
        }
        state.revealed && state.typedResult != null -> TypedVerdict(hidden, state.typed, state.typedResult, compact)
    }
    if (state.canTryAgain) QuietButton(tr("Try again"), onClick = actions.onTryAgain, modifier = NoFocus.padding(top = AppSpacing.s).testTag("flashcard-try-again"))
}

/** How the word typed compared: right, right but for an accent or a slip, or wrong; short of right, what was typed against the word. */
@Composable
private fun TypedVerdict(hidden: String, typed: String, result: TypedResult, compact: Boolean) {
    val (tint, title) = when (result) {
        TypedResult.CORRECT -> AppAccents.green to tr("Correct!")
        TypedResult.ALMOST -> AppAccents.amber to tr("Almost: mind the accents")
        TypedResult.TYPO -> AppAccents.amber to tr("Almost: mind the spelling")
        TypedResult.WRONG -> AppAccents.red to tr("Not quite!")
    }
    Column(
        Modifier.fillMaxWidth().padding(top = if (compact) AppSpacing.l else AppSpacing.xl).testTag("flashcard-verdict"),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(AppSpacing.xs),
    ) {
        Text(title, style = AppText.itemTitle, color = tint)
        if (result != TypedResult.CORRECT) SentenceCheck(hidden, typed, Modifier.testTag("flashcard-typed-check"))
    }
}

/** Whether the hidden word was heard, and the sentence word by word as it was heard. */
@Composable
private fun SpokenVerdict(sentence: String, heard: String, result: TypedResult, compact: Boolean) {
    val right = result != TypedResult.WRONG
    Column(
        Modifier.fillMaxWidth().padding(top = if (compact) AppSpacing.l else AppSpacing.xl).testTag("flashcard-verdict"),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(AppSpacing.xs),
    ) {
        Text(if (right) tr("Correct!") else tr("Not quite!"), style = AppText.itemTitle, color = if (right) AppAccents.green else AppAccents.red)
        SentenceCheck(sentence, heard, Modifier.testTag("flashcard-heard-check"))
    }
}

private const val BLANK = "[...]"

private val REVIEW_WIDTH = 1048.dp

/** The answer slot at the foot: Show answer and the answers in its place are the same height, so neither moves the other. */
private val ANSWER_SLOT = 76.dp
private val ANSWER_SLOT_COMPACT = 76.dp
private val FINISHED_ICON_TILE = 64.dp
private val ANSWER_FIELD_WIDTH = 420.dp

/**
 * For the page's buttons: a click does not move the keyboard focus onto them, so it stays with
 * the page, whose keys answer the card. A focused button that goes away (Show answer once
 * pressed, Previous card once disabled) would otherwise leave nothing to take the keys.
 */
private val NoFocus = Modifier.focusProperties { canFocus = false }

/** The answers: all four, or Again and Good only. */
@Composable
private fun Answers(actions: FlashcardActions, compact: Boolean, twoButtons: Boolean, waits: Map<Rating, CardWait> = emptyMap(), suggested: Rating? = null) {
    val ratings = if (twoButtons) listOf(Rating.AGAIN, Rating.GOOD) else Rating.entries
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(if (compact) AppSpacing.s else AppSpacing.l)) {
        ratings.forEach { rating ->
            val tint = rating.tint
            val label = tr(rating.label)
            // The answer a typed or said word earned stands out, and Enter gives it.
            val chosen = rating == suggested
            Column(
                Modifier.weight(1f).heightIn(min = if (compact) ANSWER_SLOT_COMPACT else ANSWER_SLOT).clip(AppShapes.panel)
                    .background(tint.copy(alpha = if (chosen) AppAlpha.soft else AppAlpha.tint))
                    .border(if (chosen) AppBorders.selected(tint) else AppBorders.hairline(tint.copy(alpha = AppAlpha.disabled)), AppShapes.panel)
                    .then(if (chosen) Modifier.semantics { selected = true } else Modifier)
                    .then(NoFocus).clickable(onClickLabel = label) { actions.onAnswer(rating) }.padding(vertical = if (compact) AppSpacing.l else AppSpacing.xl, horizontal = AppSpacing.xs).testTag("answer-${rating.label}"),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.Center,
            ) {
                Text(label, style = AppText.itemTitle, color = tint)
                // When the card would come back, so the four answers can be told apart before choosing.
                waits[rating]?.let { Text(it.short(), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.testTag("wait-${rating.label}")) }
            }
        }
    }
}

/** No card to show: the day's cards are done, a card being learned is still waiting, or there are none yet. */
@Composable
private fun Finished(state: FlashcardsUiState, actions: FlashcardActions) {
    val colors = MaterialTheme.colorScheme
    val waiting = state.nextLearningAt
    Column(
        Modifier.fillMaxWidth().cardSurface(AppShapes.large).padding(AppSpacing.huge),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(AppSpacing.m),
    ) {
        // With no answer given there was nothing to review: the mascot, not a tick.
        if (state.answered == 0 && !state.limitReached) {
            EmptyStateIllustration(Modifier.width(if (LocalWindowWidth.current.isCompact) AppSizes.emptyArtCompact else AppSizes.emptyArt))
        } else {
            Box(Modifier.size(FINISHED_ICON_TILE).clip(AppShapes.circle).background(AppAccents.green.copy(alpha = AppAlpha.soft)), contentAlignment = Alignment.Center) {
                Icon(Icons.Default.Check, contentDescription = null, tint = AppAccents.green, modifier = Modifier.size(AppSizes.iconXLarge))
            }
        }
        if (state.limitReached) {
            QuickSessionDone(state, actions)
            return@Column
        }
        val lesson = LocalOverLesson.current
        val title = when {
            waiting != null -> tr("Nothing to review right now")
            lesson && state.answered > 0 -> tr("The lesson's cards are done")
            lesson -> tr("No cards for this lesson's words")
            state.answered > 0 -> tr("All done for today")
            else -> tr("No cards are due")
        }
        Text(title, style = AppText.headline, textAlign = TextAlign.Center)
        val detail = when {
            waiting != null -> tr("A card you are learning comes back at {0}.", clockTime(waiting))
            lesson && state.answered > 0 -> trPlural(state.answered, "You answered {0} card.", "You answered {0} cards.")
            lesson -> null
            state.answered > 0 -> trPlural(state.answered, "You answered {0} card. Come back tomorrow for more.", "You answered {0} cards. Come back tomorrow for more.")
            else -> null
        }
        if (detail != null) Text(detail, style = MaterialTheme.typography.bodyLarge, color = colors.onSurfaceVariant, textAlign = TextAlign.Center)
        // Over a lesson its stages are the way on: none of the ways below.
        if (LocalOverLesson.current) return@Column
        // Reading is where new cards come from, so it is the way on, back into the text read last.
        state.reading?.let { reading ->
            PrimaryButton(tr("Continue reading"), onClick = { actions.onRead(reading.bookId) }, modifier = NoFocus.padding(top = AppSpacing.s).testTag("continue-reading"), icon = AppIcons.MenuBook)
        }
        // Past the day's limits: more new cards, the coming days' reviews, the forgotten ones, or practice.
        SecondaryButton(tr("Study more"), onClick = actions.onStudyMore, modifier = NoFocus.testTag("study-more"), icon = Icons.Default.Add)
        if (state.canUndo) QuietButton(tr("Previous card"), onClick = actions.onUndo, modifier = NoFocus)
    }
}

/** A quick session's answers are given: how many cards are still due, and the way on to them. */
@Composable
private fun QuickSessionDone(state: FlashcardsUiState, actions: FlashcardActions) {
    Text(tr("Quick session done"), style = AppText.headline, textAlign = TextAlign.Center, modifier = Modifier.testTag("quick-session-done"))
    Text(
        trPlural(state.answered, "You answered {0} card.", "You answered {0} cards.") + " " +
            trPlural(state.counts.total, "{0} more is due today.", "{0} more are due today."),
        style = MaterialTheme.typography.bodyLarge,
        color = MaterialTheme.colorScheme.onSurfaceVariant,
        textAlign = TextAlign.Center,
    )
    PrimaryButton(tr("Keep going"), onClick = actions.onKeepGoing, modifier = NoFocus.padding(top = AppSpacing.s).testTag("keep-going"), icon = AppIcons.Style)
    state.reading?.let { reading ->
        SecondaryButton(tr("Continue reading"), onClick = { actions.onRead(reading.bookId) }, modifier = NoFocus.testTag("continue-reading"), icon = AppIcons.MenuBook)
    }
}

/**
 * The wait before the first card while the session's speech is made, so that no card waits for its
 * sound: how much is ready, and the way to start at once.
 */
@Composable
private fun PreparingAudio(onStart: () -> Unit, compact: Boolean) {
    val colors = MaterialTheme.colorScheme
    Column(
        Modifier.fillMaxWidth().cardSurface(AppShapes.large).padding(if (compact) AppSpacing.xl else AppSpacing.huge).testTag("preparing-audio"),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(AppSpacing.m),
    ) {
        Box(Modifier.size(FINISHED_ICON_TILE).clip(AppShapes.circle).background(colors.primary.copy(alpha = AppAlpha.tint)), contentAlignment = Alignment.Center) {
            Icon(AppIcons.Headphones, contentDescription = null, tint = colors.primary, modifier = Modifier.size(AppSizes.iconXLarge))
        }
        Text(tr("Preparing the audio"), style = AppText.headline, textAlign = TextAlign.Center)
        Text(
            tr("Making the first card's sound. The others are made in the background while you review."),
            style = MaterialTheme.typography.bodyLarge,
            color = colors.onSurfaceVariant,
            textAlign = TextAlign.Center,
        )
        LoadingIndicator(Modifier.padding(top = AppSpacing.s).testTag("preparing-audio-progress"))
        SecondaryButton(tr("Start now"), onClick = onStart, modifier = NoFocus.padding(top = AppSpacing.s).testTag("start-without-waiting"))
    }
}

internal fun clockTime(instant: Instant): String {
    val time = instant.toLocalDateTime(TimeZone.currentSystemDefault()).time
    return "${time.hour.toString().padStart(2, '0')}:${time.minute.toString().padStart(2, '0')}"
}

/** A wait as short as a button has room for: "<1m", "10m", "4h", "3d", "2mo", "1.5y". */
internal fun CardWait.short(): String {
    val days = days ?: duration.inWholeDays.toInt().takeIf { duration >= 1.days }
    return when {
        days == null && duration < 1.minutes -> tr("<1m")
        days == null && duration < 1.hours -> tr("{0}m", duration.inWholeMinutes)
        days == null -> tr("{0}h", duration.inWholeHours)
        days < 30 -> tr("{0}d", days)
        days < 365 -> tr("{0}mo", days / 30)
        else -> tr("{0}y", (days / 36.5).roundToInt() / 10.0)
    }
}

private val FLASHCARDS_DIALOG_WIDTH = 880.dp

/** Whether the cards are shown over a lesson, whose stages lead on once they are done. */
internal val LocalOverLesson = staticCompositionLocalOf { false }
