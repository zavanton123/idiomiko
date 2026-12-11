package com.idiomiko.feature.reading

import com.idiomiko.core.ui.components.rememberPicture
import androidx.compose.ui.layout.ContentScale
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.Image
import com.idiomiko.core.ui.navigation.LocalAnalytics
import androidx.compose.animation.core.animateFloatAsState
import com.idiomiko.core.ui.theme.readingFontFamily
import com.idiomiko.core.domain.service.SetupKind
import com.idiomiko.core.ui.components.LocalPreparing
import com.idiomiko.core.ui.navigation.LocalFlashcardsDialog
import com.idiomiko.core.ui.navigation.LocalFlashcardsPanel
import com.idiomiko.core.ui.navigation.LessonCards
import com.idiomiko.core.ui.navigation.LocalStageCheck
import com.idiomiko.core.domain.model.ReadingStage
import androidx.compose.material.icons.filled.Close
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.ui.input.key.onKeyEvent
import com.idiomiko.core.domain.service.SentenceTranslation
import com.idiomiko.core.domain.service.TranslationEngine
import kotlin.math.roundToInt
import com.idiomiko.core.domain.service.SpeechEngine
import com.idiomiko.core.ui.components.AppMenu
import com.idiomiko.core.ui.components.AppMenuItem
import com.idiomiko.core.domain.playlists.PlaylistPlayer
import com.idiomiko.feature.playlists.AddToPlaylistButton
import com.idiomiko.feature.playlists.NewPlaylistDialog
import com.idiomiko.core.ui.components.inLearnedScript
import com.idiomiko.core.ui.components.learningLevels
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.focusable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.only
import androidx.compose.foundation.layout.WindowInsetsSides
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.ui.layout.LayoutCoordinates
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.unit.IntSize
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.automirrored.filled.List
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Info
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.graphics.Color
import kotlinx.coroutines.flow.drop
import androidx.compose.ui.backhandler.BackHandler
import androidx.compose.ui.ExperimentalComposeUiApi
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.material3.rememberStandardBottomSheetState
import androidx.compose.material3.rememberBottomSheetScaffoldState
import androidx.compose.material3.SheetValue
import androidx.compose.material3.BottomSheetScaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.input.key.isShiftPressed
import androidx.compose.ui.input.key.Key
import com.idiomiko.core.ui.hotkeys.ShiftTracker
import androidx.compose.ui.input.key.key
import androidx.compose.ui.input.key.utf16CodePoint
import co.touchlab.kermit.Logger
import com.idiomiko.core.ui.audio.Speaker
import androidx.compose.ui.input.key.onPreviewKeyEvent
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.draw.shadow
import androidx.compose.runtime.SideEffect
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.runtime.CompositionLocalProvider
import com.idiomiko.feature.terms.form.LocalTypingReporter
import androidx.compose.ui.input.key.KeyEventType
import androidx.compose.ui.input.key.type
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.style.TextDirection
import androidx.compose.ui.unit.dp
import androidx.compose.foundation.layout.offset
import androidx.compose.material3.BottomSheetDefaults
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.layout.layout
import androidx.compose.ui.window.Popup
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.idiomiko.core.domain.model.TermStatus
import com.idiomiko.core.domain.service.LocalTranslationProblem
import com.idiomiko.core.domain.settings.HotkeyAction
import com.idiomiko.core.domain.model.BookStats
import com.idiomiko.core.domain.stats.BookStatsCalculator
import com.idiomiko.core.ui.audio.rememberCanSpeak
import com.idiomiko.core.ui.audio.rememberSpeaker
import com.idiomiko.core.domain.service.SentenceAudioState
import com.idiomiko.core.domain.service.SentenceAudio
import org.koin.compose.getKoin
import androidx.compose.runtime.collectAsState
import org.koin.compose.koinInject
import com.idiomiko.core.domain.language.LanguageCodes
import com.idiomiko.core.domain.morphology.Chinese
import com.idiomiko.core.ui.components.AboveTargetPositionProvider
import androidx.compose.ui.platform.LocalDensity
import com.idiomiko.core.ui.components.AppDivider
import com.idiomiko.core.ui.components.AppDialogSurface
import com.idiomiko.core.ui.components.AppScreenDialog
import com.idiomiko.core.ui.navigation.rememberPracticeOpener
import com.idiomiko.core.ui.components.AppIconButton
import com.idiomiko.core.ui.components.BarSurface
import com.idiomiko.core.ui.components.LinkText
import com.idiomiko.core.ui.components.Notice
import com.idiomiko.core.ui.components.PopupCard
import com.idiomiko.core.ui.components.AppIcons
import com.idiomiko.core.ui.components.AppTooltip
import com.idiomiko.core.ui.components.BadgeEmphasis
import com.idiomiko.core.ui.components.CountBadge
import com.idiomiko.core.ui.components.AppTopBar
import com.idiomiko.core.ui.components.AppVerticalDivider
import com.idiomiko.core.ui.components.IconTile
import com.idiomiko.core.ui.components.NavSection
import com.idiomiko.core.ui.components.StatusDistributionBar
import com.idiomiko.core.ui.components.ToastHost
import com.idiomiko.core.ui.components.rememberToastState
import com.idiomiko.core.ui.components.ErrorMessage
import com.idiomiko.core.ui.components.LoadingIndicator
import com.idiomiko.core.ui.components.LocalLessonOpen
import com.idiomiko.core.ui.components.LocalWindowWidth
import com.idiomiko.core.ui.components.PrimaryButton
import com.idiomiko.core.ui.components.QuietButton
import com.idiomiko.core.ui.components.SecondaryButton
import com.idiomiko.core.ui.components.TextInputDialog
import com.idiomiko.core.ui.hotkeys.HotkeyMatcher
import com.idiomiko.core.ui.i18n.tr
import com.idiomiko.core.ui.i18n.trPlural
import com.idiomiko.core.ui.navigation.Route
import com.idiomiko.core.ui.state.CollectEvents
import com.idiomiko.core.ui.theme.AppAlpha
import com.idiomiko.core.ui.theme.AppBorders
import com.idiomiko.core.ui.theme.AppElevation
import com.idiomiko.core.ui.theme.AppShapes
import com.idiomiko.core.ui.theme.AppSizes
import com.idiomiko.core.ui.theme.AppSpacing
import com.idiomiko.core.ui.theme.AppText
import com.idiomiko.core.ui.theme.fontFamily
import com.idiomiko.core.ui.theme.IdiomikoTheme
import com.idiomiko.feature.terms.form.TermFormEvent
import com.idiomiko.feature.terms.form.TermFormKey
import com.idiomiko.feature.terms.form.TermFormPanel
import com.idiomiko.feature.terms.form.TermFormViewModel
import com.idiomiko.feature.terms.examples.ExamplesSearchScreen
import com.idiomiko.feature.terms.list.TermsScreen
import com.idiomiko.feature.terms.list.BulkEditDialog
import kotlinx.coroutines.launch
import androidx.compose.ui.platform.testTag
import org.koin.compose.viewmodel.koinViewModel
import kotlin.random.Random
import org.koin.core.parameter.parametersOf
import com.idiomiko.core.ui.components.EdgeScrollbar
import com.idiomiko.core.ui.components.SpinnerSize
import com.idiomiko.core.ui.components.SyncingIndicator
import com.idiomiko.core.ui.components.AppSpinner
import com.idiomiko.feature.terms.anki.ankiLabel
import com.idiomiko.core.ui.files.saveBinaryFile
import com.idiomiko.core.domain.practice.PracticeSetup
import com.idiomiko.feature.terms.list.PracticeSetupDialog
import com.idiomiko.feature.reading.practice.PracticeScreen
import com.idiomiko.core.ui.components.FreshViewModels
import com.idiomiko.core.domain.practice.PracticeSource
import com.idiomiko.core.ui.theme.AppMotion

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ReadingScreen(
    bookId: Long,
    initialPage: Int?,
    onNavigate: (Route) -> Unit,
    /** Leaves a book for the library. */
    onHome: () -> Unit,
    /** Leaves a lesson for its course, given the course's id. */
    onCourse: (String) -> Unit = { onHome() },
    /** Leaves a news article for the news. */
    onNews: () -> Unit = { onHome() },
    /** Leaves a book's page for the book's pages, each a lesson of its own. */
    onPages: () -> Unit = { onHome() },
    viewModel: ReadingViewModel = koinViewModel(key = "reading-$bookId") { parametersOf(bookId, initialPage) },
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    // A lesson keeps the playlist player's bar off its screen.
    val lessonOpen = LocalLessonOpen.current
    val inLesson = state.lesson != null
    DisposableEffect(inLesson) {
        lessonOpen.value = inLesson
        onDispose { lessonOpen.value = false }
    }
    val leave: () -> Unit = { state.lesson?.let { onCourse(it.course.id) } ?: if (state.news) onNews() else onHome() }
    val clipboard = LocalClipboardManager.current
    val uriHandler = LocalUriHandler.current
    val theme = IdiomikoTheme.current
    val wide = LocalWindowWidth.current.isExpanded
    val scope = rememberCoroutineScope()
    // The reader's settings: a large dialog over the page, or a screen of their own on a phone.
    val phone = LocalWindowWidth.current.isCompact
    var paneOpen by remember { mutableStateOf(false) }
    val openPane: () -> Unit = { paneOpen = true }
    // True while a text field of the term pane is being typed in: the hotkeys then stay out of the typing.
    var typing by remember { mutableStateOf(false) }
    val focusRequester = remember { FocusRequester() }
    val shift = remember { ShiftTracker() }
    val toast = rememberToastState()
    var newPlaylist by remember { mutableStateOf(false) }
    var examplesLanguageId by rememberSaveable(bookId) { mutableStateOf<Long?>(null) }
    var examplesText by rememberSaveable(bookId) { mutableStateOf("") }
    var embeddedTermForm by remember { mutableStateOf<TermFormViewModel?>(null) }
    // The lesson's saved words, listed over the reader beyond a phone.
    var lessonVocabulary by remember { mutableStateOf<List<Long>?>(null) }
    // A phone stage standing in the text's place (the words, the quiz) has no reader settings to open.
    var textReplaced by remember { mutableStateOf(false) }
    val closeExamples: () -> Unit = {
        examplesLanguageId = null
        viewModel.refresh()
        embeddedTermForm?.refresh()
    }
    // Examples opened from the embedded term form stay over this reader. Other destinations retain
    // their normal navigation behaviour and dismiss the overlay before leaving.
    val navigateFromReader: (Route) -> Unit = { route ->
        if (route is Route.Examples) {
            examplesLanguageId = route.languageId
            examplesText = route.text
        }
        else {
            closeExamples()
            onNavigate(route)
        }
    }
    // Beyond a phone the practice opens over the reader, which stays where it was.
    val practise = rememberPracticeOpener(navigateFromReader, stageCheck(state, ReadingStage.QUIZ, viewModel::checkStage))
    val practiseAll = rememberPracticeOpener(navigateFromReader)
    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) {
        viewModel.onResumed()
        // Back in front (from the examples, say) the text takes the keys again, even with the term pane open, which the focus below leaves alone.
        if (!state.loading) runCatching { focusRequester.requestFocus() }
    }

    CollectEvents(viewModel.events) { event ->
        when (event) {
            is ReadingEvent.CopyText -> clipboard.setText(AnnotatedString(event.text))
            is ReadingEvent.OpenUrl -> uriHandler.openUri(event.url)
            is ReadingEvent.Navigate -> onNavigate(Route.Read(event.bookId, event.page))
            ReadingEvent.BookFinished -> leave()
            is ReadingEvent.Toast -> if (event.undoable) toast.show(event.message, tr("Undo"), viewModel::undoMarkKnown) else toast.show(event.message)
            is ReadingEvent.AnkiFile -> if (saveBinaryFile(event.export.fileName.removeSuffix(".apkg"), "apkg", event.export.bytes)) viewModel.ankiSaved(event.export)
        }
    }
    LaunchedEffect(state.loading, state.panel) {
        if (!state.loading && state.panel == ReadingPanel.None) {
            typing = false
            runCatching { focusRequester.requestFocus() }
        }
    }
    LaunchedEffect(examplesLanguageId) {
        if (examplesLanguageId == null && !state.loading) runCatching { focusRequester.requestFocus() }
    }

    val hotkeys = state.settings.hotkeys
    val rtl = state.language?.rightToLeft == true
    val nextIncrement = if (rtl) -1 else 1
    // Shared with the text below, so the keyboard drives the same reading aloud as the buttons.
    val speaker = rememberSpeaker(koinInject(), koinInject(), koinInject<SentenceAudio>())
    // The sentence reading stopped on outlives leaving the screen (for the examples, say), so play goes on from it.
    var readingPlace by rememberSaveable { mutableStateOf(-1) }
    val continuous = remember(speaker) { ContinuousReading(speaker, scope, readingPlace.takeIf { it >= 0 }) }
    LaunchedEffect(continuous) { snapshotFlow { continuous.currentIndex }.collect { readingPlace = it ?: -1 } }

    // Without the learning levels shown, level 1's key is Learning's, which keeps a word already being learned at its level.
    val levels = learningLevels
    fun handleAction(action: HotkeyAction): Boolean {
        when (action) {
            HotkeyAction.LISTEN_PLAY_PAUSE -> continuous.toggle()
            HotkeyAction.LISTEN_PREVIOUS, HotkeyAction.LISTEN_PREVIOUS_ARROW -> continuous.previous()
            HotkeyAction.LISTEN_NEXT, HotkeyAction.LISTEN_NEXT_ARROW -> continuous.next()
            HotkeyAction.LISTEN_REPEAT, HotkeyAction.LISTEN_REPEAT_ARROW -> continuous.repeat()
            HotkeyAction.LISTEN_PAUSE, HotkeyAction.LISTEN_PAUSE_ARROW -> continuous.toggle()
            HotkeyAction.PREV_COLORED_WORD -> viewModel.moveCursor(-nextIncrement, CursorTarget.COLORED_WORD)
            HotkeyAction.NEXT_COLORED_WORD -> viewModel.moveCursor(nextIncrement, CursorTarget.COLORED_WORD)
            HotkeyAction.TEXT_LARGER -> viewModel.stepFontSize(1)
            HotkeyAction.TEXT_SMALLER -> viewModel.stepFontSize(-1)
            HotkeyAction.LINES_FURTHER -> viewModel.stepLineHeight(1)
            HotkeyAction.LINES_CLOSER -> viewModel.stepLineHeight(-1)
            HotkeyAction.TOGGLE_TERM_PANE -> viewModel.toggleTermPane()
            HotkeyAction.TEXT_RESET -> viewModel.resetFontSize()
            HotkeyAction.LINES_RESET -> viewModel.resetLineHeight()
            HotkeyAction.LISTEN_AUTO_PAUSE -> viewModel.toggleAutoPause()
            HotkeyAction.START_HOVER -> viewModel.startHoverMode()
            HotkeyAction.PREV_WORD -> viewModel.moveCursor(-nextIncrement, CursorTarget.WORD)
            HotkeyAction.NEXT_WORD -> viewModel.moveCursor(nextIncrement, CursorTarget.WORD)
            HotkeyAction.PREV_UNKNOWN_WORD -> viewModel.moveCursor(-nextIncrement, CursorTarget.UNKNOWN_WORD)
            HotkeyAction.NEXT_UNKNOWN_WORD -> viewModel.moveCursor(nextIncrement, CursorTarget.UNKNOWN_WORD)
            HotkeyAction.PREV_SENTENCE -> viewModel.moveCursor(-nextIncrement, CursorTarget.SENTENCE_START)
            HotkeyAction.NEXT_SENTENCE -> viewModel.moveCursor(nextIncrement, CursorTarget.SENTENCE_START)
            HotkeyAction.STATUS_1 -> if (levels) viewModel.setStatus(TermStatus.NEW_1) else viewModel.setLearning()
            HotkeyAction.STATUS_2 -> viewModel.setStatus(TermStatus.NEW_2)
            HotkeyAction.STATUS_3 -> viewModel.setStatus(TermStatus.LEARNING_3)
            HotkeyAction.STATUS_4 -> viewModel.setStatus(TermStatus.LEARNING_4)
            HotkeyAction.STATUS_IGNORE -> viewModel.setStatus(TermStatus.IGNORED)
            HotkeyAction.STATUS_WELL_KNOWN -> viewModel.setStatus(TermStatus.WELL_KNOWN)
            HotkeyAction.STATUS_UP -> viewModel.shiftStatus(1)
            HotkeyAction.STATUS_DOWN -> viewModel.shiftStatus(-1)
            HotkeyAction.DELETE_TERM -> viewModel.setStatus(TermStatus.UNKNOWN)
            HotkeyAction.MARK_READ -> viewModel.markPageRead(false, 0)
            HotkeyAction.MARK_READ_WELL_KNOWN -> viewModel.markPageRead(true, 0)
            HotkeyAction.TRANSLATE_SENTENCE -> viewModel.translate(TextScope.SENTENCE)
            HotkeyAction.TRANSLATE_PARAGRAPH -> viewModel.translate(TextScope.PARAGRAPH)
            HotkeyAction.TRANSLATE_PAGE -> viewModel.translate(TextScope.PAGE)
            HotkeyAction.COPY_SENTENCE -> viewModel.copy(TextScope.SENTENCE)
            HotkeyAction.COPY_PARAGRAPH -> viewModel.copy(TextScope.PARAGRAPH)
            HotkeyAction.COPY_PAGE -> viewModel.copy(TextScope.PAGE)
            HotkeyAction.PAGE_TERM_LIST -> onNavigate(Route.Terms(viewModel.pageTermIds(), bookId, state.pageNumber))
            // A lesson's text belongs to its course, so it is not edited from here.
            HotkeyAction.EDIT_PAGE -> if (state.lesson == null) onNavigate(Route.EditPage(bookId, state.pageNumber)) else return false
            HotkeyAction.NEXT_THEME -> viewModel.nextTheme()
            HotkeyAction.SAVE_TERM -> return false
            // The flashcards' shortcuts act on their own screen.
            else -> return false
        }
        return true
    }

    if (paneOpen) {
        val closePane = { paneOpen = false }
        if (phone) {
            AppScreenDialog(onDismissRequest = closePane, modifier = Modifier.testTag("reader-settings")) {
                ReaderPane(state, viewModel, onClose = closePane)
            }
        } else {
            AppDialogSurface(onDismissRequest = closePane, modifier = Modifier.windowInsetsPadding(WindowInsets.safeDrawing).testTag("reader-settings"), maxWidth = SETTINGS_DIALOG_WIDTH) {
                ReaderPane(state, viewModel, onClose = closePane)
            }
        }
    }
    Box(Modifier.fillMaxSize()) {
        TermSheet(
            enabled = !wide,
            open = state.panel != ReadingPanel.None,
            onClosed = viewModel::closePanel,
            sheet = { CompositionLocalProvider(LocalTypingReporter provides { typing = it }) { PanelContent(state, viewModel, navigateFromReader, onForm = { embeddedTermForm = it }) } },
        ) {
        Column(
            Modifier
                .fillMaxSize()
                .background(theme.readingBackground)
                // The headers take the top inset themselves, so their colour runs up behind the status bar.
                .windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Horizontal + WindowInsetsSides.Bottom))
                .focusRequester(focusRequester)
                .focusable()
                // Before the focused button sees it, so Space after clicking a button still plays or pauses.
                .onFocusChanged { if (!it.hasFocus) shift.reset() }
                .onPreviewKeyEvent { event ->
                    val isShift = event.key == Key.ShiftLeft || event.key == Key.ShiftRight
                    if (shift.onKey(isShift, down = event.type == KeyEventType.KeyDown)) return@onPreviewKeyEvent false
                    // Escape deselects the words, or else does nothing: left to the window it would mean "back" and leave the text.
                    if (event.key == Key.Escape && (event.type != KeyEventType.KeyDown || typing || state.items.isEmpty())) return@onPreviewKeyEvent true
                    if (event.type != KeyEventType.KeyDown || typing || state.items.isEmpty()) return@onPreviewKeyEvent false
                    val pressed = HotkeyMatcher.fromEvent(event)?.let(shift::adjust) ?: return@onPreviewKeyEvent false
                    val action = HotkeyAction.resolve(hotkeys, pressed, wordSelected = state.marked.isNotEmpty(), listening = state.readsAloud)
                    Logger.d { "Reader key ${event.key} (char ${event.utf16CodePoint}, Shift flag ${event.isShiftPressed}, Shift held ${shift.held}) read as $pressed: ${action ?: "no shortcut"}" }
                    if (action == null) return@onPreviewKeyEvent event.key == Key.Escape
                    handleAction(action)
                },
        ) {
            val compact = LocalWindowWidth.current.isCompact
            when {
                compact -> ReadingHeader(state, onHome = leave, onSettings = openPane.takeUnless { textReplaced })
                else -> {
                    AppTopBar(title = "Idiomiko", onNavigate = onNavigate, section = when {
                        state.lesson != null -> NavSection.COURSES
                        state.news -> NavSection.NEWS
                        else -> NavSection.BOOKS
                    })
                }
            }
            // As on Word frequency, the term pane is docked at the window's edge, the height of the page under the bar,
            // beside a divider; the reader's own toolbar belongs to the text and keeps to its side.
            Row(Modifier.weight(1f)) {
                Column(Modifier.weight(1f).fillMaxHeight()) {
                    Box(Modifier.weight(1f).fillMaxWidth().background(MaterialTheme.colorScheme.surfaceVariant.copy(alpha = AppAlpha.line))) {
                        ReadingBody(
                            state, viewModel, speaker, continuous,
                            onHome = leave,
                            onPractice = { setup -> practise(Route.Practice(bookId, state.pageNumber, setup = setup.encode())) },
                            onPracticeAll = { setup -> practiseAll(Route.Practice(bookId, page = null, setup = setup.encode())) },
                            onSettings = { onNavigate(Route.OfflineTranslation) },
                            onMenu = openPane,
                            onCourses = { onNavigate(Route.Courses) },
                            onLessonVocabulary = { lessonVocabulary = viewModel.pageTermIds() },
                            onNewPlaylist = { newPlaylist = true },
                            onAddedToPlaylist = { name -> toast.show(tr("Added to {0}", name)) },
                            focusText = { runCatching { focusRequester.requestFocus() } },
                            onTextReplaced = { textReplaced = it },
                            onNavigate = navigateFromReader,
                        )
                    }
                }
                if (wide && state.panel != ReadingPanel.None) {
                    AppVerticalDivider()
                    Box(Modifier.width(TERM_PANEL_WIDTH).fillMaxHeight().background(MaterialTheme.colorScheme.surface)) {
                        CompositionLocalProvider(LocalTypingReporter provides { typing = it }) { PanelContent(state, viewModel, navigateFromReader, onForm = { embeddedTermForm = it }) }
                    }
                }
            }
        }
        }
    }

    examplesLanguageId?.let { languageId ->
        // Beyond a phone the examples and their word's dictionary take the whole window, inside the dialog's margin.
        AppDialogSurface(
            onDismissRequest = closeExamples,
            modifier = Modifier.fillMaxHeight()
                .windowInsetsPadding(WindowInsets.safeDrawing)
                .testTag("examples-dialog"),
            maxWidth = if (phone) AppSizes.contentWidth else Dp.Infinity,
        ) {
            ExamplesSearchScreen(
                languageId = languageId,
                text = examplesText,
                onNavigate = navigateFromReader,
                onBack = closeExamples,
                dialog = true,
            )
        }
    }
    lessonVocabulary?.let { ids ->
        // Statuses changed in the list show in the text once it closes.
        val close = { lessonVocabulary = null; viewModel.refresh() }
        AppDialogSurface(
            onDismissRequest = close,
            modifier = Modifier.fillMaxHeight().windowInsetsPadding(WindowInsets.safeDrawing).testTag("lesson-vocabulary-dialog"),
            maxWidth = Dp.Infinity,
        ) {
            Box(Modifier.fillMaxSize()) {
                TermsScreen(
                    termIds = ids,
                    onNavigate = { route -> close(); navigateFromReader(route) },
                    onBack = close,
                    dialog = true,
                    title = if (state.lesson != null) tr("Lesson vocabulary") else tr("Page vocabulary"),
                )
                // The stage's check stays in the lower right corner, over the list as it scrolls.
                stageCheck(state, ReadingStage.WORDS, viewModel::checkStage)?.let { check -> Box(Modifier.align(Alignment.BottomEnd).padding(AppSpacing.xxl)) { check(close) } }
            }
        }
    }
    // A playlist made from the reader starts with the open text, and the reader stays.
    if (newPlaylist) {
        NewPlaylistDialog(
            bookId = bookId,
            onCreated = { _, name -> newPlaylist = false; toast.show(tr("Added to {0}", name)) },
            onDismiss = { newPlaylist = false },
        )
    }
    state.pageDone?.let { done ->
        PageCompleteDialog(
            done = done,
            onClose = viewModel::pageDoneSeen,
            onPages = { viewModel.pageDoneSeen(); onPages() },
            onNext = viewModel::openNextPage,
        )
    }
    state.lessonSummary?.let { summary ->
        LessonCompleteDialog(
            summary = summary,
            onClose = viewModel::lessonSummarySeen,
            onCourse = { viewModel.lessonSummarySeen(); leave() },
            onNext = viewModel::openNextLesson,
        )
    }
    // Above the bar of stages, whose Check button it would otherwise cover.
    ToastHost(toast, lift = if (phone) PHONE_TOAST_LIFT else TOAST_LIFT)
}

/**
 * On narrower windows the term pane is a sheet over the page that leaves the text live: a tap on
 * another word shows that word, and the pane goes only when it is swiped down, closed from its
 * button, or with Back. The page is dimmed behind it like any sheet's, but the dim lets touches
 * through. [open] follows the pane; [onClosed] hears that it was put away.
 */
@OptIn(ExperimentalMaterial3Api::class, ExperimentalComposeUiApi::class)
@Composable
private fun TermSheet(enabled: Boolean, open: Boolean, onClosed: () -> Unit, sheet: @Composable () -> Unit, content: @Composable () -> Unit) {
    if (!enabled) {
        content()
        return
    }
    val sheetState = rememberStandardBottomSheetState(initialValue = SheetValue.Hidden, skipHiddenState = false)
    val scaffold = rememberBottomSheetScaffoldState(bottomSheetState = sheetState)
    val closed by rememberUpdatedState(onClosed)
    LaunchedEffect(open) { if (open) sheetState.partialExpand() else sheetState.hide() }
    // Hidden by a swipe is the pane closed by hand.
    LaunchedEffect(sheetState) {
        snapshotFlow { sheetState.currentValue }.drop(1).collect { if (it == SheetValue.Hidden) closed() }
    }
    BackHandler(enabled = open) { closed() }
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val full = maxHeight
        BottomSheetScaffold(
            // Opened all the way, the sheet's last row stays above the gesture bar.
            sheetContent = { Box(Modifier.fillMaxWidth().height(full * 0.9f).windowInsetsPadding(WindowInsets.navigationBars.only(WindowInsetsSides.Bottom))) { if (open) sheet() } },
            scaffoldState = scaffold,
            sheetPeekHeight = full * 0.55f,
            // The default sheet width (640dp) leaves a tablet's sheet narrower than its page.
            sheetMaxWidth = Dp.Unspecified,
            sheetDragHandle = { SheetHandle() },
            containerColor = Color.Transparent,
        ) {
            val dim by animateFloatAsState(if (open) 1f else 0f, AppMotion.spec(AppMotion.short))
            val scrim = BottomSheetDefaults.ScrimColor
            Box(Modifier.fillMaxSize()) {
                content()
                // Drawn only, with no pointer input of its own, so a tap still reaches the word under it.
                if (dim > 0f) Box(Modifier.matchParentSize().testTag("term-sheet-dim").background(scrim.copy(alpha = scrim.alpha * dim)))
            }
        }
    }
}

/** The sheet's grabber, with less room around it than Material's. */
@Composable
private fun SheetHandle() {
    Box(
        Modifier.padding(top = AppSpacing.s, bottom = AppSpacing.xs).size(width = HANDLE_WIDTH, height = AppSizes.trackThin).clip(AppShapes.tiny)
            .background(MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = AppAlpha.disabled)),
    )
}

@Composable
/** The phone's bar over the text; [onSettings] is null while a stage stands in the text's place, as there is no reader to set up. */
private fun ReadingHeader(state: ReadingUiState, onHome: () -> Unit, onSettings: (() -> Unit)?) {
    BarSurface(raised = true) {
        Row(
            Modifier.fillMaxWidth().windowInsetsPadding(WindowInsets.safeDrawing.only(WindowInsetsSides.Top)).padding(horizontal = AppSpacing.s, vertical = AppSpacing.xs),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            AppIconButton(
                Icons.AutoMirrored.Filled.ArrowBack,
                contentDescription = when {
                    state.news -> tr("Back to news")
                    state.lesson != null -> tr("Back to course")
                    else -> tr("Back")
                },
                onClick = onHome,
            )
            Text(
                state.book?.title.orEmpty(),
                Modifier.weight(1f),
                style = MaterialTheme.typography.titleMedium.copy(textDirection = if (state.language?.rightToLeft == true) TextDirection.Rtl else TextDirection.Ltr),
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
            if (state.pageCount > 1) {
                Text(
                    "${state.pageNumber}/${state.pageCount}",
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 1,
                    modifier = Modifier.semantics { contentDescription = tr("Page {0} of {1}", state.pageNumber, state.pageCount) },
                )
            }
            SyncingIndicator()
            if (onSettings != null) AppIconButton(Icons.Default.Settings, contentDescription = tr("Reader settings"), onClick = onSettings, modifier = Modifier.testTag("reader-settings"))
        }
    }
}

/** The lesson's photo over its text, where it has one. */
@Composable
private fun LessonPicture(lessonId: String) {
    val picture = rememberPicture(lessonId) ?: return
    Image(
        picture,
        contentDescription = null,
        modifier = Modifier.padding(bottom = AppSpacing.xl).widthIn(max = LESSON_PICTURE_WIDTH).fillMaxWidth()
            .aspectRatio(LESSON_PICTURE_RATIO).clip(AppShapes.large),
        contentScale = ContentScale.Crop,
    )
}

private val LESSON_PICTURE_WIDTH = 560.dp
private const val LESSON_PICTURE_RATIO = 16f / 9f

/** Wide-screen breadcrumb above the title in the text's card, with the page position and slider at its end. */
@Composable
private fun ReaderBreadcrumb(state: ReadingUiState, viewModel: ReadingViewModel, onHome: () -> Unit, onCourses: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    val rtl = state.language?.rightToLeft == true
    Row(Modifier.fillMaxWidth().padding(bottom = AppSpacing.m), verticalAlignment = Alignment.CenterVertically) {
        Row(Modifier.weight(1f), verticalAlignment = Alignment.CenterVertically) {
            val lesson = state.lesson
            val separator: @Composable () -> Unit = {
                Text("/", style = MaterialTheme.typography.bodyLarge, color = colors.outline, modifier = Modifier.padding(horizontal = AppSpacing.s))
            }
            if (state.news) {
                LinkText(tr("News"), onHome, color = colors.onSurfaceVariant, icon = Icons.AutoMirrored.Filled.ArrowBack)
            } else if (lesson == null) {
                val home = tr("Home")
                LinkText(tr("Books"), onHome, Modifier.semantics { contentDescription = home }, color = colors.onSurfaceVariant, icon = Icons.Default.Home)
            } else {
                LinkText(tr("Courses"), onCourses, color = colors.onSurfaceVariant, icon = Icons.AutoMirrored.Filled.ArrowBack)
                separator()
                // One line: a long course name gives way before the lesson's title does.
                LinkText(lesson.course.title.inLearnedScript(), onHome, Modifier.weight(0.6f, fill = false), color = colors.onSurfaceVariant, maxLines = 1)
            }
            separator()
            Text(
                state.book?.title.orEmpty().inLearnedScript(),
                Modifier.weight(1f, fill = false).padding(end = AppSpacing.l),
                style = AppText.emphasis.copy(textDirection = if (rtl) TextDirection.Rtl else TextDirection.Ltr),
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
            )
        }
        // Where the page is in the book; its other pages open from the book's list of pages.
        if (state.pageCount > 1) {
            Text(
                tr("Page {0} of {1}", state.pageNumber, state.pageCount),
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 1,
                softWrap = false,
                modifier = Modifier.testTag("page-position"),
            )
        }
    }
}

@OptIn(ExperimentalComposeUiApi::class)
@Composable
private fun ReadingBody(
    state: ReadingUiState,
    viewModel: ReadingViewModel,
    speaker: Speaker,
    continuous: ContinuousReading,
    onHome: () -> Unit,
    onPractice: (PracticeSetup) -> Unit,
    /** Practising every word being learned in the book, with the kinds of question chosen. */
    onPracticeAll: (PracticeSetup) -> Unit,
    onSettings: () -> Unit,
    /** Opening the reader's settings, from the floating button a wide window shows. */
    onMenu: () -> Unit,
    onCourses: () -> Unit,
    /** Opening the saved words of the page, for its stage of checking them. */
    onLessonVocabulary: () -> Unit,
    /** Making a playlist that starts with this text. */
    onNewPlaylist: () -> Unit,
    /** Confirming that the text went into the playlist with this name. */
    onAddedToPlaylist: (String) -> Unit,
    focusText: () -> Unit,
    /** Whether a stage a phone shows in place of the text is open. */
    onTextReplaced: (Boolean) -> Unit,
    /** Leaving the reader from a stage a phone shows in place of the text. */
    onNavigate: (Route) -> Unit,
) {
    val theme = IdiomikoTheme.current
    if (state.loading) {
        LoadingIndicator()
        return
    }
    if (state.error != null) {
        ErrorMessage(state.error, Modifier.padding(AppSpacing.l))
        return
    }
    val speechLanguage = state.language?.name?.let { LanguageCodes.codeFor(it) }
    val speakSentence: (Int) -> Unit = remember(continuous) { { place -> continuous.sentenceClicked(place) } }
    val playingSentence by speaker.playing.collectAsState()
    // The speaker knows texts only; which of the page's sentences is heard (a text can occur twice) comes from continuous reading.
    val playingPlace = continuous.currentIndex?.takeIf { playingSentence != null && playingSentence == continuous.current }
    val synthesizing by speaker.working.collectAsState()
    val audioStates by viewModel.sentenceAudioStates.collectAsState()
    // Sentences whose audio is still being made: queued or under way ahead of time, or the one just asked for.
    val preparingSentences = remember(audioStates, playingSentence, synthesizing) {
        audioStates.filterValues { it == SentenceAudioState.PREPARING }.keys + listOfNotNull(playingSentence.takeIf { synthesizing })
    }
    // The callbacks are built once, so they read the state through this rather than the value of the first frame.
    val current by rememberUpdatedState(state)
    val pageSentences = remember(state.page) { state.page.spokenSentences() }
    val canSpeak = rememberCanSpeak(speaker, speechLanguage)
    SideEffect { continuous.canSpeak = canSpeak }
    LaunchedEffect(pageSentences, speechLanguage) { continuous.setPage(pageSentences, speechLanguage) }
    LaunchedEffect(continuous) { speaker.playing.collect(continuous::speakerTaken) }
    // The reader's own reading aloud and a playlist's would talk over each other: the reader's takes over. A reader
    // shown without the app around it has no playlists.
    val koin = getKoin()
    val playlistPlayer = remember(koin) { koin.getOrNull<PlaylistPlayer>() }
    LaunchedEffect(speaker, playlistPlayer) { speaker.playing.collect { if (it != null && playlistPlayer?.state?.value?.isPlaying == true) playlistPlayer.pause() } }
    SideEffect {
        continuous.autoPause = state.settings.autoPause
        continuous.sentencePause = state.settings.sentencePauseMillis.toLong()
        // Reading aloud ends with the page, a lesson of its own.
        continuous.turnPage = { false }
    }
    val speakWord by rememberUpdatedState { index: Int -> viewModel.wordToSpeak(index)?.let { speaker.speak(it, speechLanguage) } }
    val callbacks = remember(viewModel) {
        ReadingTextCallbacks(
            onClick = { index, shift ->
                if (!shift) speakWord(index)
                viewModel.onWordClick(index, shift)
                focusText()
            },
            onSecondaryClick = { index -> viewModel.markToLearn(index); focusText() },
            onTap = { index ->
                speakWord(index)
                viewModel.onWordTap(index)
            },
            onLongPress = { index ->
                val tokenIndex = current.items[index].index
                if (!viewModel.state.value.selecting) viewModel.startSelection(tokenIndex) else viewModel.endSelection(tokenIndex, copy = false)
            },
            onHover = viewModel::onHover,
            onDragStart = { index -> viewModel.startSelection(current.items[index].index) },
            onDrag = { index -> viewModel.updateSelection(current.items[index].index) },
            onDragEnd = { index, shift -> viewModel.endSelection(current.items[index].index, copy = shift) },
            popupContent = { _, word ->
                current.popup?.let { popup ->
                    val gap = with(LocalDensity.current) { AppSpacing.s.roundToPx() }
                    Popup(
                        popupPositionProvider = remember(word, gap) { AboveTargetPositionProvider(word, gap) },
                        onDismissRequest = viewModel::hidePopup,
                    ) { TermPopupCard(popup.popup) }
                }
            },
        )
    }
    // The sentences shown while practising translation; a new page hides them all again.
    var revealed by remember(state.book?.id, state.pageNumber) { mutableStateOf(emptySet<Int>()) }
    // The translations shown while they are blurred, likewise.
    var translationsRevealed by remember(state.book?.id, state.pageNumber) { mutableStateOf(emptySet<Int>()) }
    // Another stage hides every sentence and translation again.
    LaunchedEffect(state.stage) { revealed = emptySet(); translationsRevealed = emptySet() }
    // The stages done in a dialog over the text: the page's words, its quiz and the day's flashcards.
    var quizSetup by remember { mutableStateOf(false) }
    val compact = LocalWindowWidth.current.isCompact
    // A phone shows the page's words and its quiz in the text's place, between the lesson's bar and its stages.
    var inlineStage by remember { mutableStateOf<InlineStage?>(null) }
    // A stage shown in the text's place counts as a screen of its own.
    val analytics = LocalAnalytics.current
    LaunchedEffect(inlineStage) {
        when (inlineStage) {
            is InlineStage.Words -> "/read/vocabulary"
            InlineStage.QuizSetup -> "/read/quiz-setup"
            is InlineStage.Quiz -> "/read/quiz"
            is InlineStage.Flashcards -> "/read/flashcards"
            null -> null
        }?.let(analytics::screen)
    }
    val textReplaced = inlineStage != null
    LaunchedEffect(textReplaced) { onTextReplaced(textReplaced) }
    // Statuses changed in the words or the quiz show in the text once it is back.
    val closeInline: () -> Unit = {
        if (inlineStage != null) {
            inlineStage = null
            viewModel.refresh()
        }
    }
    // The page's words being learned whose flashcards the dialog goes over; null while it is closed.
    var flashcards by remember { mutableStateOf<List<Long>?>(null) }
    val flashcardsDialog = LocalFlashcardsDialog.current
    val flashcardsPanel = LocalFlashcardsPanel.current
    val noLearning = tr("No words on this page are being learned")
    val openStage: (ReadingStage) -> Unit = { stage ->
        closeInline()
        when (stage) {
            ReadingStage.WORDS -> if (compact) inlineStage = InlineStage.Words(viewModel.pageTermIds()) else onLessonVocabulary()
            ReadingStage.QUIZ -> when {
                viewModel.pageLearningTermIds().isEmpty() -> viewModel.notice(noLearning)
                compact -> inlineStage = InlineStage.QuizSetup
                else -> quizSetup = true
            }
            // The day's cards, as the Flashcards page has them.
            ReadingStage.FLASHCARDS -> when {
                compact && flashcardsPanel != null -> inlineStage = InlineStage.Flashcards(viewModel.pageLearningTermIds())
                flashcardsDialog != null -> flashcards = viewModel.pageLearningTermIds()
            }
            else -> Unit
        }
    }
    val selectStage: (ReadingStage) -> Unit = { stage ->
        viewModel.selectStage(stage)
        openStage(stage)
    }
    // A stage reached by checking the one before opens its dialog at once; coming back to the screen does not open it again.
    var stagesOpened by rememberSaveable { mutableStateOf(state.stagesReached) }
    LaunchedEffect(state.stagesReached) {
        if (state.stagesReached != stagesOpened) {
            stagesOpened = state.stagesReached
            openStage(state.stage)
        }
    }
    if (quizSetup) {
        state.book?.let { book ->
            PracticeSetupDialog(PracticeSource.Page(book.id, state.pageNumber), onStart = { setup -> quizSetup = false; onPractice(setup) }, onDismiss = { quizSetup = false })
        }
    }
    flashcards?.let { termIds ->
        CompositionLocalProvider(LocalStageCheck provides stageCheck(state, ReadingStage.FLASHCARDS, viewModel::checkStage)) {
            flashcardsDialog?.invoke(LessonCards(termIds, viewModel::lessonCardsDone)) { flashcards = null; viewModel.refresh() }
        }
    }
    // The story's, also while the lesson's questions stand in for it: the reading stage's words to mark.
    val unknownWords = remember(state.storyPage, state.page) { BookStatsCalculator.calculate(state.storyItems).distinctUnknowns }
    val scrollState = rememberScrollState()
    // A new page starts at its top; coming back to the screen (from the examples, say) keeps the place it was scrolled to.
    var scrolledPage by rememberSaveable { mutableStateOf(state.pageNumber) }
    LaunchedEffect(state.pageNumber) {
        if (scrolledPage != state.pageNumber) {
            scrolledPage = state.pageNumber
            scrollState.scrollTo(0)
        }
    }
    // Another stage starts at the top of the text too, and its reading aloud from the first sentence.
    var scrolledStage by rememberSaveable { mutableStateOf(state.stage.name) }
    LaunchedEffect(state.stage) {
        if (scrolledStage != state.stage.name) {
            scrolledStage = state.stage.name
            continuous.restart()
            scrollState.scrollTo(0)
        }
    }
    // When the text reflows because the reading area changed size (the term pane opening beside it,
    // a resized window), the word the reader clicked is scrolled back to the middle of the view.
    val wordLocator = remember { WordLocator() }
    val viewport = remember { arrayOfNulls<LayoutCoordinates>(1) }
    var viewportSize by remember { mutableStateOf(IntSize.Zero) }
    // The stages whose note above the text the reader closed; the others still show theirs.
    var closedNotes by remember { mutableStateOf(emptySet<ReadingStage>()) }
    CentreWordOnResize(scrollState, state.marked.minOrNull(), wordLocator, viewportSize) { viewport[0] }
    val edgePadding = AppSpacing.l
    // No card around the text: it runs on the page itself, with a slim margin at the window's edges.
    val cardModifier = Modifier.fillMaxWidth().padding(start = edgePadding, end = edgePadding, top = AppSpacing.l)
    // The controls sit under the text rather than over it, so they never hide a line of it.
    Column(Modifier.fillMaxSize().background(theme.readingBackground)) {
    val shown = inlineStage
    BackHandler(enabled = shown != null) { closeInline() }
    if (shown != null) Box(Modifier.weight(1f).fillMaxWidth()) {
        state.book?.let { book -> InlineStageView(shown, state, viewModel, PracticeSource.Page(book.id, state.pageNumber), onShow = { inlineStage = it }, onClose = closeInline, onNavigate = onNavigate) }
    } else
    Box(Modifier.weight(1f).fillMaxWidth()) {
    Column(
        Modifier.fillMaxSize()
            .onGloballyPositioned { viewport[0] = it; if (it.size != viewportSize) viewportSize = it.size }
            .verticalScroll(scrollState),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Column(cardModifier) {
            // A phone's bar already shows the title, and the text should start near the top.
            if (!compact) {
                ReaderBreadcrumb(state, viewModel, onHome, onCourses)
                Text(
                    state.book?.title.orEmpty(),
                    style = AppText.screenTitle.copy(color = theme.readingText, textDirection = if (state.language?.rightToLeft == true) TextDirection.Rtl else TextDirection.Ltr),
                )
            }
            val stats = remember(state.storyPage, state.page) { BookStatsCalculator.calculate(state.storyItems) }
            // The bar of unknown words shows only while some are left.
            val unknownLeft = stats.distinctUnknowns > 0
            if (unknownLeft) PageVocabulary(stats)
            val notice = state.translationProgress != null || state.translationError != null
            state.translationProgress?.let { TranslationProgress(it) }
                ?: state.translationError?.let { TranslationNotice(it, viewModel, onSettings) }
            // A phone's text starts under its bar; a wider page keeps the line under its title.
            if (unknownLeft || notice || !compact) AppDivider(Modifier.padding(bottom = AppSpacing.xl))
            if (state.stage !in closedNotes) {
                StageNote(state.stage, state.pageStages, onAction = { openStage(state.stage) }, onClose = { closedNotes += state.stage }, Modifier.padding(bottom = AppSpacing.xl))
            } else {
                // A closed note leaves the stage's name, which opens it again.
                Text(
                    state.stage.title(),
                    style = AppText.sectionTitle,
                    modifier = Modifier.padding(bottom = AppSpacing.l).clickable { closedNotes -= state.stage }.testTag("stage-title"),
                )
            }
            state.flash?.let { Text(it, color = MaterialTheme.colorScheme.tertiary, style = MaterialTheme.typography.labelLarge) }
            // Under the stage's note, so the page opens on what to do, then the picture of what the lesson is about.
            state.lesson?.let { LessonPicture(it.lesson.id) }
            val chinese = state.language?.let { LanguageCodes.codeFor(it.name) } in setOf("zh", "yue")
            // Pinyin above the words is kept; zhuyin is written from it when chosen.
            val wantsZhuyin = state.settings.zhuyin && chinese
            val zhuyinReadings = remember(state.readings, wantsZhuyin) {
                if (wantsZhuyin) state.readings.mapValues { (_, parts) -> parts.map { it.copy(reading = Chinese.zhuyin(it.reading)) } } else emptyMap()
            }
            // Retelling has only the translation in front of the reader.
            if (state.stage == ReadingStage.RETELL) {
                TranslationOnlyText(state.page, state.translations, theme, state.settings.readingFontScale, state.settings.readingLineHeight)
            } else CompositionLocalProvider(LocalWordLocator provides wordLocator) { ReadingText(
                page = state.page,
                theme = theme,
                marked = state.marked,
                hovered = state.hovered,
                selection = state.selection,
                popupItem = state.popup?.itemIndex,
                fontScale = state.settings.readingFontScale,
                lineHeight = state.settings.readingLineHeight,
                rightToLeft = state.language?.rightToLeft == true,
                fontFamily = readingFontFamily(state.settings.readingFont),
                // On a phone, sentence audio always uses ReadingText's fixed leading gutter. Letting
                // its buttons flow inside a paragraph can split the reading text between words.
                splitSentences = state.settings.splitSentences || (compact && state.settings.showSentencePlay),
                readings = when {
                    !state.settings.showReadings -> emptyMap()
                    wantsZhuyin -> zhuyinReadings
                    else -> state.readings
                },
                toneColors = state.settings.toneColors && chinese,
                justify = state.settings.justifyText,
                // Turning the translation back needs it shown, first; an answer's would give it away.
                translations = when {
                    state.stage == ReadingStage.QUESTIONS -> null
                    state.settings.showTranslations || state.stage == ReadingStage.REVERSE -> state.translations
                    else -> null
                },
                translationFirst = state.stage == ReadingStage.REVERSE,
                // A phone has no room for two columns: the translation goes under its sentence.
                sideBySide = state.settings.sideBySideTranslations && !compact,
                practice = state.stage.blursText || state.stage == ReadingStage.QUESTIONS,
                blurTranslations = state.settings.blurTranslations && state.stage in BLURRED_TRANSLATION_STAGES,
                translationsRevealed = translationsRevealed,
                onTranslationRevealed = { no, shown -> translationsRevealed = if (shown) translationsRevealed + no else translationsRevealed - no },
                // Of the questions, only the answers are hidden.
                hideOnly = if (state.stage == ReadingStage.QUESTIONS) state.answerSentences else null,
                revealed = revealed,
                onRevealed = { no, shown -> revealed = if (shown) revealed + no else revealed - no },
                onSpeakSentence = if (state.settings.showSentencePlay && canSpeak) speakSentence else null,
                playingSentence = playingPlace,
                preparingSentences = preparingSentences,
                // A sentence played on its own is highlighted while heard; continuous reading's place stays marked when paused.
                readingSentence = if (state.readsAloud) (if (playingSentence != null) playingPlace else continuous.currentIndex) else null,
                readingHeard = playingSentence != null,
                followReading = continuous.active,
                edgePadding = edgePadding,
                callbacks = callbacks,
            ) }
            if (state.selecting) {
                Text(tr("Long-press the last word of the expression, or tap to cancel."), style = MaterialTheme.typography.labelSmall, modifier = Modifier.clickable { viewModel.cancelSelection() })
            }
            ReadingFooter(
                state, viewModel, onPracticeAll, edgePadding,
                playlistBookId = state.book?.id?.takeIf { playlistPlayer != null },
                onNewPlaylist = onNewPlaylist,
                onAddedToPlaylist = onAddedToPlaylist,
            )
        }
        Spacer(Modifier.height(CONTROLS_ROOM))
    }
    EdgeScrollbar(scrollState)
    }
    if (compact) {
        // A phone's player sits over its stages, while reading aloud is on; the settings are in the bar at the top.
        val sentenceControls = state.readsAloud && pageSentences.isNotEmpty()
        Column(Modifier.fillMaxWidth()) {
            // Nothing to read aloud over the words, the quiz or the cards, nor in the stages where the learner speaks.
            if (shown == null && state.stage !in SPOKEN_STAGES && sentenceControls) MobileReaderActions(
                playback = MobilePlayback(
                    onPreviousSentence = continuous::previous,
                    previousEnabled = canSpeak && continuous.currentIndex != null && continuous.currentIndex!! > 0,
                    onPlay = continuous::toggle,
                    playEnabled = canSpeak,
                    playDisabledReason = noVoiceReason(state),
                    playing = continuous.active || playingPlace != null,
                    onNextSentence = continuous::next,
                    nextEnabled = canSpeak && continuous.currentIndex != pageSentences.lastIndex,
                ),
            )
            Row(
                Modifier.fillMaxWidth().padding(horizontal = AppSpacing.l).padding(top = AppSpacing.s, bottom = AppSpacing.m)
                    .shadow(AppElevation.low, AppShapes.card).clip(AppShapes.card)
                    .background(MaterialTheme.colorScheme.surface).border(AppBorders.hairline(), AppShapes.card)
                    // As tall as the player, with room above the stages for the tick of a checked one.
                    .height(MOBILE_ACTION_BAR_HEIGHT).padding(horizontal = AppSpacing.s).testTag("mobile-stages"),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(AppSpacing.s),
            ) {
                // The check keeps its size: the stages share the rest, smaller on a narrow phone.
                BoxWithConstraints(Modifier.weight(1f)) {
                    StageChain(
                        state.pageStages, state.stages, state.stage, selectStage,
                        size = fittedStageSize(state.pageStages.size, maxWidth), badges = mapOf(ReadingStage.READ_ALOUD to unknownWords).filterKeys { it !in state.stages },
                    )
                }
                CheckStageButton(state.stage, state.stage in state.stages, { closeInline(); viewModel.checkStage() }, size = COMPACT_CHECK_SIZE, waitingFor = stageWaitsFor(state))
            }
        }
    } else {
        ReaderBar(
            state = state,
            stages = { stageSize, checkSize ->
                StageChain(state.pageStages, state.stages, state.stage, selectStage, size = stageSize, badges = mapOf(ReadingStage.READ_ALOUD to unknownWords).filterKeys { it !in state.stages })
                AppVerticalDivider(Modifier.height(checkSize - AppSpacing.m).padding(horizontal = AppSpacing.l))
                CheckStageButton(state.stage, state.stage in state.stages, viewModel::checkStage, size = checkSize, waitingFor = stageWaitsFor(state))
            },
            onMenu = onMenu,
            playlist = playlistPlayer?.let { { AddToPlaylistButton(state.book?.id ?: 0, CONTROL_SIZE, onCreate = onNewPlaylist, onAdded = onAddedToPlaylist) } },
            playback = if (state.readsAloud && pageSentences.isNotEmpty() && state.stage !in SPOKEN_STAGES) {
                {
                    ContinuousControls(
                        playing = continuous.active || playingPlace != null,
                        onPlay = continuous::toggle,
                        playEnabled = canSpeak,
                        playDisabledReason = noVoiceReason(state),
                        modifier = Modifier,
                    )
                }
            } else null,
        )
    }
    }
}

/**
 * The bar along the bottom of a wide window: the reader's settings, the page's
 * stages with the button that checks the one being worked on, and the playlist and reading aloud.
 */
@Composable
private fun ReaderBar(
    state: ReadingUiState,
    stages: @Composable (stageSize: Dp, checkSize: Dp) -> Unit,
    onMenu: () -> Unit,
    playlist: (@Composable () -> Unit)?,
    playback: (@Composable () -> Unit)?,
    modifier: Modifier = Modifier,
) {
    val colors = MaterialTheme.colorScheme
    BoxWithConstraints(
        modifier.fillMaxWidth().background(colors.surface)
            .drawBehind { drawLine(colors.outlineVariant, Offset.Zero, Offset(size.width, 0f), 1.dp.toPx()) }
            .padding(horizontal = AppSpacing.xl, vertical = AppSpacing.m)
            .testTag("reader-bar"),
    ) {
        // A narrower window takes smaller stages, so the bar still holds everything in one row.
        val roomy = maxWidth >= ROOMY_BAR_WIDTH
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Row(horizontalArrangement = Arrangement.spacedBy(AppSpacing.m), verticalAlignment = Alignment.CenterVertically) {
                FooterCircle(tr("Reader settings"), Icons.Default.Settings, FooterCircleStyle.Filled, onClick = onMenu)
            }
            Spacer(Modifier.weight(1f))
            Row(verticalAlignment = Alignment.CenterVertically) {
                stages(if (roomy) STAGE_SIZE else COMPACT_STAGE_SIZE, if (roomy) CHECK_SIZE else COMPACT_CHECK_SIZE)
            }
            Spacer(Modifier.weight(1f))
            Row(horizontalArrangement = Arrangement.spacedBy(AppSpacing.m), verticalAlignment = Alignment.CenterVertically) {
                playlist?.invoke()
                playback?.invoke()
            }
        }
    }
}

/** What the play control says when there is no voice to read with. */
@Composable
private fun noVoiceReason(state: ReadingUiState): String = tr("No {0} voice on this device", tr(state.language?.name.orEmpty()))

/** What a phone's player plays: the page's sentences one after another. */
private class MobilePlayback(
    val onPreviousSentence: () -> Unit,
    val previousEnabled: Boolean,
    val onPlay: () -> Unit,
    val playEnabled: Boolean,
    val playDisabledReason: String,
    val playing: Boolean,
    val onNextSentence: () -> Unit,
    val nextEnabled: Boolean,
)

/** Phone controls stay in one place above the safe bottom while the page scrolls behind them. */
@Composable
private fun MobileReaderActions(playback: MobilePlayback, modifier: Modifier = Modifier) {
    val colors = MaterialTheme.colorScheme
    Row(
        modifier.fillMaxWidth().padding(horizontal = AppSpacing.l).padding(top = AppSpacing.s)
            .shadow(AppElevation.low, AppShapes.card).clip(AppShapes.card)
            .background(colors.surface).border(AppBorders.hairline(), AppShapes.card)
            .height(MOBILE_ACTION_BAR_HEIGHT).padding(horizontal = AppSpacing.s).testTag("mobile-player"),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        MobileActionSlot {
            MobileReaderButton(AppIcons.SkipPrevious, tr("Previous sentence"), playback.onPreviousSentence, enabled = playback.previousEnabled)
        }
        MobileActionSlot {
            MobileReaderButton(
                if (playback.playing) AppIcons.Pause else AppIcons.PlayArrow,
                if (!playback.playEnabled) playback.playDisabledReason else if (playback.playing) tr("Pause reading") else tr("Read the page"),
                playback.onPlay,
                enabled = playback.playEnabled,
                primary = true,
                size = MOBILE_PLAY_SIZE,
            )
        }
        MobileActionSlot {
            MobileReaderButton(AppIcons.SkipNext, tr("Next sentence"), playback.onNextSentence, enabled = playback.nextEnabled)
        }
    }
}

@Composable
private fun RowScope.MobileActionSlot(content: @Composable () -> Unit) {
    Box(Modifier.weight(1f), contentAlignment = Alignment.Center) { content() }
}

@Composable
private fun MobileReaderButton(
    icon: ImageVector,
    description: String,
    onClick: () -> Unit,
    enabled: Boolean = true,
    primary: Boolean = false,
    size: Dp = MOBILE_ACTION_SIZE,
    modifier: Modifier = Modifier,
) {
    val colors = MaterialTheme.colorScheme
    val background = if (primary && enabled) colors.primary else Color.Transparent
    val foreground = when {
        !enabled -> colors.onSurface.copy(alpha = AppAlpha.disabled)
        primary -> colors.onPrimary
        else -> colors.onSurfaceVariant
    }
    Box(
        modifier.size(size).clip(AppShapes.circle).background(background)
            .clickable(enabled = enabled, onClick = onClick)
            .semantics { contentDescription = description },
        contentAlignment = Alignment.Center,
    ) {
        Icon(icon, contentDescription = null, tint = foreground, modifier = Modifier.size(if (primary) AppSizes.iconXLarge else AppSizes.iconLarge))
    }
}

/** The small round buttons beside the play button share one size. */
private val CONTROL_SIZE = 40.dp
private val PLAY_CONTROL_SIZE = 60.dp
private val FOOTER_CONTROL_SIZE = 52.dp
private val MOBILE_ACTION_SIZE = 48.dp
/** The stages where translations can be blurred: reading aloud and listening. */
private val BLURRED_TRANSLATION_STAGES = setOf(ReadingStage.READ_ALOUD, ReadingStage.LISTEN)
private val MOBILE_PLAY_SIZE = 56.dp
private val MOBILE_ACTION_BAR_HEIGHT = 68.dp

/** Room under the text, so the floating play controls do not cover its end. */
private val CONTROLS_ROOM = 48.dp
private val TOAST_LIFT = 112.dp
private val PHONE_TOAST_LIFT = 176.dp
/** From this width the bar's stages take their full size. */
private val ROOMY_BAR_WIDTH = 900.dp
/** The reader settings dialog beyond a phone, room for two columns of cards. */
private val SETTINGS_DIALOG_WIDTH = 1040.dp
/** The widest the text runs on a wide window. */
/** The docked term pane, as wide as Word frequency's. */
private val TERM_PANEL_WIDTH = 440.dp
/** A stage a phone's lesson shows in place of its text: the page's words, the choice of a quiz, or the quiz. */
private sealed interface InlineStage {
    class Words(val termIds: List<Long>) : InlineStage
    data object QuizSetup : InlineStage
    class Quiz(val setup: PracticeSetup) : InlineStage
    /** The flashcards of the page's words being learned, [termIds]. */
    class Flashcards(val termIds: List<Long>) : InlineStage
}

/** [stage] in the text's place; [onShow] moves on to another, from the quiz's choice to the quiz and back. */
@Composable
private fun InlineStageView(
    stage: InlineStage,
    state: ReadingUiState,
    viewModel: ReadingViewModel,
    page: PracticeSource.Page,
    onShow: (InlineStage) -> Unit,
    onClose: () -> Unit,
    onNavigate: (Route) -> Unit,
) {
    val leave: (Route) -> Unit = { route -> onClose(); onNavigate(route) }
    when (stage) {
        // The stages' own check, under the list, finishes it.
        is InlineStage.Words -> TermsScreen(termIds = stage.termIds, onNavigate = leave, onBack = onClose, dialog = true)
        InlineStage.QuizSetup -> PracticeSetupDialog(page, onStart = { setup -> onShow(InlineStage.Quiz(setup)) }, onDismiss = onClose, inline = true)
        is InlineStage.Quiz -> FreshViewModels {
            PracticeScreen(page, stage.setup, onNavigate = leave, onBack = onClose, dialog = true, onPractiseAgain = { onShow(InlineStage.QuizSetup) })
        }
        is InlineStage.Flashcards -> LocalFlashcardsPanel.current?.invoke(LessonCards(stage.termIds, viewModel::lessonCardsDone), onClose)
    }
}

/**
 * The green check of the footer, for a dialog of [stage] over the text to show while that stage is the one being worked on:
 * it closes the dialog and checks the stage. Null for a dialog of another stage.
 */
private fun stageCheck(state: ReadingUiState, stage: ReadingStage, onCheck: () -> Unit): (@Composable (onClose: () -> Unit) -> Unit)? =
    if (state.stage != stage) null else { close -> CheckStageButton(stage, stage in state.stages, onCheck = { close(); onCheck() }, waitingFor = stageWaitsFor(state)) }

/**
 * Why [state]'s stage cannot be checked yet, or null when it can: the flashcards wait for every card
 * due to be answered, the quiz for the page's practice to reach its result. A page with no word being learned has
 * neither a quiz nor cards, so nothing to wait for. A stage checked already stays checkable.
 */
@Composable
private fun stageWaitsFor(state: ReadingUiState): String? {
    if (state.stage in state.stages) return null
    val learning = state.page.words.any { it.status.isLearning && it.termId != null }
    return when (state.stage) {
        ReadingStage.FLASHCARDS -> tr("Answer all the flashcards first").takeIf { learning && state.lessonCardsDonePage != state.pageNumber }
        ReadingStage.QUIZ -> tr("Finish the quiz first").takeIf { learning && !state.quizFinished }
        else -> null
    }
}

private val HANDLE_WIDTH = 32.dp
private val VOCABULARY_BAR_WIDTH = 360.dp
private val SOURCE_DIVIDER_HEIGHT = 20.dp

/** The page's play button, to read on from sentence to sentence. */
@Composable
private fun ContinuousControls(
    playing: Boolean,
    onPlay: () -> Unit,
    playEnabled: Boolean,
    playDisabledReason: String,
    modifier: Modifier,
) {
    val colors = MaterialTheme.colorScheme
    val playDescription = if (!playEnabled) playDisabledReason else if (playing) tr("Pause reading") else tr("Read the page")
    Row(modifier, verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.m)) {
        AppTooltip(playDescription) {
            Box(
                Modifier.size(PLAY_CONTROL_SIZE).shadow(AppElevation.raised, AppShapes.circle).clip(AppShapes.circle)
                    .background(if (playEnabled) colors.primary else colors.surfaceVariant)
                    .clickable(enabled = playEnabled, onClick = onPlay)
                    .semantics { contentDescription = playDescription },
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    if (playing) AppIcons.Pause else AppIcons.PlayArrow,
                    contentDescription = null,
                    tint = if (playEnabled) colors.onPrimary else colors.onSurface.copy(alpha = AppAlpha.disabled),
                    modifier = Modifier.size(AppSizes.iconXLarge),
                )
            }
        }
    }
}

/** Missing models get an Install button, failures a retry; every notice links to Settings. */
@Composable
private fun TranslationNotice(problem: LocalTranslationProblem, viewModel: ReadingViewModel, onSettings: () -> Unit) {
    // The models are on their way in the background.
    if (problem is LocalTranslationProblem.ModelMissing && SetupKind.TRANSLATION in LocalPreparing.current) {
        Notice(tr("Getting offline translation ready…"), Modifier.padding(top = AppSpacing.s, bottom = AppSpacing.m), busy = true)
        return
    }
    val failed = problem is LocalTranslationProblem.Failed
    Notice(
        when (problem) {
            is LocalTranslationProblem.Failed -> tr("Offline translation failed: {0}", problem.message)
            is LocalTranslationProblem.ModelMissing -> tr("Offline translation for {0} \u2192 {1} is available, but its models are not installed.", languageName(problem.fromCode), languageName(problem.toCode))
            is LocalTranslationProblem.NoModel -> tr("{0} has no {1} \u2192 {2} model. Turn offline translation off to use MyMemory.", problem.engineName, tr(problem.fromName), tr(problem.toName))
        },
        Modifier.padding(top = AppSpacing.s, bottom = AppSpacing.m),
        tint = if (failed) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.primary,
        icon = if (failed) Icons.Default.Warning else Icons.Default.Info,
        action = {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.s)) {
                when (problem) {
                    is LocalTranslationProblem.ModelMissing -> PrimaryButton(tr("Install"), onClick = viewModel::installOfflineModels)
                    is LocalTranslationProblem.NoModel -> {}
                    is LocalTranslationProblem.Failed -> SecondaryButton(tr("Try again"), onClick = viewModel::retryOfflineTranslation)
                }
                QuietButton(tr("Settings"), onClick = onSettings)
            }
        },
    )
}

/** The translated name of the language with [code], or the code when it is not a known one. */
private fun languageName(code: String): String = LanguageCodes.option(code)?.name?.let { tr(it) } ?: code

@Composable
private fun TranslationProgress(message: String) {
    Notice(tr("Setting up offline translation: {0}", message), Modifier.padding(top = AppSpacing.s, bottom = AppSpacing.m), busy = true)
}

/** How many of the page's different words are still unknown, as a bar and a count, under the title. */
@Composable
private fun PageVocabulary(stats: BookStats) {
    val colors = MaterialTheme.colorScheme
    Row(Modifier.fillMaxWidth().padding(top = AppSpacing.m, bottom = AppSpacing.l), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.l)) {
        StatusDistributionBar(stats, Modifier.widthIn(max = VOCABULARY_BAR_WIDTH).weight(1f, fill = false).fillMaxWidth(), scope = "on this page")
        Text(
            trPlural(stats.distinctUnknowns, "{0} unknown word", "{0} unknown words"),
            style = MaterialTheme.typography.bodyMedium,
            color = colors.onSurfaceVariant,
            modifier = Modifier.testTag("page-unknown-words"),
        )
    }
}

@Composable
private fun ReadingFooter(
    state: ReadingUiState,
    viewModel: ReadingViewModel,
    onPracticeAll: (PracticeSetup) -> Unit,
    edgePadding: Dp,
    /** The text to put in a playlist from a phone, whose bar has no room for it; null when this build has no playlist player. */
    playlistBookId: Long?,
    onNewPlaylist: () -> Unit,
    onAddedToPlaylist: (String) -> Unit,
) {
    val colors = MaterialTheme.colorScheme
    val compact = LocalWindowWidth.current.isCompact
    val uriHandler = LocalUriHandler.current
    val last = state.isLastPage
    // At the end of a book: how many words being learned it holds, page by page, to practise them all.
    var bookWords by remember { mutableStateOf(0) }
    LaunchedEffect(last, state.items) { bookWords = if (last && state.lesson == null) viewModel.bookPracticeCount() else 0 }
    var settingUp by remember { mutableStateOf<PracticeSource?>(null) }
    settingUp?.let { source ->
        PracticeSetupDialog(source, onStart = { setup -> settingUp = null; onPracticeAll(setup) }, onDismiss = { settingUp = null })
    }
    // A lesson is one page, finished through its stages: the page's own work is in the stages, the whole text's here.
    val showPracticeAll = last && bookWords > 0 && state.pageCount > 1
    // A lesson's words go to Anki from the Vocabulary page; its end has nothing of its own.
    val showAnki = last && viewModel.canExportToAnki && bookWords > 0 && state.lesson == null
    val showPlaylist = compact && playlistBookId != null && last
    if (!showPracticeAll && !showAnki && !showPlaylist && state.book?.sourceUri.isNullOrBlank()) return
    Column(Modifier.fillMaxWidth().padding(top = AppSpacing.xxxl), verticalArrangement = Arrangement.spacedBy(AppSpacing.xxxl)) {
        val source = state.book?.sourceUri
        if (!source.isNullOrBlank()) {
            SourceChip(source) { uriHandler.openUri(source) }
        }
        if (!showPracticeAll && !showAnki && !showPlaylist) return@Column
        // Reaches the page's edges, below the text, a line above it.
        val strip = Modifier.bleed(edgePadding).drawBehind { drawLine(colors.outlineVariant, Offset.Zero, Offset(size.width, 0f), 1.dp.toPx()) }
            .padding(horizontal = edgePadding, vertical = if (compact) AppSpacing.l else AppSpacing.xl)
        Row(strip.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.m)) {
            Spacer(Modifier.weight(1f))
            if (showPracticeAll) {
                FooterCircle(
                    if (state.news) tr("Practise the article's words") else tr("Practise the book's words"),
                    if (state.news) AppIcons.Newspaper else AppIcons.MenuBook,
                    FooterCircleStyle.Outlined,
                    Modifier.testTag("practice-all"),
                ) { state.book?.let { settingUp = PracticeSource.Book(it.id) } }
            }
            if (showPlaylist) {
                AddToPlaylistButton(playlistBookId!!, FOOTER_CONTROL_SIZE, onCreate = onNewPlaylist, onAdded = onAddedToPlaylist, iconSize = AppSizes.iconLarge)
            }
            if (showAnki) {
                val progress = state.ankiProgress
                FooterCircle(
                    if (progress == null || progress.done.isEmpty()) tr("Export to Anki") else ankiLabel(progress.done, progress.sending),
                    AppIcons.Download,
                    FooterCircleStyle.Outlined,
                    Modifier.testTag("export-to-anki"),
                    busy = progress != null,
                    onClick = viewModel::exportToAnki,
                )
            }
        }
    }
}

/** Widens the content by [horizontal] on each side, into its parent's padding. */
private fun Modifier.bleed(horizontal: Dp) = layout { measurable, constraints ->
    val extra = horizontal.roundToPx()
    val width = constraints.maxWidth + 2 * extra
    val placeable = measurable.measure(constraints.copy(minWidth = width, maxWidth = width))
    layout(constraints.maxWidth, placeable.height) { placeable.place(-extra, 0) }
}

private enum class FooterCircleStyle { Outlined, Filled }

/** A round footer button, its label shown as a tooltip and read out by screen readers; [badge] counts what it acts on. */
@Composable
private fun FooterCircle(label: String, icon: ImageVector, style: FooterCircleStyle, modifier: Modifier = Modifier, badge: Int = 0, busy: Boolean = false, onClick: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    val (background, tint) = when (style) {
        FooterCircleStyle.Outlined -> colors.surface to colors.primary
        FooterCircleStyle.Filled -> colors.primary to colors.onPrimary
    }
    AppTooltip(label, modifier) {
        Box {
            Box(
                Modifier.size(FOOTER_CONTROL_SIZE).shadow(AppElevation.raised, AppShapes.circle).clip(AppShapes.circle).background(background)
                    .then(if (style == FooterCircleStyle.Outlined) Modifier.border(AppBorders.selected(colors.primary), AppShapes.circle) else Modifier)
                    .clickable(onClick = onClick)
                    .semantics { contentDescription = label },
                contentAlignment = Alignment.Center,
            ) {
                // Busy, a spinner stands for the icon until the work is done.
                if (busy) AppSpinner(Modifier.size(AppSizes.iconLarge), size = SpinnerSize.Small, color = tint)
                else Icon(icon, contentDescription = null, tint = tint, modifier = Modifier.size(AppSizes.iconLarge))
            }
            if (badge > 0) CountBadge(badge, Modifier.align(Alignment.TopEnd).testTag("footer-badge").offset(x = AppSpacing.xs, y = -AppSpacing.xs), emphasis = BadgeEmphasis.Solid)
        }
    }
}

@Composable
private fun SourceChip(url: String, onClick: () -> Unit) {
    val colors = MaterialTheme.colorScheme
    val host = url.substringAfter("://").substringBefore("/").removePrefix("www.")
    Row(
        Modifier.clip(AppShapes.panel).border(AppBorders.hairline(), AppShapes.panel).clickable(onClick = onClick)
            .padding(horizontal = AppSpacing.m, vertical = AppSpacing.s),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(AppSpacing.s),
    ) {
        IconTile(AppIcons.Link, size = 32)
        Text(tr("Read the full story"), style = AppText.emphasis, color = colors.primary)
        AppVerticalDivider(Modifier.height(SOURCE_DIVIDER_HEIGHT))
        Text(host, style = MaterialTheme.typography.bodyMedium, color = colors.onSurfaceVariant)
        Icon(AppIcons.OpenInNew, contentDescription = tr("Open source"), tint = colors.onSurfaceVariant, modifier = Modifier.size(AppSizes.iconSmall))
    }
}

@Composable
private fun PanelContent(
    state: ReadingUiState,
    viewModel: ReadingViewModel,
    onNavigate: (Route) -> Unit,
    onForm: (TermFormViewModel?) -> Unit,
) {
    when (val panel = state.panel) {
        ReadingPanel.None -> Unit
        is ReadingPanel.EditTerm -> EmbeddedTermForm(TermFormKey.ById(panel.termId, panel.sentence), "edit-${panel.termId}-${panel.version}", viewModel, onNavigate, onForm)
        is ReadingPanel.NewTerm -> EmbeddedTermForm(TermFormKey.ByText(panel.languageId, panel.text, panel.sentence), "new-${panel.languageId}-${panel.text}", viewModel, onNavigate, onForm)
        is ReadingPanel.BulkEdit -> Column(Modifier.padding(AppSpacing.m)) {
            SideEffect { onForm(null) }
            Text(trPlural(panel.termIds.size, "Updating {0} term", "Updating {0} terms"), style = MaterialTheme.typography.titleMedium)
            BulkEditDialog(count = panel.termIds.size, onApply = viewModel::applyBulkUpdate, onDismiss = viewModel::closePanel)
        }
    }
}

@Composable
private fun EmbeddedTermForm(
    key: TermFormKey,
    keyString: String,
    viewModel: ReadingViewModel,
    onNavigate: (Route) -> Unit,
    onForm: (TermFormViewModel?) -> Unit,
) {
    // Each opening gets a new form, since a form may have moved on to a looked-up word.
    val opening = remember(keyString) { Random.nextLong() }
    val formViewModel = koinViewModel<TermFormViewModel>(key = "reading-term-$keyString-$opening") { parametersOf(key) }
    DisposableEffect(formViewModel) {
        onForm(formViewModel)
        onDispose { onForm(null) }
    }
    CollectEvents(formViewModel.events) { event ->
        when (event) {
            is TermFormEvent.Saved -> if (event.keepOpen) viewModel.onTermChanged() else viewModel.onTermFormDone()
            TermFormEvent.Deleted -> viewModel.onTermFormDone()
            is TermFormEvent.OpenParent -> viewModel.openParentTerm(event.languageId, event.text)
            is TermFormEvent.OpenTerm -> viewModel.openTermFromExample(event.languageId, event.text, event.sentence)
        }
    }
    Column(Modifier.fillMaxSize()) {
        TermFormPanel(
            viewModel = formViewModel,
            modifier = Modifier.weight(1f),
            embedded = true,
            onClose = { formViewModel.flush(); viewModel.closePanel() },
            onDuplicateClick = { onNavigate(Route.EditTerm(it)) },
            onOpenExamples = { languageId, text -> onNavigate(Route.Examples(languageId, text)) },
            onManageDictionaries = { languageId -> onNavigate(Route.ManageDictionaries(languageId)) },
        )
    }
}

/** The stages where the learner says the text: reverse translation, questions and retelling, with no player to read it for them. */
private val SPOKEN_STAGES = setOf(ReadingStage.REVERSE, ReadingStage.QUESTIONS, ReadingStage.RETELL)
