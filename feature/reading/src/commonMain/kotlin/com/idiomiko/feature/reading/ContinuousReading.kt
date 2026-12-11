package com.idiomiko.feature.reading

import androidx.compose.runtime.Stable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.idiomiko.core.ui.audio.Speaker
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/**
 * Reads the page aloud sentence after sentence, with [sentencePause] of silence between them, turning
 * to the next page at the end of one. With [autoPause] it stops after each sentence and stays on it;
 * the next [play] moves on to the following one. [currentIndex] is the sentence being read, or the one it stopped on. Sentences
 * are known by their place on the page, since the same text can occur twice; the speaker, which
 * knows texts only, is given [current].
 */
@Stable
class ContinuousReading(private val speaker: Speaker, private val scope: CoroutineScope, initialIndex: Int? = null) {
    var active: Boolean by mutableStateOf(false)
        private set

    /**
     * The place of the current sentence among the page's spoken sentences, or null before reading
     * starts. [initialIndex] is the place kept from before the screen was left, which the first page
     * set keeps when it is on it.
     */
    var currentIndex: Int? by mutableStateOf(initialIndex)
        private set

    /** The text of the current sentence. */
    val current: String? get() = currentIndex?.let { sentences.getOrNull(it) }

    var autoPause: Boolean = false

    /** The silence between one sentence and the next, in milliseconds. */
    var sentencePause: Long = 0

    /** False without a voice for the language: a sentence said by none ends at once, so reading would run through the text. */
    var canSpeak: Boolean = true

    /** Turns to the next page; false on the last page. */
    var turnPage: () -> Boolean = { false }

    private var sentences: List<String> = emptyList()
    private var languageCode: String? = null

    /** Set once a page was given, after which a different page means another page was opened. */
    private var pageSet = false

    /** Set when the page was turned mid-reading, so the new page is read from its first sentence. */
    private var readNewPage = false

    /** Set when an auto-pause fell at the end of a page, so the next play turns the page. */
    private var pageEnded = false

    /** Set when an auto-pause stopped after the current sentence was read, so the next play reads the one after it. */
    private var moveOnPlay = false

    /** Set while the current sentence is one played with its own button, which [play] resumes without reading on. */
    private var readingAlone = false

    /** The silence after the current sentence, before the next one is read; reading counts as going on meanwhile. */
    private var gap: Job? = null

    fun setPage(sentences: List<String>, languageCode: String?) {
        val changed = sentences != this.sentences
        val first = !pageSet
        pageSet = true
        this.sentences = sentences
        this.languageCode = languageCode
        if (!changed) return
        pageEnded = false
        moveOnPlay = false
        if (readNewPage) {
            readNewPage = false
            if (sentences.isNotEmpty()) read(0) else stopReading()
        } else if (first) {
            // The place kept from before stays when the page has it.
            currentIndex = currentIndex?.takeIf { it in sentences.indices }
        } else if (currentIndex != null) {
            // Another page was opened by hand while reading (or paused): the old page's sentence stops too.
            if (active || speaker.paused.value != null) {
                speaker.stop()
                stopReading()
            }
            currentIndex = null
        }
    }

    /** Back to before the page's first sentence, its sentence stopped: another stage reads the page from its start. */
    fun restart() {
        val held = current
        if (held != null && (speaker.playing.value == held || speaker.paused.value == held)) speaker.stop()
        stopReading()
        pageEnded = false
        moveOnPlay = false
        readingAlone = false
        currentIndex = null
    }

    /** The player's button: it pauses whatever sentence on the page is being heard, read-through or alone. */
    fun toggle() {
        when {
            active -> pause()
            current != null && speaker.playing.value == current -> if (!speaker.pause()) speaker.stop()
            else -> play()
        }
    }

    fun play() {
        if (!canSpeak) return
        // A sentence paused part-way goes on from where it was held.
        val held = current
        if (held != null && speaker.paused.value == held && speaker.resume()) {
            if (!readingAlone) active = true
            return
        }
        if (pageEnded) {
            pageEnded = false
            nextPage()
            return
        }
        if (sentences.isEmpty()) return
        val index = currentIndex?.takeIf { it in sentences.indices } ?: 0
        if (moveOnPlay) {
            moveOnPlay = false
            if (index + 1 < sentences.size) read(index + 1) else nextPage()
            return
        }
        read(index)
    }

    /** Reads the sentence after the current one; on the page's last sentence it stays where it is. */
    fun next() {
        val index = (currentIndex ?: -1) + 1
        if (index !in sentences.indices) return
        pageEnded = false
        read(index)
    }

    /** Reads the sentence before the current one (the first stays the first). */
    fun previous() {
        if (sentences.isEmpty()) return
        pageEnded = false
        read(((currentIndex ?: 0) - 1).coerceAtLeast(0))
    }

    /** Reads the current sentence again from its start. */
    fun repeat() {
        if (sentences.isEmpty()) return
        pageEnded = false
        read(currentIndex?.takeIf { it in sentences.indices } ?: 0)
    }

    /**
     * Holds the sentence where it is, so the next [play] goes on from there; a voice that cannot be
     * held stops instead, and the next [play] reads the sentence again.
     */
    fun pause() {
        active = false
        readNewPage = false
        // In the silence between sentences the current one was heard to the end, so play goes on with the next.
        if (endGap()) moveOnPlay = true else if (!speaker.pause()) speaker.stop()
    }

    /**
     * A sentence's own button, by the sentence's place on the page: while reading, reading carries
     * on from it (or pauses on the one being read); otherwise it is read alone, and the next [play]
     * reads it again if it was stopped, or the one after it once it was heard to the end.
     */
    fun sentenceClicked(index: Int) {
        if (!canSpeak || index !in sentences.indices) return
        val sentence = sentences[index]
        if (active) {
            if (index == currentIndex) pause() else read(index)
            return
        }
        // The sentence reading was paused on: its button goes on with it.
        if (index == currentIndex && speaker.paused.value == sentence) {
            play()
            return
        }
        val same = index == currentIndex
        currentIndex = index
        pageEnded = false
        moveOnPlay = false
        when {
            same && sentence == speaker.playing.value -> speaker.stop()
            same && sentence == speaker.paused.value -> speaker.resume()
            else -> {
                readingAlone = true
                speaker.speak(sentence, languageCode) { if (!active && currentIndex == index) moveOnPlay = true }
            }
        }
    }

    /**
     * Something else took the speaker (a word read on click, say), so reading stops. Silence means
     * nothing here: the speaker is silent for an instant whenever it moves from one sentence to
     * the next, and while the next page loads; the end of a sentence comes through its callback.
     */
    fun speakerTaken(playing: String?) {
        if (active && !readNewPage && playing != null && playing != current) {
            active = false
            readNewPage = false
            if (endGap()) moveOnPlay = true
        }
    }

    private fun read(index: Int) {
        if (!canSpeak) {
            stopReading()
            return
        }
        endGap()
        moveOnPlay = false
        readingAlone = false
        active = true
        currentIndex = index
        speaker.speak(sentences[index], languageCode) { finished(index) }
    }

    private fun finished(index: Int) {
        if (!active || currentIndex != index) return
        val next = index + 1
        when {
            // The highlight stays on the sentence just read until play is pressed again.
            next in sentences.indices && autoPause -> {
                active = false
                moveOnPlay = true
            }
            next in sentences.indices && sentencePause > 0 -> gap = scope.launch {
                delay(sentencePause)
                gap = null
                if (active && currentIndex == index) read(next)
            }
            next in sentences.indices -> read(next)
            autoPause -> {
                active = false
                pageEnded = true
            }
            else -> nextPage()
        }
    }

    private fun nextPage() {
        if (canSpeak && turnPage()) {
            active = true
            readNewPage = true
        } else {
            stopReading()
            currentIndex = null
        }
    }

    private fun stopReading() {
        active = false
        readNewPage = false
        endGap()
    }

    /** Ends the silence between sentences, if reading is in one; true when it was. */
    private fun endGap(): Boolean {
        val waiting = gap?.isActive == true
        gap?.cancel()
        gap = null
        return waiting
    }
}
