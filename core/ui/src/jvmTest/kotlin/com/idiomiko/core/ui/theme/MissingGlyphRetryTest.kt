package com.idiomiko.core.ui.theme

import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.time.Duration.Companion.seconds

@OptIn(ExperimentalCoroutinesApi::class)
class MissingGlyphRetryTest {
    private var asked = 0

    private fun TestScope.retry(onAsk: MissingGlyphRetry.() -> Unit = {}): MissingGlyphRetry {
        lateinit var retry: MissingGlyphRetry
        retry = MissingGlyphRetry(backgroundScope, firstWait = 3.seconds, maxTries = 3) {
            asked++
            retry.onAsk()
        }
        return retry
    }

    @Test
    fun `characters that get no font are asked for again`() = runTest {
        val retry = retry()
        retry.onMissing(setOf(0x4ED5, 0x4E8B))
        advanceTimeBy(2.seconds)
        assertEquals(0, asked)
        advanceTimeBy(2.seconds)
        assertEquals(1, asked)
        advanceTimeBy(60.seconds)
        assertEquals(1, asked, "nothing is missing any more")
    }

    @Test
    fun `a font that comes in time leaves nothing to ask`() = runTest {
        val retry = retry()
        retry.onMissing(setOf(0x4ED5))
        advanceTimeBy(1.seconds)
        retry.onFontInstalled()
        advanceTimeBy(60.seconds)
        assertEquals(0, asked)
    }

    @Test
    fun `asking again clears Compose's list, which is no new font`() = runTest {
        val retry = retry { onFontInstalled(); onMissing(setOf(0x10FFFF)) }
        retry.onMissing(setOf(0x10FFFF))
        advanceTimeBy(600.seconds)
        assertEquals(3, asked, "a character no font has is given up")
    }

    @Test
    fun `a character given up does not keep a new one from being asked for`() = runTest {
        var missing = setOf(0x10FFFF)
        val retry = retry { onMissing(missing) }
        retry.onMissing(missing)
        advanceTimeBy(600.seconds)
        assertEquals(3, asked)
        retry.onMissing(setOf(0x10FFFF, 0x4ED5))
        advanceTimeBy(4.seconds)
        assertEquals(4, asked)
        missing = emptySet()
        advanceUntilIdle()
    }
}
