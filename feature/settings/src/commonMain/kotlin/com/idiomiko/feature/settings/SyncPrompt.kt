package com.idiomiko.feature.settings

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.platform.testTag
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.idiomiko.core.domain.account.AccountException
import com.idiomiko.core.domain.account.AccountProblem
import com.idiomiko.core.domain.account.AccountRepository
import com.idiomiko.core.domain.account.SyncPhase
import com.idiomiko.core.domain.account.SyncProgress
import com.idiomiko.core.domain.account.SyncResult
import com.idiomiko.core.domain.account.SyncRunner
import com.idiomiko.core.domain.account.SyncStatus
import com.idiomiko.core.domain.account.SyncSummary
import com.idiomiko.core.ui.components.AppDialog
import com.idiomiko.core.ui.components.AppSpinner
import com.idiomiko.core.ui.components.QuietButton
import com.idiomiko.core.ui.components.SpinnerSize
import com.idiomiko.core.ui.components.ToastHost
import com.idiomiko.core.ui.components.rememberToastState
import com.idiomiko.core.ui.i18n.formatCount
import com.idiomiko.core.ui.i18n.tr
import com.idiomiko.core.ui.theme.AppSpacing
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlin.time.Instant

enum class SyncStep { ASK, SYNCING, DONE, FAILED }

/** The question whether to sync now, asked from the app bar or by pulling a phone page down, and how that sync went. */
data class SyncPromptState(
    val open: Boolean = false,
    /** Whether this build can reach an account service. */
    val available: Boolean = false,
    val signedIn: Boolean = false,
    val step: SyncStep = SyncStep.ASK,
    /** A sync is under way. */
    val running: Boolean = false,
    val progress: SyncProgress? = null,
    /** When this device last synced. */
    val lastSynced: Instant? = null,
    /** The last sync did not finish. */
    val lastFailed: Boolean = false,
    /** The account refused the last sync for want of a subscription. */
    val paused: Boolean = false,
    /** This device holds changes not sent yet; taken as so until it is known. */
    val unsent: Boolean = true,
    val summary: SyncSummary? = null,
    val problem: AccountProblem? = null,
    val problemText: String? = null,
    /** The account holds another library: the account page asks whether to combine them. */
    val combine: Boolean = false,
    /** The sync finished after the dialog was closed, to be said once. */
    val doneUnseen: Boolean = false,
    /** How a combining of two libraries, done in the background, ended (true when they are one), to be said once. */
    val combinedUnseen: Boolean? = null,
    /** The app comes from Google Play or the App Store, whose rules allow no link to pay elsewhere. */
    val storeBuild: Boolean = false,
    /** Where the account can subscribe in the browser, once a sync was refused for want of a subscription; null without one. */
    val checkoutUrl: String? = null,
) {
    /** The sync asked for was refused for want of a subscription. */
    val subscriptionNeeded: Boolean get() = step == SyncStep.FAILED && problem == AccountProblem.SUBSCRIPTION_REQUIRED
}

@OptIn(ExperimentalCoroutinesApi::class)
class SyncPromptViewModel(
    private val sync: SyncRunner,
    private val accounts: AccountRepository,
    storeBuild: Boolean = false,
    private val requests: AccountRequests = AccountRequests(),
) : ViewModel() {
    private val _state = MutableStateFlow(SyncPromptState(available = accounts.available, signedIn = accounts.signedIn.value != null, storeBuild = storeBuild))
    val state: StateFlow<SyncPromptState> = _state.asStateFlow()

    init {
        viewModelScope.launch {
            sync.status.collect { s -> _state.update { it.copy(running = s.running, progress = s.progress, lastSynced = s.lastSynced ?: it.lastSynced, lastFailed = s.problem != null && !s.paused, paused = s.paused) } }
        }
        viewModelScope.launch { accounts.signedIn.collect { email -> _state.update { it.copy(signedIn = email != null) } } }
        viewModelScope.launch { sync.combined.collect { done -> _state.update { it.copy(combinedUnseen = done) } } }
        // Signing in to another account makes everything here unsent to it.
        viewModelScope.launch { accounts.signedIn.flatMapLatest { sync.unsent() }.collect { unsent -> _state.update { it.copy(unsent = unsent) } } }
    }

    /** Asks again, or shows the sync this dialog started while it still runs. */
    fun open() = _state.update {
        if (it.step == SyncStep.SYNCING) it.copy(open = true)
        else it.copy(open = true, step = SyncStep.ASK, summary = null, problem = null, problemText = null, doneUnseen = false)
    }

    /** Closes the dialog; a sync under way goes on. */
    fun close() = _state.update { it.copy(open = false) }

    fun syncNow() {
        if (_state.value.step == SyncStep.SYNCING) return
        _state.update { it.copy(step = SyncStep.SYNCING, summary = null, problem = null, problemText = null) }
        viewModelScope.launch {
            try {
                when (val result = sync.syncNow()) {
                    // Only the reader can choose to combine two libraries, which the account page asks.
                    SyncResult.NeedsCombining -> _state.update { it.copy(step = SyncStep.ASK, combine = it.open, open = false) }
                    is SyncResult.Done -> _state.update { it.copy(step = SyncStep.DONE, summary = result.summary, doneUnseen = !it.open) }
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: AccountException) {
                // The app-wide question about the cleared account takes over from here.
                if (e.problem == AccountProblem.ACCOUNT_CLEARED) return@launch _state.update { it.copy(step = SyncStep.ASK, open = false) }
                val checkout = if (e.problem == AccountProblem.SUBSCRIPTION_REQUIRED) checkout() else null
                _state.update { it.copy(step = SyncStep.FAILED, problem = e.problem, problemText = e.message, checkoutUrl = checkout) }
            } catch (e: Exception) {
                _state.update { it.copy(step = SyncStep.FAILED, problem = AccountProblem.SERVER, problemText = e.message) }
            }
        }
    }

    /** Where the account can subscribe, for the dialog's Subscribe; none in the phone apps. */
    private suspend fun checkout(): String? {
        if (_state.value.storeBuild) return null
        return try {
            accounts.account().plan.checkoutUrl
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            // Without it the dialog still leads to the plans.
            null
        }
    }

    /** The checkout opened in the browser: the account page beneath it reads the plan again until the subscription arrives. */
    fun checkoutOpened() {
        requests.checkoutOpened()
        close()
    }

    fun combineSeen() = _state.update { it.copy(combine = false) }

    fun doneSeen() = _state.update { it.copy(doneUnseen = false) }

    fun combinedSeen() = _state.update { it.copy(combinedUnseen = null) }
}

/** The sync dialog, hosted once for the whole app; [onOpenAccount] leads to the account page. */
@Composable
fun SyncPrompt(viewModel: SyncPromptViewModel, onOpenAccount: () -> Unit, onOpenPlans: () -> Unit) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val toast = rememberToastState()
    LaunchedEffect(state.combine) {
        if (!state.combine) return@LaunchedEffect
        viewModel.combineSeen()
        onOpenAccount()
    }
    LaunchedEffect(state.doneUnseen) {
        if (!state.doneUnseen) return@LaunchedEffect
        toast.show(tr("This device is in sync"))
        viewModel.doneSeen()
    }
    // Wherever the reader went after asking: the account page's sync card says why when it failed.
    LaunchedEffect(state.combinedUnseen) {
        val done = state.combinedUnseen ?: return@LaunchedEffect
        if (done) toast.show(tr("The libraries are combined"))
        else toast.showProblem(tr("The libraries could not be combined"))
        viewModel.combinedSeen()
    }
    ToastHost(toast)
    val uri = LocalUriHandler.current
    when {
        !state.open -> {}
        state.subscriptionNeeded -> SubscriptionNeededDialog(
            state.storeBuild,
            onSeePlans = { viewModel.close(); onOpenPlans() },
            onSubscribe = state.checkoutUrl?.let { url -> { viewModel.checkoutOpened(); onOpenPlans(); uri.openUri(url) } },
            onDismiss = viewModel::close,
        )
        else -> SyncDialog(state, viewModel, onOpenAccount = { viewModel.close(); onOpenAccount() })
    }
}

@Composable
internal fun SyncDialog(state: SyncPromptState, actions: SyncPromptViewModel?, onOpenAccount: () -> Unit) {
    val ready = state.available && state.signedIn
    val close = { actions?.close(); Unit }
    AppDialog(
        onDismissRequest = close,
        modifier = Modifier.testTag("sync-dialog"),
        title = { Text(if (!ready || state.step == SyncStep.ASK) tr("Sync your data?") else tr("Sync")) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(AppSpacing.s)) {
                when {
                    !state.available -> Text(tr("This version of the app has no account service to sign in to."))
                    !state.signedIn -> Text(tr("Sign in to your account to sync your library with your other devices."))
                    state.step == SyncStep.ASK -> Text(tr("Your words, texts, reading and learning setup are brought up to date with your account and your other devices."))
                    state.step == SyncStep.SYNCING -> {
                        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(AppSpacing.m)) {
                            AppSpinner(size = SpinnerSize.Small)
                            Text(tr("Syncing…"))
                        }
                        state.progress?.let(::progressLine)?.let { line ->
                            Text(line, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.testTag("sync-progress"))
                        }
                    }
                    state.step == SyncStep.DONE -> {
                        Text(tr("This device is in sync"))
                        state.summary?.let { done ->
                            Text(
                                tr("Sent: {0} · Taken from other devices: {1}", done.sent, done.changed),
                                style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.testTag("sync-summary"),
                            )
                        }
                    }
                    else -> {
                        val problem = state.problem ?: AccountProblem.SERVER
                        Text(problemTitle(problem, state.problemText), color = MaterialTheme.colorScheme.error, modifier = Modifier.testTag("sync-problem"))
                        problemMessage(problem, state.problemText)?.let { Text(it, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant) }
                    }
                }
            }
        },
        confirmButton = {
            when {
                !ready || state.step == SyncStep.FAILED && state.problem in ACCOUNT_PROBLEMS -> QuietButton(tr("Open Account"), onClick = onOpenAccount)
                state.step == SyncStep.ASK -> QuietButton(tr("Sync now"), onClick = { actions?.syncNow() }, modifier = Modifier.testTag("sync-confirm"))
                state.step == SyncStep.FAILED -> QuietButton(tr("Try again"), onClick = { actions?.syncNow() })
                state.step == SyncStep.DONE -> QuietButton(tr("OK"), onClick = close)
                else -> QuietButton(tr("Close"), onClick = close)
            }
        },
        dismissButton = when {
            !ready || state.step == SyncStep.ASK -> ({ QuietButton(tr("Cancel"), onClick = close) })
            state.step == SyncStep.FAILED -> ({ QuietButton(tr("Close"), onClick = close) })
            else -> null
        },
    )
}

/** The account refused the last sync for want of a subscription: sync waits for one rather than failing. */
internal val SyncStatus.paused: Boolean get() = problem == AccountProblem.SUBSCRIPTION_REQUIRED

/** Problems the account page explains and solves, rather than trying again. */
private val ACCOUNT_PROBLEMS = setOf(AccountProblem.SIGNED_OUT, AccountProblem.NOT_SET_UP, AccountProblem.EMAIL_UNCONFIRMED)

/** What the sync under way is doing, in a line; null while it has nothing to send. */
internal fun progressLine(progress: SyncProgress): String? = when (progress.phase) {
    SyncPhase.SENDING -> progress.total?.takeIf { it > 0 }?.let { tr("Sending {0} of {1}", formatCount(progress.done), formatCount(it)) }
    SyncPhase.RECEIVING -> tr("Taking changes from other devices: {0}", formatCount(progress.done))
    SyncPhase.APPLYING -> progress.total?.takeIf { it > 0 }?.let { tr("Applying {0} of {1}", formatCount(progress.done), formatCount(it)) } ?: tr("Applying…")
}
