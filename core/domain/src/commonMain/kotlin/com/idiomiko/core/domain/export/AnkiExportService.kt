package com.idiomiko.core.domain.export

import com.idiomiko.core.domain.dictionary.DictionaryLookup
import com.idiomiko.core.domain.dictionary.DictionaryPacks
import com.idiomiko.core.domain.dictionary.OfflineDictionary
import com.idiomiko.core.domain.flashcards.Cloze
import com.idiomiko.core.domain.language.LanguageCodes
import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.model.Term
import com.idiomiko.core.domain.repository.LanguageRepository
import com.idiomiko.core.domain.repository.TermRepository
import com.idiomiko.core.domain.service.SentenceAudio
import com.idiomiko.core.domain.service.SentenceTranslator
import com.idiomiko.core.domain.settings.SettingsRepository
import kotlinx.datetime.TimeZone
import kotlinx.datetime.toLocalDateTime
import kotlin.coroutines.cancellation.CancellationException
import kotlin.time.Clock
import kotlin.time.Instant

/**
 * Exports terms as Anki cloze notes: the sentence the term was read in with the term blanked
 * out, the sentence's translation, the term's translation, lemma and part of speech, and the
 * sentence read aloud. The note type matches Language Reactor's cards.
 *
 * A note stands for a card's content, not a term: a sentence is shared by the forms of a word
 * family read in it, and all of them blank out the same form, so they make one note between
 * them. Its guid comes from that content, so Anki never adds a second copy of the same card,
 * even from a later export.
 */
class AnkiExportService(
    private val terms: TermRepository,
    private val languages: LanguageRepository,
    private val dictionary: OfflineDictionary,
    private val translator: SentenceTranslator,
    private val audio: SentenceAudio,
    private val settings: SettingsRepository,
    private val packager: AnkiPackager,
    private val clock: Clock = Clock.System,
    private val timeZone: () -> TimeZone = { TimeZone.currentSystemDefault() },
) {
    /**
     * The package, the ids of the terms in it (several may share a note), how many notes it
     * holds and how many terms were left out as already exported.
     */
    class Export(val fileName: String, val bytes: ByteArray, val termIds: List<Long>, val notes: Int, val skipped: Int)

    /**
     * Builds the package for [termIds], leaving out terms exported before; null when none is
     * left. [onProgress] reports how many terms are done out of the total.
     */
    suspend fun export(termIds: Collection<Long>, onProgress: (done: Int, total: Int) -> Unit = { _, _ -> }): Export? {
        val now = clock.now()
        val prepared = prepare(termIds, now, onProgress) ?: return null
        return Export("${stamp(now)}.apkg", packager.pack(prepared.collection, now), prepared.notesTerms.flatten(), prepared.collection.notes.size, prepared.skipped)
    }

    /** Records that the terms of [export] are in Anki now, once its file was saved. */
    suspend fun markExported(export: Export) = terms.markAnkiExported(export.termIds, clock.now())

    /** What [send] did: notes added, notes Anki already had, notes it refused (with why), and terms left out as exported before. */
    class Sent(val added: Int, val duplicates: Int, val failed: List<String>, val skipped: Int)

    /**
     * Adds the notes of [termIds] straight into the running Anki through [connection], leaving out
     * terms exported before; null when none is left. The terms whose notes are in Anki afterwards,
     * added now or there already, count as exported.
     */
    suspend fun send(termIds: Collection<Long>, connection: AnkiConnection, onProgress: (done: Int, total: Int) -> Unit = { _, _ -> }): Sent? {
        val now = clock.now()
        val prepared = prepare(termIds, now, onProgress) ?: return null
        val result = connection.add(prepared.collection)
        val inAnki = (result.added + result.duplicates).flatMap { prepared.notesTerms[it] }
        if (inAnki.isNotEmpty()) terms.markAnkiExported(inAnki, clock.now())
        return Sent(result.added.size, result.duplicates.size, result.failed.values.distinct(), prepared.skipped)
    }

    /** The notes of [termIds] not exported before, with the terms each note stands for, in note order. */
    private class Prepared(val collection: AnkiCollection, val notesTerms: List<List<Long>>, val skipped: Int)

    private suspend fun prepare(termIds: Collection<Long>, now: Instant, onProgress: (done: Int, total: Int) -> Unit): Prepared? {
        val native = settings.current.nativeLanguage.trim().lowercase().ifEmpty { "en" }
        val order = termIds.withIndex().associate { (i, id) -> id to i }
        val all = terms.getByIds(termIds).sortedBy { order[it.id] }
        val selected = all.filter { it.ankiExportedAt == null }
        if (selected.isEmpty()) return null
        // Terms whose cards would read the same (a family's forms sharing a sentence) make one note; the first keeps it.
        val notes = LinkedHashMap<String, AnkiNote>()
        val noteTerms = LinkedHashMap<String, MutableList<Long>>()
        val media = AnkiMediaList()
        selected.forEachIndexed { index, term ->
            onProgress(index, selected.size)
            val language = languages.getById(term.languageId) ?: return@forEachIndexed
            val note = noteFor(term, language, native, now, media)
            notes.getOrPut(note.guid) { note }
            noteTerms.getOrPut(note.guid) { mutableListOf() } += term.id
        }
        onProgress(selected.size, selected.size)
        return Prepared(AnkiCollection(noteType(), notes.values.toList(), media.all), notes.keys.map { noteTerms.getValue(it) }, all.size - selected.size)
    }

    internal suspend fun noteFor(term: Term, language: Language, native: String, now: Instant, media: AnkiMediaStore): AnkiNote {
        val code = LanguageCodes.codeFor(language.name) ?: language.name.lowercase()
        val word = term.displayText
        val sentence = term.sentence?.trim()?.takeIf { it.isNotEmpty() }
        val lookup = attempt { lookup(code, native, word) }?.inScript(language.chineseScript)
        val lemma = term.parents.firstOrNull()?.displayText ?: lookup?.parentSuggestion ?: word
        val partOfSpeech = lookup?.entries?.firstOrNull()?.pos?.replaceFirstChar { it.uppercase() }.orEmpty()
        val translation = sentence?.let { attempt { translator.translate(it, language) } }.orEmpty()
        val spoken = sentence ?: word
        val name = "idiomiko-${Sha1.hex("$code|$spoken".encodeToByteArray()).take(16)}.wav"
        // A sentence two cards share is spoken once.
        val clip = if (media.has(name)) "[sound:$name]" else attempt { audio.audioFor(spoken, code) }?.let { wav ->
            media.add(AnkiMedia(name, wav))
            "[sound:$name]"
        }.orEmpty()
        val cloze = sentence?.let { cloze(it, Cloze.cardRange(it, term, terms), word) } ?: "{{c1::$word}}"
        val fields = listOf(
            cloze,
            "WORD|$lemma|$code",
            sentence ?: word,
            translation,
            word,
            lemma,
            partOfSpeech,
            "",
            term.translation.orEmpty(),
            SOURCE,
            code,
            native,
            term.romanization.orEmpty(),
            "",
            "",
            "",
            "",
            stamp(term.createdAt ?: now, pretty = true),
            stamp(now, pretty = true),
            sentence.orEmpty(),
            translation,
            "",
            "",
            clip,
        )
        return AnkiNote(
            // The card's content names the note, so the same card is never added twice.
            guid = Sha1.hex("idiomiko|$code|$cloze".encodeToByteArray()).take(16),
            deck = "Idiomiko::${language.name}",
            fields = fields,
            tags = listOf("Idiomiko::lang::$code", "Idiomiko::source::reading"),
        )
    }

    private suspend fun lookup(code: String, native: String, word: String): DictionaryLookup? {
        val pack = DictionaryPacks.find(code, native)?.id ?: return null
        if (!dictionary.isAvailable(pack)) return null
        return dictionary.lookup(pack, word)
    }

    /** The sentence with [found] (the word, or the form of its family read there) blanked out; [word] before the sentence when nothing was found. */
    internal fun cloze(sentence: String, found: IntRange?, word: String): String {
        if (found == null) return "{{c1::$word}}<br>$sentence"
        return sentence.substring(0, found.first) + "{{c1::" + sentence.substring(found) + "}}" + sentence.substring(found.last + 1)
    }

    internal fun stamp(instant: Instant, pretty: Boolean = false): String {
        val t = instant.toLocalDateTime(timeZone())
        fun two(n: Int) = n.toString().padStart(2, '0')
        val date = "${t.year}-${two(t.month.ordinal + 1)}-${two(t.day)}"
        return if (pretty) "$date ${two(t.hour)}:${two(t.minute)}" else "${date}_${two(t.hour)}-${two(t.minute)}"
    }

    private inline fun <T> attempt(block: () -> T?): T? = try {
        block()
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        null
    }

    companion object {
        const val SOURCE = "Idiomiko"

        val FIELDS = listOf(
            "Cloze", "Item Key", "Subtitle", "Translation", "Word", "Lemma", "Part of Speech", "Color", "Word Definition", "Source",
            "Language", "Translation Language", "Word Transliteration", "Phrase Transliteration", "Subtitle Index", "Item ID", "Item Title",
            "Date Created", "Date Modified", "Context", "Context Translation", "Prev Image", "Next Image", "Audio Clip",
        )

        fun noteType() = AnkiNoteType("Idiomiko", FIELDS, FRONT, BACK, CSS)

        private val FRONT = """
<div class="tl-page">
    <div class="tl-card">
        <div class="tl-top">
            {{#Item Title}}<div class="tl-title">{{Item Title}}</div>{{/Item Title}}
            <div class="tl-sentence" lang="{{Language}}">{{cloze:Cloze}}</div>
            {{#Translation}}<div class="tl-translation" lang="{{Translation Language}}">{{Translation}}</div>{{/Translation}}
        </div>
    </div>
</div>
""".trim()

        private val BACK = """
<div class="tl-page">
    <div class="tl-card">
        <div class="tl-top">
            {{#Item Title}}<div class="tl-title">{{Item Title}}</div>{{/Item Title}}
            <div class="tl-sentence" lang="{{Language}}">{{cloze:Cloze}}</div>
            {{#Translation}}<div class="tl-translation" lang="{{Translation Language}}">{{Translation}}</div>{{/Translation}}
        </div>
        <div class="tl-bottom">
            <div class="tl-word-row">
                <span class="tl-word" lang="{{Language}}">{{Word}}</span>
                {{#Part of Speech}}<span class="tl-pos">{{Part of Speech}}</span>{{/Part of Speech}}
                {{#Word Definition}}<span class="tl-definition" lang="{{Translation Language}}">{{Word Definition}}</span>{{/Word Definition}}
            </div>
            {{#Word Transliteration}}<div class="tl-reading">{{Word Transliteration}}</div>{{/Word Transliteration}}
        </div>
    </div>
    {{Audio Clip}}
</div>
""".trim()

        private val CSS = """
html, body {
    height: 100%;
    margin: 0;
    padding: 0;
}
.card {
    margin: 0;
    padding: 0;
    min-height: 100vh;
    box-sizing: border-box;
    display: flex;
    align-items: center;
    justify-content: center;
    font-family: Arial, Helvetica, sans-serif;
    text-align: center;
    color: #222222;
    background: #e9ecf2;
}
.nightMode.card {
    background: #17191d;
}
.tl-page {
    width: 100%;
    box-sizing: border-box;
    padding: 24px;
    display: flex;
    flex-direction: column;
    align-items: center;
}
.tl-card {
    width: 100%;
    max-width: 860px;
    border-radius: 22px;
    overflow: hidden;
    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.18);
}
.nightMode .tl-card {
    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.45);
}
.tl-top {
    background: #24324f;
    color: #ffffff;
    padding: 36px 40px;
}
.tl-title {
    font-size: 16px;
    color: #aab6d0;
    margin-bottom: 12px;
}
.tl-sentence {
    font-size: 38px;
    line-height: 1.35;
}
.cloze {
    color: #ffd166;
    font-weight: 600;
}
.tl-translation {
    font-size: 22px;
    line-height: 1.4;
    color: #aab6d0;
    margin-top: 16px;
}
.tl-bottom {
    background: #f7f5ef;
    color: #222222;
    padding: 24px 40px;
}
.tl-word-row {
    display: flex;
    justify-content: center;
    align-items: baseline;
    gap: 16px;
    flex-wrap: wrap;
}
.tl-word {
    font-size: 32px;
    font-weight: 500;
}
.tl-pos {
    font-size: 14px;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: #7a6a3a;
    background: #ffe9a8;
    border-radius: 6px;
    padding: 3px 9px;
}
.tl-definition {
    font-size: 24px;
    color: #444444;
}
.tl-reading {
    font-size: 18px;
    color: #8a7f66;
    margin-top: 8px;
}
.replay-button {
    margin-top: 20px;
}
.replay-button svg {
    width: 52px;
    height: 52px;
}
@media (max-width: 600px) {
    .tl-top, .tl-bottom { padding-left: 22px; padding-right: 22px; }
    .tl-sentence { font-size: 28px; }
    .tl-translation { font-size: 18px; }
    .tl-word { font-size: 26px; }
    .tl-definition { font-size: 20px; }
}
""".trim()
    }
}
