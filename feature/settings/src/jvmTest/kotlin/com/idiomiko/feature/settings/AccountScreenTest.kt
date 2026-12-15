package com.idiomiko.feature.settings

import com.idiomiko.core.ui.LocalPlansOffered
import com.idiomiko.core.ui.LocalStorePlanSource
import com.idiomiko.core.ui.navigation.Route
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.graphics.toAwtImage
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.platform.UriHandler
import androidx.compose.ui.test.ComposeUiTest
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.text.TextLayoutResult
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.hasAnyAncestor
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.isDialog
import androidx.compose.ui.test.isRoot
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextClearance
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.test.runDesktopComposeUiTest
import com.idiomiko.core.domain.account.AccountException
import com.idiomiko.core.domain.account.AccountInfo
import com.idiomiko.core.domain.account.AccountProblem
import com.idiomiko.core.domain.account.AccountRepository
import com.idiomiko.core.domain.account.SyncRunner
import com.idiomiko.core.domain.account.LibrarySync
import com.idiomiko.core.domain.account.Plan
import com.idiomiko.core.domain.account.PlanPeriod
import com.idiomiko.core.domain.account.CheckoutException
import com.idiomiko.core.domain.account.IdentitySignIn
import com.idiomiko.core.domain.account.InPlaceCheckout
import com.idiomiko.core.domain.account.WebCheckoutSetup
import com.idiomiko.core.domain.account.SignInClients
import com.idiomiko.core.domain.account.SignInProvider
import com.idiomiko.core.domain.account.SignedInDevice
import com.idiomiko.core.domain.account.StoreException
import com.idiomiko.core.domain.account.StoreProduct
import com.idiomiko.core.domain.account.StoreProducts
import com.idiomiko.core.domain.account.StorePurchases
import com.idiomiko.core.domain.account.StoreReceipt
import com.idiomiko.core.domain.account.Subscriptions
import com.idiomiko.core.domain.account.SyncProgress
import com.idiomiko.core.domain.account.SyncSummary
import com.idiomiko.core.ui.components.AccountBadge
import com.idiomiko.core.ui.components.LocalAccountBadge
import com.idiomiko.core.ui.components.ProvideWindowWidth
import androidx.compose.ui.test.assertIsSelected
import com.idiomiko.core.ui.theme.IdiomikoTheme
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.emptyFlow
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.runBlocking
import java.io.File
import javax.imageio.ImageIO
import kotlin.test.Test
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import androidx.compose.runtime.mutableStateOf
import com.idiomiko.core.domain.account.CouponInfo
import androidx.compose.ui.test.assertTextContains
import androidx.compose.ui.test.assertTextEquals
import kotlin.test.assertEquals
import kotlin.test.assertTrue
import kotlin.time.Duration.Companion.milliseconds
import kotlin.time.Duration.Companion.minutes
import kotlin.time.Instant

/** The account page signed out and in: signing in, confirming the email, the plan, combining two libraries. */
@OptIn(ExperimentalTestApi::class)
class AccountScreenTest {

    /** One account with this password, its email not confirmed until the code 123456 is given. */
    private class FakeAccounts(
        override val available: Boolean = true,
        var active: Boolean = true,
        val checkoutUrl: String? = null,
        val manageUrl: String? = null,
        val activeUntil: Instant? = Instant.parse("2027-01-31T12:00:00Z"),
        val source: String = "paddle",
        var period: PlanPeriod? = null,
        val webCheckout: WebCheckoutSetup? = null,
        val renewsAt: Instant? = null,
        val freeForever: Boolean = false,
        /** What each coupon code does; null for one the service cannot check. */
        val coupons: Map<String, CouponInfo?> = emptyMap(),
    ) : AccountRepository {
        val asked = mutableListOf<String>()
        override suspend fun coupon(code: String): CouponInfo? { asked += code; return if (code in coupons) coupons[code] else CouponInfo(valid = false) }
        override suspend fun webCheckout() = webCheckout
        override val signedIn = MutableStateFlow<String?>(null)
        var confirmed = true
        val reported = mutableListOf<StoreReceipt>()
        var uploaded: ByteArray? = null

        private fun info() = AccountInfo(
            "reader@example.com", confirmed, true, emptyList(), Plan(active, activeUntil.takeIf { active }, source.takeIf { active }, checkoutUrl, manageUrl, period.takeIf { active }, renewsAt, freeForever), id = "u1",
            picture = uploaded?.let { "u1" }, ownPicture = uploaded != null,
        )
        override suspend fun uploadPicture(image: ByteArray) { uploaded = image }
        override suspend fun removePicture() { uploaded = null }
        override suspend fun register(email: String, password: String) = signIn(email, password)
        override suspend fun signIn(email: String, password: String): AccountInfo {
            if (password !in setOf("correct horse", "Correct-horse-7")) throw AccountException(AccountProblem.BAD_CREDENTIALS, "Wrong email or password")
            signedIn.value = email
            return info()
        }
        override suspend fun signOut() { signedIn.value = null }
        override suspend fun account() = info()
        override suspend fun sendConfirmationCode() {}
        override suspend fun confirmEmail(code: String) {
            if (code != "123456") throw AccountException(AccountProblem.WRONG_CODE, "Wrong code")
            confirmed = true
        }
        override suspend fun forgotPassword(email: String) {}
        override suspend fun resetPassword(email: String, code: String, password: String) {
            if (code != "123456") throw AccountException(AccountProblem.WRONG_CODE, "That code is wrong or has expired")
        }
        override suspend fun devices() = listOf(
            SignedInDevice("desk", "Studio Mac", "desktop", Instant.parse("2026-10-26T09:00:00Z"), current = true),
            SignedInDevice("phone", "Pixel 9", "android", Instant.parse("2026-10-25T21:30:00Z"), current = false),
        )
        override suspend fun signOutDevice(id: String) {}
        override suspend fun deleteAccount() { signedIn.value = null }
        override suspend fun reportPurchase(receipt: StoreReceipt) { reported += receipt }
        override suspend fun signInClients() = SignInClients(googleDesktop = "desktop-client")
        override suspend fun signInWith(provider: SignInProvider, idToken: String): AccountInfo {
            if (idToken != "id-token-1") throw AccountException(AccountProblem.INVALID, "Not a token")
            signedIn.value = "google-user@example.com"
            return info()
        }
    }

    /** The addresses the page opened in the browser. */
    private val opened = mutableListOf<String>()
    private val navigated = mutableListOf<Route>()

    /** What syncs the page shown last, as asked from elsewhere in the app. */
    private lateinit var runner: SyncRunner

    /** A library that holds changes not sent yet while [unsent], until it syncs. */
    private class FakeSync(var combining: Boolean = false, unsent: Boolean = false, private val synced: Instant? = null, var refusal: AccountProblem? = null) : LibrarySync {
        var syncs = 0
        val unsentNow = MutableStateFlow(unsent)
        override suspend fun syncNow(progress: (SyncProgress) -> Unit): SyncSummary {
            refusal?.let { throw AccountException(it, "Sync needs an active subscription") }
            syncs++; combining = false; unsentNow.value = false; return SyncSummary(sent = 3, received = 5, changed = 2)
        }
        override suspend fun needsCombining() = combining
        override fun unsent() = unsentNow
        override fun lastSynced() = synced
    }

    /** A store that sells both plans, or that cannot be reached while [offline]. */
    private class FakeStore(val offline: Boolean = false) : StorePurchases {
        val bought = mutableListOf<Pair<String, String>>()
        override suspend fun products(ids: List<String>): List<StoreProduct> {
            if (offline) throw StoreException("The App Store cannot be reached")
            return listOf(StoreProduct(StoreProducts.MONTHLY, "Monthly", "€3.99"), StoreProduct(StoreProducts.YEARLY, "Yearly", "€29.99"))
        }
        override suspend fun buy(productId: String, accountId: String): StoreReceipt { bought += productId to accountId; return StoreReceipt.GooglePlay(productId, "token-1") }
        override suspend fun owned() = listOf<StoreReceipt>(StoreReceipt.GooglePlay(StoreProducts.YEARLY, "token-0"))
    }

    /** Paddle's overlay as the web app opens it: the checkouts asked for, each paid unless [fails] or [closes]. */
    private class FakeOverlay(var fails: Boolean = false, var closes: Boolean = false) : InPlaceCheckout {
        val opened = mutableListOf<List<String>>()
        override suspend fun open(setup: WebCheckoutSetup, priceId: String, email: String, accountId: String): Boolean {
            if (fails) throw CheckoutException("The checkout could not be loaded")
            opened += listOf(priceId, email, accountId)
            return !closes
        }
    }

    /** Google, as the desktop reaches it: the person signs in, or [cancels]. */
    private class FakeIdentity(var cancels: Boolean = false) : IdentitySignIn {
        override fun offers(clients: SignInClients) = listOfNotNull(SignInProvider.GOOGLE.takeIf { clients.googleDesktop != null })
        override suspend fun idToken(provider: SignInProvider, clients: SignInClients) = if (cancels) null else "id-token-1"
    }

    private fun ComposeUiTest.show(
        accounts: FakeAccounts, sync: LibrarySync = FakeSync(), store: StorePurchases? = null, identity: IdentitySignIn? = null, knownWords: Int? = null,
        storeBuild: Boolean = false, requests: AccountRequests = AccountRequests(), overlay: InPlaceCheckout? = null, plans: Boolean = false,
        plansOffered: Boolean = true, storeSource: String? = null,
    ): AccountViewModel {
        runner = SyncRunner(sync)
        val viewModel = AccountViewModel(
            accounts, runner, store?.let { Subscriptions(it, accounts) }, identity, knownWords?.let { flowOf(it) } ?: emptyFlow(), storeBuild = storeBuild,
            requests = requests, inPlaceCheckout = overlay,
        )
        setContent {
            CompositionLocalProvider(LocalUriHandler provides object : UriHandler { override fun openUri(uri: String) { opened += uri } }, LocalPlansOffered provides plansOffered, LocalStorePlanSource provides storeSource) {
                IdiomikoTheme {
                    ProvideWindowWidth {
                        if (plans) PlansScreen(onNavigate = { navigated += it }, onBack = {}, viewModel = viewModel)
                        else AccountScreen(onNavigate = { navigated += it }, onBack = {}, viewModel = viewModel)
                    }
                }
            }
        }
        waitForIdle()
        return viewModel
    }

    private fun ComposeUiTest.save(env: String, suffix: String = "") {
        System.getenv(env)?.let { waitForIdle(); ImageIO.write(onAllNodes(isRoot())[0].captureToImage().toAwtImage(), "png", File(it.replace(".png", "$suffix.png"))) }
    }

    @Test
    fun signingInWithGoogle() = runDesktopComposeUiTest(width = 1800, height = 1600) {
        val accounts = FakeAccounts()
        val identity = FakeIdentity(cancels = true)
        show(accounts, identity = identity)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-google").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(0, onAllNodesWithTag("account-apple").fetchSemanticsNodes().size, "the service takes no Apple sign-in here")
        // The page sits in the middle of a wide window.
        val page = onNodeWithTag("account-page").fetchSemanticsNode().boundsInRoot
        val window = onAllNodes(isRoot())[0].fetchSemanticsNode().boundsInRoot
        assertEquals(page.left - window.left, window.right - page.right, 2f)
        save("ACCOUNT_SCREENSHOT", "-providers")
        onNodeWithText("Continue with Google").performClick()
        waitForIdle()
        assertEquals(null, accounts.signedIn.value, "given up in the browser")

        identity.cancels = false
        onNodeWithText("Continue with Google").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-card").fetchSemanticsNodes().isNotEmpty() }
        assertEquals("google-user@example.com", accounts.signedIn.value)
    }

    /** Sign out in the bar's account menu signs the device out as the page's own button does, and the page asks to sign in again. */
    @Test
    fun signingOutFromTheAccountMenu() = runDesktopComposeUiTest(width = 1586, height = 1000) {
        val accounts = FakeAccounts()
        runBlocking { accounts.signIn("reader@example.com", "correct horse") }
        val badge = AccountBadgeViewModel(accounts)
        runner = SyncRunner(FakeSync())
        val viewModel = AccountViewModel(accounts, runner)
        setContent {
            IdiomikoTheme {
                ProvideWindowWidth {
                    CompositionLocalProvider(LocalAccountBadge provides AccountBadge("reader@example.com", "Ana Reader", null, signOut = badge::signOut) {}) {
                        AccountScreen(onNavigate = {}, onBack = {}, viewModel = viewModel)
                    }
                }
            }
        }
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-card").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("settings-sidebar").assertDoesNotExist()
        onNodeWithTag("account-avatar").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-menu").fetchSemanticsNodes().isNotEmpty() }
        shot("NAV_MENU_SCREENSHOT", "-signed-in")
        onNodeWithTag("account-menu-sign-out").performClick()
        waitUntil(timeoutMillis = 5_000) { accounts.signedIn.value == null }
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-email").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(0, onAllNodesWithTag("account-card").fetchSemanticsNodes().size)
    }

    /** The open person menu over the signed-out page, as the window shows it. */
    @Test
    fun signedOutTheAccountMenuSaysSo() = runDesktopComposeUiTest(width = 1586, height = 1000) {
        show(FakeAccounts(), identity = FakeIdentity())
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-google").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("account-button").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("Not signed in").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("Sign out").assertDoesNotExist()
        shot("NAV_MENU_SCREENSHOT", "-signed-out")
    }

    /** The window as it shows, the menus over the page included, saved where the environment variable [env] says. */
    private fun ComposeUiTest.shot(env: String, suffix: String) {
        val path = System.getenv(env) ?: return
        waitForIdle()
        val roots = onAllNodes(isRoot())
        val page = roots[0].captureToImage().toAwtImage()
        val canvas = java.awt.image.BufferedImage(page.width, page.height, java.awt.image.BufferedImage.TYPE_INT_ARGB)
        val g = canvas.createGraphics()
        g.drawImage(page, 0, 0, null)
        for (i in 1 until roots.fetchSemanticsNodes().size) {
            val bounds = roots[i].fetchSemanticsNode().boundsInWindow
            g.drawImage(roots[i].captureToImage().toAwtImage(), bounds.left.toInt(), bounds.top.toInt(), null)
        }
        g.dispose()
        ImageIO.write(canvas, "png", File(path.replace(".png", "$suffix.png")))
    }

    @Test
    fun signedOutAWideWindowShowsWhatAnAccountGivesBesideTheForm() = runDesktopComposeUiTest(width = 1586, height = 1000) {
        show(FakeAccounts(), identity = FakeIdentity())
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-google").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("Your learning, everywhere").assertExists()
        onNodeWithText("Sign in, and subscribe to Idiomiko Sync to keep your books, vocabulary, progress and settings the same on all your devices.").assertExists()
        onNodeWithText("Pick up exactly where you left off").assertExists()
        onNodeWithTag("account-mascot").assertExists()
        onNodeWithText("Welcome back").assertExists()
        onNodeWithText("or").assertExists()
        val pitch = onNodeWithTag("account-pitch").fetchSemanticsNode().boundsInRoot
        val email = onNodeWithTag("account-email").fetchSemanticsNode().boundsInRoot
        assertTrue(pitch.right <= email.left, "the form stands beside the panel")
        save("ACCOUNT_SCREENSHOT", "-signed-out-wide")

        onNodeWithTag("account-switch").performClick()
        onNodeWithText("Create your account").assertExists()
        onNodeWithText("Already have an account?").assertExists()
        onNodeWithText("At least 8 characters").assertExists()
        assertEquals(0, onAllNodesWithTag("account-forgot").fetchSemanticsNodes().size, "no reset while making an account")
        save("ACCOUNT_SCREENSHOT", "-create-account")
        onNodeWithTag("account-switch").performClick()
        onNodeWithText("Welcome back").assertExists()
    }

    /** Beside the settings sidebar, a window not much wider than the card needs keeps the panel beside the form. */
    @Test
    fun signedOutANarrowerWideWindowKeepsThePanelBesideTheForm() = runDesktopComposeUiTest(width = 1100, height = 1000) {
        show(FakeAccounts(), identity = FakeIdentity())
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-google").fetchSemanticsNodes().isNotEmpty() }
        val pitch = onNodeWithTag("account-pitch").fetchSemanticsNode().boundsInRoot
        val email = onNodeWithTag("account-email").fetchSemanticsNode().boundsInRoot
        assertTrue(pitch.right <= email.left, "the form stands beside the panel")
        save("ACCOUNT_SCREENSHOT", "-signed-out-medium")
    }

    @Test
    fun signedOutAPhoneHasTheHeadlineAboveTheForm() = runDesktopComposeUiTest(width = 400, height = 1100) {
        show(FakeAccounts(), identity = FakeIdentity(), storeBuild = true)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-google").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("Your learning, everywhere").assertExists()
        // The phone apps' stores allow no word on buying elsewhere.
        onNodeWithText("Sign in to use your Idiomiko account. Sync is available to Idiomiko Sync subscribers.").assertExists()
        assertEquals(0, onAllNodesWithText("Continue on any device").fetchSemanticsNodes().size, "the phone keeps only the headline")
        val pitch = onNodeWithTag("account-pitch").fetchSemanticsNode().boundsInRoot
        val email = onNodeWithTag("account-email").fetchSemanticsNode().boundsInRoot
        assertTrue(pitch.bottom <= email.top, "the headline is above the form")
        save("ACCOUNT_SCREENSHOT", "-signed-out-phone")
    }

    /** Where the store builds offer no plans, signing in mentions no subscription, plan or price. */
    @Test
    fun signedOutWithoutPlansOfferedThePitchNamesNoSubscription() = runDesktopComposeUiTest(width = 400, height = 1100) {
        show(FakeAccounts(), identity = FakeIdentity(), storeBuild = true, plansOffered = false)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-google").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("Sign in to use your Idiomiko account and sync between your devices.").assertExists()
        for (word in listOf("subscri", "plan", "\$")) assertEquals(0, onAllNodesWithText(word, substring = true, ignoreCase = true).fetchSemanticsNodes().size, word)
        save("ACCOUNT_SCREENSHOT", "-signed-out-no-plans")
    }

    @Test
    fun creatingAnAccountSignsIn() = runDesktopComposeUiTest(width = 1400, height = 1100) {
        val accounts = FakeAccounts(active = false)
        show(accounts)
        onNodeWithTag("account-switch").performClick()
        onNodeWithTag("account-email").performTextInput("new@example.com")
        onNodeWithTag("account-submit").assertIsNotEnabled()
        // A weak password is named so and its unmet rules stay open; it is not sent.
        onNodeWithTag("account-password").performTextInput("correct horse")
        onNodeWithTag("password-strength").assertTextContains("Weak", substring = true)
        onNodeWithTag("account-submit").assertIsNotEnabled()
        onNodeWithTag("account-password").performTextClearance()
        onNodeWithTag("account-password").performTextInput("Correct-horse-7")
        onNodeWithTag("password-strength").assertTextContains("Strong", substring = true)
        onNodeWithTag("account-submit").assertIsNotEnabled()
        // The confirmation must match.
        onNodeWithTag("account-password-confirm").performTextInput("Correct-horse-8")
        onNodeWithTag("account-password-mismatch", useUnmergedTree = true).assertExists()
        onNodeWithTag("account-submit").assertIsNotEnabled()
        save("ACCOUNT_SCREENSHOT", "-create-mismatch")
        onNodeWithTag("account-password-confirm").performTextClearance()
        onNodeWithTag("account-password-confirm").performTextInput("Correct-horse-7")
        onNodeWithTag("account-password-mismatch", useUnmergedTree = true).assertDoesNotExist()
        onNodeWithText("Create account").assertExists()
        onNodeWithTag("account-submit").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-card").fetchSemanticsNodes().isNotEmpty() }
        assertEquals("new@example.com", accounts.signedIn.value)
        waitForIdle()
        onNodeWithTag("subscription-needed").assertDoesNotExist()
    }

    /** An address that is not one keeps the buttons off, and is pointed out once the field is left. */
    @Test
    fun aMistypedEmailIsPointedOutAndNotSent() = runDesktopComposeUiTest(width = 1400, height = 1100) {
        val accounts = FakeAccounts()
        show(accounts)
        onNodeWithTag("account-email").performTextInput("zavanton")
        onNodeWithTag("account-email-error", useUnmergedTree = true).assertDoesNotExist()
        onNodeWithTag("account-password").performClick().performTextInput("correct horse")
        onNodeWithTag("account-email-error", useUnmergedTree = true).assertTextEquals("Enter a valid email address")
        onNodeWithTag("account-forgot").assertIsNotEnabled()
        onNodeWithTag("account-submit").assertIsNotEnabled()

        onNodeWithTag("account-email").performTextInput("@example.com")
        onNodeWithTag("account-password").performClick()
        onNodeWithTag("account-email-error", useUnmergedTree = true).assertDoesNotExist()
        onNodeWithTag("account-forgot").assertIsEnabled()
        onNodeWithTag("account-submit").assertIsEnabled()
        save("ACCOUNT_SCREENSHOT", "-email")
    }

    @Test
    fun aForgottenPasswordIsResetWithTheCodeInTheForm() = runDesktopComposeUiTest(width = 1400, height = 1100) {
        val accounts = FakeAccounts()
        show(accounts)
        onNodeWithTag("account-forgot").assertIsNotEnabled()
        onNodeWithTag("account-email").performTextInput("reader@example.com")
        onNodeWithTag("account-forgot").assertIsEnabled().performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("Choose a new password").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("We sent a code to reader@example.com. Enter it with your new password.").assertExists()
        onNodeWithTag("account-pitch").assertExists()
        save("ACCOUNT_SCREENSHOT", "-reset")

        onNodeWithTag("reset-cancel").performClick()
        onNodeWithText("Welcome back").assertExists()
        onNodeWithTag("account-forgot").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("reset-code").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("reset-code").performTextInput("123456")
        onNodeWithTag("reset-password").performTextInput("Correct-horse-7")
        onNodeWithTag("reset-submit").assertIsNotEnabled()
        onNodeWithTag("reset-password-confirm").performTextInput("Correct-horse-7")
        onNodeWithTag("reset-submit").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-card").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("Your new password is set").assertExists()
        assertEquals("reader@example.com", accounts.signedIn.value)
    }

    @Test
    fun aProblemGoesOnceTheReaderMovesOn() = runDesktopComposeUiTest(width = 1400, height = 1100) {
        val viewModel = show(FakeAccounts())
        fun problemShown() = onAllNodesWithTag("account-problem").fetchSemanticsNodes().isNotEmpty()
        onNodeWithTag("account-email").performTextInput("reader@example.com")
        onNodeWithTag("account-forgot").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("reset-code").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("reset-code").performTextInput("000000")
        onNodeWithTag("reset-password").performTextInput("Correct-horse-7")
        onNodeWithTag("reset-password-confirm").performTextInput("Correct-horse-7")
        onNodeWithTag("reset-submit").performClick()
        waitUntil(timeoutMillis = 5_000) { problemShown() }

        onNodeWithTag("reset-cancel").performClick()
        onNodeWithText("Welcome back").assertExists()
        assertTrue(!problemShown(), "cancelling the reset leaves its problem behind")

        viewModel.signIn("reader@example.com", "wrong")
        waitUntil(timeoutMillis = 5_000) { problemShown() }
        onNodeWithText("Create an account").performClick()
        waitForIdle()
        assertTrue(!problemShown(), "switching to a new account leaves the sign-in's problem behind")

    }

    @Test
    fun aProblemGoesOnceTheReaderLeavesThePage() = runDesktopComposeUiTest(width = 1400, height = 1100) {
        runner = SyncRunner(FakeSync())
        val viewModel = AccountViewModel(FakeAccounts(), runner)
        var onPage by mutableStateOf(true)
        setContent { IdiomikoTheme { ProvideWindowWidth { if (onPage) AccountScreen(onNavigate = {}, onBack = {}, viewModel = viewModel) } } }
        viewModel.signIn("reader@example.com", "wrong")
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-problem").fetchSemanticsNodes().isNotEmpty() }
        onPage = false
        waitForIdle()
        onPage = true
        waitForIdle()
        onNodeWithText("Welcome back").assertExists()
        onNodeWithTag("account-problem").assertDoesNotExist()
    }

    @Test
    fun thePasswordCanBeShownAndHiddenAgain() = runDesktopComposeUiTest(width = 1400, height = 1100) {
        show(FakeAccounts())
        onNodeWithTag("account-password").performTextInput("correct horse")
        assertEquals("•".repeat(13), drawnPassword())
        onNodeWithContentDescription("Show password").performClick()
        assertEquals("correct horse", drawnPassword())
        onNodeWithContentDescription("Hide password").performClick()
        assertEquals("•".repeat(13), drawnPassword())
    }

    /** The password as the field draws it. */
    private fun ComposeUiTest.drawnPassword(): String {
        waitForIdle()
        val layouts = mutableListOf<TextLayoutResult>()
        onNodeWithTag("account-password").fetchSemanticsNode().config[SemanticsActions.GetTextLayoutResult].action!!(layouts)
        return layouts.first().layoutInput.text.text
    }

    @Test
    fun withoutAServiceItSaysSo() = runDesktopComposeUiTest(width = 1400, height = 900) {
        show(FakeAccounts(available = false))
        onNodeWithText("Accounts are not available yet").assertExists()
        assertEquals(0, onAllNodesWithTag("account-email").fetchSemanticsNodes().size)
    }

    /** A plan active with no end needs no line saying so. */
    @Test
    fun aPlanWithNoEndSaysNothing() = runDesktopComposeUiTest(width = 400, height = 1600) {
        val accounts = FakeAccounts(activeUntil = null).apply { signedIn.value = "reader@example.com"; confirmed = true }
        val viewModel = show(accounts)
        waitUntil(timeoutMillis = 5_000) { viewModel.state.value.account != null }
        waitForIdle()
        assertEquals(0, onAllNodesWithText("Sync is", substring = true).fetchSemanticsNodes().size)
    }

    @Test
    fun signingInShowsTheAccount() = runDesktopComposeUiTest(width = 1400, height = 1600) {
        val accounts = FakeAccounts().apply { confirmed = false }
        show(accounts)
        save("ACCOUNT_SCREENSHOT", "-signed-out")
        onNodeWithTag("account-email").performTextInput("reader@example.com")
        onNodeWithTag("account-password").performTextInput("wrong one")
        onNodeWithTag("account-submit").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("Wrong email or password").fetchSemanticsNodes().isNotEmpty() }

        onNodeWithTag("account-password").performTextClearance()
        onNodeWithTag("account-password").performTextInput("correct horse")
        onNodeWithTag("account-submit").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("confirm-email-card").fetchSemanticsNodes().isNotEmpty() }
        // The plans have a page of their own.
        onNodeWithTag("account-plans").assertDoesNotExist()
        onNodeWithText("Pixel 9").assertDoesNotExist()

        // The email is not confirmed yet, so the account offers nothing else: a wrong code says so, the right one confirms it.
        onNodeWithTag("account-card").assertDoesNotExist()
        onNodeWithTag("account-sync-card").assertDoesNotExist()
        onNodeWithTag("account-plan").assertDoesNotExist()
        onNodeWithTag("account-change-photo").assertDoesNotExist()
        onNodeWithTag("account-sign-out").assertExists()
        save("ACCOUNT_SCREENSHOT", "-unconfirmed")
        onNodeWithTag("confirm-code").performTextInput("000000")
        onNodeWithText("Confirm").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("That code is wrong or has expired").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("confirm-code").performTextClearance()
        onNodeWithTag("confirm-code").performTextInput("123456")
        onNodeWithText("Confirm").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("Your email is confirmed").fetchSemanticsNodes().isNotEmpty() }

        onNodeWithTag("account-sync-card").assertExists()
        assertEquals(0, onAllNodesWithText("Cloud backups").fetchSemanticsNodes().size, "the account keeps no backups")
        save("ACCOUNT_SCREENSHOT")
    }

    /** The email's link confirms the account on whatever device it is opened: the page notices by itself. */
    @Test
    fun confirmingWithTheEmailsLinkIsNoticed() = runDesktopComposeUiTest(width = 1400, height = 1600) {
        val accounts = FakeAccounts().apply { confirmed = false; signedIn.value = "reader@example.com" }
        show(accounts)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("confirm-code").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("We sent an email to reader@example.com.", substring = true).assertExists()
        accounts.confirmed = true
        waitUntil(timeoutMillis = 15_000) { onAllNodesWithText("Your email is confirmed").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("confirm-code").assertDoesNotExist()
        onNodeWithTag("account-sync-card").assertExists()
    }

    /** Without a subscription the profile says Free and leads to the checkout; with one, it names it and leads to where it is changed. */
    @Test
    fun theProfileSaysThePlanAndLeadsOn() = runDesktopComposeUiTest(width = 1400, height = 1400) {
        val free = FakeAccounts(active = false, checkoutUrl = "https://idiomiko.com/checkout?account=u1").apply { signedIn.value = "reader@example.com"; confirmed = true }
        show(free)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-plan").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("account-plan-name").assertTextEquals("Free")
        onNodeWithTag("account-plan-change").assertDoesNotExist()
        save("ACCOUNT_SCREENSHOT", "-plan-free")
        onNodeWithTag("account-plan-subscribe").performClick()
        assertEquals(listOf<Route>(Route.Plans), navigated, "the plan is chosen in the app")
        assertEquals(emptyList(), opened)
    }

    @Test
    fun aMonthlySubscriptionIsChangedWhereItWasBought() = runDesktopComposeUiTest(width = 1400, height = 1400) {
        val monthly = FakeAccounts(manageUrl = "https://gumroad.com/subscriptions/s1/manage", period = PlanPeriod.MONTHLY).apply { signedIn.value = "reader@example.com"; confirmed = true }
        show(monthly)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-plan").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("account-plan-name").assertTextEquals("Idiomiko Sync, monthly")
        onNodeWithText("Sync is active until 2027-01-31.").assertExists()
        onNodeWithTag("account-plan-subscribe").assertDoesNotExist()
        save("ACCOUNT_SCREENSHOT", "-plan-monthly")
        onNodeWithTag("account-plan-change").performClick()
        assertEquals(listOf("https://gumroad.com/subscriptions/s1/manage"), opened)
    }

    /** A membership free for good has no date, though the service keeps one for it. */
    @Test
    fun aSubscriptionFreeForeverSaysSoInsteadOfADate() = runDesktopComposeUiTest(width = 1400, height = 1400) {
        val free = FakeAccounts(source = "gumroad", period = PlanPeriod.YEARLY, renewsAt = Instant.parse("2027-01-28T12:00:00Z"), freeForever = true)
            .apply { signedIn.value = "reader@example.com"; confirmed = true }
        show(free)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-plan").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("Free forever.").assertExists()
        onNodeWithText("2027", substring = true).assertDoesNotExist()
        save("ACCOUNT_SCREENSHOT", "-plan-free-forever")
    }

    /** One that renews says when, without the days the service allows for a late payment. */
    @Test
    fun aSubscriptionThatRenewsSaysWhen() = runDesktopComposeUiTest(width = 1400, height = 1400) {
        val yearly = FakeAccounts(source = "gumroad", period = PlanPeriod.YEARLY, renewsAt = Instant.parse("2027-01-28T12:00:00Z"))
            .apply { signedIn.value = "reader@example.com"; confirmed = true }
        show(yearly)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-plan").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("Renews on 2027-01-28.").assertExists()
        onNodeWithText("Sync is active until", substring = true).assertDoesNotExist()
    }

    /** A store build that does not sell in its store says a running subscription, without a way to change it; without one, no plan at all. */
    @Test
    fun withoutPlansOfferedASubscriptionIsSaidWithoutAWayToChangeIt() = runDesktopComposeUiTest(width = 400, height = 1400) {
        val monthly = FakeAccounts(manageUrl = "https://gumroad.com/subscriptions/s1/manage", checkoutUrl = "https://idiomiko.com/checkout?account=u1", period = PlanPeriod.MONTHLY)
            .apply { signedIn.value = "reader@example.com"; confirmed = true }
        show(monthly, storeBuild = true, plansOffered = false)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-plan").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("account-plan-name").assertTextEquals("Idiomiko Sync, monthly")
        onNodeWithText("Sync is active until 2027-01-31.").assertExists()
        onNodeWithTag("account-plan-change").assertDoesNotExist()
        onNodeWithTag("account-plan-subscribe").assertDoesNotExist()
        save("ACCOUNT_SCREENSHOT", "-no-plans-monthly")
    }

    /** The App Store build changes only a subscription bought in the App Store: one bought on the website is said, without its page. */
    @Test
    fun theAppStoreBuildChangesOnlyItsOwnStoresSubscription() = runDesktopComposeUiTest(width = 400, height = 1400) {
        val web = FakeAccounts(manageUrl = "https://gumroad.com/subscriptions/s1/manage", source = "gumroad", period = PlanPeriod.MONTHLY)
            .apply { signedIn.value = "reader@example.com"; confirmed = true }
        show(web, storeBuild = true, storeSource = "apple")
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-plan").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("account-plan-name").assertTextEquals("Idiomiko Sync, monthly")
        onNodeWithText("Sync is active until 2027-01-31.").assertExists()
        onNodeWithTag("account-plan-change").assertDoesNotExist()
        onNodeWithTag("account-plan-subscribe").assertDoesNotExist()
        assertTrue(opened.isEmpty())
    }

    @Test
    fun theAppStoreBuildChangesASubscriptionBoughtThereInTheAppStore() = runDesktopComposeUiTest(width = 400, height = 1400) {
        val apple = FakeAccounts(manageUrl = "https://apps.apple.com/account/subscriptions", source = "apple", period = PlanPeriod.YEARLY)
            .apply { signedIn.value = "reader@example.com"; confirmed = true }
        show(apple, storeBuild = true, storeSource = "apple")
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-plan-change").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("account-plan-change").performClick()
        assertEquals(listOf("https://apps.apple.com/account/subscriptions"), opened)
    }

    @Test
    fun withoutPlansOfferedAnAccountWithoutSubscriptionShowsNoPlan() = runDesktopComposeUiTest(width = 400, height = 1400) {
        val free = FakeAccounts(active = false, checkoutUrl = "https://idiomiko.com/checkout?account=u1").apply { signedIn.value = "reader@example.com"; confirmed = true }
        val viewModel = show(free, storeBuild = true, plansOffered = false)
        waitUntil(timeoutMillis = 5_000) { viewModel.state.value.account != null }
        waitForIdle()
        onNodeWithTag("account-card").assertExists()
        onNodeWithTag("account-plan").assertDoesNotExist()
        onNodeWithTag("account-plan-subscribe").assertDoesNotExist()
        onNodeWithText("Free").assertDoesNotExist()
        assertEquals(emptyList(), opened)
        assertEquals(emptyList(), navigated)
    }

    @Test
    fun syncGivenAtNoCostHasNoButton() = runDesktopComposeUiTest(width = 1400, height = 1400) {
        show(FakeAccounts(source = "free").apply { signedIn.value = "reader@example.com"; confirmed = true })
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-plan").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("account-plan-name").assertTextEquals("Idiomiko Sync")
        onNodeWithText("Sync is included with this account at no cost.").assertExists()
        onNodeWithTag("account-plan-subscribe").assertDoesNotExist()
        onNodeWithTag("account-plan-change").assertDoesNotExist()
    }

    @Test
    fun thePlansPageShowsTheAccountsPlan() = runDesktopComposeUiTest(width = 1400, height = 1600) {
        val accounts = FakeAccounts().apply { signedIn.value = "reader@example.com"; confirmed = true }
        show(accounts, plans = true)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("Sync is active until 2027-01-31.").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("account-card").assertDoesNotExist()
        save("ACCOUNT_SCREENSHOT", "-plans-page")
    }

    /** Signed out, the plans show all the same, none of them marked as the reader's, and subscribing starts with signing in. */
    @Test
    fun signedOutThePlansPageShowsThePlansAndSubscribingSignsIn() = runDesktopComposeUiTest(width = 1400, height = 1600) {
        show(FakeAccounts(), plans = true)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("plan-yearly").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("plans-sign-in").assertExists()
        for (tile in listOf("plan-free", "plan-monthly", "plan-yearly")) onNodeWithTag(tile).assertExists()
        onNodeWithTag("plan-current").assertDoesNotExist()
        save("PLANS_SIGNED_OUT_SCREENSHOT", "")
        onNodeWithTag("account-subscribe-yearly").performClick()
        onNodeWithTag("account-subscribe-monthly").performClick()
        assertEquals(listOf<Route>(Route.Account, Route.Account), navigated)
        assertEquals(emptyList(), opened, "no checkout opens before signing in")
    }

    @Test
    fun signedOutTheStoreBuildsPlansPageLeadsToSigningIn() = runDesktopComposeUiTest(width = 1400, height = 1400) {
        show(FakeAccounts(), plans = true, storeBuild = true)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("plan-sync").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("plan-current").assertDoesNotExist()
        onNodeWithTag("plans-sign-in-button").performClick()
        assertEquals(listOf<Route>(Route.Account), navigated)
    }

    private val coupons = mapOf(
        "RUSBRA100" to CouponInfo(valid = true, percentOff = 100, freeForever = true), "HALF" to CouponInfo(valid = true, percentOff = 50),
        "TMNT100" to CouponInfo(valid = true), "LATER" to null,
    )

    /** Apply says what a code does, or that it does nothing, beside the field; one typed since says nothing yet. */
    @Test
    fun applyingACouponSaysWhatItDoes() = runDesktopComposeUiTest(width = 1400, height = 1600) {
        val accounts = FakeAccounts(active = false, checkoutUrl = "https://idiomiko.com/checkout?account=u1", coupons = coupons).apply { signedIn.value = "reader@example.com" }
        show(accounts, plans = true)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("plans-coupon").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("Enter a discount coupon").assertExists()
        onNodeWithTag("plans-coupon-apply").assertIsNotEnabled()
        fun apply(code: String, says: String) {
            onNodeWithTag("plans-coupon").performTextClearance()
            onNodeWithTag("plans-coupon").performTextInput(code)
            onNodeWithTag("plans-coupon-note").assertTextEquals("Applied at checkout, if you have one.")
            onNodeWithTag("plans-coupon-apply").performClick()
            waitUntil(timeoutMillis = 5_000) { onAllNodesWithText(says).fetchSemanticsNodes().isNotEmpty() }
        }
        apply("rus-bra 100", "Coupon applied: free forever.")
        onNodeWithTag("plans-coupon").assertTextContains("RUSBRA100")
        save("ACCOUNT_SCREENSHOT", "-coupon")
        apply("half", "Coupon applied: 50% off.")
        apply("tmnt100", "Coupon applied. The checkout shows the discount.")
        apply("later", "This code could not be checked now. If it is valid, the checkout applies it.")
        apply("nosuch", "This code is not valid. Correct it, or clear it to pay the full price.")
        save("ACCOUNT_SCREENSHOT", "-coupon-refused")
        assertEquals(emptyList(), opened)
    }

    /** The code goes on with the plan, applied or only typed; a wrong one holds the checkout back until it is corrected or cleared. */
    @Test
    fun aCouponGoesToTheCheckoutUnlessItIsWrong() = runDesktopComposeUiTest(width = 1400, height = 1600) {
        val accounts = FakeAccounts(active = false, checkoutUrl = "https://idiomiko.com/checkout?account=u1", coupons = coupons).apply { signedIn.value = "reader@example.com" }
        show(accounts, plans = true)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("plans-coupon").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("plans-coupon").performTextInput("rusbra10")
        onNodeWithTag("account-subscribe-yearly").performScrollTo().performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("This code is not valid. Correct it, or clear it to pay the full price.").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("account-subscribe-yearly").performScrollTo().performClick()
        waitForIdle()
        assertEquals(emptyList(), opened, "the checkout would ask the full price without a word")

        onNodeWithTag("plans-coupon").performTextInput("0")
        onNodeWithTag("account-subscribe-yearly").performScrollTo().performClick()
        waitUntil(timeoutMillis = 5_000) { opened.isNotEmpty() }
        assertEquals("https://idiomiko.com/checkout?account=u1&plan=yearly&code=RUSBRA100", opened.single())
        // Known by now, it is not asked about again.
        onNodeWithTag("account-subscribe-monthly").performScrollTo().performClick()
        assertEquals("https://idiomiko.com/checkout?account=u1&plan=monthly&code=RUSBRA100", opened.last())
        assertEquals(listOf("RUSBRA10", "RUSBRA100"), accounts.asked)

        onNodeWithTag("plans-coupon").performTextClearance()
        onNodeWithTag("account-subscribe-monthly").performScrollTo().performClick()
        assertEquals("https://idiomiko.com/checkout?account=u1&plan=monthly", opened.last())

        // One the service cannot check is left to the checkout.
        onNodeWithTag("plans-coupon").performTextInput("later")
        onNodeWithTag("account-subscribe-monthly").performScrollTo().performClick()
        waitUntil(timeoutMillis = 5_000) { opened.size == 4 }
        assertEquals("https://idiomiko.com/checkout?account=u1&plan=monthly&code=LATER", opened.last())
    }

    @Test
    fun withoutASubscriptionTheCheckoutOpensInTheBrowser() = runDesktopComposeUiTest(width = 1400, height = 1600) {
        val accounts = FakeAccounts(active = false, checkoutUrl = "https://api.example.com/checkout?account=u1").apply { signedIn.value = "reader@example.com" }
        show(accounts, plans = true)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-subscribe-yearly").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("account-subscribe-yearly").performScrollTo().performClick()
        assertEquals(listOf("https://api.example.com/checkout?account=u1&plan=yearly"), opened)
        onNodeWithText("The checkout opens in your browser. Come back here when it is done.").assertDoesNotExist()
        assertEquals(0, onAllNodesWithTag("account-manage").fetchSemanticsNodes().size)
        save("ACCOUNT_SCREENSHOT", "-subscribe")
    }

    /** Each of the store's plans with its name, length and price, the renewal terms, and the terms and privacy policy beside them. */
    @Test
    fun inThePhoneAppsTheStoresPlansAreBoughtThere() = runDesktopComposeUiTest(width = 400, height = 1600) {
        val accounts = FakeAccounts(active = false).apply { signedIn.value = "reader@example.com" }
        val store = FakeStore()
        show(accounts, store = store, storeBuild = true, plans = true)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-buy-${StoreProducts.YEARLY}").fetchSemanticsNodes().isNotEmpty() }
        onNode(hasText("Yearly") and hasAnyAncestor(hasTestTag("account-product-${StoreProducts.YEARLY}"))).assertExists()
        onNodeWithText("€29.99 a year").assertExists()
        onNodeWithText("€3.99 a month").assertExists()
        onNodeWithTag("account-buy-${StoreProducts.YEARLY}").assertTextEquals("Subscribe yearly")
        onNodeWithTag("account-buy-${StoreProducts.MONTHLY}").assertTextEquals("Subscribe monthly")
        onNodeWithTag("account-store-terms").assertTextContains("renews automatically", substring = true)
        onNodeWithTag("account-store-terms").assertTextContains("at least 24 hours before the current period ends", substring = true)
        onNodeWithTag("account-terms").performScrollTo().performClick()
        onNodeWithTag("account-privacy").performScrollTo().performClick()
        assertEquals(listOf("https://idiomiko.com/terms", "https://idiomiko.com/privacy"), opened)
        save("ACCOUNT_SCREENSHOT", "-store")
        onNodeWithTag("account-buy-${StoreProducts.YEARLY}").performScrollTo().performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("Thank you: sync is on").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(listOf(StoreProducts.YEARLY to "u1"), store.bought)
        assertEquals(listOf<StoreReceipt>(StoreReceipt.GooglePlay(StoreProducts.YEARLY, "token-1")), accounts.reported)

        onNodeWithTag("account-restore-purchases").performScrollTo().performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("Your purchases are restored").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(2, accounts.reported.size)
    }

    /** Without the store's plans, the page says they can't be shown, names no other way to pay, and still restores purchases. */
    @Test
    fun whenTheStoresPlansCannotBeLoadedThePageSaysSoAndStillRestores() = runDesktopComposeUiTest(width = 400, height = 1600) {
        val accounts = FakeAccounts(active = false, checkoutUrl = "https://idiomiko.com/checkout?account=u1").apply { signedIn.value = "reader@example.com" }
        show(accounts, store = FakeStore(offline = true), storeBuild = true, plans = true)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-plans-unavailable").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("The plans can't be shown right now. Try again later.").assertExists()
        onNodeWithTag("account-buy-${StoreProducts.YEARLY}").assertDoesNotExist()
        for (word in listOf("website", "\$")) assertEquals(0, onAllNodesWithText(word, substring = true, ignoreCase = true).fetchSemanticsNodes().size, word)
        onNodeWithTag("account-restore-purchases").performScrollTo().performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("Your purchases are restored").fetchSemanticsNodes().isNotEmpty() }
        assertTrue(opened.isEmpty())
    }

    @Test
    fun aStoresSubscriptionIsManagedThere() = runDesktopComposeUiTest(width = 1400, height = 1600) {
        val accounts = FakeAccounts(manageUrl = "https://apps.apple.com/account/subscriptions").apply { signedIn.value = "reader@example.com" }
        show(accounts, plans = true)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-manage").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("account-manage").performScrollTo().performClick()
        assertEquals(listOf("https://apps.apple.com/account/subscriptions"), opened)
        assertEquals(0, onAllNodesWithTag("account-subscribe-yearly").fetchSemanticsNodes().size)
    }

    @Test
    fun aSyncAskedElsewhereThatWouldCombineAsksHere() = runDesktopComposeUiTest(width = 1400, height = 1600) {
        val accounts = FakeAccounts().apply { signedIn.value = "reader@example.com" }
        val sync = FakeSync(combining = true)
        show(accounts, sync = sync)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-card").fetchSemanticsNodes().isNotEmpty() }
        runBlocking { runner.syncNow() }
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("Your account already has data").fetchSemanticsNodes().isNotEmpty() }
        // Three ways: both combined, the default, or either library in the other's place.
        for (choice in listOf("combine", "account", "device")) onNodeWithTag("library-$choice").assertExists()
        onNodeWithTag("library-combine").assertIsSelected()
        onNodeWithTag("library-account").performClick()
        onNodeWithTag("library-confirm").assertTextEquals("Replace")
        save("ACCOUNT_SCREENSHOT", "-library-choice")
        onNodeWithTag("library-combine").performClick()
        onNodeWithTag("library-confirm").assertTextEquals("Combine").performClick()
        // The question goes at once; the combining goes on in the background, and the app's snackbar says when it is done.
        onNodeWithText("Your account already has data").assertDoesNotExist()
        onNodeWithTag("account-sign-out").assertIsEnabled()
        waitUntil(timeoutMillis = 5_000) { sync.syncs == 1 }
    }

    @Test
    fun withoutASubscriptionFreeIsTheCurrentPlan() = runDesktopComposeUiTest(width = 400, height = 1600) {
        val accounts = FakeAccounts(active = false).apply { signedIn.value = "reader@example.com" }
        show(accounts, plans = true)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("plan-current").fetchSemanticsNodes().isNotEmpty() }
        onNode(hasTestTag("plan-current") and hasAnyAncestor(hasTestTag("plan-free"))).assertExists()
        onNodeWithTag("plan-free").assertIsSelected()
        save("ACCOUNT_SCREENSHOT", "-signed-in-phone")
    }

    /** The desktop and web apps compare the plans with their prices, and subscribe in the browser. */
    @Test
    fun theDesktopComparesThePlansWithTheirPrices() = runDesktopComposeUiTest(width = 1586, height = 1900) {
        val accounts = FakeAccounts(active = false, checkoutUrl = "https://idiomiko.com/checkout?account=u1").apply { signedIn.value = "reader@example.com"; confirmed = true }
        show(accounts, plans = true)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("plan-current").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("Free").assertExists()
        onNodeWithText("Monthly").assertExists()
        onNodeWithText("Yearly").assertExists()
        onNodeWithText("\$4.99 a month").assertExists()
        onNodeWithText("\$39.99 a year").assertExists()
        onNodeWithText("Idiomiko Sync, paid yearly: save 33%").assertExists()
        assertEquals(2, onAllNodesWithText("Cancel any time").fetchSemanticsNodes().size)
        onNode(hasTestTag("plan-current") and hasAnyAncestor(hasTestTag("plan-free"))).assertExists()
        val tiles = listOf("plan-free", "plan-monthly", "plan-yearly").map { onNodeWithTag(it).fetchSemanticsNode().boundsInRoot }
        assertTrue(tiles.zipWithNext().all { (a, b) -> a.right <= b.left }, "the plans stand side by side")
        assertTrue(tiles.all { it.height == tiles[0].height }, "of equal height")
        onNodeWithTag("account-plans-note").assertDoesNotExist()
        onNodeWithTag("plan-sync").assertDoesNotExist()
        save("ACCOUNT_SCREENSHOT", "-plans")
        // Each opens the checkout for its own period, so the plans are not asked for twice.
        onNodeWithTag("account-subscribe-monthly").performScrollTo().performClick()
        onNodeWithTag("account-subscribe-yearly").performScrollTo().performClick()
        assertEquals(listOf("monthly", "yearly").map { "https://idiomiko.com/checkout?account=u1&plan=$it" }, opened)
    }

    /** Back from the checkout, the plan is read again until the subscription arrives, which may take a while: sync is on without a restart. */
    @Test
    fun afterTheCheckoutThePlanIsReadAgainUntilItIsActive() = runDesktopComposeUiTest(width = 1586, height = 1900) {
        val accounts = FakeAccounts(active = false, checkoutUrl = "https://idiomiko.com/checkout?account=u1").apply { signedIn.value = "reader@example.com"; confirmed = true }
        show(accounts, requests = AccountRequests(checkPlanEvery = 100.milliseconds), plans = true)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-subscribe-yearly").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("account-subscribe-yearly").performScrollTo().performClick()
        assertEquals(listOf("https://idiomiko.com/checkout?account=u1&plan=yearly"), opened)
        Thread.sleep(300)
        onNode(hasTestTag("plan-current") and hasAnyAncestor(hasTestTag("plan-free"))).assertExists()
        // The payment reaches the account service a little later.
        accounts.period = PlanPeriod.YEARLY
        accounts.active = true
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("Thank you: sync is on").fetchSemanticsNodes().isNotEmpty() }
        onNode(hasTestTag("plan-current") and hasAnyAncestor(hasTestTag("plan-yearly"))).assertExists()
        onNodeWithTag("account-subscribe-yearly").assertDoesNotExist()
    }

    /** The web app opens each paid plan's own price over the page, for this account; once paid, the plan is read again until it is active. */
    @Test
    fun theWebAppOpensTheCheckoutOverThePage() = runDesktopComposeUiTest(width = 1586, height = 1900) {
        val accounts = FakeAccounts(active = false, checkoutUrl = "https://idiomiko.com/checkout?account=u1", webCheckout = WebCheckoutSetup(true, "test_abc", "pri_m", "pri_y"))
            .apply { signedIn.value = "reader@example.com"; confirmed = true }
        val overlay = FakeOverlay(closes = true)
        show(accounts, overlay = overlay, requests = AccountRequests(checkPlanEvery = 100.milliseconds), plans = true)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-subscribe-monthly").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("The checkout opens in your browser. Come back here when it is done.").assertDoesNotExist()
        onNodeWithTag("account-subscribe-monthly").performScrollTo().performClick()
        waitUntil(timeoutMillis = 5_000) { overlay.opened.isNotEmpty() }
        assertEquals(listOf("pri_m", "reader@example.com", "u1"), overlay.opened.single())
        assertTrue(opened.isEmpty(), "nothing opens in the browser")

        overlay.closes = false
        onNodeWithTag("account-subscribe-yearly").performScrollTo().performClick()
        waitUntil(timeoutMillis = 5_000) { overlay.opened.size == 2 }
        assertEquals("pri_y", overlay.opened.last().first())
        accounts.period = PlanPeriod.YEARLY
        accounts.active = true
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("Thank you: sync is on").fetchSemanticsNodes().isNotEmpty() }
        onNode(hasTestTag("plan-current") and hasAnyAncestor(hasTestTag("plan-yearly"))).assertExists()
    }

    /** Without the service's web checkout, the web app opens the checkout page in a new tab as the desktop does. */
    @Test
    fun withoutAWebCheckoutTheWebAppOpensTheCheckoutPage() = runDesktopComposeUiTest(width = 1586, height = 1900) {
        val accounts = FakeAccounts(active = false, checkoutUrl = "https://idiomiko.com/checkout?account=u1").apply { signedIn.value = "reader@example.com"; confirmed = true }
        val overlay = FakeOverlay()
        show(accounts, overlay = overlay, plans = true)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-subscribe-monthly").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("account-subscribe-monthly").performScrollTo().performClick()
        assertEquals(listOf("https://idiomiko.com/checkout?account=u1&plan=monthly"), opened)
        assertTrue(overlay.opened.isEmpty())
    }

    /** A checkout script that does not load is said, and the checkout page opens in a new tab instead. */
    @Test
    fun aCheckoutThatCannotOpenOverThePageOpensInANewTab() = runDesktopComposeUiTest(width = 1586, height = 1900) {
        val accounts = FakeAccounts(active = false, checkoutUrl = "https://idiomiko.com/checkout?account=u1", webCheckout = WebCheckoutSetup(false, "live_abc", "pri_m", "pri_y"))
            .apply { signedIn.value = "reader@example.com"; confirmed = true }
        show(accounts, overlay = FakeOverlay(fails = true), plans = true)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-subscribe-yearly").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("account-subscribe-yearly").performScrollTo().performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("The checkout could not be opened here, so it opened in a new tab.").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(listOf("https://idiomiko.com/checkout?account=u1"), opened)
    }

    /** A lapsed subscription renewed: the sync the account refused runs again by itself once the page reads the plan, and nothing stays paused. */
    @Test
    fun aRefusedSyncResumesOnceThePlanIsActiveAgain() = runDesktopComposeUiTest(width = 1586, height = 1150) {
        val accounts = FakeAccounts(active = false).apply { signedIn.value = "reader@example.com"; confirmed = true }
        val sync = FakeSync(unsent = true, refusal = AccountProblem.SUBSCRIPTION_REQUIRED)
        val viewModel = show(accounts, sync = sync)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-sync-now").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("account-sync-now").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("subscription-needed").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("Not now").performClick()
        onNodeWithText("Sync paused: needs a subscription").assertExists()

        accounts.active = true
        sync.refusal = null
        viewModel.reload()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("Everything is synced").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(1, sync.syncs)
        onNodeWithText("Sync paused: needs a subscription").assertDoesNotExist()
    }

    /** An account the service lets sync without paying is on neither paid plan, and is told sync costs it nothing. */
    @Test
    fun anAccountGivenSyncIsToldItCostsNothing() = runDesktopComposeUiTest(width = 1586, height = 1900) {
        val accounts = FakeAccounts(activeUntil = null, source = "free").apply { signedIn.value = "reader@example.com"; confirmed = true }
        show(accounts, plans = true)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("plan-until").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("plan-until").assertTextEquals("Sync is included with this account at no cost.")
        onNodeWithTag("plan-current").assertDoesNotExist()
        onNodeWithTag("account-subscribe-monthly").assertDoesNotExist()
        save("ACCOUNT_SCREENSHOT", "-plans-no-cost")
    }

    /** A subscriber sees their plan marked, until when it runs, and where to manage it. */
    @Test
    fun aSubscribersPlanSaysUntilWhenItRuns() = runDesktopComposeUiTest(width = 1586, height = 1900) {
        val accounts = FakeAccounts(manageUrl = "https://customer-portal.paddle.com/cpl_1", period = PlanPeriod.MONTHLY).apply { signedIn.value = "reader@example.com"; confirmed = true }
        show(accounts, plans = true)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("plan-current").fetchSemanticsNodes().isNotEmpty() }
        onNode(hasTestTag("plan-current") and hasAnyAncestor(hasTestTag("plan-monthly"))).assertExists()
        assertEquals(1, onAllNodesWithTag("plan-current").fetchSemanticsNodes().size)
        onNode(hasTestTag("plan-until") and hasAnyAncestor(hasTestTag("plan-monthly"))).assertTextEquals("Sync is active until 2027-01-31.")
        onNodeWithTag("account-subscribe-monthly").assertDoesNotExist()
        onNodeWithTag("account-manage").performScrollTo().performClick()
        assertEquals(listOf("https://customer-portal.paddle.com/cpl_1"), opened)
        save("ACCOUNT_SCREENSHOT", "-plans-subscribed")
    }

    /** The App Store allows no price, link or button to pay elsewhere: the plans are compared, without the website's prices or its management. */
    @Test
    fun theAppStoreBuildComparesPlansWithoutTheWebsitesPricesOrWaysToPay() = runDesktopComposeUiTest(width = 400, height = 2200) {
        val accounts = FakeAccounts(active = false, checkoutUrl = "https://idiomiko.com/checkout?account=u1", manageUrl = "https://customer-portal.paddle.com/cpl_1")
            .apply { signedIn.value = "reader@example.com"; confirmed = true }
        show(accounts, storeBuild = true, plans = true)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("plan-current").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("Idiomiko Sync").assertExists()
        onNodeWithText("Monthly or yearly").assertExists()
        assertEquals(0, onAllNodesWithText("\$", substring = true).fetchSemanticsNodes().size, "no price")
        onNodeWithTag("plan-monthly").assertDoesNotExist()
        onNodeWithTag("account-subscribe-monthly").assertDoesNotExist()
        onNodeWithTag("account-subscribe-yearly").assertDoesNotExist()
        onNodeWithTag("account-manage").assertDoesNotExist()
        onNodeWithTag("account-buy-${StoreProducts.YEARLY}").assertDoesNotExist()
        assertEquals(0, onAllNodesWithText("website", substring = true, ignoreCase = true).fetchSemanticsNodes().size, "nothing of the website")
        onNodeWithTag("account-plans").performScrollTo()
        save("ACCOUNT_SCREENSHOT", "-plans-phone")
    }

    @Test
    fun signedInThePageShowsTheProfileBesideHowSyncingStands() = runDesktopComposeUiTest(width = 1586, height = 1150) {
        val accounts = FakeAccounts().apply { signedIn.value = "reader@example.com"; confirmed = true }
        val sync = FakeSync(synced = kotlin.time.Clock.System.now() - 12.minutes)
        val viewModel = show(accounts, sync = sync, knownWords = 1540)
        waitUntil(timeoutMillis = 5_000) { viewModel.state.value.account != null }
        waitForIdle()
        onNodeWithTag("account-signed-in").assertExists()
        assertEquals(0, onAllNodesWithText("Signed in with").fetchSemanticsNodes().size, "how the account signs in is not shown")
        onNodeWithText("Everything is synced").assertExists()
        onNodeWithText("1,540 words").assertExists()
        assertEquals(2, onAllNodesWithText("Up to date").fetchSemanticsNodes().size)
        onNodeWithText("Last synced 12 minutes ago").assertExists()
        val profile = onNodeWithTag("account-card").fetchSemanticsNode().boundsInRoot
        val syncCard = onNodeWithTag("account-sync-card").fetchSemanticsNode().boundsInRoot
        assertTrue(profile.right <= syncCard.left, "the cards stand side by side")
        assertEquals(profile.height, syncCard.height, "of equal height")
        assertEquals(0, sync.syncs, "opening the page syncs nothing")
        save("ACCOUNT_SCREENSHOT", "-signed-in")
    }

    /** On a phone, Change photo first asks whether the photo comes from the gallery or the camera. */
    @Test
    fun aPhoneChoosesOrTakesAPhoto() = runDesktopComposeUiTest(width = 400, height = 800) {
        val chosen = mutableListOf<String>()
        setContent {
            IdiomikoTheme { ProvideWindowWidth { PhotoSourceSheet(onGallery = { chosen += "gallery" }, onCamera = { chosen += "camera" }, onDismiss = {}) } }
        }
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("Choose from gallery").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("Take photo").assertExists()
        save("PHOTO_SOURCE_SCREENSHOT")
        onNodeWithTag("photo-source-gallery").performClick()
        onNodeWithTag("photo-source-camera").performClick()
        assertEquals(listOf("gallery", "camera"), chosen)
    }

    /** The photo can be changed from the profile; once one is uploaded it can be removed again. */
    @Test
    fun anUploadedPhotoCanBeRemoved() = runDesktopComposeUiTest(width = 1586, height = 1150) {
        val accounts = FakeAccounts().apply { signedIn.value = "reader@example.com"; confirmed = true }
        val viewModel = show(accounts)
        waitUntil(timeoutMillis = 5_000) { viewModel.state.value.account != null }
        waitForIdle()
        onNodeWithTag("account-change-photo").assertExists()
        onNodeWithTag("account-change-picture").assertExists()
        onNodeWithTag("account-remove-photo").assertDoesNotExist()

        viewModel.uploadPicture(byteArrayOf(1, 2, 3))
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("Your photo is saved").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(listOf<Byte>(1, 2, 3), accounts.uploaded?.toList())
        save("ACCOUNT_SCREENSHOT", "-own-photo")

        onNodeWithTag("account-remove-photo").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("Your photo is removed").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(null, accounts.uploaded)
        onNodeWithTag("account-remove-photo").assertDoesNotExist()
    }

    /** Either library can take the other's place at any time, from the sync card. */
    @Test
    fun theSyncCardOffersToReplaceALibrary() = runDesktopComposeUiTest(width = 1586, height = 1150) {
        val accounts = FakeAccounts().apply { signedIn.value = "reader@example.com"; confirmed = true }
        show(accounts, sync = FakeSync())
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-replace-library").fetchSemanticsNodes().isNotEmpty() }
        save("ACCOUNT_SCREENSHOT", "-replace-button")
        onNodeWithTag("account-replace-library").performScrollTo().performClick()
        onNodeWithText("Which data do you want to keep?").assertExists()
        shot("ACCOUNT_SCREENSHOT", "-keep-data")
        onNodeWithTag("library-combine").assertDoesNotExist()
        onNodeWithTag("library-account").assertIsSelected()
        onNodeWithTag("library-device").assertExists()
        onNodeWithTag("library-confirm").assertTextEquals("Replace")
        onNodeWithText("Cancel").performClick()
        onNodeWithText("Which data do you want to keep?").assertDoesNotExist()
    }

    @Test
    fun syncNowSendsWhatIsNotSentYet() = runDesktopComposeUiTest(width = 1586, height = 1150) {
        val accounts = FakeAccounts().apply { signedIn.value = "reader@example.com"; confirmed = true }
        val sync = FakeSync(unsent = true)
        show(accounts, sync = sync)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("Changes not sent yet").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(3, onAllNodesWithText("Not sent yet").fetchSemanticsNodes().size)
        onNodeWithTag("account-last-synced").assertDoesNotExist()
        save("ACCOUNT_SCREENSHOT", "-signed-in-unsent")

        onNodeWithTag("account-sync-now").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("Everything is synced").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(1, sync.syncs)
        onNodeWithText("Last synced just now").assertExists()
        onNodeWithText("This device is in sync").assertExists()
    }

    /** The account refusing to sync without a subscription pauses sync: no failure, and the way to sync again. */
    @Test
    fun aSyncRefusedForWantOfASubscriptionPauses() = runDesktopComposeUiTest(width = 1586, height = 1150) {
        val accounts = FakeAccounts(active = false, checkoutUrl = "https://idiomiko.com/checkout?account=u1").apply { signedIn.value = "reader@example.com"; confirmed = true }
        val sync = FakeSync(refusal = AccountProblem.SUBSCRIPTION_REQUIRED)
        show(accounts, sync = sync)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-sync-now").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("account-sync-now").performClick()
        // Said once, for the sync asked for, leading to the plans or the checkout.
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("subscription-needed").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("Sync is for subscribers").assertExists()
        shot("ACCOUNT_SCREENSHOT", "-subscription-needed")
        onNodeWithTag("subscription-plans").performClick()
        onNodeWithTag("subscription-needed").assertDoesNotExist()
        waitForIdle()
        assertEquals(listOf<Route>(Route.Plans), navigated, "See plans opens the Plans page")
        // Then calmly, where sync's status is shown.
        onNodeWithText("Sync paused: needs a subscription").assertExists()
        onNodeWithText("Sync is for Idiomiko Sync subscribers. Choose a plan on the Plans page to sync again.").assertExists()
        onNodeWithText("Sync failed").assertDoesNotExist()
        save("ACCOUNT_SCREENSHOT", "-paused")

        // Asked again, it is said again.
        onNodeWithTag("account-sync-now").performScrollTo().performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("subscription-needed").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("Not now").performClick()
        assertTrue(opened.isEmpty())
        onNodeWithTag("subscription-needed").assertDoesNotExist()
    }

    /** The App Store build leads to its own plans: no link to the website's checkout, nothing of the website. */
    @Test
    fun theAppStoreBuildLeadsOnlyToItsPlans() = runDesktopComposeUiTest(width = 400, height = 900) {
        val accounts = FakeAccounts(active = false, checkoutUrl = "https://idiomiko.com/checkout?account=u1").apply { signedIn.value = "reader@example.com"; confirmed = true }
        show(accounts, sync = FakeSync(refusal = AccountProblem.SUBSCRIPTION_REQUIRED), storeBuild = true)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-sync-now").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("account-sync-now").performScrollTo().performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("subscription-needed").fetchSemanticsNodes().isNotEmpty() }
        onNode(hasText("Sync is part of Idiomiko Sync", substring = true) and hasAnyAncestor(isDialog())).assertExists()
        onNodeWithTag("subscription-subscribe").assertDoesNotExist()
        onNodeWithTag("subscription-plans").assertExists()
        shot("ACCOUNT_SCREENSHOT", "-subscription-needed-phone")
        onNodeWithText("Not now").performClick()
        onNodeWithTag("subscription-needed").assertDoesNotExist()
        onNodeWithText("Sync paused: needs a subscription").assertExists()
        onNodeWithText("Sync is for Idiomiko Sync subscribers. Choose a plan on the Plans page to sync again.").assertExists()
        assertEquals(0, onAllNodesWithText("website", substring = true, ignoreCase = true).fetchSemanticsNodes().size)
        assertTrue(opened.isEmpty())
    }

    /** Where the store builds offer no plans, a refused sync says that sync is not part of the account yet and that the details went by email, and the sync card says the same. */
    @Test
    fun withoutPlansOfferedARefusedSyncSaysSyncIsNotPartOfTheAccountYet() = runDesktopComposeUiTest(width = 400, height = 900) {
        val accounts = FakeAccounts(active = false, checkoutUrl = "https://idiomiko.com/checkout?account=u1", manageUrl = "https://customer-portal.paddle.com/cpl_1")
            .apply { signedIn.value = "reader@example.com"; confirmed = true }
        show(accounts, sync = FakeSync(refusal = AccountProblem.SUBSCRIPTION_REQUIRED), storeBuild = true, plansOffered = false)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-sync-now").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("account-sync-now").performScrollTo().performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("subscription-needed").fetchSemanticsNodes().isNotEmpty() }
        onNode(hasText("Sync isn't part of your account yet") and hasAnyAncestor(isDialog())).assertExists()
        onNode(hasText("We've sent the details to your email address.") and hasAnyAncestor(isDialog())).assertExists()
        onNodeWithTag("subscription-subscribe").assertDoesNotExist()
        onNodeWithTag("subscription-plans").assertDoesNotExist()
        shot("ACCOUNT_SCREENSHOT", "-sync-unavailable-phone")
        onNodeWithText("OK").performClick()
        onNodeWithTag("subscription-needed").assertDoesNotExist()
        onNode(hasText("We've sent the details to your email address.") and hasAnyAncestor(hasTestTag("account-sync-status"))).assertExists()
        for (word in listOf("subscri", "plan", "website", "\$", "Free")) assertEquals(0, onAllNodesWithText(word, substring = true, ignoreCase = true).fetchSemanticsNodes().size, word)
        assertTrue(opened.isEmpty())
        assertTrue(navigated.isEmpty())
    }

    @Test
    fun withoutPlansOfferedSigningInWithoutASubscriptionSaysSyncIsNotPartOfTheAccountYet() = runDesktopComposeUiTest(width = 400, height = 1150) {
        show(FakeAccounts(active = false, checkoutUrl = "https://idiomiko.com/checkout?account=u1"), storeBuild = true, plansOffered = false)
        onNodeWithTag("account-email").performTextInput("reader@example.com")
        onNodeWithTag("account-password").performTextInput("correct horse")
        onNodeWithTag("account-submit").performScrollTo().performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("subscription-needed").fetchSemanticsNodes().isNotEmpty() }
        onNode(hasText("We've sent the details to your email address.") and hasAnyAncestor(isDialog())).assertExists()
        onNodeWithText("Not now").assertDoesNotExist()
        onNodeWithTag("subscription-plans").assertDoesNotExist()
        onNodeWithText("OK").performClick()
        onNodeWithTag("account-card").assertExists()
    }

    /** Signing in is asking to sync: an account without a subscription is told so once. */
    @Test
    fun signingInWithoutASubscriptionSaysSyncIsForSubscribers() = runDesktopComposeUiTest(width = 1400, height = 1150) {
        val accounts = FakeAccounts(active = false, checkoutUrl = "https://idiomiko.com/checkout?account=u1")
        show(accounts)
        onNodeWithTag("account-email").performTextInput("reader@example.com")
        onNodeWithTag("account-password").performTextInput("correct horse")
        onNodeWithTag("account-submit").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("subscription-needed").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("Not now").performClick()
        onNodeWithTag("subscription-needed").assertDoesNotExist()
        onNodeWithTag("account-card").assertExists()
    }

    @Test
    fun signingOutShowsTheSignInAgain() = runDesktopComposeUiTest(width = 1400, height = 1150) {
        val accounts = FakeAccounts().apply { signedIn.value = "reader@example.com" }
        show(accounts)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-card").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("account-sign-out").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("Welcome back").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(null, accounts.signedIn.value)
    }

    @Test
    fun deletingTheAccountAsksFirst() = runDesktopComposeUiTest(width = 1400, height = 1150) {
        val accounts = FakeAccounts().apply { signedIn.value = "reader@example.com" }
        show(accounts)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("account-card").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("This action cannot be undone.").assertExists()
        onNodeWithTag("account-delete").assertTextEquals("Delete")
        onNodeWithTag("account-delete").performScrollTo().performClick()
        onNodeWithText("Delete your account?").assertExists()
        onNode(hasText("Cancel") and hasAnyAncestor(isDialog())).performClick()
        assertEquals("reader@example.com", accounts.signedIn.value, "kept when not confirmed")

        onNodeWithTag("account-delete").performScrollTo().performClick()
        onNode(hasText("Delete account") and hasClickAction() and hasAnyAncestor(isDialog())).performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("Your account is deleted").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(null, accounts.signedIn.value)
        onNodeWithText("Welcome back").assertExists()
    }
}
