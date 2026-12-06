package com.idiomiko.core.domain.service

import kotlin.time.Duration
import kotlin.time.DurationUnit
import kotlin.time.TimeSource

/**
 * How long each step of starting the app takes, to find what keeps the first screen waiting. Each step is
 * reported as it ends, with its own time and the time since the app's code began; [report] sends the line on,
 * to the log, which the app sets up at start.
 */
object StartupTimings {
    private val origin = TimeSource.Monotonic.markNow()
    private var done = false

    /** Where the lines go; nowhere until the app sets it. */
    var report: (String) -> Unit = {}

    /** Runs [block] as the step called [name] and reports how long it took, also when it fails. */
    suspend fun <T> step(name: String, block: suspend () -> T): T {
        val start = TimeSource.Monotonic.markNow()
        try {
            return block()
        } finally {
            line("$name took ${start.elapsedNow().ms()}")
        }
    }

    /** Reports that [name] was reached. */
    fun mark(name: String) = line(name)

    /** Reports the first screen with its data on it, once a run. */
    fun ready(name: String) {
        if (done) return
        done = true
        line("$name: the app is ready")
    }

    private fun line(text: String) = report("Startup ${origin.elapsedNow().ms()}: $text")

    private fun Duration.ms() = "${toLong(DurationUnit.MILLISECONDS)} ms"
}
