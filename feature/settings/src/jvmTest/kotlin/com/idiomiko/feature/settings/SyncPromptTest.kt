package com.idiomiko.feature.settings

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.toAwtImage
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.platform.UriHandler
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.ComposeUiTest
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.isRoot
import androidx.compose.ui.test.onLast
import androidx.compose.ui.test.onAllNodesWithContentDescription
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.runDesktopComposeUiTest
import androidx.compose.ui.test.swipeDown
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.idiomiko.core.domain.account.AccountException
import com.idiomiko.core.domain.account.AccountInfo
import com.idiomiko.core.domain.account.AccountProblem
import com.idiomiko.core.domain.account.AccountRepository
import com.idiomiko.core.domain.account.LibrarySync
import com.idiomiko.core.domain.account.SignInClients
import com.idiomiko.core.domain.account.SignInProvider
import com.idiomiko.core.domain.account.StoreReceipt
import com.idiomiko.core.domain.account.SyncPhase
import com.idiomiko.core.domain.account.SyncProgress
import com.idiomiko.core.domain.account.SyncRunner
import com.idiomiko.core.domain.account.SyncSummary
import com.idiomiko.core.ui.LocalPlansOffered
import com.idiomiko.core.ui.components.AppTopBar
import com.idiomiko.core.ui.components.LocalSyncEntry
import com.idiomiko.core.ui.components.PullToSync
import com.idiomiko.core.ui.components.SyncEntry
import com.idiomiko.core.ui.theme.IdiomikoTheme
import java.io.File
import javax.imageio.ImageIO
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue
import kotlin.time.Duration.Companion.minutes
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.flow.MutableStateFlow

/** Syncing from the wide bar's button and a phone page's pull: asked first, then the progress and what it did. */
@OptIn(ExperimentalTestApi::class)
class SyncPromptTest {

    private class Accounts(email: String?, override val available: Boolean = true, val checkout: String? = null) : AccountRepository {
        override val signedIn = MutableStateFlow(email)
        override suspend fun register(email: String, password: String): AccountInfo = error("not here")
        override suspend fun signIn(email: String, password: String): AccountInfo = error("not here")
        override suspend fun signOut() { signedIn.value = null }
        override suspend fun account(): AccountInfo =
            checkout?.let { AccountInfo("reader@example.com", true, true, emptyList(), com.idiomiko.core.domain.account.Plan(false, checkoutUrl = it)) } ?: error("not here")
        override suspend fun sendConfirmationCode() {}
        override suspend fun confirmEmail(code: String) {}
        override suspend fun forgotPassword(email: String) {}
        override suspend fun resetPassword(email: String, code: String, password: String) {}
        override suspend fun devices() = emptyList<com.idiomiko.core.domain.account.SignedInDevice>()
        override suspend fun signOutDevice(id: String) {}
        override suspend fun deleteAccount() {}
        override suspend fun reportPurchase(receipt: StoreReceipt) {}
        override suspend fun signInClients() = SignInClients()
        override suspend fun signInWith(provider: SignInProvider, idToken: String): AccountInfo = error("not here")
    }

    private class Sync(var combining: Boolean = false, var failing: Boolean = false, val hold: CompletableDeferred<Unit>? = null, var refusal: AccountProblem? = null) : LibrarySync {
        var syncs = 0
        /** What this device holds unsent; a sync that finishes sends it all. */
        val pending = MutableStateFlow(false)
        /** When this device synced before the app started. */
        var before: kotlin.time.Instant? = null
        override fun unsent() = pending
        override fun lastSynced() = before
        override suspend fun syncNow(progress: (SyncProgress) -> Unit): SyncSummary {
            progress(SyncProgress(SyncPhase.SENDING, 12_000, 47_480))
            hold?.await()
            if (failing) throw AccountException(AccountProblem.OFFLINE, "No connection")
            refusal?.let { throw AccountException(it, "Sync needs an active subscription") }
            syncs++
            pending.value = false
            return SyncSummary(sent = 3, received = 5, changed = 2)
        }
        override suspend fun needsCombining() = combining
    }

    /** The account pages opened. */
    private var accountOpened = 0
    private var plansOpened = 0

    /** The addresses opened in the browser. */
    private val opened = mutableListOf<String>()

    private val requests = AccountRequests()

    /** The wide bar over a page, with the dialog hosted as the app hosts it. */
    private fun ComposeUiTest.showBar(
        accounts: AccountRepository, sync: LibrarySync, runner: SyncRunner = SyncRunner(sync), storeBuild: Boolean = false, plansOffered: Boolean = true,
    ): SyncPromptViewModel {
        val viewModel = SyncPromptViewModel(runner, accounts, storeBuild, requests)
        setContent {
            val state by viewModel.state.collectAsStateWithLifecycle()
            CompositionLocalProvider(LocalUriHandler provides object : UriHandler { override fun openUri(uri: String) { opened += uri } }, LocalPlansOffered provides plansOffered) { IdiomikoTheme {
                CompositionLocalProvider(LocalSyncEntry provides SyncEntry(state.running, state.lastSynced, state.lastFailed, state.unsent, state.paused, viewModel::open)) {
                    AppTopBar(title = "Home", onNavigate = {})
                }
                SyncPrompt(viewModel, onOpenAccount = { accountOpened++ }, onOpenPlans = { plansOpened++ })
            } }
        }
        return viewModel
    }

    @Test
    fun theBarsButtonAsksThenSyncsAndSaysWhatItDid() = runDesktopComposeUiTest(width = 1600, height = 900) {
        val sync = Sync()
        showBar(Accounts("reader@example.com"), sync)
        onNodeWithTag("sync-dialog").assertDoesNotExist()
        onNodeWithTag("sync-button").performClick()
        onNodeWithText("Sync your data?").assertExists()
        assertEquals(0, sync.syncs, "nothing syncs before the answer")
        onNodeWithTag("sync-confirm").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("sync-summary").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(1, sync.syncs)
        onNodeWithText("This device is in sync").assertExists()
        onNodeWithText("Sent: 3 · Taken from other devices: 2").assertExists()
        onNodeWithText("OK").performClick()
        onNodeWithTag("sync-dialog").assertDoesNotExist()
        // The bar says when the device last synced.
        onNodeWithContentDescription("Synced just now").assertExists()
    }

    /** Green only while nothing changed here is unsent: a change turns the cloud grey, a sync green again; a failed one leaves it grey. */
    @Test
    fun theBarSaysWhenChangesWaitToBeSent() = runDesktopComposeUiTest(width = 1600, height = 900) {
        val sync = Sync().apply { before = kotlin.time.Clock.System.now() - 2.minutes }
        showBar(Accounts("reader@example.com"), sync)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithContentDescription("Synced 2 minutes ago").fetchSemanticsNodes().isNotEmpty() }

        sync.pending.value = true
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithContentDescription("Changes not synced yet").fetchSemanticsNodes().isNotEmpty() }
        sync.failing = true
        onNodeWithTag("sync-button").performClick()
        onNodeWithTag("sync-confirm").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithContentDescription("Sync failed").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(true, sync.pending.value, "nothing was sent")

        sync.failing = false
        onNodeWithText("Try again").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithContentDescription("Synced just now").fetchSemanticsNodes().isNotEmpty() }
    }

    @Test
    fun theProgressShowsWhileItSyncs() = runDesktopComposeUiTest(width = 1600, height = 900) {
        val hold = CompletableDeferred<Unit>()
        showBar(Accounts("reader@example.com"), Sync(hold = hold))
        onNodeWithTag("sync-button").performClick()
        onNodeWithTag("sync-confirm").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("sync-progress").fetchSemanticsNodes().isNotEmpty() }
        // In the dialog, and as the bar's status.
        assertEquals(1, onAllNodesWithText("Syncing…").fetchSemanticsNodes().size)
        onNodeWithContentDescription("Syncing…").assertExists()
        onNodeWithText("Sending 12,000 of 47,480").assertExists()
        hold.complete(Unit)
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("sync-summary").fetchSemanticsNodes().isNotEmpty() }
    }

    @Test
    fun signedOutItLeadsToTheAccountPage() = runDesktopComposeUiTest(width = 1600, height = 900) {
        val sync = Sync()
        showBar(Accounts(null), sync)
        onNodeWithTag("sync-button").performClick()
        onNodeWithText("Sign in to your account to sync your library with your other devices.").assertExists()
        onNodeWithTag("sync-confirm").assertDoesNotExist()
        onNodeWithText("Open Account").performClick()
        waitForIdle()
        assertEquals(1, accountOpened)
        assertEquals(0, sync.syncs)
        onNodeWithTag("sync-dialog").assertDoesNotExist()
    }

    @Test
    fun twoLibrariesAreCombinedOnlyFromTheAccountPage() = runDesktopComposeUiTest(width = 1600, height = 900) {
        val sync = Sync(combining = true)
        showBar(Accounts("reader@example.com"), sync)
        onNodeWithTag("sync-button").performClick()
        onNodeWithTag("sync-confirm").performClick()
        waitUntil(timeoutMillis = 5_000) { accountOpened == 1 }
        assertEquals(0, sync.syncs, "nothing is combined before the answer")
        onNodeWithTag("sync-dialog").assertDoesNotExist()
    }

    /** Combining asked for on the account page runs in the background; the app says how it ended wherever the reader is. */
    @Test
    fun aCombiningInTheBackgroundSaysWhenItIsDone() = runDesktopComposeUiTest(width = 1600, height = 900) {
        val sync = Sync(combining = true)
        val runner = SyncRunner(sync)
        showBar(Accounts("reader@example.com"), sync, runner)
        runner.combine()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("The libraries are combined").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(1, sync.syncs)
        sync.failing = true
        runner.combine()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("The libraries could not be combined").fetchSemanticsNodes().isNotEmpty() }
    }

    @Test
    fun aSyncThatFailsSaysWhyAndTriesAgain() = runDesktopComposeUiTest(width = 1600, height = 900) {
        val sync = Sync(failing = true)
        showBar(Accounts("reader@example.com"), sync)
        onNodeWithTag("sync-button").performClick()
        onNodeWithTag("sync-confirm").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("sync-problem").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("The account service cannot be reached").assertExists()
        sync.failing = false
        onNodeWithText("Try again").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("sync-summary").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(1, sync.syncs)
    }

    /** A sync refused for want of a subscription is no failure: the bar says sync is paused, until a sync goes through. */
    @Test
    fun theBarSaysSyncIsPausedWithoutASubscription() = runDesktopComposeUiTest(width = 1600, height = 900) {
        val sync = Sync(refusal = AccountProblem.SUBSCRIPTION_REQUIRED)
        val viewModel = showBar(Accounts("reader@example.com"), sync)
        onNodeWithTag("sync-button").performClick()
        onNodeWithTag("sync-confirm").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithContentDescription("Sync paused: needs a subscription").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(0, onAllNodesWithContentDescription("Sync failed").fetchSemanticsNodes().size)
        // Without a checkout to hand, the question leads to the Plans page.
        onNodeWithText("Sync is for subscribers").assertExists()
        onNodeWithTag("subscription-subscribe").assertDoesNotExist()
        onNodeWithTag("subscription-plans").performClick()
        assertEquals(1, plansOpened)
        assertEquals(0, accountOpened)
        onNodeWithTag("subscription-needed").assertDoesNotExist()
        sync.refusal = null
        viewModel.open()
        onNodeWithTag("sync-confirm").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithContentDescription("Synced just now").fetchSemanticsNodes().isNotEmpty() }
    }

    /** Subscribe opens the account's checkout in the browser, and the Plans page beneath it, which reads the plan again on the way back. */
    @Test
    fun aRefusedSyncLeadsToTheCheckout() = runDesktopComposeUiTest(width = 1600, height = 900) {
        showBar(Accounts("reader@example.com", checkout = "https://idiomiko.com/checkout?account=u1"), Sync(refusal = AccountProblem.SUBSCRIPTION_REQUIRED))
        onNodeWithTag("sync-button").performClick()
        onNodeWithTag("sync-confirm").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("subscription-needed").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("Sync is part of Idiomiko Sync", substring = true).assertExists()
        System.getenv("SYNC_SCREENSHOT")?.let { waitForIdle(); ImageIO.write(onAllNodes(isRoot()).onLast().captureToImage().toAwtImage(), "png", File(it.replace(".png", "-subscription.png"))) }
        onNodeWithTag("subscription-subscribe").performClick()
        assertEquals(listOf("https://idiomiko.com/checkout?account=u1"), opened)
        assertEquals(1, plansOpened)
        onNodeWithTag("subscription-needed").assertDoesNotExist()
    }

    /** The App Store build's question names no price, link or website: it leads to the store's plans only. */
    @Test
    fun theAppStoreBuildLeadsOnlyToItsPlans() = runDesktopComposeUiTest(width = 400, height = 800) {
        val viewModel = showBar(Accounts("reader@example.com", checkout = "https://idiomiko.com/checkout?account=u1"), Sync(refusal = AccountProblem.SUBSCRIPTION_REQUIRED), storeBuild = true)
        viewModel.open()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("sync-confirm").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("sync-confirm").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("subscription-needed").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("Sync is part of Idiomiko Sync", substring = true).assertExists()
        for (word in listOf("website", "\$")) assertEquals(0, onAllNodesWithText(word, substring = true, ignoreCase = true).fetchSemanticsNodes().size, word)
        onNodeWithTag("subscription-subscribe").assertDoesNotExist()
        System.getenv("SYNC_SCREENSHOT")?.let { waitForIdle(); ImageIO.write(onAllNodes(isRoot()).onLast().captureToImage().toAwtImage(), "png", File(it.replace(".png", "-subscription-phone.png"))) }
        onNodeWithTag("subscription-plans").performClick()
        onNodeWithTag("subscription-needed").assertDoesNotExist()
        assertEquals(1, plansOpened)
        assertEquals(0, accountOpened)
        assertTrue(opened.isEmpty())
    }

    /** Where the store builds offer no plans, a refused sync says that sync is not part of the account yet and that the details went by email: no plan, subscription, website or link. */
    @Test
    fun withoutPlansOfferedARefusedSyncSaysSyncIsNotPartOfTheAccountYet() = runDesktopComposeUiTest(width = 1600, height = 900) {
        showBar(
            Accounts("reader@example.com", checkout = "https://idiomiko.com/checkout?account=u1"), Sync(refusal = AccountProblem.SUBSCRIPTION_REQUIRED),
            storeBuild = true, plansOffered = false,
        )
        onNodeWithTag("sync-button").performClick()
        onNodeWithTag("sync-confirm").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTag("subscription-needed").fetchSemanticsNodes().isNotEmpty() }
        onNodeWithText("We've sent the details to your email address.").assertExists()
        for (word in listOf("subscri", "plan", "website", "\$")) assertEquals(0, onAllNodesWithText(word, substring = true, ignoreCase = true).fetchSemanticsNodes().size, word)
        onNodeWithTag("subscription-subscribe").assertDoesNotExist()
        onNodeWithTag("subscription-plans").assertDoesNotExist()
        System.getenv("SYNC_SCREENSHOT")?.let { waitForIdle(); ImageIO.write(onAllNodes(isRoot()).onLast().captureToImage().toAwtImage(), "png", File(it.replace(".png", "-unavailable.png"))) }
        onNodeWithText("OK").performClick()
        onNodeWithTag("subscription-needed").assertDoesNotExist()
        onNodeWithContentDescription("Sync isn't part of your account yet").assertExists()
        assertEquals(0, plansOpened)
        assertTrue(opened.isEmpty())
    }

    @Test
    fun withoutAServiceTheBarHasNoButton() = runDesktopComposeUiTest(width = 1600, height = 900) {
        setContent { IdiomikoTheme { AppTopBar(title = "Home", onNavigate = {}) } }
        onNodeWithTag("sync-button").assertDoesNotExist()
    }

    @Test
    fun pullingAPhonePageDownAsksToSync() = runDesktopComposeUiTest(width = 400, height = 800) {
        val sync = Sync()
        val accounts = Accounts("reader@example.com")
        val viewModel = SyncPromptViewModel(SyncRunner(sync), accounts)
        setContent {
            IdiomikoTheme {
                PullToSync(enabled = true, onPull = viewModel::open, modifier = Modifier.fillMaxSize()) {
                    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).testTag("page")) {
                        repeat(40) { Text("Row $it", Modifier.height(40.dp)) }
                    }
                }
                SyncPrompt(viewModel, onOpenAccount = {}, onOpenPlans = {})
            }
        }
        onNodeWithTag("page").performTouchInput { swipeDown(startY = top + 10f, endY = bottom, durationMillis = 400) }
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithText("Sync your data?").fetchSemanticsNodes().isNotEmpty() }
        assertEquals(0, sync.syncs, "a pull only asks")
        // A short question, so a phone keeps it a dialog rather than a page of its own.
        assertTrue(onNodeWithTag("sync-dialog").fetchSemanticsNode().boundsInRoot.height < 600f, "the question is a dialog, not the whole screen")
        System.getenv("SYNC_PHONE_SCREENSHOT")?.let { waitForIdle(); ImageIO.write(onAllNodes(isRoot())[0].captureToImage().toAwtImage(), "png", File(it)) }
    }
}
