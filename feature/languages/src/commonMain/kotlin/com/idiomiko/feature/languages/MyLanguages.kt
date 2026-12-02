package com.idiomiko.feature.languages

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.idiomiko.core.ui.components.AppDialog
import com.idiomiko.core.ui.components.AppDivider
import com.idiomiko.core.ui.components.AppSpinner
import com.idiomiko.core.ui.components.SpinnerSize
import com.idiomiko.core.ui.components.ButtonSize
import com.idiomiko.core.ui.components.ButtonTone
import com.idiomiko.core.ui.components.LanguageFlag
import com.idiomiko.core.ui.components.LanguageChoice
import com.idiomiko.core.ui.components.LearningLanguageState
import com.idiomiko.core.ui.components.QuietButton
import com.idiomiko.core.ui.i18n.formatCount
import com.idiomiko.core.ui.i18n.tr
import com.idiomiko.core.ui.i18n.trPlural
import com.idiomiko.core.ui.theme.AppAlpha
import com.idiomiko.core.ui.theme.AppBorders
import com.idiomiko.core.ui.theme.AppShapes
import com.idiomiko.core.ui.theme.AppSpacing
import com.idiomiko.core.ui.theme.AppText

/**
 * The languages being learned, the current one first, each with the words known in it, a way to
 * learn it now ([onLearn]) when it is not the current one, and a way to remove it with all its data.
 */
@Composable
internal fun MyLanguagesCard(
    learning: LearningLanguageState,
    onRemove: (Long, String) -> Unit,
    modifier: Modifier = Modifier,
    removing: List<String> = emptyList(),
    onLearn: (LanguageChoice) -> Unit = learning::select,
) {
    val colors = MaterialTheme.colorScheme
    Column(
        modifier.clip(AppShapes.card).background(colors.surface).border(AppBorders.hairline(colors.outlineVariant), AppShapes.card).padding(AppSpacing.l).testTag("my-languages"),
    ) {
        Text(tr("I'm learning"), Modifier.padding(bottom = AppSpacing.m), style = AppText.sectionTitle)
        // The language learned now comes first, the others after it by name.
        val mine = learning.myChoices.sortedByDescending { it.id == learning.currentId }
        mine.forEachIndexed { index, choice ->
            Row(Modifier.fillMaxWidth().padding(vertical = AppSpacing.s), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.l)) {
                LanguageFlag(choice.label, 26.dp)
                Column(Modifier.weight(1f)) {
                    Text(tr(choice.label), style = AppText.emphasis, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    val words = learning.wordsKnown(choice.id)
                    val note = listOfNotNull(
                        words?.let { trPlural(it, "{0} word", "{0} words", formatCount(it)) },
                        tr("Learning now").takeIf { choice == learning.current },
                    ).joinToString(" · ")
                    if (note.isNotEmpty()) Text(note, style = MaterialTheme.typography.bodySmall, color = colors.onSurfaceVariant)
                }
                if (choice != learning.current) {
                    QuietButton(tr("Learn"), onClick = { onLearn(choice) }, size = ButtonSize.Compact, modifier = Modifier.testTag("learn-" + choice.tag))
                }
                QuietButton(tr("Remove"), onClick = { onRemove(choice.id, choice.name) }, tone = ButtonTone.Danger, size = ButtonSize.Compact, modifier = Modifier.testTag("remove-" + choice.tag))
            }
            if (index < mine.lastIndex) AppDivider(color = colors.outlineVariant.copy(alpha = AppAlpha.muted))
        }
        // A language goes from the list as its removal starts; its files go on being deleted in the background.
        removing.forEach { name ->
            Row(Modifier.fillMaxWidth().padding(vertical = AppSpacing.s).testTag("removing-language"), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.m)) {
                AppSpinner(size = SpinnerSize.Small)
                Text(tr("Removing {0}…", tr(name)), style = MaterialTheme.typography.bodyMedium, color = colors.onSurfaceVariant)
            }
        }
    }
}

/** Asks before a language goes, saying what goes with it; nothing is counted, so it can be confirmed at once. */
@Composable
internal fun RemoveLanguageDialog(prompt: LanguagesViewModel.RemovalPrompt, onConfirm: () -> Unit, onDismiss: () -> Unit) {
    val name = tr(prompt.name)
    val text = tr("Everything you have in {0} is deleted: texts, saved words, progress, flashcards and downloads. This cannot be undone.", name)
    AppDialog(
        onDismissRequest = onDismiss,
        modifier = Modifier.testTag("remove-language-dialog"),
        title = { Text(tr("Remove {0}?", name)) },
        text = { Text(text) },
        confirmButton = { QuietButton(tr("Remove"), onClick = onConfirm, tone = ButtonTone.Danger, modifier = Modifier.testTag("confirm-remove")) },
        dismissButton = { QuietButton(tr("Cancel"), onClick = onDismiss) },
    )
}
