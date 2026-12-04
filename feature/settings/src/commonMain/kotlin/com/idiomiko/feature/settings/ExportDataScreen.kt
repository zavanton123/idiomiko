package com.idiomiko.feature.settings

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.testTag
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import co.touchlab.kermit.Logger
import com.idiomiko.core.domain.export.ExportProgress
import com.idiomiko.core.domain.export.ReadableExportRepository
import com.idiomiko.core.ui.components.AppCard
import com.idiomiko.core.ui.components.AppIcons
import com.idiomiko.core.ui.components.AppProgressBar
import com.idiomiko.core.ui.components.AppTopBar
import com.idiomiko.core.ui.components.ButtonSize
import com.idiomiko.core.ui.components.IconTile
import com.idiomiko.core.ui.components.InfoBanner
import com.idiomiko.core.ui.components.LocalWindowWidth
import com.idiomiko.core.ui.components.NavSection
import com.idiomiko.core.ui.components.PageColumn
import com.idiomiko.core.ui.components.PrimaryButton
import com.idiomiko.core.ui.components.ScreenHeader
import com.idiomiko.core.ui.components.ScrollColumn
import com.idiomiko.core.ui.components.SettingsPane
import com.idiomiko.core.ui.components.SettingsSection
import com.idiomiko.core.ui.components.ToastHost
import com.idiomiko.core.ui.components.rememberToastState
import com.idiomiko.core.ui.i18n.tr
import com.idiomiko.core.ui.navigation.Route
import com.idiomiko.core.ui.theme.AppSpacing
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.withContext
import com.idiomiko.core.domain.export.BufferedByteSink
import com.idiomiko.core.ui.components.SecondaryButton
import com.idiomiko.core.ui.files.SaveTarget
import com.idiomiko.core.ui.files.openSaveTarget
import org.koin.compose.koinInject
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class ExportDataState(
    /** The save dialog is open, before the export starts. */
    val choosing: Boolean = false,
    val working: Boolean = false,
    /** The Anki deck being made, while one is. */
    val progress: ExportProgress? = null,
    /** How the last export ended, for the app to tell wherever the user is; null once told. */
    val notice: ExportNotice? = null,
    val error: String? = null,
) {
    val busy: Boolean get() = choosing || working
}

/** How an export ended: [failed] ones offer to open the page, which says why. */
data class ExportNotice(val text: String, val failed: Boolean = false)

/**
 * The export at work, for the whole app rather than for the page: going to another page neither cancels it
 * nor hides it, and coming back shows how far it is. It asks where to save first and writes the file as it is made,
 * so that the export never has to fit in memory. Only one runs at a time, and [cancel] stops it and removes the file.
 */
class ExportDataRunner(
    private val readable: ReadableExportRepository,
    private val scope: CoroutineScope = CoroutineScope(SupervisorJob() + Dispatchers.Default),
    private val openTarget: suspend (baseName: String) -> SaveTarget? = { openSaveTarget(it, "zip") },
) {
    private val _state = MutableStateFlow(ExportDataState())
    val state: StateFlow<ExportDataState> = _state.asStateFlow()
    private var job: Job? = null

    /** Asks where to save the export, then makes it there in the background. Called where dialogs can open. */
    suspend fun start() {
        var asked = false
        _state.update { if (it.busy) it else it.copy(choosing = true, error = null).also { asked = true } }
        if (!asked) return
        val target = try {
            openTarget(readable.fileName())
        } finally {
            _state.update { it.copy(choosing = false) }
        }
        if (target == null) return
        _state.update { it.copy(working = true, progress = null) }
        job = scope.launch {
            try {
                val buffered = BufferedByteSink(target)
                readable.write(buffered) { progress -> _state.update { it.copy(progress = progress) } }
                buffered.flush()
                target.close()
                _state.update { it.copy(working = false, progress = null, notice = ExportNotice(tr("Data exported"))) }
            } catch (e: CancellationException) {
                withContext(NonCancellable) { target.discard() }
                _state.update { it.copy(working = false, progress = null, notice = ExportNotice(tr("Export cancelled"))) }
                throw e
            } catch (e: Exception) {
                Logger.w(e) { "Export failed" }
                withContext(NonCancellable) { target.discard() }
                val error = tr("Could not export your data: {0}", e.message ?: e::class.simpleName.orEmpty())
                _state.update { it.copy(working = false, progress = null, error = error, notice = ExportNotice(error, failed = true)) }
            }
        }
    }

    /** Stops the export at work; the part already written is removed. */
    fun cancel() {
        job?.cancel()
    }

    fun noticeSeen() = _state.update { it.copy(notice = null) }
}

class ExportDataViewModel(private val runner: ExportDataRunner) : ViewModel() {
    val state: StateFlow<ExportDataState> = runner.state

    fun export() {
        viewModelScope.launch { runner.start() }
    }

    fun cancel() = runner.cancel()
}

/**
 * Tells how an export ended, as a snackbar over whatever page is open, since the user may have left the page
 * meanwhile; a failed one offers to open the page. Placed once, at the root of the app.
 */
@Composable
fun ExportDataNotice(onOpen: () -> Unit) {
    val runner = koinInject<ExportDataRunner>()
    val state by runner.state.collectAsStateWithLifecycle()
    val toast = rememberToastState()
    LaunchedEffect(state.notice) {
        val notice = state.notice ?: return@LaunchedEffect
        if (notice.failed) toast.show(notice.text, tr("Open"), onOpen) else toast.show(notice.text)
        runner.noticeSeen()
    }
    ToastHost(toast)
}

/** What the export holds: the icon, the kind of file, and what is in it. */
private val CONTENTS = listOf(
    Triple(AppIcons.TableChart, "Spreadsheets (CSV)", "Your words, flashcards, reviews, daily activity, course progress and playlists. They open in LibreOffice, Google Sheets, Numbers or Excel."),
    Triple(AppIcons.Flashcards, "Anki deck", "Your flashcards with audio, each card's progress and every review, ready to import into Anki."),
    Triple(AppIcons.Description, "Notes (Markdown)", "Every course, book and video transcript on this device, read or not. They open in any text editor, or as a vault in Obsidian."),
    Triple(AppIcons.Explore, "A page for your browser", "\"Open me.html\" shows all of it: search your words, read your texts, see your progress. It works offline."),
)

/** Saves all the user's data as files that open without Idiomiko; one folder per language, in a zip. */
@Composable
fun ExportDataScreen(onNavigate: (Route) -> Unit, onBack: () -> Unit, viewModel: ExportDataViewModel) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    if (LocalWindowWidth.current.isCompact) {
        Scaffold(
            topBar = { AppTopBar(title = tr("Export my data"), onNavigate = onNavigate, onBack = onBack, section = NavSection.SETTINGS) },
            containerColor = MaterialTheme.colorScheme.surfaceContainerLow,
        ) { padding ->
            ScrollColumn(
                Modifier.padding(padding).fillMaxWidth(),
                contentModifier = Modifier.padding(horizontal = AppSpacing.l, vertical = AppSpacing.m),
                verticalArrangement = Arrangement.spacedBy(AppSpacing.l),
            ) {
                AppCard { ExportCardContent(state, viewModel, compact = true) }
            }
        }
    } else Scaffold(
        topBar = { AppTopBar(title = "Idiomiko", onNavigate = onNavigate, section = NavSection.SETTINGS) },
        containerColor = MaterialTheme.colorScheme.surfaceContainerLow,
    ) { padding ->
        SettingsPane(SettingsSection.EXPORT_DATA, padding, onNavigate) { inner ->
            PageColumn(inner) {
                ScreenHeader(tr("Export my data"), null, onBackToSettings = onBack)
                AppCard { ExportCardContent(state, viewModel, compact = false) }
            }
        }
    }
}

@Composable
private fun ExportCardContent(state: ExportDataState, viewModel: ExportDataViewModel, compact: Boolean) {
    val colors = MaterialTheme.colorScheme
    Column(verticalArrangement = Arrangement.spacedBy(AppSpacing.l)) {
        for ((icon, title, text) in CONTENTS) ContentRow(icon, tr(title), tr(text))
        Text(
            tr("This copy is for reading and keeping. To move your data to another device, use a backup, which Idiomiko can restore."),
            style = MaterialTheme.typography.bodySmall,
            color = colors.onSurfaceVariant,
        )
        if (state.working) {
            val progress = state.progress
            Column(Modifier.fillMaxWidth()) {
                Text(
                    if (progress == null) tr("Exporting your data") + "…"
                    else tr("Making the Anki deck for {0}: {1} of {2} cards", tr(progress.language), progress.done.toString(), progress.total.toString()),
                    style = MaterialTheme.typography.bodyMedium,
                )
                AppProgressBar(progress?.let { it.done.toFloat() / it.total.coerceAtLeast(1) }, Modifier.padding(top = AppSpacing.s))
            }
        }
        state.error?.let { InfoBanner(it, tint = colors.error, icon = Icons.Default.Warning) }
        val wide = if (compact) Modifier.fillMaxWidth() else Modifier
        if (state.working) {
            SecondaryButton(
                tr("Cancel"),
                onClick = viewModel::cancel,
                modifier = wide.testTag("cancel-export"),
                icon = Icons.Default.Close,
                size = ButtonSize.Large,
            )
        } else {
            PrimaryButton(
                tr("Export my data"),
                onClick = viewModel::export,
                modifier = wide.testTag("export-my-data"),
                icon = AppIcons.Download,
                enabled = !state.busy,
                size = ButtonSize.Large,
            )
        }
    }
}

@Composable
private fun ContentRow(icon: ImageVector, title: String, text: String) {
    Row(Modifier.fillMaxWidth()) {
        IconTile(icon, size = 44)
        Spacer(Modifier.width(AppSpacing.l))
        Column(Modifier.weight(1f)) {
            Text(title, style = MaterialTheme.typography.titleSmall)
            Spacer(Modifier.height(AppSpacing.xxs))
            Text(text, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}
