package com.idiomiko.feature.settings

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import com.idiomiko.core.ui.components.AppDialog
import com.idiomiko.core.ui.components.QuietButton
import com.idiomiko.core.ui.i18n.tr
import com.idiomiko.core.ui.theme.AppSpacing
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlin.time.Clock
import kotlin.time.Duration
import kotlin.time.Duration.Companion.minutes
import kotlin.time.Duration.Companion.seconds
import kotlin.time.Instant

/**
 * Said once for each sync the reader asked for that the account refused for want of a subscription. The
 * desktop and web apps lead to the plans and to the checkout in the browser, when the account has one;
 * the phone apps only say that sync is for subscribers, as their stores require.
 */
@Composable
internal fun SubscriptionNeededDialog(storeBuild: Boolean, onSeePlans: () -> Unit, onSubscribe: (() -> Unit)?, onDismiss: () -> Unit) {
    AppDialog(
        onDismissRequest = onDismiss,
        modifier = Modifier.testTag("subscription-needed"),
        title = { Text(tr("Sync is for subscribers")) },
        text = {
            Text(
                if (storeBuild) storeNote()
                else tr("Sync is part of Idiomiko Sync: your words, flashcards, progress, texts, playlists and settings the same on all your devices. Everything else stays free on this device."),
            )
        },
        confirmButton = {
            when {
                storeBuild -> QuietButton(tr("OK"), onClick = onDismiss)
                onSubscribe != null -> QuietButton(tr("Subscribe"), onClick = onSubscribe, modifier = Modifier.testTag("subscription-subscribe"))
                else -> QuietButton(tr("See plans"), onClick = onSeePlans, modifier = Modifier.testTag("subscription-plans"))
            }
        },
        dismissButton = when {
            storeBuild -> null
            onSubscribe != null -> ({
                Row(horizontalArrangement = Arrangement.spacedBy(AppSpacing.s)) {
                    QuietButton(tr("Not now"), onClick = onDismiss)
                    QuietButton(tr("See plans"), onClick = onSeePlans, modifier = Modifier.testTag("subscription-plans"))
                }
            })
            else -> ({ QuietButton(tr("Not now"), onClick = onDismiss) })
        },
    )
}

/**
 * What the rest of the app asks of the account page: to show its plans once it opens, and to read the plan
 * again every [checkPlanEvery] after the web checkout was opened, until it is active or [CHECKOUT_WAIT] has passed.
 */
class AccountRequests(private val clock: Clock = Clock.System, val checkPlanEvery: Duration = 5.seconds) {
    private val _showPlans = MutableStateFlow(false)
    val showPlans: StateFlow<Boolean> = _showPlans.asStateFlow()

    fun showPlans() {
        _showPlans.value = true
    }

    fun plansShown() {
        _showPlans.value = false
    }

    private var checkoutOpenedAt: Instant? = null

    fun checkoutOpened() {
        checkoutOpenedAt = clock.now()
    }

    /** The checkout was opened a short while ago, and the plan has not turned active since. */
    val awaitingCheckout: Boolean get() = checkoutOpenedAt?.let { clock.now() - it < CHECKOUT_WAIT } == true

    fun checkoutDone() {
        checkoutOpenedAt = null
    }
}

/** Long enough to fill in the checkout and for the payment to reach the account service. */
private val CHECKOUT_WAIT = 20.minutes
