package com.idiomiko.feature.playlists

import com.idiomiko.core.ui.components.rememberTextPicture
import androidx.compose.ui.layout.ContentScale
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.idiomiko.core.domain.playlists.PlaybackProblem
import com.idiomiko.core.domain.playlists.PlayerStatus
import com.idiomiko.core.domain.playlists.RepeatMode
import com.idiomiko.core.ui.components.AppDialogSurface
import com.idiomiko.core.ui.components.AppDivider
import com.idiomiko.core.ui.components.AppIconButton
import com.idiomiko.core.ui.components.AppIcons
import com.idiomiko.core.ui.components.AppSlider
import com.idiomiko.core.ui.components.AppTooltip
import com.idiomiko.core.ui.components.BarSurface
import com.idiomiko.core.ui.components.IconButtonSize
import com.idiomiko.core.ui.components.IconButtonStyle
import com.idiomiko.core.ui.components.IconTile
import com.idiomiko.core.ui.components.LocalWindowWidth
import com.idiomiko.core.ui.components.PrimaryButton
import com.idiomiko.core.ui.components.QuietButton
import com.idiomiko.core.ui.components.SecondaryButton
import com.idiomiko.core.ui.components.SelectMenu
import com.idiomiko.core.ui.i18n.tr
import com.idiomiko.core.ui.navigation.Route
import com.idiomiko.core.ui.theme.AppAccents
import com.idiomiko.core.ui.theme.AppAlpha
import com.idiomiko.core.ui.theme.AppShapes
import com.idiomiko.core.ui.theme.AppSpacing
import com.idiomiko.core.ui.theme.AppText
import org.koin.compose.viewmodel.koinViewModel

/**
 * The bar the app shows while a playlist is loaded, whatever screen is open: the text and the
 * playlist, which open the player (on the player they open nothing, its card leading to the text), the controls, the
 * place in the text and the speed, and a close button at its end that stops the player until a
 * playlist is played again.
 * A phone shows a small one with play and next, which opens the player; [onPlayerScreen] leaves it
 * out there, as the player screen has the controls itself.
 */
@Composable
fun PlayerBar(onNavigate: (Route) -> Unit, onPlayerScreen: Boolean, viewModel: PlayerViewModel = koinViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    if (!state.player.isLoaded) return
    val compact = LocalWindowWidth.current.isCompact
    if (compact && onPlayerScreen) return
    BarSurface(raised = true, modifier = Modifier.testTag("player-bar")) {
        Column {
            AppDivider()
            if (compact) MiniBar(state, viewModel, onOpen = { onNavigate(Route.Player) })
            else WideBar(state, viewModel, onNavigate, onPlayerScreen)
        }
    }
}

/** The text and its playlist, opening the player, which its headphones show. */
@Composable
private fun NowPlayingTitle(state: PlayerUiState, modifier: Modifier, onOpen: () -> Unit) {
    // The tooltip does not pass a weight on, so the box carries it.
    Box(modifier) { AppTooltip(tr("Open the player")) { NowPlayingTitleRow(state, Modifier.fillMaxWidth(), AppIcons.Headphones, onOpen) } }
}

/** The text and its playlist; [onOpen] null leaves it a label, as on the player itself. */
@Composable
private fun NowPlayingTitleRow(state: PlayerUiState, modifier: Modifier, icon: ImageVector, onOpen: (() -> Unit)?) {
    val colors = MaterialTheme.colorScheme
    val p = state.player
    Row(
        modifier.clip(AppShapes.control).then(if (onOpen != null) Modifier.clickable(onClick = onOpen) else Modifier).padding(AppSpacing.xs),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(AppSpacing.m),
    ) {
        val picture = p.item?.let { rememberTextPicture(it.bookId) }
        if (picture != null) Image(picture, contentDescription = null, modifier = Modifier.size(TILE.dp).clip(AppShapes.panel), contentScale = ContentScale.Crop)
        else IconTile(icon, size = TILE)
        Column(Modifier.weight(1f)) {
            Text(p.item?.title.orEmpty(), style = AppText.label, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Text(p.playlist?.name.orEmpty(), style = MaterialTheme.typography.bodySmall, color = colors.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
    }
}

@Composable
private fun MiniBar(state: PlayerUiState, viewModel: PlayerViewModel, onOpen: () -> Unit) {
    val p = state.player
    Row(Modifier.fillMaxWidth().padding(horizontal = AppSpacing.m, vertical = AppSpacing.s), verticalAlignment = Alignment.CenterVertically) {
        NowPlayingTitle(state, Modifier.weight(1f).testTag("open-player"), onOpen)
        PlayPauseButton(state, viewModel, IconButtonSize.Regular)
        Tip(tr("Next text")) { AppIconButton(AppIcons.SkipNext, contentDescription = it, onClick = viewModel.player::next, enabled = p.hasNext) }
        CloseButton(viewModel)
    }
}

@Composable
private fun WideBar(state: PlayerUiState, viewModel: PlayerViewModel, onNavigate: (Route) -> Unit, onPlayerScreen: Boolean) {
    Row(
        Modifier.fillMaxWidth().padding(horizontal = AppSpacing.l, vertical = AppSpacing.s),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(AppSpacing.l),
    ) {
        // The text opens the player; on the player it is only a label, the card's Go to source leading to the text.
        if (onPlayerScreen) {
            NowPlayingTitleRow(state, Modifier.weight(1f).testTag("now-playing-title"), AppIcons.Description, onOpen = null)
        } else {
            NowPlayingTitle(state, Modifier.weight(1f).testTag("open-player"), onOpen = { onNavigate(Route.Player) })
        }
        // The player shows the place in the text on its own card, so the bar leaves its seek bar out there.
        PlayerControls(state, viewModel, Modifier.weight(2.2f), wide = true, showSeek = !onPlayerScreen)
        // Closed on the player itself, nothing would be left to show there: the playlists take its place.
        CloseButton(viewModel, onClosed = { if (onPlayerScreen) onNavigate(Route.Playlists) })
    }
}

/** Stops the player, keeping where listening got to; the bar, and the system's controls, go with it. */
@Composable
private fun CloseButton(viewModel: PlayerViewModel, onClosed: () -> Unit = {}) {
    val label = tr("Close player")
    AppTooltip(label) {
        AppIconButton(Icons.Default.Close, contentDescription = label, onClick = { viewModel.player.stop(); onClosed() }, style = IconButtonStyle.Outlined, shape = AppShapes.circle, modifier = Modifier.testTag("close-player"))
    }
}

/**
 * Shuffle, previous, play or pause, next and repeat, then the place in the text with its seek bar
 * and the speed; on one row when [wide], else the buttons above the seek bar. Without [showSeek] a wide
 * row has the buttons in its middle and the speed at its end, a narrow one [leading] first.
 */
@Composable
internal fun PlayerControls(
    state: PlayerUiState,
    viewModel: PlayerViewModel,
    modifier: Modifier = Modifier,
    wide: Boolean = false,
    showSeek: Boolean = true,
    leading: @Composable () -> Unit = {},
) {
    val colors = MaterialTheme.colorScheme
    val p = state.player
    val player = viewModel.player
    // Shuffle and repeat when off: a light grey, well apart from their blue when on.
    val off = colors.outline.copy(alpha = AppAlpha.half)
    val buttons: @Composable () -> Unit = {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.s)) {
            Tip(if (p.shuffle) tr("Shuffle on") else tr("Shuffle off")) {
                AppIconButton(AppIcons.Shuffle, contentDescription = it, onClick = { player.setShuffle(!p.shuffle) }, selected = p.shuffle, tint = if (p.shuffle) colors.primary else off, modifier = Modifier.testTag("shuffle"))
            }
            Tip(tr("Previous text")) { AppIconButton(AppIcons.SkipPrevious, contentDescription = it, onClick = player::previous, tint = colors.primary, modifier = Modifier.testTag("bar-previous")) }
            PlayPauseButton(state, viewModel, IconButtonSize.Large)
            Tip(tr("Next text")) { AppIconButton(AppIcons.SkipNext, contentDescription = it, onClick = player::next, enabled = p.hasNext, tint = colors.primary, modifier = Modifier.testTag("bar-next")) }
            val repeat = when (p.repeat) {
                RepeatMode.OFF -> tr("Repeat off")
                RepeatMode.ALL -> tr("Repeat the playlist")
                RepeatMode.ONE -> tr("Repeat the text")
            }
            Tip(repeat) {
                AppIconButton(
                    if (p.repeat == RepeatMode.ONE) AppIcons.RepeatOne else AppIcons.Repeat,
                    contentDescription = it,
                    onClick = viewModel::cycleRepeat,
                    selected = p.repeat != RepeatMode.OFF,
                    tint = if (p.repeat != RepeatMode.OFF) colors.primary else off,
                    modifier = Modifier.testTag("repeat"),
                )
            }
        }
    }
    val speed: @Composable () -> Unit = {
        AppTooltip(tr("Playback speed")) {
            SelectMenu(
                PlayerViewModel.SPEEDS,
                PlayerViewModel.SPEEDS.minByOrNull { kotlin.math.abs(it - state.speed) },
                onSelect = player::setSpeed,
                optionLabel = ::speedLabel,
                buttonModifier = Modifier.testTag("speed"),
            )
        }
    }
    val seek: @Composable (Modifier) -> Unit = { m ->
        var dragging by remember { mutableStateOf<Float?>(null) }
        Row(m, verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.s)) {
            Text(clockTime(state.elapsed), style = MaterialTheme.typography.bodySmall, color = colors.onSurfaceVariant)
            Box(Modifier.weight(1f)) {
                AppTooltip(tr("Position in the text")) {
                    AppSlider(
                        value = dragging ?: p.textProgress,
                        onValueChange = { dragging = it },
                        valueRange = 0f..1f,
                        onValueChangeFinished = { dragging?.let(player::seek); dragging = null },
                        modifier = Modifier.fillMaxWidth().testTag("seek"),
                    )
                }
            }
            Text(clockTime(state.total), style = MaterialTheme.typography.bodySmall, color = colors.onSurfaceVariant)
            speed()
        }
    }
    if (wide && !showSeek) {
        Row(modifier, verticalAlignment = Alignment.CenterVertically) {
            Spacer(Modifier.weight(1f))
            buttons()
            Spacer(Modifier.weight(1f))
            speed()
        }
    } else if (wide) {
        Row(modifier, verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.xl)) {
            buttons()
            seek(Modifier.weight(1f))
        }
    } else if (!showSeek) {
        // A phone's player: [leading], the buttons in the middle and the speed on one row.
        Row(modifier, verticalAlignment = Alignment.CenterVertically) {
            leading()
            Spacer(Modifier.weight(1f))
            buttons()
            Spacer(Modifier.weight(1f))
            speed()
        }
    } else {
        Column(modifier, horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(AppSpacing.s)) {
            buttons()
            seek(Modifier.fillMaxWidth())
        }
    }
}

/** "1×", "1.25×". */
internal fun speedLabel(speed: Float): String {
    val text = if (speed == speed.toInt().toFloat()) speed.toInt().toString() else speed.toString().trimEnd('0')
    return "$text×"
}

@Composable
private fun PlayPauseButton(state: PlayerUiState, viewModel: PlayerViewModel, size: IconButtonSize) {
    val p = state.player
    val complete = p.status == PlayerStatus.COMPLETE
    val label = when {
        complete -> tr("Play again")
        p.isPlaying -> tr("Pause")
        else -> tr("Play")
    }
    Tip(label) {
        AppIconButton(
            when {
                complete -> AppIcons.Replay
                p.isPlaying -> AppIcons.Pause
                else -> AppIcons.PlayArrow
            },
            contentDescription = it,
            onClick = viewModel.player::toggle,
            size = size,
            style = IconButtonStyle.Filled,
            loading = p.status == PlayerStatus.LOADING,
            modifier = Modifier.testTag("play-pause"),
        )
    }
}

/** A control with its [label] as both its tooltip and what a screen reader says. */
@Composable
private fun Tip(label: String, control: @Composable (String) -> Unit) {
    AppTooltip(label) { control(label) }
}

/**
 * Says the text cannot be played, why, and what can be done: with no voice, download one (through
 * the language's downloads, [onDownloadVoice]), use the system's voice or skip the text; with no
 * words to read, take it out of the playlist or skip it; a text deleted from the library is only
 * told, as listening has gone on without it.
 */
@Composable
fun PlaybackProblemDialog(onDownloadVoice: (languageId: Long) -> Unit, viewModel: PlayerViewModel = koinViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val p = state.player
    val problem = p.problem ?: return
    val player = viewModel.player
    ProblemDialog(
        problem,
        title = p.item?.title.orEmpty(),
        place = tr("Text {0} of {1}", p.queueIndex + 1, p.order.size),
        onDownload = {
            player.dismissProblem()
            if (problem is PlaybackProblem.NoVoice) onDownloadVoice(problem.languageId)
        },
        onSystemVoice = player::useSystemVoice,
        onSkip = player::skip,
        onDismiss = player::dismissProblem,
        onRemove = player::removeCurrent,
    )
}

@Composable
internal fun ProblemDialog(
    problem: PlaybackProblem,
    title: String,
    place: String,
    onDownload: () -> Unit,
    onSystemVoice: () -> Unit,
    onSkip: () -> Unit,
    onDismiss: () -> Unit,
    onRemove: () -> Unit = {},
) {
    val colors = MaterialTheme.colorScheme
    val compact = LocalWindowWidth.current.isCompact
    AppDialogSurface(onDismissRequest = onDismiss, maxWidth = DIALOG_WIDTH, fullScreenOnPhone = false) {
        Box(Modifier.testTag("playback-problem")) {
            AppIconButton(Icons.Default.Close, contentDescription = tr("Close"), onClick = onDismiss, modifier = Modifier.align(Alignment.TopEnd).padding(AppSpacing.m))
            Column(Modifier.fillMaxWidth().padding(AppSpacing.xxl), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(AppSpacing.m)) {
                Box(Modifier.size(WARNING_CIRCLE).clip(AppShapes.circle).background(AppAccents.orange.copy(alpha = AppAlpha.soft)), contentAlignment = Alignment.Center) {
                    Icon(Icons.Default.Warning, contentDescription = null, tint = AppAccents.orange, modifier = Modifier.size(WARNING_ICON))
                }
                Text(if (problem is PlaybackProblem.TextGone) tr("Text no longer available") else tr("Can't play this text"), style = AppText.screenTitle, textAlign = TextAlign.Center)
                Text(problemMessage(problem), style = MaterialTheme.typography.bodyLarge, color = colors.onSurfaceVariant, textAlign = TextAlign.Center)
                // The text in question: the one that cannot be played; a deleted one is named in the message.
                if (problem !is PlaybackProblem.TextGone) Row(
                    Modifier.fillMaxWidth().clip(AppShapes.card).background(colors.surfaceContainerLow).padding(AppSpacing.l),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(AppSpacing.l),
                ) {
                    IconTile(AppIcons.Description, size = TILE)
                    Column(Modifier.weight(1f)) {
                        Text(title, style = MaterialTheme.typography.bodyLarge, maxLines = 2, overflow = TextOverflow.Ellipsis)
                        Text(place, style = MaterialTheme.typography.bodyMedium, color = colors.onSurfaceVariant)
                    }
                }
                val actions: List<@Composable (Modifier) -> Unit> = when (problem) {
                    is PlaybackProblem.NoVoice -> if (!problem.systemVoice) listOf(
                        { m -> QuietButton(tr("Skip text"), onClick = onSkip, modifier = m.widthIn(min = SKIP_WIDTH).testTag("skip-text")) },
                    ) else listOf(
                        { m -> PrimaryButton(tr("Download voice"), onClick = onDownload, modifier = m.testTag("download-voice")) },
                        { m -> SecondaryButton(tr("Use system voice"), onClick = onSystemVoice, modifier = m.testTag("system-voice")) },
                        { m -> QuietButton(tr("Skip text"), onClick = onSkip, modifier = m.widthIn(min = SKIP_WIDTH).testTag("skip-text")) },
                    )
                    is PlaybackProblem.NoText -> listOf(
                        { m -> PrimaryButton(tr("Remove from playlist"), onClick = onRemove, modifier = m.testTag("remove-text")) },
                        { m -> QuietButton(tr("Skip text"), onClick = onSkip, modifier = m.widthIn(min = SKIP_WIDTH).testTag("skip-text")) },
                    )
                    is PlaybackProblem.TextGone -> listOf(
                        { m -> PrimaryButton(tr("OK"), onClick = onDismiss, modifier = m.testTag("text-gone-ok")) },
                    )
                }
                if (compact) {
                    actions.forEach { it(Modifier.fillMaxWidth()) }
                } else {
                    Row(horizontalArrangement = Arrangement.spacedBy(AppSpacing.m), verticalAlignment = Alignment.CenterVertically) {
                        actions.forEach { it(Modifier) }
                    }
                }
            }
        }
    }
}

private const val TILE = 40
private val DIALOG_WIDTH = 640.dp
private val WARNING_CIRCLE = 88.dp
private val WARNING_ICON = 44.dp
private val SKIP_WIDTH = 120.dp
