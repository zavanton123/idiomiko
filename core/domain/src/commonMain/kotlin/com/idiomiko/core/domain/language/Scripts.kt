package com.idiomiko.core.domain.language

/** The writing systems text is in, as far as telling one language's translations from another's needs. */
enum class Script { LATIN, CYRILLIC, GREEK, ARABIC, HEBREW, SYRIAC, HAN, KANA, HANGUL, DEVANAGARI, BENGALI, GURMUKHI, GUJARATI, TAMIL, TELUGU, KANNADA, SINHALA, THAI, LAO, KHMER, GEORGIAN, ARMENIAN, ETHIOPIC }

object Scripts {
    /** The scripts a language is written in; Latin when it is not one of the others. */
    fun of(languageCode: String): Set<Script> = when (languageCode.trim().lowercase()) {
        "ru", "uk", "be", "bg", "sr", "mk", "kk", "ky", "tg", "mn", "tt", "ba", "cv" -> setOf(Script.CYRILLIC)
        "el", "grc" -> setOf(Script.GREEK)
        "ar", "arz", "apc", "fa", "ur", "ps", "ug", "sd" -> setOf(Script.ARABIC)
        "he", "yi" -> setOf(Script.HEBREW)
        "aii" -> setOf(Script.SYRIAC)
        "zh" -> setOf(Script.HAN)
        "ja" -> setOf(Script.KANA, Script.HAN)
        "ko" -> setOf(Script.HANGUL, Script.HAN)
        "hi", "mr", "ne", "sa" -> setOf(Script.DEVANAGARI)
        "bn" -> setOf(Script.BENGALI)
        "pa" -> setOf(Script.GURMUKHI)
        "gu" -> setOf(Script.GUJARATI)
        "ta" -> setOf(Script.TAMIL)
        "kn" -> setOf(Script.KANNADA)
        "te" -> setOf(Script.TELUGU)
        "si" -> setOf(Script.SINHALA)
        "th" -> setOf(Script.THAI)
        "ka" -> setOf(Script.GEORGIAN)
        "hy" -> setOf(Script.ARMENIAN)
        "am", "ti", "gez" -> setOf(Script.ETHIOPIC)
        else -> setOf(Script.LATIN)
    }

    /** The script most of the letters in [text] belong to, or null when it has none it recognises. */
    fun dominant(text: String): Script? =
        text.mapNotNull { scriptOf(it) }.groupingBy { it }.eachCount().maxByOrNull { it.value }?.key

    private fun scriptOf(c: Char): Script? = when (c.code) {
        in 0x41..0x5A, in 0x61..0x7A, in 0xC0..0x24F, in 0x1E00..0x1EFF -> if (c.isLetter()) Script.LATIN else null
        in 0x370..0x3FF, in 0x1F00..0x1FFF -> Script.GREEK
        in 0x400..0x52F -> Script.CYRILLIC
        in 0x530..0x58F -> Script.ARMENIAN
        in 0x590..0x5FF -> Script.HEBREW
        in 0x600..0x6FF, in 0x750..0x77F -> Script.ARABIC
        in 0x700..0x74F -> Script.SYRIAC
        in 0x900..0x97F -> Script.DEVANAGARI
        in 0x980..0x9FF -> Script.BENGALI
        in 0xA00..0xA7F -> Script.GURMUKHI
        in 0xA80..0xAFF -> Script.GUJARATI
        in 0xB80..0xBFF -> Script.TAMIL
        in 0xC00..0xC7F -> Script.TELUGU
        in 0xC80..0xCFF -> Script.KANNADA
        in 0xD80..0xDFF -> Script.SINHALA
        in 0xE00..0xE7F -> Script.THAI
        in 0x10A0..0x10FF -> Script.GEORGIAN
        in 0x1200..0x139F, in 0x2D80..0x2DDF, in 0xAB00..0xAB2F -> if (c.isLetter()) Script.ETHIOPIC else null
        in 0x3040..0x30FF -> Script.KANA
        in 0x4E00..0x9FFF, in 0x3400..0x4DBF -> Script.HAN
        in 0xAC00..0xD7AF, in 0x1100..0x11FF -> Script.HANGUL
        else -> null
    }
}
