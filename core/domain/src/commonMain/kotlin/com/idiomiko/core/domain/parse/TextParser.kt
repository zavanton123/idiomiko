package com.idiomiko.core.domain.parse

import com.idiomiko.core.domain.model.Language

/**
 * Splits text into tokens according to language rules.
 */
interface TextParser {
    /** Parser name for display in the UI. */
    val name: String

    fun parse(text: String, language: Language): List<ParsedToken>

    /** Pronunciation of the text, when the parser can derive it. */
    fun reading(text: String): String? = null

    /**
     * Lowercases the text. Most languages can use the built-in operation,
     * but some (like Turkish) need special handling.
     */
    fun lowercase(text: String): String = text.lowercase()
}

/**
 * The language's `a.|b.` sentence-split exceptions without empty or blank choices: a list ending in "|", as several
 * predefined languages' did, would add one that matches before any word.
 */
fun withoutEmptyExceptions(exceptions: String): String = exceptions.split('|').filter { it.isNotBlank() }.joinToString("|")

/** Applies the language's `from=to|from=to` character substitutions. */
internal fun applyCharacterSubstitutions(text: String, substitutions: String): String {
    var result = text
    substitutions.split("|").forEach { replacement ->
        val parts = replacement.trim().split("=")
        if (parts.size >= 2) {
            val from = parts[0].trim()
            val to = parts[1].trim()
            if (from.isNotEmpty()) result = result.replace(from, to)
        }
    }
    return result
}

/**
 * Word character patterns written for PHP regexes could contain `\x{0600}`, and those written for
 * Python `\U00015C00`; convert these to the `\u0600` form understood by all Kotlin regex engines, or
 * to the character itself beyond the Basic Multilingual Plane, which `\u` cannot reach.
 */
internal fun normalizeRegexEscapes(pattern: String): String =
    Regex("""\\x\{([0-9A-Fa-f]+)\}|\\U([0-9A-Fa-f]{8})""").replace(pattern) { match ->
        val code = (match.groupValues[1].ifEmpty { match.groupValues[2] }).toInt(16)
        if (code <= 0xFFFF) "\\u" + code.toString(16).padStart(4, '0') else {
            val offset = code - 0x10000
            charArrayOf((0xD800 + (offset shr 10)).toChar(), (0xDC00 + (offset and 0x3FF)).toChar()).concatToString()
        }
    }

/**
 * The token or tokens of the stretch of [text] from [start] until [end], which holds no words. One that ends
 * a sentence is cut before what opens the next: in `dijo. «¿Qué`, `. ` ends a sentence and `«¿` begins one.
 */
internal fun nonWordTokens(text: String, start: Int, end: Int, splitChars: String): List<ParsedToken> {
    val terminator = (start until end).lastOrNull { endsSentenceAt(text, it, splitChars) }
        ?: return listOf(ParsedToken(text.substring(start, end), isWord = false))
    // With no word after it, an opening mark has no sentence to begin.
    val opening = if (end < text.length) (terminator + 1 until end).firstOrNull { opensSentenceAt(text, it) } else null
    return listOfNotNull(
        ParsedToken(text.substring(start, opening ?: end), isWord = false, isEndOfSentence = true),
        opening?.let { ParsedToken(text.substring(it, end), isWord = false) },
    )
}

/**
 * Whether the character at [i] is one of [splitChars] that ends a sentence there: not one between two digits, as the
 * point of 38.000 or 2.5 is, nor the one of an ordinal, nor the ¡ before a word, which opens in Spanish and closes
 * after a word in Amharic.
 */
internal fun endsSentenceAt(text: String, i: Int, splitChars: String): Boolean {
    if (text[i] !in splitChars) return false
    val after = text.getOrNull(i + 1) ?: return true
    if (text[i] == '¡') return !after.isLetterOrDigit() && after !in "¿¡"
    if (text.getOrNull(i - 1)?.isDigit() != true) return true
    return !after.isDigit() && !(text[i] == '.' && isOrdinalAt(text, i))
}

/**
 * Whether the point at [i], after a number, writes it as an ordinal, as Latvian, Czech or German do (1940. gadā,
 * vom 16. bis zum Ende): the word after it goes on in lowercase. Georgian has no capitals to begin a sentence with.
 */
private fun isOrdinalAt(text: String, i: Int): Boolean {
    var next = i + 1
    while (next < text.length && text[next].isWhitespace()) next++
    return next > i + 1 && next < text.length && text[next].isLowerCase() && text[next] !in GEORGIAN
}

private val GEORGIAN = '\u10D0'..'\u10FF'

/** Marks that only ever open: what they enclose comes after them. */
private const val OPENING_MARKS = "¿¡„‚([{「『（［【〈《〔"

/** Quotes that open in one language and close in another (« in Spanish and Danish), or do both in one ("). */
private const val QUOTES = "\"'“”‘’«»‹›"

private const val DASHES = "—–―-"

/** Punctuation that follows a closing quote, never an opening one. */
private const val AFTER_CLOSING = ",.;:!?)]}،؛、。"

/**
 * Whether the mark at [i], after the end of a sentence, opens the next one. A quote that can do either opens when a
 * space parts it from the sentence before and none from what follows, the French « having one on both sides; Chinese,
 * written without spaces, opens with “ and closes with ”. A dash after a space begins what follows it, and so does a
 * number, its currency before it.
 */
private fun opensSentenceAt(text: String, i: Int): Boolean {
    val mark = text[i]
    val before = text[i - 1]
    val after = text[i + 1]
    return when (mark) {
        in OPENING_MARKS -> true
        in DASHES -> before.isWhitespace()
        in QUOTES -> when {
            after in AFTER_CLOSING -> false
            before.isWhitespace() -> !after.isWhitespace() || mark in "«‹"
            else -> mark in "“‘" && before in "。！？：”’" && !after.isWhitespace()
        }
        else -> before.isWhitespace() && (mark.isDigit() || mark.category == CharCategory.CURRENCY_SYMBOL && after.isDigit())
    }
}
