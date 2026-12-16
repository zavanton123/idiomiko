package com.idiomiko.core.ui.theme

import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlin.time.Duration
import kotlin.time.Duration.Companion.seconds

/**
 * Has the text of the web app ask again for the characters it has no font for.
 *
 * In a browser Compose downloads the fonts a text turns out to need, but it empties its queue of
 * requests after each download while it remembers their characters as asked for, so one that came in
 * the meantime is lost and its characters stay empty boxes. When no font has come [firstWait] after a
 * request, [askAgain] has every such text ask anew; a character no font has is given up after [maxTries].
 */
class MissingGlyphRetry(
    private val scope: CoroutineScope,
    private val firstWait: Duration = 3.seconds,
    private val maxTries: Int = 4,
    private val askAgain: () -> Unit,
) {
    private val waiting = mutableSetOf<Int>()
    private val tries = mutableMapOf<Int, Int>()
    private var retry: Job? = null
    private var asking = false

    /** Text was laid out with [codepoints] that no loaded font has. */
    fun onMissing(codepoints: Set<Int>) {
        waiting += codepoints
        if (retry?.isActive == true) return
        val fewest = waiting.minOfOrNull { tries[it] ?: 0 } ?: return
        if (fewest >= maxTries) return
        retry = scope.launch {
            delay(firstWait * (1 shl fewest))
            waiting.forEach { tries[it] = (tries[it] ?: 0) + 1 }
            waiting.clear()
            retry = null
            asking = true
            try {
                askAgain()
            } finally {
                asking = false
            }
        }
    }

    /** A font was loaded: every text still lacking characters asks for them again by itself. */
    fun onFontInstalled() {
        if (asking) return
        retry?.cancel()
        retry = null
        waiting.clear()
        tries.clear()
    }
}
