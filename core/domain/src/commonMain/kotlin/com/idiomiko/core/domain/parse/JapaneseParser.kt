package com.idiomiko.core.domain.parse

import com.idiomiko.core.domain.morphology.Japanese
import com.idiomiko.core.domain.morphology.Morphology
import kotlin.concurrent.Volatile

/**
 * Japanese: the longest stretch that is a word of the lexicon, or an inflection of one by
 * Yomitan's Japanese rules ("食べました" for "食べる"), as Yomitan scans Japanese text.
 */
class JapaneseParser : SegmentingParser("Japanese", "ja", joinUnknown = false) {
    /** "食べさせられませんでした" is eight kana longer than "食べる". */
    override val inflectionLength: Int = 10

    /** The beginnings of one lexicon's words, kept until another lexicon is read with. */
    private class Beginnings(val lexicon: Lexicon) {
        private val inEndings: Set<Char>? = Morphology.forLanguage("ja")?.transformer?.lettersLost
        private val known: Set<String> = HashSet<String>().apply {
            for (word in lexicon.all) for (end in 1..word.length) if (isTelling(word, end)) add(normalized(word.substring(0, end)))
        }

        /**
         * Whether [text] begins as a word of the lexicon does. An inflection changes the kana a word ends
         * in, so all of a stretch up to its last kanji is in the word too, and 食べました友だち can be none.
         * It is told only where kana come before that kanji, as in a stretch that runs over several words,
         * and not for the few kanji an ending has (食べ過ぎる).
         */
        fun fit(text: String): Boolean {
            val end = text.indexOfLast { Japanese.isKanji(it) } + 1
            return !isTelling(text, end) || inEndings?.contains(text[end - 1]) != false || normalized(text.substring(0, end)) in known
        }

        private fun isTelling(text: String, end: Int): Boolean =
            end > 1 && Japanese.isKanji(text[end - 1]) && (0 until end - 1).any { text[it].isKana() }

        /** As every spelling the rules try for a text reads: kana as hiragana, without drawn-out sounds, in standard kanji. */
        private fun normalized(text: String): String =
            Japanese.standardizeKanji(Japanese.katakanaToHiragana(text.filter { it !in EMPHATIC }))
    }

    @Volatile
    private var beginnings: Beginnings? = null

    private fun beginningsOf(lexicon: Lexicon): Beginnings =
        beginnings?.takeIf { it.lexicon === lexicon } ?: Beginnings(lexicon).also { beginnings = it }

    override fun matches(text: String, lexicon: Lexicon): Boolean {
        if (text in lexicon) return true
        // Inflections end in kana; a stretch ending in a kanji is a word or nothing.
        if (text.length < 2 || !text.last().isKana() || !beginningsOf(lexicon).fit(text)) return false
        return Morphology.forLanguage("ja")?.anyCandidate(text) { it in lexicon } == true
    }

    override fun matcher(lexicon: Lexicon): (String) -> Boolean {
        val answers = HashMap<String, Boolean>()
        return { text ->
            answers[text] ?: matches(text, lexicon).also {
                // A long book has too many stretches to keep them all.
                if (answers.size >= MAX_ANSWERS) answers.clear()
                answers[text] = it
            }
        }
    }

    private companion object {
        const val MAX_ANSWERS = 50_000

        /** The marks of a sound drawn out, which the rules also try a word without (すっごーい for すごい). */
        const val EMPHATIC = "っッー"

        fun Char.isKana(): Boolean = this in '぀'..'ヿ'
    }
}
