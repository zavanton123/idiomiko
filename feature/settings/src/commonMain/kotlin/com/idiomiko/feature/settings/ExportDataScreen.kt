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
import com.idiomiko.core.domain.export.ReadableExport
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
import com.idiomiko.core.ui.files.saveBinaryFile
import com.idiomiko.core.ui.i18n.tr
import com.idiomiko.core.ui.navigation.Route
import com.idiomiko.core.ui.theme.AppSpacing
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

data class ExportDataState(
    val working: Boolean = false,
    /** The Anki deck being made, while one is. */
    val progress: ExportProgress? = null,
    /** An export made and not saved yet: it waits for the page, where the user chooses where it goes. */
    val ready: ReadableExport? = null,
    /** Whether the save dialog was opened for [ready] already, so it is not opened again by itself. */
    val offered: Boolean = false,
    /** How the last export went, shown for a moment. */
    val message: String? = null,
    val error: String? = null,
)

/**
 * The export at work, for the whole app rather than for the page: going to another page neither cancels it
 * nor hides it, and coming back shows how far it is. Only one runs at a time.
 */
class ExportDataRunner(
    private val readable: ReadableExportRepository,
    private val scope: CoroutineScope = CoroutineScope(SupervisorJob() + Dispatchers.Default),
    /** Asks where the zip goes and writes it there; false when the user chose not to. */
    private val saveFile: suspend (ReadableExport) -> Boolean = { saveBinaryFile(it.name, "zip", it.bytes) },
) {
    private val _state = MutableStateFlow(ExportDataState())
    val state: StateFlow<ExportDataState> = _state.asStateFlow()

    fun start() {
        var started = false
        _state.update { if (it.working) it else it.copy(working = true, progress = null, ready = null, offered = false, error = null).also { started = true } }
        if (!started) return
        scope.launch {
            try {
                val export = readable.create { progress -> _state.update { it.copy(progress = progress) } }
                _state.update { it.copy(working = false, progress = null, ready = export) }
            } catch (e: CancellationException) {
                _state.update { it.copy(working = false, progress = null) }
                throw e
            } catch (e: Exception) {
                Logger.w(e) { "Export failed" }
                _state.update { it.copy(working = false, progress = null, error = tr("Could not export your data: {0}", e.message ?: e::class.simpleName.orEmpty())) }
            }
        }
    }

    /** Asks where to save the export that is ready; it stays ready when the user closes the dialog. */
    suspend fun save() {
        val export = _state.value.ready ?: return
        _state.update { it.copy(offered = true) }
        if (saveFile(export)) {
            _state.update { if (it.ready === export) it.copy(ready = null, message = tr("Data exported")) else it }
        }
    }

    fun messageSeen() = _state.update { it.copy(message = null) }
}

class ExportDataViewModel(private val runner: ExportDataRunner) : ViewModel() {
    val state: StateFlow<ExportDataState> = runner.state

    fun export() = runner.start()

    fun save() {
        viewModelScope.launch { runner.save() }
    }

    fun messageSeen() = runner.messageSeen()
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
    val toast = rememberToastState()
    LaunchedEffect(state.message) {
        state.message?.let { toast.show(it); viewModel.messageSeen() }
    }
    // An export finished while the page was not shown is offered for saving once the page is back.
    LaunchedEffect(state.ready, state.offered) {
        if (state.ready != null && !state.offered) viewModel.save()
    }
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
    ToastHost(toast)
}

@Composable
private fun ExportCardContent(state: ExportDataState, viewModel: ExportDataViewModel, compact: Boolean) {
    val colors = MaterialTheme.colorScheme
    Column(verticalArrangement = Arrangement.spacedBy(AppSpacing.l)) {
        for ((icon, title, text) in CONTENTS) ContentRow(icon, tr(title), tr(text))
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
        if (state.ready != null) {
            Text(tr("Your export is ready."), style = MaterialTheme.typography.bodyMedium)
            PrimaryButton(
                tr("Save the export"),
                onClick = viewModel::save,
                modifier = wide.testTag("save-export"),
                icon = AppIcons.Download,
                size = ButtonSize.Large,
            )
        } else {
            PrimaryButton(
                tr("Export my data"),
                onClick = viewModel::export,
                modifier = wide.testTag("export-my-data"),
                icon = AppIcons.Download,
                enabled = !state.working,
                size = ButtonSize.Large,
            )
        }
        Text(
            tr("This copy is for reading and keeping. To move your data to another device, use a backup, which Idiomiko can restore."),
            style = MaterialTheme.typography.bodySmall,
            color = colors.onSurfaceVariant,
        )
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
