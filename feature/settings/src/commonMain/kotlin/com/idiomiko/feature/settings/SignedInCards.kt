package com.idiomiko.feature.settings

import com.idiomiko.core.ui.components.QuietButton
import com.idiomiko.core.ui.components.PrimaryButton
import com.idiomiko.core.ui.components.AppDivider
import com.idiomiko.core.domain.account.PlanPeriod
import com.idiomiko.core.domain.account.Plan
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ExitToApp
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.idiomiko.core.domain.account.AccountInfo
import com.idiomiko.core.ui.LocalPlansOffered
import com.idiomiko.core.ui.LocalStorePlanSource
import com.idiomiko.core.ui.components.AppIcons
import com.idiomiko.core.ui.components.AppSpinner
import com.idiomiko.core.ui.components.ButtonTone
import com.idiomiko.core.ui.components.CardHeader
import com.idiomiko.core.ui.components.CardHeaderSize
import com.idiomiko.core.ui.components.ConfirmDialog
import com.idiomiko.core.ui.components.IconTile
import com.idiomiko.core.ui.components.LocalAccountBadge
import com.idiomiko.core.ui.components.LocalWindowWidth
import com.idiomiko.core.ui.components.SecondaryButton
import com.idiomiko.core.ui.components.SpinnerSize
import com.idiomiko.core.ui.components.StatusDot
import com.idiomiko.core.ui.components.StatusPill
import com.idiomiko.core.ui.components.StatusTints
import com.idiomiko.core.ui.components.TintedSurface
import com.idiomiko.core.ui.components.cardSurface
import com.idiomiko.core.ui.components.relativeTo
import com.idiomiko.core.ui.i18n.formatCount
import com.idiomiko.core.ui.i18n.tr
import com.idiomiko.core.ui.i18n.trPlural
import com.idiomiko.core.ui.theme.AppAccents
import com.idiomiko.core.ui.theme.AppAlpha
import com.idiomiko.core.ui.theme.AppShapes
import com.idiomiko.core.ui.theme.AppSizes
import com.idiomiko.core.ui.theme.AppSpacing
import com.idiomiko.core.ui.theme.AppText
import kotlinx.coroutines.delay
import kotlin.time.Clock
import kotlin.time.Duration.Companion.seconds

/**
 * Signed in: the profile beside how syncing stands, of equal height, with the plans and deleting the
 * account below them. A phone, or a window too narrow for two cards, stacks them. Until the account's email
 * is confirmed, the page asks for that alone.
 */
@Composable
internal fun SignedInCards(state: AccountUiState, actions: AccountViewModel?, onOpenPlans: () -> Unit = {}) {
    val compact = LocalWindowWidth.current.isCompact
    if (state.unconfirmed) return ConfirmEmailCard(state, actions)
    BoxWithConstraints(Modifier.fillMaxWidth()) {
        if (compact || maxWidth < SIDE_BY_SIDE_WIDTH) {
            Column(verticalArrangement = Arrangement.spacedBy(if (compact) AppSpacing.l else AppSpacing.xl)) {
                ProfileCard(state, actions, onOpenPlans, Modifier)
                SyncCard(state, actions, Modifier)
            }
        } else {
            Row(Modifier.fillMaxWidth().height(IntrinsicSize.Min), horizontalArrangement = Arrangement.spacedBy(AppSpacing.xl)) {
                ProfileCard(state, actions, onOpenPlans, Modifier.weight(1f).fillMaxHeight())
                SyncCard(state, actions, Modifier.weight(1f).fillMaxHeight())
            }
        }
    }
    DeleteAccountCard(state, actions)
}

/** A card of the signed-in page: the card surface with the cards' padding, its header and [content] under it. */
@Composable
internal fun AccountPart(title: String?, icon: ImageVector?, modifier: Modifier, content: @Composable ColumnScope.() -> Unit) {
    val compact = LocalWindowWidth.current.isCompact
    Column(modifier.fillMaxWidth().cardSurface().padding(if (compact) AppSpacing.l else AppSpacing.xl), verticalArrangement = Arrangement.spacedBy(AppSpacing.l)) {
        if (title != null) CardHeader(title, icon = icon, size = if (compact) CardHeaderSize.Dense else CardHeaderSize.Card)
        content()
    }
}

@Composable
private fun ProfileCard(state: AccountUiState, actions: AccountViewModel?, onOpenPlans: () -> Unit, modifier: Modifier) {
    val compact = LocalWindowWidth.current.isCompact
    val account = state.account
    val email = state.signedIn.orEmpty()
    // The bar's avatar has the picture already fetched.
    val badge = LocalAccountBadge.current
    val name = account?.name ?: badge?.name
    AccountPart(null, null, modifier.testTag("account-card")) {
        Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(AppSpacing.s)) {
            ProfilePicture(
                state, actions, name, email, badge?.picture, if (compact) AVATAR_COMPACT else AVATAR,
                letterStyle = if (compact) AppText.headline else AppText.screenTitle,
            )
            Text(name ?: email, style = AppText.headline, textAlign = TextAlign.Center)
            if (name != null) Text(email, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, textAlign = TextAlign.Center)
            StatusPill(tr("Signed in"), AppAccents.onWash(StatusTints.ok), Modifier.padding(top = AppSpacing.xs).testTag("account-signed-in"))
        }
        // Without plans to offer, only a running subscription is said, and nothing leads to buying or changing one.
        val plansOffered = LocalPlansOffered.current
        account?.plan?.takeIf { plansOffered || it.active }?.let { CurrentPlan(state, it, actions, onOpenPlans, plansOffered) }
        Spacer(Modifier.weight(1f))
        SecondaryButton(
            tr("Sign out"), onClick = { actions?.signOut() }, icon = Icons.AutoMirrored.Filled.ExitToApp, enabled = state.busy == null,
            modifier = Modifier.fillMaxWidth().testTag("account-sign-out"),
        )
    }
}

/**
 * The account's plan under the profile: Free with the way to subscribe, or the subscription with the way to change it
 * where it was bought. Subscribing is the website's checkout, but in the store builds, whose stores sell on the Plans
 * page; a subscription with nowhere to change it, and sync given at no cost, lead to the Plans page or nowhere. A store
 * build changes only a subscription bought in its own store: one bought elsewhere is said, with no way to the
 * place that sold it.
 */
@Composable
private fun CurrentPlan(state: AccountUiState, plan: Plan, actions: AccountViewModel?, onOpenPlans: () -> Unit, plansOffered: Boolean) {
    val uri = LocalUriHandler.current
    val given = plan.active && plan.source == FREE_SOURCE
    val name = when {
        !plan.active -> tr("Free")
        given -> SYNC_PLAN
        plan.period == PlanPeriod.MONTHLY -> tr("Idiomiko Sync, monthly")
        plan.period == PlanPeriod.YEARLY -> tr("Idiomiko Sync, yearly")
        else -> SYNC_PLAN
    }
    val checkout = plan.checkoutUrl?.takeIf { !plan.active && !state.storeBuild }
    val button: (@Composable () -> Unit)? = when {
        !plansOffered -> null
        !plan.active -> ({
            PrimaryButton(
                tr("Subscribe"),
                onClick = { if (checkout != null) { actions?.checkoutOpened(); uri.openUri(checkout) } else onOpenPlans() },
                modifier = Modifier.testTag("account-plan-subscribe"),
            )
        })
        given -> null
        state.storeBuild && plan.source != LocalStorePlanSource.current -> null
        else -> ({
            SecondaryButton(
                tr("Change subscription"),
                onClick = { plan.manageUrl?.let(uri::openUri) ?: onOpenPlans() },
                modifier = Modifier.testTag("account-plan-change"),
            )
        })
    }
    Column(Modifier.fillMaxWidth().testTag("account-plan"), verticalArrangement = Arrangement.spacedBy(AppSpacing.m)) {
        AppDivider()
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.l)) {
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(AppSpacing.xxs)) {
                Text(tr("Plan"), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                Text(name, style = AppText.labelStrong, modifier = Modifier.testTag("account-plan-name"))
                planText(state)?.let { Text(it, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant) }
            }
            button?.invoke()
        }
    }
}

/** What the sync card says, the most pressing first. */
private enum class SyncShown { SYNCING, PAUSED, FAILED, UNSENT, SYNCED }

private fun AccountUiState.syncShown(): SyncShown = when {
    sync.running || busy == AccountTask.SYNCING -> SyncShown.SYNCING
    sync.paused -> SyncShown.PAUSED
    sync.problem != null -> SyncShown.FAILED
    unsent -> SyncShown.UNSENT
    else -> SyncShown.SYNCED
}

@Composable
private fun SyncCard(state: AccountUiState, actions: AccountViewModel?, modifier: Modifier) {
    val shown = state.syncShown()
    AccountPart(tr("Sync"), AppIcons.Cloud, modifier.testTag("account-sync-card")) {
        SyncStatusPanel(state, shown)
        Column {
            val words = state.knownWords?.let { n -> trPlural(n, "{0} word", "{0} words").replaceFirst(n.toString(), formatCount(n)) }
            SyncPartRow(AppIcons.Book, tr("Books and courses"), shown, state.unsent)
            SyncPartRow(AppIcons.Translate, tr("Vocabulary"), shown, state.unsent, upToDate = words)
            SyncPartRow(AppIcons.Tune, tr("Progress and settings"), shown, state.unsent)
        }
        Spacer(Modifier.weight(1f))
        SecondaryButton(
            tr("Sync now"), onClick = { actions?.syncNow() }, icon = AppIcons.Sync, enabled = state.busy == null,
            loading = shown == SyncShown.SYNCING, tint = MaterialTheme.colorScheme.primary,
            modifier = Modifier.fillMaxWidth().testTag("account-sync-now"),
        )
        QuietButton(
            tr("Replace a library…"), onClick = { actions?.replaceLibrary() }, enabled = state.busy == null,
            modifier = Modifier.fillMaxWidth().testTag("account-replace-library"),
        )
    }
}

/**
 * Whether everything is synced, what is not sent yet, the sync under way, that sync waits for a subscription
 * or why the last one failed, and when it last synced.
 */
@Composable
private fun SyncStatusPanel(state: AccountUiState, shown: SyncShown) {
    val colors = MaterialTheme.colorScheme
    val tint = when (shown) {
        SyncShown.SYNCED -> StatusTints.ok
        SyncShown.UNSENT, SyncShown.PAUSED -> StatusTints.warning
        SyncShown.FAILED -> colors.error
        SyncShown.SYNCING -> colors.primary
    }
    val (title, message) = when (shown) {
        SyncShown.SYNCED -> tr("Everything is synced") to null
        SyncShown.UNSENT -> tr("Changes not sent yet") to tr("Sync to send what changed on this device.")
        SyncShown.SYNCING -> tr("Syncing…") to (state.sync.progress?.let(::progressLine) ?: tr("Bringing your library up to date."))
        SyncShown.PAUSED -> when {
            !LocalPlansOffered.current -> syncUnavailableTitle() to syncUnavailableNote()
            else -> tr("Sync paused: needs a subscription") to tr("Sync is for Idiomiko Sync subscribers. Choose a plan on the Plans page to sync again.")
        }
        SyncShown.FAILED -> {
            val problem = state.sync.problem!!
            tr("Sync failed") to listOfNotNull(problemTitle(problem, null), problemMessage(problem, null)).joinToString("\n")
        }
    }
    TintedSurface(tint, Modifier.testTag("account-sync-status")) {
        Row(horizontalArrangement = Arrangement.spacedBy(AppSpacing.l), verticalAlignment = Alignment.CenterVertically) {
            if (shown == SyncShown.SYNCING) AppSpinner(size = SpinnerSize.Medium, color = tint)
            else Icon(
                when (shown) {
                    SyncShown.SYNCED -> Icons.Default.CheckCircle
                    SyncShown.UNSENT -> AppIcons.CloudUpload
                    else -> AppIcons.CloudOff
                },
                contentDescription = null, tint = AppAccents.onWash(tint), modifier = Modifier.size(AppSizes.iconXLarge),
            )
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(AppSpacing.xxs)) {
                Text(title, style = AppText.itemTitle)
                if (message != null) Text(message, style = MaterialTheme.typography.bodyMedium, color = colors.onSurfaceVariant)
                val synced = state.sync.lastSynced
                if (synced != null && shown != SyncShown.SYNCING) {
                    // The time since the last sync moves on while nothing else changes.
                    val now by produceState(Clock.System.now(), synced) {
                        while (true) {
                            value = Clock.System.now()
                            delay(TICK)
                        }
                    }
                    Row(Modifier.padding(top = AppSpacing.xs), horizontalArrangement = Arrangement.spacedBy(AppSpacing.s), verticalAlignment = Alignment.CenterVertically) {
                        StatusDot(tint, size = AppSizes.dot)
                        Text(tr("Last synced {0}", synced.relativeTo(now)), style = MaterialTheme.typography.bodySmall, color = colors.onSurfaceVariant, modifier = Modifier.testTag("account-last-synced"))
                    }
                }
            }
        }
    }
}

/**
 * A part of the library and whether it is sent: there is one flag for all of it, so every part says the same.
 * [upToDate] says more than "Up to date" where it can, as the vocabulary's word count.
 */
@Composable
private fun SyncPartRow(icon: ImageVector, label: String, shown: SyncShown, unsent: Boolean, upToDate: String? = null) {
    val colors = MaterialTheme.colorScheme
    Row(Modifier.fillMaxWidth().padding(vertical = AppSpacing.m), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.m)) {
        Box(Modifier.size(AppSizes.tileSmall).clip(AppShapes.compact).background(colors.primary.copy(alpha = AppAlpha.tint)), contentAlignment = Alignment.Center) {
            Icon(icon, contentDescription = null, tint = colors.primary, modifier = Modifier.size(AppSizes.iconCompact))
        }
        Text(label, Modifier.weight(1f), style = MaterialTheme.typography.bodyLarge)
        when {
            shown == SyncShown.SYNCING -> PartState(null, tr("Syncing…"), colors.onSurfaceVariant)
            unsent -> PartState(null, tr("Not sent yet"), AppAccents.onWash(StatusTints.warning))
            else -> PartState(Icons.Default.Check, upToDate ?: tr("Up to date"), AppAccents.onWash(StatusTints.ok))
        }
    }
}

@Composable
private fun PartState(icon: ImageVector?, text: String, color: Color) {
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.xs)) {
        if (icon != null) Icon(icon, contentDescription = null, tint = color, modifier = Modifier.size(AppSizes.iconSmall))
        Text(text, style = AppText.label, color = color)
    }
}

@Composable
private fun DeleteAccountCard(state: AccountUiState, actions: AccountViewModel?) {
    var confirming by remember { mutableStateOf(false) }
    val compact = LocalWindowWidth.current.isCompact
    val red = MaterialTheme.colorScheme.error
    val button: @Composable (Modifier) -> Unit = { modifier ->
        SecondaryButton(tr("Delete"), onClick = { confirming = true }, enabled = state.busy == null, tone = ButtonTone.Danger, modifier = modifier.testTag("account-delete"))
    }
    TintedSurface(red, Modifier.testTag("account-delete-card"), shape = AppShapes.card, padding = PaddingValues(if (compact) AppSpacing.l else AppSpacing.xl)) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.l)) {
            IconTile(Icons.Default.Warning, size = if (compact) DELETE_TILE_COMPACT else DELETE_TILE, tint = red)
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(AppSpacing.xxs)) {
                Text(tr("Delete account"), style = AppText.sectionTitle)
                Text(tr("This action cannot be undone."), style = AppText.label, color = red)
            }
            if (!compact) button(Modifier)
        }
        if (compact) button(Modifier.fillMaxWidth())
    }
    if (confirming) DeleteAccountQuestion(actions) { confirming = false }
}

/** Asked before the account goes for good; [onAnswered] either way. */
@Composable
internal fun DeleteAccountQuestion(actions: AccountViewModel?, onAnswered: () -> Unit) {
    ConfirmDialog(
        title = tr("Delete your account?"),
        text = tr("Your account and everything kept with it are deleted for good. This device is signed out; its library stays."),
        confirmLabel = tr("Delete account"),
        destructive = true,
        onConfirm = { onAnswered(); actions?.deleteAccount() },
        onDismiss = onAnswered,
    )
}


/** The page's width from which the profile and the sync card stand side by side. */
private val SIDE_BY_SIDE_WIDTH = 760.dp

/** The profile's picture on a wide window and on a phone. */
private val AVATAR = 96.dp
private val AVATAR_COMPACT = 72.dp

/** The size of the delete card's warning tile, on a wide window and on a phone. */
private const val DELETE_TILE = 48
private const val DELETE_TILE_COMPACT = 40

private val TICK = 30.seconds
