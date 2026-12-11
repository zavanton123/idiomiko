package com.idiomiko.feature.settings

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.idiomiko.core.ui.components.APP_NAME
import com.idiomiko.core.ui.components.AppTopBar
import com.idiomiko.core.ui.components.LocalWindowWidth
import com.idiomiko.core.ui.components.NavSection
import com.idiomiko.core.ui.components.PageColumn
import com.idiomiko.core.ui.components.PrimaryButton
import com.idiomiko.core.ui.components.ScreenHeader
import com.idiomiko.core.ui.components.ScrollColumn
import com.idiomiko.core.ui.components.ToastHost
import com.idiomiko.core.ui.components.rememberToastState
import com.idiomiko.core.ui.i18n.tr
import com.idiomiko.core.ui.navigation.Route
import com.idiomiko.core.ui.theme.AppSpacing
import org.koin.compose.viewmodel.koinViewModel

/**
 * The plans on a page of their own: Free and Idiomiko Sync, with the way to subscribe while the account has no
 * subscription. Reached from the wide bar's Plans tab, a phone's account menu and the "See plans" of the sync's
 * questions; signed out, it leads to signing in, as a plan is the account's.
 */
@Composable
fun PlansScreen(onNavigate: (Route) -> Unit, onBack: () -> Unit, viewModel: AccountViewModel = koinViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val compact = LocalWindowWidth.current.isCompact
    // Back from the checkout in the browser, or from a store, the plan may have changed.
    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) { viewModel.reload() }
    val toast = rememberToastState()
    AccountPageEffects(state, viewModel, toast)
    Scaffold(
        topBar = { AppTopBar(title = if (compact) tr("Plans") else APP_NAME, onNavigate = onNavigate, onBack = onBack.takeIf { compact }, section = NavSection.PLANS) },
        containerColor = MaterialTheme.colorScheme.surfaceContainerLow,
    ) { padding ->
        val content: @Composable () -> Unit = { PlansContent(state, viewModel, onNavigate) }
        if (compact) {
            ScrollColumn(
                Modifier.padding(padding).fillMaxSize(),
                contentModifier = Modifier.padding(horizontal = AppSpacing.l, vertical = AppSpacing.m),
                verticalArrangement = Arrangement.spacedBy(AppSpacing.l),
            ) { content() }
        } else {
            PageColumn(padding) {
                Column(Modifier.widthIn(max = PAGE_WIDTH).align(Alignment.CenterHorizontally).testTag("plans-page"), verticalArrangement = Arrangement.spacedBy(AppSpacing.xl)) { content() }
            }
        }
    }
    ToastHost(toast)
}

@Composable
private fun PlansContent(state: AccountUiState, actions: AccountViewModel, onNavigate: (Route) -> Unit) {
    ScreenHeader(tr("Plans"), null)
    when {
        !state.available -> NotSetUpCard()
        state.signedOut -> AccountPart(tr("Sign in to choose a plan"), null, Modifier.testTag("plans-sign-in")) {
            Text(
                tr("A plan belongs to your Idiomiko account. Sign in, or create an account, to subscribe."),
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            PrimaryButton(tr("Sign in"), onClick = { onNavigate(Route.Account) })
        }
        // A subscription belongs to an account whose email is confirmed.
        state.unconfirmed -> AccountPart(null, null, Modifier.testTag("plans-confirm-email")) { ConfirmEmail(state, actions) }
        else -> PlansCard(state, actions)
    }
}
