package com.idiomiko.feature.settings

import com.idiomiko.core.domain.analytics.NoAnalytics
import com.idiomiko.core.domain.analytics.Analytics
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.idiomiko.core.domain.account.AccountClearing
import com.idiomiko.core.domain.account.AccountException
import com.idiomiko.core.domain.account.AccountInfo
import com.idiomiko.core.domain.account.AccountProblem
import com.idiomiko.core.domain.account.AccountRepository
import com.idiomiko.core.domain.account.CouponInfo
import com.idiomiko.core.domain.account.SyncRunner
import com.idiomiko.core.domain.account.SyncResult
import com.idiomiko.core.domain.account.CheckoutException
import com.idiomiko.core.domain.account.IdentityException
import com.idiomiko.core.domain.account.InPlaceCheckout
import com.idiomiko.core.domain.account.PlanPeriod
import com.idiomiko.core.domain.account.WebCheckoutSetup
import com.idiomiko.core.domain.account.IdentitySignIn
import com.idiomiko.core.domain.account.SignInClients
import com.idiomiko.core.domain.account.SignInProvider
import com.idiomiko.core.domain.account.StoreException
import com.idiomiko.core.domain.account.StoreProduct
import com.idiomiko.core.domain.account.Subscriptions
import kotlinx.coroutines.CancellationException
import com.idiomiko.core.domain.account.SyncStatus
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.emptyFlow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlin.time.Duration.Companion.seconds

/** What the account page shows. */
data class AccountUiState(
    /** Whether this build can reach an account service. */
    val available: Boolean = false,
    /** The email of the account this device is signed in to; null when signed out. */
    val signedIn: String? = null,
    val account: AccountInfo? = null,
    /** The first sync would combine this device's library with the account's: the page asks first. */
    val confirmCombine: Boolean = false,
    /** The reader asked to replace one library with the other, and chooses which. */
    val replacing: Boolean = false,
    /** What the store sells here, while the account has no subscription; null until the store answered, empty when it could not. */
    val products: List<StoreProduct>? = null,
    /** Whether the store can restore purchases here. */
    val storeAvailable: Boolean = false,
    /** The providers this app can sign in with, as the service takes them. */
    val signInProviders: List<SignInProvider> = emptyList(),
    /** What is under way, shown with a spinner; null when nothing is. */
    val busy: AccountTask? = null,
    /** What went wrong last, until the next action. */
    val problem: AccountProblem? = null,
    val problemText: String? = null,
    /** A reset code was sent to this address; the page asks for it and a new password. */
    val resetSentTo: String? = null,
    /** The last thing done, said once. */
    val done: AccountDone? = null,
    /** How syncing stands on this device: under way, when it last synced, why it last failed. */
    val sync: SyncStatus = SyncStatus(),
    /** This device holds changes not sent to the account yet; taken as so until it is known. */
    val unsent: Boolean = true,
    /** The words known across the languages being learned, as last counted; null where not counted. */
    val knownWords: Int? = null,
    /** The app comes from Google Play or the App Store, whose rules allow no price or link to pay elsewhere. */
    val storeBuild: Boolean = false,
    /** The reader tried to sync, or signed in to, and the account has no subscription: the page says so once. */
    val subscriptionNeeded: Boolean = false,
    /** Paddle's checkout to open over the web app, while the account has no subscription; null elsewhere. */
    val webCheckout: WebCheckoutSetup? = null,
    /** The checkout could not be opened over the page: the page says so and opens the browser's instead. */
    val checkoutFailed: Boolean = false,
    /** What the coupon code last applied on the Plans page does; null while none is, or once it was changed. */
    val coupon: CouponCheck? = null,
) {
    /** The account's email is still to be confirmed: until then the account can do nothing else. */
    val unconfirmed: Boolean get() = account?.emailVerified == false

    /** Signed out again: what is about the account goes, what is about this device stays. */
    fun signedOut(): AccountUiState = AccountUiState(available = available, sync = sync, unsent = unsent, knownWords = knownWords, storeBuild = storeBuild)
}

/** A coupon code being looked up, or what it does: [info] is null when the service could not tell, which leaves it to the checkout. */
data class CouponCheck(val code: String, val checking: Boolean = false, val info: CouponInfo? = null) {
    val refused: Boolean get() = info?.valid == false
}

/** How often the account is looked at while the email's link may be opened elsewhere. */
private val CHECK_CONFIRMED_EVERY = 5.seconds

/** Which library sync keeps: both, the account's, or this device's. */
enum class LibraryChoice { COMBINE, ACCOUNT, DEVICE }

enum class AccountTask { SIGNING_IN, LOADING, SENDING_CODE, CONFIRMING, SUBSCRIBING, SYNCING, DELETING, PICTURE }

enum class AccountDone { EMAIL_CONFIRMED, CODE_SENT, PASSWORD_RESET, SUBSCRIBED, PURCHASES_RESTORED, SYNCED, ACCOUNT_DELETED, PICTURE_SAVED, PICTURE_REMOVED }

/** The account this device is signed in to, and combining its library with the account's when the reader agrees. */
@OptIn(ExperimentalCoroutinesApi::class)
class AccountViewModel(
    private val accounts: AccountRepository,
    private val sync: SyncRunner,
    /** Buying in the store, in the phone apps; null elsewhere. */
    private val subscriptions: Subscriptions? = null,
    /** Signing in with Google or Apple, where the platform can; null elsewhere. */
    private val identity: IdentitySignIn? = null,
    /** The words known across the languages being learned, for the sync card's vocabulary row. */
    knownWords: Flow<Int> = emptyFlow(),
    /** Anonymous usage counts: an account made or signed in to, and how, which also turns sync on. */
    private val analytics: Analytics = NoAnalytics,
    /** Whether the app comes from a store whose rules allow no price or link to pay elsewhere. */
    storeBuild: Boolean = false,
    private val requests: AccountRequests = AccountRequests(),
    /** Opening the checkout over the page, in the web app; null elsewhere. */
    private val inPlaceCheckout: InPlaceCheckout? = null,
    /** Replacing one library with the other; null where the page cannot. */
    private val clearing: AccountClearing? = null,
) : ViewModel() {
    private var clients = SignInClients()

    private val _state = MutableStateFlow(AccountUiState(storeBuild = storeBuild))
    val state: StateFlow<AccountUiState> = _state.asStateFlow()

    init {
        reload()
        // A sync asked for elsewhere found two libraries: the question is asked here.
        viewModelScope.launch { sync.status.map { it.waitingToCombine }.distinctUntilChanged().collect { waiting -> if (waiting) _state.update { it.copy(confirmCombine = true) } } }
        viewModelScope.launch { sync.status.collect { status -> _state.update { it.copy(sync = status) } } }
        // Signing in to another account makes everything here unsent to it.
        viewModelScope.launch { accounts.signedIn.flatMapLatest { sync.unsent() }.collect { unsent -> _state.update { it.copy(unsent = unsent) } } }
        viewModelScope.launch { knownWords.collect { words -> _state.update { it.copy(knownWords = words) } } }
        // Signed out from the bar's account menu, the page shows the sign-in again.
        viewModelScope.launch {
            accounts.signedIn.collect { email ->
                if (email == null && _state.value.signedIn != null) {
                    _state.update { it.signedOut() }
                    offerProviders()
                }
            }
        }
    }

    /** Reads what the account holds again, when signed in. */
    fun reload() {
        _state.update { it.copy(available = accounts.available, signedIn = accounts.signedIn.value) }
        if (accounts.signedIn.value != null) work(AccountTask.LOADING) { load() } else offerProviders()
    }

    /** Asks the service which providers it takes, for the sign-in to offer the ones this app can use. */
    private fun offerProviders() {
        val identity = identity ?: return
        if (!accounts.available) return
        viewModelScope.launch {
            clients = accounts.signInClients()
            _state.update { it.copy(signInProviders = identity.offers(clients)) }
        }
    }

    /** Signs in with [provider]: the platform asks the person there, and the service checks the token it gives. */
    fun signInWith(provider: SignInProvider) = work(AccountTask.SIGNING_IN) {
        val credential = identity?.credential(provider, clients) ?: return@work
        accounts.signInWith(provider, credential)
        analytics.event("signed_in", mapOf("with" to provider.name.lowercase()))
        loadSignedIn()
    }

    fun signIn(email: String, password: String) = work(AccountTask.SIGNING_IN) {
        accounts.signIn(email.trim(), password)
        analytics.event("signed_in", mapOf("with" to "email"))
        loadSignedIn()
    }

    fun register(email: String, password: String) = work(AccountTask.SIGNING_IN) {
        accounts.register(email.trim(), password)
        analytics.event("signed_up", mapOf("with" to "email"))
        // A new account is not met with the question of subscribing; the plans are on their page.
        load()
    }

    fun signOut() = work(AccountTask.LOADING) {
        accounts.signOut()
        _state.update { it.signedOut() }
        offerProviders()
    }

    fun sendCode() = work(AccountTask.SENDING_CODE) {
        accounts.sendConfirmationCode()
        _state.update { it.copy(done = AccountDone.CODE_SENT) }
    }

    fun confirm(code: String) = work(AccountTask.CONFIRMING) {
        accounts.confirmEmail(code.trim())
        load()
    }

    /**
     * Looks every few seconds whether the email was confirmed with the link in it, opened on whatever device,
     * until it is. A look that fails is no problem to say: the next one tells.
     */
    suspend fun awaitConfirmation() {
        while (_state.value.unconfirmed) {
            delay(CHECK_CONFIRMED_EVERY)
            // Something else under way reads the account itself.
            if (_state.value.busy != null) continue
            try {
                if (accounts.account().emailVerified) load()
            } catch (e: AccountException) {
                if (e.problem == AccountProblem.SIGNED_OUT) return reload()
            }
        }
    }

    fun forgotPassword(email: String) = work(AccountTask.SENDING_CODE) {
        accounts.forgotPassword(email.trim())
        _state.update { it.copy(resetSentTo = email.trim()) }
    }

    fun resetPassword(code: String, password: String) = work(AccountTask.SIGNING_IN) {
        val email = _state.value.resetSentTo ?: return@work
        accounts.resetPassword(email, code.trim(), password)
        accounts.signIn(email, password)
        _state.update { it.copy(resetSentTo = null, done = AccountDone.PASSWORD_RESET) }
        loadSignedIn()
    }

    fun cancelReset() = _state.update { it.copy(resetSentTo = null, problem = null, problemText = null) }

    /** Moving to another form, or away from the page, leaves the last problem behind. */
    fun problemSeen() = _state.update { it.copy(problem = null, problemText = null) }

    /**
     * Syncs. A failure is said by the sync card, from the sync's own status, rather than again above it; a sync
     * the account refuses for want of a subscription is also said once, with the plan read again for its checkout.
     */
    fun syncNow() = work(AccountTask.SYNCING, sayProblem = false) {
        val result = try {
            sync.syncNow()
        } catch (e: AccountException) {
            if (e.problem != AccountProblem.SUBSCRIPTION_REQUIRED) throw e
            try {
                load()
            } finally {
                _state.update { it.copy(subscriptionNeeded = true) }
            }
            return@work
        }
        when (result) {
            SyncResult.NeedsCombining -> _state.update { it.copy(confirmCombine = true) }
            is SyncResult.Done -> _state.update { it.copy(confirmCombine = false, done = AccountDone.SYNCED) }
        }
    }

    /** Combines the two libraries, the reader's answer to the page's question: the question goes, and the work goes on in the background. */
    fun combine() {
        _state.update { it.copy(confirmCombine = false) }
        sync.combine()
    }

    fun cancelCombine() = _state.update { it.copy(confirmCombine = false) }

    /** Asks which library replaces the other, at any time. */
    fun replaceLibrary() = _state.update { it.copy(replacing = true) }

    fun cancelReplace() = _state.update { it.copy(replacing = false) }

    /**
     * The reader's choice of library, when this device's and the account's differ or at any time: both combined,
     * the account's in place of this device's, or this device's in place of the account's.
     */
    fun chooseLibrary(choice: LibraryChoice) {
        _state.update { it.copy(confirmCombine = false, replacing = false) }
        val clearing = clearing
        when {
            choice == LibraryChoice.COMBINE -> sync.combine()
            clearing == null -> Unit
            else -> work(AccountTask.SYNCING) {
                if (choice == LibraryChoice.ACCOUNT) clearing.useAccountLibrary() else clearing.useDeviceLibrary()
                _state.update { it.copy(done = AccountDone.SYNCED) }
            }
        }
    }

    fun subscriptionSeen() = _state.update { it.copy(subscriptionNeeded = false) }


    /** The checkout opened in the browser: the plan is read again until the subscription arrives, so sync works at once. */
    fun checkoutOpened() {
        requests.checkoutOpened()
        watchCheckout()
    }

    private var couponCheck: Job? = null

    /** The code in the field changed: what was said of the one before no longer holds. */
    fun couponChanged() {
        couponCheck?.cancel()
        _state.update { it.copy(coupon = null) }
    }

    fun applyCoupon(code: String) {
        if (code.isEmpty()) return
        couponCheck?.cancel()
        couponCheck = viewModelScope.launch { checkCoupon(code) }
    }

    private suspend fun checkCoupon(code: String): CouponCheck {
        _state.update { it.copy(coupon = CouponCheck(code, checking = true)) }
        val check = CouponCheck(code, info = accounts.coupon(code))
        _state.update { it.copy(coupon = check) }
        return check
    }

    /**
     * Runs [open], which opens the browser's checkout, unless the coupon [code] is refused: the checkout would
     * ask the full price without a word. A code not applied yet is looked up first.
     */
    fun subscribeInBrowser(code: String, open: () -> Unit) {
        val go = { checkoutOpened(); open() }
        val known = _state.value.coupon?.takeIf { it.code == code && !it.checking }
        // At once where it can be, as a browser may block a tab opened some time after the press.
        if (code.isEmpty() || known?.refused == false) return go()
        if (known != null) return
        couponCheck?.cancel()
        couponCheck = viewModelScope.launch { if (!checkCoupon(code).refused) go() }
    }

    /** Opens the checkout of [period]'s price over the page; once paid, the plan is read again until the subscription arrives. */
    fun subscribeInPlace(period: PlanPeriod) {
        val state = _state.value
        val checkout = inPlaceCheckout ?: return
        val setup = state.webCheckout ?: return
        val account = state.account ?: return
        val price = setup.price(period) ?: return
        viewModelScope.launch {
            try {
                if (checkout.open(setup, price, account.email, account.id)) checkoutOpened()
            } catch (e: CancellationException) {
                throw e
            } catch (_: CheckoutException) {
                _state.update { it.copy(checkoutFailed = true) }
            }
        }
    }

    fun checkoutFailureSeen() = _state.update { it.copy(checkoutFailed = false) }

    private var checkout: Job? = null

    private fun watchCheckout() {
        if (checkout?.isActive == true) return
        checkout = viewModelScope.launch {
            while (requests.awaitingCheckout) {
                delay(requests.checkPlanEvery)
                val account = try {
                    accounts.account()
                } catch (e: CancellationException) {
                    throw e
                } catch (_: Exception) {
                    // Offline for a moment, or signed out meanwhile: the next look tells.
                    continue
                }
                _state.update { it.copy(account = account) }
                if (account.plan.active) return@launch subscribed()
            }
        }
    }

    private fun subscribed() {
        sync.accountReady()
        requests.checkoutDone()
        _state.update { it.copy(done = AccountDone.SUBSCRIBED) }
    }

    fun deleteAccount() = work(AccountTask.DELETING) {
        accounts.deleteAccount()
        _state.update { it.signedOut().copy(done = AccountDone.ACCOUNT_DELETED) }
        offerProviders()
    }

    fun doneSeen() = _state.update { it.copy(done = null) }

    /** Makes [image], a JPEG, the account's picture; the bar's avatar follows once the account is read again. */
    fun uploadPicture(image: ByteArray) = work(AccountTask.PICTURE) {
        accounts.uploadPicture(image)
        load()
        _state.update { it.copy(done = AccountDone.PICTURE_SAVED) }
    }

    /** Removes the uploaded picture, showing Google's again where the account has one. */
    fun removePicture() = work(AccountTask.PICTURE) {
        accounts.removePicture()
        load()
        _state.update { it.copy(done = AccountDone.PICTURE_REMOVED) }
    }

    /** Signing in is asking to sync: an account without a subscription is told at once that sync needs one. */
    private suspend fun loadSignedIn() {
        load()
        val account = _state.value.account ?: return
        if (account.emailVerified && !account.plan.active) _state.update { it.copy(subscriptionNeeded = true) }
    }

    private suspend fun load() {
        val account = accounts.account()
        _state.update {
            // Confirmed since the last look, by the code here or the email's link anywhere.
            val confirmed = it.unconfirmed && account.emailVerified && it.account?.id == account.id
            it.copy(
                signedIn = accounts.signedIn.value, account = account, storeAvailable = subscriptions != null,
                done = if (confirmed) AccountDone.EMAIL_CONFIRMED else it.done,
            )
        }
        if (!account.emailVerified) return
        if (inPlaceCheckout != null && !account.plan.active && _state.value.webCheckout == null) {
            viewModelScope.launch { accounts.webCheckout()?.let { setup -> _state.update { it.copy(webCheckout = setup) } } }
        }
        if (requests.awaitingCheckout) if (account.plan.active) subscribed() else watchCheckout()
        else if (account.plan.active) sync.accountReady()
        // The store answers in its own time, and one that cannot be reached leaves the page without plans to buy.
        val store = subscriptions ?: return
        if (account.plan.active) return _state.update { it.copy(products = emptyList()) }
        viewModelScope.launch {
            val products = try {
                store.products()
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
                emptyList()
            }
            _state.update { it.copy(products = products) }
        }
    }

    /** Buys the store's [productId] for this account; the plan is read again once the service has the purchase. */
    fun subscribe(productId: String) = work(AccountTask.SUBSCRIBING) {
        val store = subscriptions ?: return@work
        if (!store.subscribe(productId)) return@work
        load()
        _state.update { it.copy(done = AccountDone.SUBSCRIBED) }
    }

    /** Hands the service the subscriptions this store account already holds. */
    fun restorePurchases() = work(AccountTask.SUBSCRIBING) {
        val store = subscriptions ?: return@work
        store.restore()
        load()
        _state.update { it.copy(done = AccountDone.PURCHASES_RESTORED) }
    }

    /** Runs [action] as [task]; a failure is kept for the page to say, and signing out elsewhere shows the sign-in again. */
    private fun work(task: AccountTask, sayProblem: Boolean = true, action: suspend () -> Unit) {
        if (_state.value.busy != null) return
        _state.update { it.copy(busy = task, problem = null, problemText = null, done = null) }
        viewModelScope.launch {
            try {
                action()
            } catch (e: CancellationException) {
                throw e
            } catch (e: AccountException) {
                _state.update {
                    val signedOut = e.problem == AccountProblem.SIGNED_OUT
                    if (signedOut) it.signedOut().copy(problem = e.problem, problemText = e.message)
                    else if (sayProblem) it.copy(problem = e.problem, problemText = e.message) else it
                }
                if (e.problem == AccountProblem.SIGNED_OUT) offerProviders()
            } catch (e: IdentityException) {
                _state.update { it.copy(problem = AccountProblem.INVALID, problemText = e.message) }
            } catch (e: StoreException) {
                _state.update { it.copy(problem = AccountProblem.INVALID, problemText = e.message) }
            } catch (e: Exception) {
                if (sayProblem) _state.update { it.copy(problem = AccountProblem.SERVER, problemText = e.message) }
            } finally {
                _state.update { it.copy(busy = null) }
            }
        }
    }
}
