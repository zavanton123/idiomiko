package com.idiomiko.core.domain.account

import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.async
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue
import kotlin.time.Clock
import kotlin.time.Duration.Companion.hours
import kotlin.time.Instant
import kotlinx.coroutines.flow.first

/** Syncing only when asked: one sync at a time, never combining unasked, the status said as it goes. */
@OptIn(ExperimentalCoroutinesApi::class)
class SyncRunnerTest {

    private class Sync : LibrarySync {
        var started = 0
        var syncs = 0
        var combining = false
        var failWith: AccountProblem? = null
        /** Holds each sync halfway until completed, as a long one over the network. */
        var hold: CompletableDeferred<Unit>? = null
        override suspend fun syncNow(progress: (SyncProgress) -> Unit): SyncSummary {
            started++
            progress(SyncProgress(SyncPhase.SENDING, 12_000, 47_480))
            hold?.await()
            failWith?.let { throw AccountException(it, "No") }
            syncs++
            return SyncSummary(0, 0, 0)
        }
        /** The account refuses even to say whether the libraries would combine, as one without a subscription does. */
        var checkFailsWith: AccountProblem? = null
        override suspend fun needsCombining(): Boolean {
            checkFailsWith?.let { throw AccountException(it, "No") }
            return combining
        }
        var before: Instant? = null
        override fun lastSynced() = before
    }

    private class Env(scope: TestScope) {
        val sync = Sync()
        val clock = object : Clock { override fun now() = Instant.fromEpochMilliseconds(scope.testScheduler.currentTime) }
        val runner = SyncRunner(sync, clock)
    }

    @Test
    fun aSyncRunsWhenAskedAndSaysWhenItEnded() = runTest {
        val env = Env(this)
        assertNull(env.runner.status.value.lastSynced)
        assertTrue(env.runner.syncNow() is SyncResult.Done)
        assertEquals(1, env.sync.syncs)
        assertEquals(Instant.fromEpochMilliseconds(testScheduler.currentTime), env.runner.status.value.lastSynced)
        advanceTimeBy(5.hours)
        assertEquals(1, env.sync.started, "nothing more after it")
    }

    @Test
    fun aSyncBeforeTheAppStartedCounts() = runTest {
        val sync = Sync().apply { before = Instant.fromEpochMilliseconds(1_000) }
        assertEquals(Instant.fromEpochMilliseconds(1_000), SyncRunner(sync).status.value.lastSynced)
    }

    @Test
    fun itWaitsWhenTwoLibrariesWouldCombine() = runTest {
        val env = Env(this)
        env.sync.combining = true
        assertEquals(SyncResult.NeedsCombining, env.runner.syncNow())
        assertEquals(0, env.sync.syncs, "combining two libraries is the reader's choice")
        assertTrue(env.runner.status.value.waitingToCombine)

        assertTrue(env.runner.syncNow(combine = true) is SyncResult.Done)
        assertEquals(1, env.sync.syncs)
        assertFalse(env.runner.status.value.waitingToCombine)
    }

    /** Combining runs on its own, past whoever asked, and says when it has ended. */
    @Test
    fun combiningRunsInTheBackgroundAndSaysHowItEnded() = runTest {
        val sync = Sync().apply { combining = true }
        val runner = SyncRunner(sync, scope = backgroundScope)
        assertEquals(SyncResult.NeedsCombining, runner.syncNow())
        val ended = async { runner.combined.first() }
        runner.combine()
        assertFalse(runner.status.value.waitingToCombine, "the question is answered at once")
        assertTrue(ended.await())
        assertEquals(1, sync.syncs)

        sync.failWith = AccountProblem.OFFLINE
        val failed = async { runner.combined.first() }
        runner.combine()
        assertFalse(failed.await())
        assertEquals(AccountProblem.OFFLINE, runner.status.value.problem)
    }

    @Test
    fun syncingAgainDuringASyncWaitsForItInsteadOfSyncingAgain() = runTest {
        val env = Env(this)
        val hold = CompletableDeferred<Unit>().also { env.sync.hold = it }
        val first = async { env.runner.syncNow() }
        runCurrent()
        assertTrue(env.runner.status.value.running)
        assertEquals(SyncProgress(SyncPhase.SENDING, 12_000, 47_480), env.runner.status.value.progress)

        val asked = async { env.runner.syncNow() }
        runCurrent()
        assertFalse(asked.isCompleted, "it waits for the sync under way")
        hold.complete(Unit)
        runCurrent()
        assertEquals(SyncResult.Done(SyncSummary(0, 0, 0)), asked.await())
        assertEquals(first.await(), asked.await())
        assertEquals(1, env.sync.started, "no second sync after it")
        assertFalse(env.runner.status.value.running)
        assertNull(env.runner.status.value.progress)
    }

    @Test
    fun aSyncThatFailsEndsAsNotRunningForWhoeverWaitedForIt() = runTest {
        val env = Env(this)
        val hold = CompletableDeferred<Unit>().also { env.sync.hold = it }
        val first = async { runCatching { env.runner.syncNow() } }
        runCurrent()
        val asked = async { runCatching { env.runner.syncNow() } }
        runCurrent()
        env.sync.failWith = AccountProblem.OFFLINE
        hold.complete(Unit)
        runCurrent()
        assertEquals(AccountProblem.OFFLINE, (first.await().exceptionOrNull() as AccountException).problem)
        assertEquals(AccountProblem.OFFLINE, (asked.await().exceptionOrNull() as AccountException).problem)
        assertFalse(env.runner.status.value.running)
        assertNull(env.runner.status.value.progress)
        assertEquals(AccountProblem.OFFLINE, env.runner.status.value.problem)

        env.sync.hold = null
        env.sync.failWith = null
        assertTrue(env.runner.syncNow() is SyncResult.Done, "the next sync runs afresh")
        assertEquals(2, env.sync.started)
        assertNull(env.runner.status.value.problem)
    }

    /** A refusal before the sync starts, while checking for another library, is the sync's problem as one during it is. */
    @Test
    fun aRefusalWhileCheckingForAnotherLibraryIsSaid() = runTest {
        val env = Env(this)
        env.sync.checkFailsWith = AccountProblem.SUBSCRIPTION_REQUIRED
        val failed = runCatching { env.runner.syncNow() }.exceptionOrNull() as AccountException
        assertEquals(AccountProblem.SUBSCRIPTION_REQUIRED, failed.problem)
        assertEquals(AccountProblem.SUBSCRIPTION_REQUIRED, env.runner.status.value.problem)
        assertFalse(env.runner.status.value.running)
        assertEquals(0, env.sync.started)
    }

    /** Once the account has a subscription again, a sync it refused for want of one runs again by itself; nothing else does. */
    @Test
    fun aSyncRefusedForWantOfASubscriptionResumesOnceTheAccountHasOne() = runTest {
        val sync = Sync()
        val runner = SyncRunner(sync, scope = backgroundScope)
        runner.subscriptionActive()
        runCurrent()
        assertEquals(0, sync.started, "nothing was refused")

        sync.failWith = AccountProblem.SUBSCRIPTION_REQUIRED
        runCatching { runner.syncNow() }
        assertEquals(AccountProblem.SUBSCRIPTION_REQUIRED, runner.status.value.problem)
        sync.failWith = null
        runner.subscriptionActive()
        runCurrent()
        assertEquals(1, sync.syncs)
        assertNull(runner.status.value.problem)
        runner.subscriptionActive()
        runCurrent()
        assertEquals(2, sync.started, "once")
    }
}
