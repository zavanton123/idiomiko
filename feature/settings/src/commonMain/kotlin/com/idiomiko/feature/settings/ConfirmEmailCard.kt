package com.idiomiko.feature.settings

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Email
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import com.idiomiko.core.ui.components.AppCard
import com.idiomiko.core.ui.components.AppDivider
import com.idiomiko.core.ui.components.AppSpinner
import com.idiomiko.core.ui.components.AppTextField
import com.idiomiko.core.ui.components.ButtonSize
import com.idiomiko.core.ui.components.ButtonTone
import com.idiomiko.core.ui.components.IconTile
import com.idiomiko.core.ui.components.LinkText
import com.idiomiko.core.ui.components.LocalWindowWidth
import com.idiomiko.core.ui.components.PrimaryButton
import com.idiomiko.core.ui.components.QuietButton
import com.idiomiko.core.ui.components.SpinnerSize
import com.idiomiko.core.ui.i18n.tr
import com.idiomiko.core.ui.theme.AppSpacing
import com.idiomiko.core.ui.theme.AppText

/**
 * All an account offers until its email is confirmed: opening the link in the email, on any device, which is
 * noticed here while the page is looked at, or typing the email's code. Signing out and deleting the account
 * are quieter, below the card.
 */
@Composable
internal fun ConfirmEmailCard(state: AccountUiState, actions: AccountViewModel?) {
    var deleting by remember { mutableStateOf(false) }
    val lifecycle = LocalLifecycleOwner.current.lifecycle
    LaunchedEffect(actions, lifecycle) { lifecycle.repeatOnLifecycle(Lifecycle.State.RESUMED) { actions?.awaitConfirmation() } }
    Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(AppSpacing.m)) {
        val padding = if (LocalWindowWidth.current.isCompact) AppSpacing.l else AppSpacing.xxxl
        AppCard(Modifier.widthIn(max = CARD_WIDTH).fillMaxWidth().testTag("confirm-email-card"), padding = PaddingValues(padding)) {
            Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(AppSpacing.xl)) {
                Asked(state.signedIn.orEmpty())
                AppDivider()
                CodeInstead(state, actions)
                AppDivider()
                NotArrived(state, actions)
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(AppSpacing.l)) {
            QuietButton(tr("Sign out"), onClick = { actions?.signOut() }, enabled = state.busy == null, modifier = Modifier.testTag("account-sign-out"))
            QuietButton(tr("Delete account"), onClick = { deleting = true }, enabled = state.busy == null, tone = ButtonTone.Danger, modifier = Modifier.testTag("account-delete"))
        }
    }
    if (deleting) DeleteAccountQuestion(actions) { deleting = false }
}

/** Where the email went and what to do with it, and that the page is looking out for it. */
@Composable
private fun Asked(email: String) {
    IconTile(Icons.Default.Email, size = ENVELOPE)
    Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(AppSpacing.s)) {
        Text(tr("Check your email"), style = if (LocalWindowWidth.current.isCompact) AppText.headline else AppText.screenTitle, textAlign = TextAlign.Center)
        val strong = SpanStyle(color = MaterialTheme.colorScheme.onSurface, fontWeight = AppText.labelStrong.fontWeight)
        val line = tr("We sent an email to {0}. Press the button in it, and this page will update by itself.", email)
        Text(
            buildAnnotatedString {
                append(line)
                val at = line.indexOf(email)
                if (email.isNotEmpty() && at >= 0) addStyle(strong, at, at + email.length)
            },
            style = MaterialTheme.typography.bodyLarge, color = MaterialTheme.colorScheme.onSurfaceVariant, textAlign = TextAlign.Center,
        )
    }
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.s)) {
        AppSpinner(size = SpinnerSize.Small)
        Text(tr("Waiting for confirmation…"), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

@Composable
private fun CodeInstead(state: AccountUiState, actions: AccountViewModel?) {
    var code by rememberSaveable { mutableStateOf("") }
    Column(Modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(AppSpacing.s)) {
        Text(tr("Or enter the code from the email"), style = AppText.label)
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.m)) {
            AppTextField(
                code, { code = it }, Modifier.weight(1f).testTag("confirm-code"), placeholder = { Text("123456") }, singleLine = true,
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
            )
            PrimaryButton(
                tr("Confirm"), onClick = { actions?.confirm(code) }, enabled = code.isNotBlank() && state.busy == null,
                loading = state.busy == AccountTask.CONFIRMING, size = ButtonSize.Large,
            )
        }
        // Said beside the code it is about.
        state.problem?.let { Text(problemTitle(it, state.problemText), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.error, modifier = Modifier.testTag("confirm-problem")) }
    }
}

@Composable
private fun NotArrived(state: AccountUiState, actions: AccountViewModel?) {
    Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(AppSpacing.s)) {
        Text(tr("No email? Look in the spam folder too."), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, textAlign = TextAlign.Center)
        LinkText(
            tr("Send a new email"), onClick = { actions?.sendCode() }, style = MaterialTheme.typography.bodyMedium, enabled = state.busy == null,
            modifier = Modifier.testTag("confirm-resend"),
        )
        Text(tr("Accounts not confirmed within 7 days are deleted."), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, textAlign = TextAlign.Center)
    }
}

/** As wide as a form reads well, rather than across a desktop window. */
private val CARD_WIDTH = 480.dp
private const val ENVELOPE = 64
