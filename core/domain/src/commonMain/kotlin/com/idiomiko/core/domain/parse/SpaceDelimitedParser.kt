package com.idiomiko.core.domain.parse

import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.model.ZWS_STRING

/**
 * A general parser for space-delimited languages such as English, French or Spanish.
 */
open class SpaceDelimitedParser : TextParser {

    override val name: String get() = "Space Delimited"

    override fun parse(text: String, language: Language): List<ParsedToken> {
        val cleanText = text
            .replace(MULTIPLE_SPACES, " ")
            .replace(ZWS_STRING, "")
        return parseToTokens(cleanText, language)
    }

    private fun parseToTokens(text: String, language: Language): List<ParsedToken> {
        val prepared = applyCharacterSubstitutions(text, language.characterSubstitutions)
            .replace("\r\n", "\n")
            .replace('{', '[')
            .replace('}', ']')

        val tokens = mutableListOf<ParsedToken>()
        val paragraphs = prepared.split("\n")
        paragraphs.forEachIndexed { index, paragraph ->
            parseParagraph(paragraph, language, tokens)
            if (index != paragraphs.lastIndex) {
                tokens.add(ParsedToken(PARAGRAPH_MARK, isWord = false, isEndOfSentence = true))
            }
        }
        return tokens
    }

    /** The words a run of word characters is read as: by default, the run itself. */
    protected open fun words(word: String): List<String> = listOf(word)

    /**
     * The words a run is read as after [previous]: the run before it when only spaces part them, or the
     * digits just before it (3개), else null. By default the run is read alone.
     */
    protected open fun words(word: String, previous: String?): List<String> = words(word)

    /** The words a run is read as after [previous] and before [next], the run after it when only spaces part them. */
    protected open fun words(word: String, previous: String?, next: String?): List<String> = words(word, previous)

    private fun parseParagraph(text: String, language: Language, tokens: MutableList<ParsedToken>) {
        val termChars = normalizeRegexEscapes(language.wordCharacters.trim()).ifEmpty { DEFAULT_WORD_CHARACTERS }
        val splitExceptions = withoutEmptyExceptions(language.exceptionsSplitSentences).replace(".", "\\.")
        val pattern = if (splitExceptions.isBlank()) "([$termChars]*)" else "($splitExceptions|[$termChars]*)"
        val wordRegex = Regex(pattern, RegexOption.IGNORE_CASE)

        val splitChars = language.regexpSplitSentences.trim().ifEmpty { DEFAULT_SPLIT_SENTENCES }

        fun addNonWords(start: Int, end: Int) {
            if (start < end) tokens.addAll(nonWordTokens(text, start, end, splitChars))
        }

        var position = 0
        var previousWord: String? = null
        val matches = wordRegex.findAll(text).filter { it.value.isNotEmpty() }.toList()
        for ((index, match) in matches.withIndex()) {
            val gap = text.substring(position, match.range.first)
            addNonWords(position, match.range.first)
            val previous = when {
                gap.lastOrNull()?.isDigit() == true -> gap.takeLastWhile { it.isDigit() }
                gap.isNotEmpty() && gap.isBlank() -> previousWord
                else -> null
            }
            val following = matches.getOrNull(index + 1)
            val next = following?.takeIf { text.substring(match.range.last + 1, it.range.first).let { gap -> gap.isNotEmpty() && gap.isBlank() } }?.value
            words(match.value, previous, next).forEach { tokens.add(ParsedToken(it, isWord = true)) }
            previousWord = match.value
            position = match.range.last + 1
        }
        addNonWords(position, text.length)
    }

    companion object {
        private val MULTIPLE_SPACES = Regex(" +")

        /** Letters, marks, modifier symbols and format characters. */
        const val DEFAULT_WORD_CHARACTERS = """\p{L}\p{M}\p{Sk}\p{Cf}"""

        /** Common sentence terminators, including the CJK full stop and question/exclamation marks. */
        const val DEFAULT_SPLIT_SENTENCES = ".!?:。！？؟۔।॥"
    }
}

/** Handles the Turkish dotted/dotless i when lowercasing. */
class TurkishParser : SpaceDelimitedParser() {
    override val name: String get() = "Turkish"

    override fun lowercase(text: String): String =
        text.replace("İ", "i").replace("I", "ı").lowercase()
}

/**
 * Azerbaijani has Turkish's dotted and dotless i (İndi is indi, Işıq is ışıq). A word saved when Azerbaijani was read as
 * space-delimited text may keep the dot an İ left over an i, which is the plain i.
 */
class AzerbaijaniParser : SpaceDelimitedParser() {
    override val name: String get() = "Azerbaijani"

    override fun lowercase(text: String): String =
        text.replace("İ", "i").replace("I", "ı").lowercase().replace("i\u0307", "i")
}
