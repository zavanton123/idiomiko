package com.idiomiko.core.domain.language

/** The fixed set of languages the app offers: what can be learned and what translations are shown in. */
object LanguageCatalog {
    /** Names of the predefined languages a user can learn, in display order. */
    val targetLanguages: List<String> = listOf(
        "Afrikaans", "Albanian", "Amharic", "Ancient Greek", "Arabic", "Armenian", "Assyrian", "Azerbaijani", "Basque", "Belarusian", "Bengali",
        "Bosnian", "Breton", "Bulgarian", "Burmese", "Cantonese", "Catalan", "Cornish", "Croatian", "Czech",
        "Danish", "Dutch", "Egyptian Arabic", "English", "Esperanto", "Estonian", "Farsi", "Finnish",
        "French", "Galician", "Georgian", "German", "Greek", "Gujarati", "Hausa", "Hawaiian", "Hebrew", "Hindi", "Hungarian",
        "Icelandic", "Indonesian", "Irish", "Italian", "Japanese", "Kannada", "Kazakh", "Khmer", "Korean", "Lao",
        "Latin", "Latvian", "Levantine Arabic", "Lithuanian", "Macedonian", "Malay", "Maltese", "Mandarin Chinese", "Manx", "Marathi",
        "Mongolian", "Nepali", "Norwegian", "Old Irish", "Pashto", "Polish", "Portuguese", "Punjabi", "Romanian", "Russian",
        "Scottish Gaelic", "Serbian", "Sinhala", "Slovak", "Slovene", "Somali", "Spanish", "Swahili", "Swedish", "Tagalog", "Tamil", "Telugu", "Thai",
        "Toki Pona", "Turkish", "Ukrainian", "Urdu", "Uzbek", "Vietnamese", "Welsh", "Yiddish", "Yoruba", "Zulu",
    )

    /** Languages translations and example sentences can be shown in. */
    val nativeLanguages: List<LanguageOption> = listOf(
        LanguageOption("en", "English"), LanguageOption("zh", "Chinese"), LanguageOption("fr", "French"),
        LanguageOption("de", "German"), LanguageOption("el", "Greek"), LanguageOption("pl", "Polish"),
        LanguageOption("pt", "Portuguese"), LanguageOption("ru", "Russian"), LanguageOption("es", "Spanish"),
    )

    /** Languages the interface is translated into, each named in itself. */
    val interfaceLanguages: List<LanguageOption> = listOf(
        LanguageOption("en", "English"), LanguageOption("zh", "中文"), LanguageOption("fr", "Français"),
        LanguageOption("de", "Deutsch"), LanguageOption("el", "Ελληνικά"), LanguageOption("pl", "Polski"),
        LanguageOption("pt", "Português"), LanguageOption("ru", "Русский"), LanguageOption("es", "Español"),
    )

    fun isTarget(name: String): Boolean = targetLanguages.any { it.equals(name.trim(), ignoreCase = true) }

    /** The native language for a stored code, falling back to the first entry for unknown codes. */
    fun nativeOption(code: String): LanguageOption =
        nativeLanguages.firstOrNull { it.code == code.trim().lowercase() } ?: nativeLanguages.first()

    /** The interface language for a stored code, falling back to the first entry for unknown codes. */
    fun interfaceOption(code: String): LanguageOption =
        interfaceLanguages.firstOrNull { it.code == code.trim().lowercase() } ?: interfaceLanguages.first()
}
