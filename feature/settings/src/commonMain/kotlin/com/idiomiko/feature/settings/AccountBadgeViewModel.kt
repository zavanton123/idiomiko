package com.idiomiko.feature.settings

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.idiomiko.core.domain.account.AccountException
import com.idiomiko.core.domain.account.AccountProfile
import com.idiomiko.core.domain.account.AccountRepository
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch

/** Who the app's bar shows as signed in, with the image of their picture once it is fetched. */
data class AccountBadgeState(
    val profile: AccountProfile? = null,
    val picture: ByteArray? = null,
    /** Where to subscribe in the browser, while the account has no subscription. */
    val checkoutUrl: String? = null,
)

/**
 * The account behind the bar's avatar. Each time the device is signed in, at launch too, the service
 * is asked once for the account's latest name and picture; the picture is fetched when it changes.
 */
class AccountBadgeViewModel(private val accounts: AccountRepository) : ViewModel() {
    private val _state = MutableStateFlow(AccountBadgeState(accounts.profile.value))
    val state: StateFlow<AccountBadgeState> = _state.asStateFlow()

    init {
        viewModelScope.launch {
            accounts.signedIn.map { it != null }.distinctUntilChanged().collect { signedIn ->
                if (signedIn) readPlan() else _state.update { it.copy(checkoutUrl = null) }
            }
        }
        viewModelScope.launch {
            accounts.profile.collectLatest { profile ->
                // The same picture under a new name or email is not fetched again.
                val kept = _state.value.picture.takeIf { profile?.picture != null && profile.picture == _state.value.profile?.picture }
                _state.update { it.copy(profile = profile, picture = kept) }
                if (profile?.picture != null && kept == null) {
                    val picture = accounts.picture()
                    _state.update { it.copy(picture = picture) }
                }
            }
        }
    }

    /** Reads the plan again, as the account menu opens, so that Subscribe is offered only while there is no subscription. */
    fun refreshPlan() {
        if (accounts.signedIn.value == null) return
        viewModelScope.launch { readPlan() }
    }

    /** The account's latest name and picture come with it; its plan says whether to offer the checkout. */
    private suspend fun readPlan() {
        try {
            val plan = accounts.account().plan
            _state.update { it.copy(checkoutUrl = plan.checkoutUrl.takeIf { !plan.active }) }
        } catch (_: AccountException) {
            // Offline, or signed out meanwhile: the bar keeps what the device has.
        }
    }

    /** Signs this device out, as the Account page's Sign out does; the avatar goes once the device is signed out. */
    fun signOut() {
        viewModelScope.launch {
            try {
                accounts.signOut()
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
                // The device forgets the sign-in first, so it is signed out here even when the service cannot be told.
            }
        }
    }
}
