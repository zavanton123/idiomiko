package com.idiomiko.core.domain.parse

import kotlinx.coroutines.delay
import kotlin.time.Duration.Companion.milliseconds
import kotlin.time.TimeSource

/**
 * Short breaks in long work. In the browser everything runs on the page's one thread, which can
 * neither draw nor answer a click until the work lets go of it.
 */
internal class Breaks {
    private var working = TimeSource.Monotonic.markNow()

    /** Pauses when the last pause is some time ago. */
    suspend fun take() {
        if (working.elapsedNow() < STRETCH) return
        delay(1)
        working = TimeSource.Monotonic.markNow()
    }

    private companion object {
        /** Less than a frame. */
        val STRETCH = 12.milliseconds
    }
}
