package com.idiomiko.feature.settings

import com.idiomiko.core.ui.components.ButtonTone
import androidx.compose.foundation.selection.selectableGroup
import com.idiomiko.core.ui.components.AppDialog
import androidx.compose.runtime.remember
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AccountCircle
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.idiomiko.core.domain.account.AccountProblem
import com.idiomiko.core.domain.account.PlanPeriod
import com.idiomiko.core.domain.account.StoreProduct
import com.idiomiko.core.domain.account.StoreProducts
import com.idiomiko.core.ui.components.APP_NAME
import com.idiomiko.core.ui.components.AppTextField
import com.idiomiko.core.ui.components.AppTopBar
import com.idiomiko.core.ui.components.ConfirmDialog
import com.idiomiko.core.ui.components.LocalWindowWidth
import com.idiomiko.core.ui.components.LinkText
import com.idiomiko.core.ui.components.NavSection
import com.idiomiko.core.ui.components.Notice
import com.idiomiko.core.ui.components.PageColumn
import com.idiomiko.core.ui.components.PrimaryButton
import com.idiomiko.core.ui.components.QuietButton
import com.idiomiko.core.ui.components.ScreenHeader
import com.idiomiko.core.ui.components.ScrollColumn
import com.idiomiko.core.ui.components.ToastHost
import com.idiomiko.core.ui.components.ToastState
import com.idiomiko.core.ui.components.rememberToastState
import com.idiomiko.core.ui.i18n.tr
import com.idiomiko.core.ui.navigation.Route
import com.idiomiko.core.ui.theme.AppSizes
import com.idiomiko.core.ui.theme.AppSpacing
import com.idiomiko.core.ui.theme.AppText
import kotlin.time.Instant
import kotlinx.datetime.TimeZone
import kotlinx.datetime.toLocalDateTime
import org.koin.compose.viewmodel.koinViewModel

/**
 * Settings: the Idiomiko account this device is signed in to. Signed out, it signs in or
 * makes an account; signed in, it shows the profile and subscription, how syncing stands, signs
 * out or deletes the account, and asks whether to combine two libraries when a sync finds another
 * one in the account.
 */
@Composable
fun AccountScreen(onNavigate: (Route) -> Unit, onBack: () -> Unit, viewModel: AccountViewModel = koinViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val compact = LocalWindowWidth.current.isCompact
    // Back from the checkout in the browser, or from a store, the plan may have changed.
    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) { viewModel.reload() }
    DisposableEffect(viewModel) { onDispose { viewModel.problemSeen() } }
    val toast = rememberToastState()
    AccountPageEffects(state, viewModel, toast)
    Scaffold(
        topBar = { AppTopBar(title = if (compact) tr("Account") else APP_NAME, onNavigate = onNavigate, onBack = onBack.takeIf { compact }, section = NavSection.ACCOUNT) },
        containerColor = MaterialTheme.colorScheme.surfaceContainerLow,
    ) { padding ->
        // The account is reached from the account menu, not among the settings: no settings sidebar beside it.
        val content: @Composable () -> Unit = { AccountContent(state, viewModel, onBack, onOpenPlans = { onNavigate(Route.Plans) }) }
        if (compact) {
            ScrollColumn(
                Modifier.padding(padding).fillMaxSize(),
                contentModifier = Modifier.padding(horizontal = AppSpacing.l, vertical = AppSpacing.m),
                verticalArrangement = Arrangement.spacedBy(AppSpacing.l),
            ) { content() }
        } else {
            PageColumn(padding) { Column(Modifier.widthIn(max = PAGE_WIDTH).align(Alignment.CenterHorizontally).testTag("account-page"), verticalArrangement = Arrangement.spacedBy(AppSpacing.xl)) { content() } }
        }
    }
    ToastHost(toast)
}

/** What the account and plans pages say for a while once something is done, and the checkout that could not open over the page. */
@Composable
internal fun AccountPageEffects(state: AccountUiState, viewModel: AccountViewModel, toast: ToastState) {
    LaunchedEffect(state.done) {
        val done = state.done ?: return@LaunchedEffect
        toast.show(doneMessage(done))
        viewModel.doneSeen()
    }
    val uri = LocalUriHandler.current
    LaunchedEffect(state.checkoutFailed) {
        if (!state.checkoutFailed) return@LaunchedEffect
        viewModel.checkoutFailureSeen()
        val url = state.account?.plan?.checkoutUrl
        if (url == null) return@LaunchedEffect toast.showProblem(tr("The checkout could not be opened; try again later."))
        viewModel.checkoutOpened()
        uri.openUri(url)
        toast.showProblem(tr("The checkout could not be opened here, so it opened in a new tab."))
    }
}

@Composable
internal fun AccountContent(state: AccountUiState, actions: AccountViewModel?, onBack: () -> Unit, onOpenPlans: () -> Unit = {}) {
    ScreenHeader(tr("Account"), null)
    // Signed out or confirming the email, a problem is said in the form, beside the fields it is about.
    if (!state.signedOut && !state.unconfirmed) state.problem?.let { ProblemNotice(it, state.problemText) }
    when {
        !state.available -> NotSetUpCard()
        state.signedOut -> SignedOutCard(state, actions)
        else -> {
            SignedInCards(state, actions, onOpenPlans)
            CombineQuestion(state, actions)
            ReplaceQuestion(state, actions)
            SubscriptionQuestion(state, actions, onOpenPlans)
        }
    }
}

@Composable
private fun SubscriptionQuestion(state: AccountUiState, actions: AccountViewModel?, onOpenPlans: () -> Unit) {
    if (!state.subscriptionNeeded) return
    val uri = LocalUriHandler.current
    val checkout = state.account?.plan?.checkoutUrl
    SubscriptionNeededDialog(
        state.storeBuild,
        onSeePlans = { actions?.subscriptionSeen(); onOpenPlans() },
        onSubscribe = checkout?.let { url -> { actions?.subscriptionSeen(); actions?.checkoutOpened(); uri.openUri(url) } },
        onDismiss = { actions?.subscriptionSeen() },
    )
}

@Composable
internal fun NotSetUpCard() {
    Notice(
        tr("Accounts are not available yet"),
        message = tr("This version of the app has no account service to sign in to."),
        icon = Icons.Default.AccountCircle,
    )
}

/**
 * The store's plans, in the App Store build, for an account without a subscription, as Apple asks: each with its
 * name, length and price, the renewal terms, and the terms of service and privacy policy beside them. Restoring is
 * offered even without plans.
 */
@Composable
internal fun StorePlans(state: AccountUiState, actions: AccountViewModel?) {
    val products = state.products
    val uris = LocalUriHandler.current
    Column(verticalArrangement = Arrangement.spacedBy(AppSpacing.m)) {
        products?.forEach { product -> StoreProductOffer(product, state, actions) }
        if (products?.isNotEmpty() == true) {
            Text(
                tr("Payment is charged to your Apple Account when you confirm the purchase. The subscription renews automatically for the same period and price unless you cancel it at least 24 hours before the current period ends. You can cancel it in your App Store account settings: in Settings, tap your name, then Subscriptions."),
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.testTag("account-store-terms"),
            )
        }
        // The store could not be reached or sells none of them here; no other way to pay may be named.
        if (products?.isEmpty() == true) {
            Text(
                tr("The plans can't be shown right now. Try again later."), style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.testTag("account-plans-unavailable"),
            )
        }
        Row(horizontalArrangement = Arrangement.spacedBy(AppSpacing.l)) {
            LinkText(tr("Terms of service"), { runCatching { uris.openUri(TERMS_URL) } }, Modifier.testTag("account-terms"), style = MaterialTheme.typography.bodyMedium)
            LinkText(tr("Privacy policy"), { runCatching { uris.openUri(PRIVACY_URL) } }, Modifier.testTag("account-privacy"), style = MaterialTheme.typography.bodyMedium)
        }
        QuietButton(tr("Restore purchases"), onClick = { actions?.restorePurchases() }, enabled = state.busy == null, modifier = Modifier.testTag("account-restore-purchases"))
    }
}

/** One of the store's subscriptions: its name as the store gives it, its price for its length, and the button that buys it. */
@Composable
private fun StoreProductOffer(product: StoreProduct, state: AccountUiState, actions: AccountViewModel?) {
    val period = storePeriod(product.id)
    Column(Modifier.testTag("account-product-${product.id}"), verticalArrangement = Arrangement.spacedBy(AppSpacing.xs)) {
        Text(product.title, style = AppText.labelStrong)
        Text(
            when (period) {
                PlanPeriod.MONTHLY -> tr("{0} a month", product.price)
                PlanPeriod.YEARLY -> tr("{0} a year", product.price)
                null -> product.price
            },
            style = MaterialTheme.typography.bodyMedium,
        )
        PrimaryButton(
            when (period) {
                PlanPeriod.MONTHLY -> tr("Subscribe monthly")
                PlanPeriod.YEARLY -> tr("Subscribe yearly")
                null -> tr("Subscribe")
            },
            onClick = { actions?.subscribe(product.id) }, enabled = state.busy == null,
            loading = state.busy == AccountTask.SUBSCRIBING, modifier = Modifier.fillMaxWidth().testTag("account-buy-${product.id}"),
        )
    }
}

/** How long a store subscription runs, by the id it is set up with. */
private fun storePeriod(productId: String): PlanPeriod? = when (productId) {
    StoreProducts.MONTHLY -> PlanPeriod.MONTHLY
    StoreProducts.YEARLY -> PlanPeriod.YEARLY
    else -> null
}

/**
 * When the account's subscription renews, or until when it runs, or that it costs nothing: for good, or because the
 * service gives the account sync without one; null without a subscription or for one with no date.
 */
internal fun planText(state: AccountUiState): String? {
    val plan = state.account?.plan?.takeIf { it.active } ?: return null
    if (plan.source == FREE_SOURCE) return tr("Sync is included with this account at no cost.")
    if (plan.freeForever) return tr("Free forever.")
    plan.renewsAt?.let { return tr("Renews on {0}.", day(it)) }
    return plan.activeUntil?.let { tr("Sync is active until {0}.", day(it)) }
}

/** The plan's source when the service lets the account sync without paying. */
internal const val FREE_SOURCE = "free"

/** Asked when a sync found another library in the account: only the reader chooses to combine them, or which one stays. */
@Composable
private fun CombineQuestion(state: AccountUiState, actions: AccountViewModel?) {
    if (!state.confirmCombine) return
    LibraryChoiceDialog(
        title = tr("Your account already has a library"),
        text = tr("This device and your account each have their own words, texts and progress. Which should sync keep?"),
        choices = LibraryChoice.entries,
        onChoose = { actions?.chooseLibrary(it) },
        onDismiss = { actions?.cancelCombine() },
    )
}

/** Replacing one library with the other, asked for from the sync card at any time. */
@Composable
private fun ReplaceQuestion(state: AccountUiState, actions: AccountViewModel?) {
    if (!state.replacing) return
    LibraryChoiceDialog(
        title = tr("Replace a library?"),
        text = tr("One library takes the other's place. This cannot be undone, but for the backup made of this device."),
        choices = listOf(LibraryChoice.ACCOUNT, LibraryChoice.DEVICE),
        onChoose = { actions?.chooseLibrary(it) },
        onDismiss = { actions?.cancelReplace() },
    )
}

/** The libraries' choices, the first chosen to begin with; replacing one is a danger, and says so. */
@Composable
internal fun LibraryChoiceDialog(title: String, text: String, choices: List<LibraryChoice>, onChoose: (LibraryChoice) -> Unit, onDismiss: () -> Unit) {
    var choice by remember(choices) { mutableStateOf(choices.first()) }
    AppDialog(
        onDismissRequest = onDismiss,
        modifier = Modifier.testTag("library-choice"),
        title = { Text(title) },
        text = {
            Column(Modifier.selectableGroup(), verticalArrangement = Arrangement.spacedBy(AppSpacing.m)) {
                Text(text)
                for (option in choices) {
                    ScopeOption(
                        selected = choice == option,
                        title = when (option) {
                            LibraryChoice.COMBINE -> tr("Combine both")
                            LibraryChoice.ACCOUNT -> tr("Use the account's library")
                            LibraryChoice.DEVICE -> tr("Use this device's library")
                        },
                        text = when (option) {
                            LibraryChoice.COMBINE -> tr("The words, texts and progress of both are kept; where the same thing was changed on both, the later change stays.")
                            LibraryChoice.ACCOUNT -> tr("This device's words, texts and progress are replaced by the account's. A backup of this device is made first; its downloads and settings stay.")
                            LibraryChoice.DEVICE -> tr("The account's library is replaced by this device's. Your other devices ask what to do at their next sync.")
                        },
                        enabled = true,
                        tag = "library-${option.name.lowercase()}",
                    ) { choice = option }
                }
            }
        },
        confirmButton = {
            QuietButton(
                if (choice == LibraryChoice.COMBINE) tr("Combine") else tr("Replace"),
                onClick = { onChoose(choice) },
                tone = if (choice == LibraryChoice.COMBINE) ButtonTone.Normal else ButtonTone.Danger,
                modifier = Modifier.testTag("library-confirm"),
            )
        },
        dismissButton = { QuietButton(tr("Cancel"), onClick = onDismiss) },
    )
}

@Composable
internal fun ProblemNotice(problem: AccountProblem, text: String?) {
    Notice(
        problemTitle(problem, text),
        message = problemMessage(problem, text),
        icon = Icons.Default.Warning,
        tint = MaterialTheme.colorScheme.error,
        modifier = Modifier.testTag("account-problem"),
    )
}

/** What went wrong with the account, in a line. */
internal fun problemTitle(problem: AccountProblem, text: String?): String = when (problem) {
    AccountProblem.NOT_SET_UP -> tr("Accounts are not available yet")
    AccountProblem.OFFLINE -> tr("The account service cannot be reached")
    AccountProblem.EMAIL_TAKEN -> tr("An account with this email exists already")
    AccountProblem.BAD_CREDENTIALS -> tr("Wrong email or password")
    AccountProblem.WRONG_CODE -> tr("That code is wrong or has expired")
    AccountProblem.SIGNED_OUT -> tr("This device was signed out")
    AccountProblem.SUBSCRIPTION_REQUIRED -> tr("This needs an active subscription")
    AccountProblem.EMAIL_UNCONFIRMED -> tr("Confirm your email to sync")
    AccountProblem.BUSY -> tr("Too many tries for now; wait a minute and try again")
    AccountProblem.TOO_MANY_CODES -> tr("Several codes have gone to this address already; check the inbox and spam folder, or try again in an hour")
    AccountProblem.NOT_FOUND -> tr("That is no longer in your account")
    AccountProblem.INVALID -> text ?: tr("That was not accepted")
    AccountProblem.SERVER -> tr("Something went wrong on the account service; try again later")
    AccountProblem.ACCOUNT_CLEARED -> tr("Your account's data was cleared on another device")
}

internal fun problemMessage(problem: AccountProblem, text: String?): String? =
    if (problem == AccountProblem.OFFLINE) listOfNotNull(tr("Check the internet connection and try again."), text).joinToString("\n") else null

/** What was just done, said in the snackbar. */
internal fun doneMessage(done: AccountDone): String = when (done) {
    AccountDone.EMAIL_CONFIRMED -> tr("Your email is confirmed")
    AccountDone.CODE_SENT -> tr("A new email is on its way")
    AccountDone.PASSWORD_RESET -> tr("Your new password is set")
    AccountDone.SUBSCRIBED -> tr("Thank you: sync is on")
    AccountDone.PURCHASES_RESTORED -> tr("Your purchases are restored")
    AccountDone.SYNCED -> tr("This device is in sync")
    AccountDone.ACCOUNT_DELETED -> tr("Your account is deleted")
    AccountDone.PICTURE_SAVED -> tr("Your photo is saved")
    AccountDone.PICTURE_REMOVED -> tr("Your photo is removed")
}

private fun day(at: Instant): String = at.toLocalDateTime(TimeZone.currentSystemDefault()).date.toString()

/** Wide enough for the sign-in form beside what an account gives, and for the profile beside the sync card. */
internal val PAGE_WIDTH = AppSizes.contentWidth

/** The sign-in, the account card's place, shown while this device has an account service and is signed in to none. */
internal val AccountUiState.signedOut: Boolean get() = available && signedIn == null
