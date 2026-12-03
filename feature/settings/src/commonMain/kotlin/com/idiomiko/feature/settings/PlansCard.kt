package com.idiomiko.feature.settings

import androidx.compose.foundation.background
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Star
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.idiomiko.core.ui.components.LocalWindowWidth
import com.idiomiko.core.ui.components.PrimaryButton
import com.idiomiko.core.ui.components.SecondaryButton
import com.idiomiko.core.ui.components.StatusPill
import com.idiomiko.core.ui.components.StatusTints
import com.idiomiko.core.ui.i18n.tr
import com.idiomiko.core.ui.theme.AppAccents
import com.idiomiko.core.ui.theme.AppAlpha
import com.idiomiko.core.ui.theme.AppBorders
import com.idiomiko.core.ui.theme.AppShapes
import com.idiomiko.core.ui.theme.AppSizes
import com.idiomiko.core.ui.theme.AppSpacing
import com.idiomiko.core.ui.theme.AppText

/** Idiomiko Sync's prices, said in the desktop and web apps only. They must match Paddle's and https://idiomiko.com/pricing. */
internal object SyncPrices {
    const val MONTHLY = "$4.99"
    const val YEARLY = "$39.99"
}

/**
 * Free beside Idiomiko Sync, monthly or yearly: what each gives, the account's own marked. The desktop and
 * web apps add the prices, subscribing in the browser and managing a subscription bought there; the phone
 * apps, whose stores forbid pointing to another way to pay, only say that sync is for subscribers.
 */
@Composable
internal fun PlansCard(state: AccountUiState, actions: AccountViewModel?) {
    val plan = state.account?.plan
    val prices = !state.storeBuild
    val view = remember { BringIntoViewRequester() }
    // Asked for once the account is read, as the cards above grow then.
    LaunchedEffect(state.showPlans, plan != null) {
        if (!state.showPlans || plan == null) return@LaunchedEffect
        view.bringIntoView()
        actions?.plansShown()
    }
    AccountPart(tr("Plans"), Icons.Default.Star, Modifier.bringIntoViewRequester(view).testTag("account-plans")) {
        BoxWithConstraints(Modifier.fillMaxWidth()) {
            val sideBySide = !LocalWindowWidth.current.isCompact && maxWidth >= TILES_SIDE_BY_SIDE
            val free: @Composable (Modifier) -> Unit = { modifier ->
                PlanTile(
                    tr("Free"), current = plan?.active == false, modifier.testTag("plan-free"), alignHeads = sideBySide,
                    price = if (prices) "$0" to tr("No subscription") else null,
                    features = listOf(tr("Everything in the app"), tr("On each of your devices"), tr("Each device keeps its own library")),
                )
            }
            val sync: @Composable (Modifier) -> Unit = { modifier ->
                PlanTile(
                    SYNC_PLAN, current = plan?.active == true, modifier.testTag("plan-sync"), alignHeads = sideBySide,
                    price = if (prices) tr("{0} a month", SyncPrices.MONTHLY) to tr("or {0} a year", SyncPrices.YEARLY) else null,
                    subtitle = tr("Monthly or yearly").takeIf { !prices },
                    features = listOf(
                        tr("Everything in Free"),
                        tr("Words, flashcards, progress, texts, playlists and settings the same on all your devices"),
                        tr("Cancel any time"),
                    ),
                    note = planText(state).takeIf { plan?.active == true },
                )
            }
            if (!sideBySide) {
                Column(verticalArrangement = Arrangement.spacedBy(AppSpacing.m)) {
                    free(Modifier)
                    sync(Modifier)
                }
            } else {
                Row(Modifier.fillMaxWidth().height(IntrinsicSize.Min), horizontalArrangement = Arrangement.spacedBy(AppSpacing.l)) {
                    free(Modifier.weight(1f).fillMaxHeight())
                    sync(Modifier.weight(1f).fillMaxHeight())
                }
            }
        }
        if (state.storeBuild) StorePlanNote(state, actions) else WebPlanActions(state, actions)
    }
}

/** The phone apps' only word on buying, which names no price, place or way to pay; or the store's own plans, where the app sells them. */
@Composable
private fun StorePlanNote(state: AccountUiState, actions: AccountViewModel?) {
    if (state.storeAvailable && state.account?.plan?.active == false) return StorePlans(state, actions)
    Text(storeNote(), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.testTag("account-plans-note"))
}

/** Subscribing in the browser while the account has no subscription, and managing one bought on the web or in a store. */
@Composable
private fun WebPlanActions(state: AccountUiState, actions: AccountViewModel?) {
    val plan = state.account?.plan ?: return
    val checkout = plan.checkoutUrl.takeIf { !plan.active }
    if (checkout == null && plan.manageUrl == null) return
    val uri = LocalUriHandler.current
    Column(verticalArrangement = Arrangement.spacedBy(AppSpacing.s)) {
        Row(horizontalArrangement = Arrangement.spacedBy(AppSpacing.m), verticalAlignment = Alignment.CenterVertically) {
            checkout?.let { url -> PrimaryButton(tr("Subscribe"), onClick = { actions?.checkoutOpened(); uri.openUri(url) }, modifier = Modifier.testTag("account-subscribe")) }
            plan.manageUrl?.let { url -> SecondaryButton(tr("Manage subscription"), onClick = { uri.openUri(url) }, modifier = Modifier.testTag("account-manage")) }
        }
        if (checkout != null) {
            Text(tr("The checkout opens in your browser. Come back here when it is done."), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

/**
 * One plan: its name, its [price] (the amount and a line under it) where the app may say it, and what it gives;
 * ringed when it is the account's. [alignHeads]: beside another plan, whose name may carry the current plan's
 * label, the name's line keeps the label's height either way, so the two plans' lines stay level.
 */
@Composable
private fun PlanTile(
    name: String,
    current: Boolean,
    modifier: Modifier,
    alignHeads: Boolean,
    price: Pair<String, String>?,
    features: List<String>,
    subtitle: String? = null,
    note: String? = null,
) {
    val colors = MaterialTheme.colorScheme
    val shape = AppShapes.panel
    Column(
        modifier.fillMaxWidth().clip(shape)
            .border(if (current) AppBorders.chosen() else AppBorders.hairline(), shape)
            .background(if (current) colors.primary.copy(alpha = AppAlpha.wash) else colors.surface)
            .semantics { selected = current }
            .padding(AppSpacing.l),
        verticalArrangement = Arrangement.spacedBy(AppSpacing.m),
    ) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.s)) {
            Text(name, Modifier.weight(1f), style = AppText.sectionTitle)
            if (current) StatusPill(tr("Current plan"), colors.primary, Modifier.testTag("plan-current"))
            else if (alignHeads) StatusPill(tr("Current plan"), colors.primary, Modifier.alpha(0f).clearAndSetSemantics {})
        }
        if (price != null) {
            Column(verticalArrangement = Arrangement.spacedBy(AppSpacing.xxs)) {
                Text(price.first, style = AppText.headline)
                Text(price.second, style = MaterialTheme.typography.bodyMedium, color = colors.onSurfaceVariant)
            }
        }
        if (subtitle != null) Text(subtitle, style = MaterialTheme.typography.bodyMedium, color = colors.onSurfaceVariant)
        Column(verticalArrangement = Arrangement.spacedBy(AppSpacing.s)) {
            features.forEach { feature ->
                Row(horizontalArrangement = Arrangement.spacedBy(AppSpacing.s)) {
                    Icon(Icons.Default.Check, contentDescription = null, tint = AppAccents.onWash(StatusTints.ok), modifier = Modifier.padding(top = AppSpacing.xxs).size(AppSizes.iconSmall))
                    Text(feature, style = MaterialTheme.typography.bodyMedium)
                }
            }
        }
        if (note != null) Text(note, style = MaterialTheme.typography.bodySmall, color = colors.onSurfaceVariant, modifier = Modifier.testTag("plan-until"))
    }
}

/** What the phone apps say of buying Idiomiko Sync: no price, link or way to pay, as their stores require. */
internal fun storeNote(): String = tr("Sync is available to Idiomiko Sync subscribers. Your subscription is managed on the Idiomiko website.")

/** The product's name, the same in every language. */
internal const val SYNC_PLAN = "Idiomiko Sync"

/** The plans card's width from which the two plans stand side by side. */
private val TILES_SIDE_BY_SIDE = 560.dp
