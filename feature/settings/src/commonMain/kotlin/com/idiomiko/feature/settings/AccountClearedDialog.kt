package com.idiomiko.feature.settings

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import co.touchlab.kermit.Logger
import com.idiomiko.core.domain.account.AccountClearing
import com.idiomiko.core.domain.account.AccountException
import com.idiomiko.core.domain.account.AccountProblem
import com.idiomiko.core.domain.account.SyncRunner
import com.idiomiko.core.ui.components.AppDialog
import com.idiomiko.core.ui.components.QuietButton
import com.idiomiko.core.ui.i18n.tr
import com.idiomiko.core.ui.theme.AppSpacing
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.drop
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import org.koin.compose.viewmodel.koinViewModel

/** What this device chose to do with the account cleared on another one. */
enum class ClearedAccountChoice { CLEAR_THIS_DEVICE, KEEP_THIS_DEVICE }

data class AccountClearedState(
    val visible: Boolean = false,
    /** The choice being carried out, the dialog staying until it is. */
    val working: ClearedAccountChoice? = null,
    /** Why the last choice could not be carried out. */
    val problem: AccountProblem? = null,
    val problemText: String? = null,
)

/**
 * Asks, wherever a sync found the account cleared on another device, whether this device clears its library too
 * or fills the account again with it; put off, it is asked again at the next sync.
 */
class AccountClearedViewModel(runner: SyncRunner, private val clearing: AccountClearing) : ViewModel() {
    private val local = MutableStateFlow(AccountClearedState())
    private val putOff = MutableStateFlow(false)

    init {
        // Each sync begun after the question was put off asks it again, should it find the account cleared too.
        viewModelScope.launch {
            runner.status.map { it.attempts }.distinctUntilChanged().drop(1).collect { putOff.value = false }
        }
    }

    val state: StateFlow<AccountClearedState> = combine(local, putOff, runner.status) { s, later, status ->
        s.copy(visible = s.working != null || (status.problem == AccountProblem.ACCOUNT_CLEARED && !later))
    }.stateIn(viewModelScope, SharingStarted.Eagerly, AccountClearedState())

    fun choose(choice: ClearedAccountChoice) {
        if (local.value.working != null) return
        local.update { it.copy(working = choice, problem = null, problemText = null) }
        viewModelScope.launch {
            try {
                when (choice) {
                    ClearedAccountChoice.CLEAR_THIS_DEVICE -> clearing.clearThisDevice().forEach { (step, why) -> Logger.w { "Could not clear $step: $why" } }
                    ClearedAccountChoice.KEEP_THIS_DEVICE -> clearing.keepThisDevice()
                }
                local.update { it.copy(working = null) }
            } catch (e: CancellationException) {
                throw e
            } catch (e: AccountException) {
                local.update { it.copy(working = null, problem = e.problem, problemText = e.message) }
            } catch (e: Exception) {
                Logger.w(e) { "Could not go on with the cleared account" }
                local.update { it.copy(working = null, problem = AccountProblem.SERVER, problemText = e.message) }
            }
        }
    }

    fun later() {
        putOff.value = true
        local.update { it.copy(problem = null, problemText = null) }
    }
}

/** The question, hosted once for the whole app. */
@Composable
fun AccountClearedPrompt(viewModel: AccountClearedViewModel = koinViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    if (state.visible) AccountClearedDialog(state, onChoose = viewModel::choose, onLater = viewModel::later)
}

@Composable
internal fun AccountClearedDialog(state: AccountClearedState, onChoose: (ClearedAccountChoice) -> Unit, onLater: () -> Unit) {
    val busy = state.working != null
    AppDialog(
        onDismissRequest = { if (!busy) onLater() },
        modifier = Modifier.testTag("account-cleared-dialog"),
        title = { Text(tr("Your account was cleared")) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(AppSpacing.s)) {
                Text(tr("Your account's synced data was cleared on another device. This device still has its library: clear it too and start over everywhere, or upload it to your account again?"))
                state.problem?.let { problem ->
                    Text(problemTitle(problem, state.problemText), color = MaterialTheme.colorScheme.error, modifier = Modifier.testTag("account-cleared-problem"))
                }
            }
        },
        confirmButton = {
            QuietButton(
                if (state.working == ClearedAccountChoice.CLEAR_THIS_DEVICE) tr("Clearing…") else tr("Clear this device"),
                onClick = { onChoose(ClearedAccountChoice.CLEAR_THIS_DEVICE) },
                enabled = !busy,
                modifier = Modifier.testTag("account-cleared-clear"),
            )
        },
        dismissButton = {
            Row(horizontalArrangement = Arrangement.spacedBy(AppSpacing.s)) {
                QuietButton(tr("Later"), onClick = onLater, enabled = !busy, modifier = Modifier.testTag("account-cleared-later"))
                QuietButton(
                    if (state.working == ClearedAccountChoice.KEEP_THIS_DEVICE) tr("Uploading…") else tr("Upload this device's library"),
                    onClick = { onChoose(ClearedAccountChoice.KEEP_THIS_DEVICE) },
                    enabled = !busy,
                    modifier = Modifier.testTag("account-cleared-keep"),
                )
            }
        },
    )
}
