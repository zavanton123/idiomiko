package com.idiomiko.feature.settings

import com.idiomiko.core.ui.components.AppTextField
import androidx.compose.foundation.layout.widthIn
import androidx.compose.runtime.setValue
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.text.input.ImeAction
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
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.idiomiko.core.domain.account.PlanPeriod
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

/**
 * Idiomiko Sync's prices in US cents, said in the desktop and web apps only. They must match Paddle's and
 * https://idiomiko.com/pricing.
 */
internal object SyncPrices {
    const val MONTHLY_CENTS = 499
    const val YEARLY_CENTS = 3999

    val monthly: String get() = dollars(MONTHLY_CENTS)
    val yearly: String get() = dollars(YEARLY_CENTS)

    /** How much a year paid at once saves over twelve months, in whole percent. */
    val yearlySaving: Int get() = 100 - (YEARLY_CENTS * 100 + MONTHLY_CENTS * 6) / (MONTHLY_CENTS * 12)

    private fun dollars(cents: Int) = "$" + (cents / 100) + "." + (cents % 100).toString().padStart(2, '0')
}

/**
 * Free beside Idiomiko Sync: what each plan gives, the account's own marked. The desktop and web apps show
 * Free, Monthly and Yearly with their prices, subscribing in the browser and managing a subscription bought
 * there; the App Store build, whose store forbids pointing to another way to pay, shows Free beside Idiomiko
 * Sync and the store's own plans, and nothing of the website.
 */
@Composable
internal fun PlansCard(state: AccountUiState, actions: AccountViewModel?, onSignIn: (() -> Unit)? = null) {
    AccountPart(null, null, Modifier.testTag("account-plans")) {
        if (onSignIn != null) {
            Text(
                tr("A plan belongs to your Idiomiko account. Sign in, or create an account, to subscribe."),
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.testTag("plans-sign-in"),
            )
        }
        if (state.storeBuild) StorePlanTiles(state, actions, onSignIn) else WebPlanTiles(state, actions, onSignIn)
    }
}

/** What the free plan gives, and what Idiomiko Sync gives besides. */
private val freeFeatures: List<String>
    get() = listOf(
        tr("Everything in the app"),
        tr("Courses, books and news to read"),
        tr("Flashcards with spaced repetition"),
        tr("Every text read aloud"),
        tr("Words and sentences translated"),
        tr("On each of your devices"),
        tr("Each device keeps its own library"),
    )

private val syncFeatures: List<String>
    get() = listOf(
        tr("Everything in Free"),
        tr("Words, flashcards, progress, texts, playlists and settings the same on all your devices"),
        tr("Pick up on any device where you left off"),
        tr("Your library comes back when you sign in on a new device"),
        tr("Supports the making of Idiomiko"),
        tr("Cancel any time"),
    )

/**
 * Free, Monthly and Yearly with their prices, each paid plan with its way to the checkout while the account has none;
 * signed out, the way to subscribe signs in first.
 */
@Composable
private fun WebPlanTiles(state: AccountUiState, actions: AccountViewModel?, onSignIn: (() -> Unit)?) {
    val plan = state.account?.plan
    val uri = LocalUriHandler.current
    val checkout = plan?.checkoutUrl?.takeIf { !plan.active }
    val current = when {
        plan == null -> null
        !plan.active -> PlanTileKind.FREE
        plan.period == PlanPeriod.MONTHLY -> PlanTileKind.MONTHLY
        plan.period == PlanPeriod.YEARLY -> PlanTileKind.YEARLY
        else -> null
    }
    val note = planText(state)
    val inPlace = state.webCheckout?.takeIf { plan?.active == false }
    var coupon by rememberSaveable { mutableStateOf("") }
    // Over the page where the web app can, each period its own price; else the service's checkout, which goes straight on to paying for the period.
    val subscribe: (PlanPeriod) -> (() -> Unit)? = { period ->
        when {
            onSignIn != null -> onSignIn
            inPlace?.price(period) != null -> { { actions?.subscribeInPlace(period) } }
            checkout != null -> { { actions?.subscribeInBrowser(coupon) { uri.openUri(checkoutLink(checkout, period, coupon)) } } }
            else -> null
        }
    }
    // The service's checkout takes a coupon code on to Gumroad's, which says nothing of a wrong one: the page does.
    if (checkout != null && inPlace == null) {
        CouponField(coupon, state.coupon, onChange = { coupon = it; actions?.couponChanged() }, onApply = { actions?.applyCoupon(coupon) })
    }
    PlanTiles(THREE_TILES_SIDE_BY_SIDE) { modifier, alignHeads ->
        PlanTile(
            tr("Free"), current == PlanTileKind.FREE, modifier.testTag("plan-free"), alignHeads,
            price = "$0" to tr("No subscription"), features = freeFeatures,
        )
        PlanTile(
            tr("Monthly"), current == PlanTileKind.MONTHLY, modifier.testTag("plan-monthly"), alignHeads,
            price = tr("{0} a month", SyncPrices.monthly) to tr("Idiomiko Sync, paid monthly"), features = syncFeatures,
            note = note.takeIf { current == PlanTileKind.MONTHLY },
            action = subscribe(PlanPeriod.MONTHLY)?.let { open -> { SecondaryButton(tr("Subscribe monthly"), onClick = open, modifier = Modifier.fillMaxWidth().testTag("account-subscribe-monthly")) } },
        )
        PlanTile(
            tr("Yearly"), current == PlanTileKind.YEARLY, modifier.testTag("plan-yearly"), alignHeads,
            price = tr("{0} a year", SyncPrices.yearly) to tr("Idiomiko Sync, paid yearly: save {0}%", SyncPrices.yearlySaving), features = syncFeatures,
            note = note.takeIf { current == PlanTileKind.YEARLY },
            action = subscribe(PlanPeriod.YEARLY)?.let { open -> { PrimaryButton(tr("Subscribe yearly"), onClick = open, modifier = Modifier.fillMaxWidth().testTag("account-subscribe-yearly")) } },
        )
    }
    // Sync given at no cost, or a subscription of no known period, belongs to neither paid plan.
    if (note != null && current == null) PlanNote(note)
    plan?.manageUrl?.let { url -> SecondaryButton(tr("Manage subscription"), onClick = { uri.openUri(url) }, modifier = Modifier.testTag("account-manage")) }
}

/** Free beside Idiomiko Sync without prices, and the store's own plans while the account has no subscription; signed out, the way to sign in. */
@Composable
private fun StorePlanTiles(state: AccountUiState, actions: AccountViewModel?, onSignIn: (() -> Unit)?) {
    val plan = state.account?.plan
    PlanTiles(TWO_TILES_SIDE_BY_SIDE) { modifier, alignHeads ->
        PlanTile(tr("Free"), plan?.active == false, modifier.testTag("plan-free"), alignHeads, price = null, features = freeFeatures)
        PlanTile(
            SYNC_PLAN, plan?.active == true, modifier.testTag("plan-sync"), alignHeads, price = null, features = syncFeatures,
            subtitle = tr("Monthly or yearly"), note = planText(state).takeIf { plan?.active == true },
        )
    }
    if (onSignIn != null) PrimaryButton(tr("Sign in"), onClick = onSignIn, modifier = Modifier.testTag("plans-sign-in-button"))
    else if (state.storeAvailable && plan?.active == false) StorePlans(state, actions)
}

private enum class PlanTileKind { FREE, MONTHLY, YEARLY }

/** The plans side by side from [sideBySideFrom] wide, of equal height; stacked on a phone or a narrower card. */
@Composable
private fun PlanTiles(sideBySideFrom: Dp, tiles: @Composable (modifier: Modifier, alignHeads: Boolean) -> Unit) {
    BoxWithConstraints(Modifier.fillMaxWidth()) {
        if (LocalWindowWidth.current.isCompact || maxWidth < sideBySideFrom) {
            Column(verticalArrangement = Arrangement.spacedBy(AppSpacing.m)) { tiles(Modifier, false) }
        } else {
            Row(Modifier.fillMaxWidth().height(IntrinsicSize.Min), horizontalArrangement = Arrangement.spacedBy(AppSpacing.l)) {
                tiles(Modifier.weight(1f).fillMaxHeight(), true)
            }
        }
    }
}

@Composable
private fun PlanNote(text: String) {
    Text(text, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.testTag("plan-until"))
}

/**
 * One plan: its name, its [price] (the amount and a line under it) where the app may say it, what it gives,
 * and its [action] at its foot; ringed when it is the account's. [alignHeads]: beside other plans, whose names
 * may carry the current plan's label, the name's line keeps the label's height either way, so their lines stay level.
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
    action: (@Composable () -> Unit)? = null,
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
        if (note != null) PlanNote(note)
        if (action != null) {
            Spacer(Modifier.weight(1f))
            action()
        }
    }
}

/** The product's name, the same in every language. */
internal const val SYNC_PLAN = "Idiomiko Sync"

/** The plans card's width from which its plans stand side by side, two of them or three. */
private val TWO_TILES_SIDE_BY_SIDE = 560.dp
private val THREE_TILES_SIDE_BY_SIDE = 760.dp

/** A coupon code as the checkout takes it, letters and digits, upper case, and what it does once applied. */
@Composable
private fun CouponField(code: String, check: CouponCheck?, onChange: (String) -> Unit, onApply: () -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(AppSpacing.s)) {
        Text(tr("Enter a discount coupon"), style = AppText.sectionTitle)
        Row(horizontalArrangement = Arrangement.spacedBy(AppSpacing.m), verticalAlignment = Alignment.CenterVertically) {
            AppTextField(
                value = code,
                onValueChange = { typed -> onChange(couponCode(typed)) },
                label = { Text(tr("Coupon code")) },
                isError = check?.refused == true,
                singleLine = true,
                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Done),
                keyboardActions = KeyboardActions(onDone = { onApply() }),
                modifier = Modifier.weight(1f, fill = false).widthIn(max = COUPON_WIDTH).testTag("plans-coupon"),
            )
            SecondaryButton(
                tr("Apply"), onClick = onApply, enabled = code.isNotEmpty() && check?.checking != true, loading = check?.checking == true,
                // Level with the field's outline, which starts under its label.
                modifier = Modifier.padding(top = AppSpacing.s).testTag("plans-coupon-apply"),
            )
        }
        val colors = MaterialTheme.colorScheme
        Text(
            couponNote(check),
            style = MaterialTheme.typography.bodySmall,
            color = when {
                check?.refused == true -> colors.error
                check?.info != null -> AppAccents.onWash(StatusTints.ok)
                else -> colors.onSurfaceVariant
            },
            modifier = Modifier.testTag("plans-coupon-note"),
        )
    }
}

/** What the field says under it: what the code does, or that it does nothing. */
private fun couponNote(check: CouponCheck?): String {
    if (check == null || check.checking) return tr("Applied at checkout, if you have one.")
    val info = check.info ?: return tr("This code could not be checked now. If it is valid, the checkout applies it.")
    val percent = info.percentOff
    return when {
        !info.valid -> tr("This code is not valid. Correct it, or clear it to pay the full price.")
        info.freeForever -> tr("Coupon applied: free forever.")
        percent != null -> tr("Coupon applied: {0}% off.", percent)
        else -> tr("Coupon applied. The checkout shows the discount.")
    }
}

internal fun couponCode(typed: String): String = typed.filter { it in 'a'..'z' || it in 'A'..'Z' || it in '0'..'9' }.uppercase().take(40)

/** The service's checkout [url] for paying by [period], with the coupon [code] when there is one: it leads on to the seller's page for both. */
internal fun checkoutLink(url: String, period: PlanPeriod, code: String): String {
    val plan = if (period == PlanPeriod.MONTHLY) "monthly" else "yearly"
    return url + (if ('?' in url) "&" else "?") + "plan=$plan" + if (code.isEmpty()) "" else "&code=$code"
}

private val COUPON_WIDTH = 320.dp
