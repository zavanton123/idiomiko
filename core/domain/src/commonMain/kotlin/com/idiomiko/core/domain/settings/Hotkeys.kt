package com.idiomiko.core.domain.settings

/**
 * A keyboard shortcut. [key] is a platform-neutral key name: a single character
 * for letters and digits (`W`, `1`), or names like `Up`, `Down`, `Left`, `Right`,
 * `Enter`, `Escape`, `Space`, `Tab`, `F1`..`F12`, and `Plus` / `Minus` for the + and −
 * keys (+ is the = key on the main keyboard), which keeps `+` free as the separator.
 */
data class Hotkey(
    val key: String,
    val shift: Boolean = false,
    val ctrl: Boolean = false,
    val alt: Boolean = false,
) {
    /** Serialised form, e.g. `Ctrl+Shift+T`. */
    val serialized: String
        get() = buildString {
            if (ctrl) append("Ctrl+")
            if (alt) append("Alt+")
            if (shift) append("Shift+")
            append(key)
        }

    override fun toString(): String = serialized

    companion object {
        fun parse(text: String): Hotkey? {
            val trimmed = text.trim()
            if (trimmed.isEmpty()) return null
            val parts = trimmed.split("+").map { it.trim() }.filter { it.isNotEmpty() }
            if (parts.isEmpty()) return null
            val key = parts.last()
            val modifiers = parts.dropLast(1).map { it.lowercase() }
            return Hotkey(
                key = if (key.length == 1) key.uppercase() else key,
                shift = "shift" in modifiers,
                ctrl = "ctrl" in modifiers || "cmd" in modifiers || "meta" in modifiers,
                alt = "alt" in modifiers,
            )
        }
    }
}

enum class HotkeyCategory(val label: String) {
    NAVIGATION("Navigation"),
    LISTENING("Listening"),
    STATUS("Update status"),
    PAGING("Paging"),
    TRANSLATE("Translate"),
    DISPLAY("Display"),
    COPY("Copy"),
    MISC("Misc"),
    FLASHCARDS("Flashcards"),
}

/**
 * All customisable hotkeys with their defaults. The plain arrows read aloud; moving between words
 * and changing a word's status take Ctrl (⌘ on a Mac) with the arrows. Should a key be given to
 * both a word shortcut and a listening one, it acts on the word while one is selected and on
 * reading aloud otherwise; see [HotkeyAction.resolve].
 */
enum class HotkeyAction(val category: HotkeyCategory, val description: String, val default: Hotkey?) {
    START_HOVER(HotkeyCategory.NAVIGATION, "Deselect all words", Hotkey("Escape")),
    PREV_WORD(HotkeyCategory.NAVIGATION, "Move to previous word", Hotkey("Left", ctrl = true)),
    NEXT_WORD(HotkeyCategory.NAVIGATION, "Move to next word", Hotkey("Right", ctrl = true)),
    PREV_UNKNOWN_WORD(HotkeyCategory.NAVIGATION, "Move to previous unknown word", null),
    NEXT_UNKNOWN_WORD(HotkeyCategory.NAVIGATION, "Move to next unknown word", null),
    PREV_COLORED_WORD(HotkeyCategory.NAVIGATION, "Move to previous coloured word (not known or ignored)", Hotkey("Left", shift = true, ctrl = true)),
    NEXT_COLORED_WORD(HotkeyCategory.NAVIGATION, "Move to next coloured word (not known or ignored)", Hotkey("Right", shift = true, ctrl = true)),
    PREV_SENTENCE(HotkeyCategory.NAVIGATION, "Move to previous sentence", null),
    NEXT_SENTENCE(HotkeyCategory.NAVIGATION, "Move to next sentence", null),

    LISTEN_PLAY_PAUSE(HotkeyCategory.LISTENING, "Play or pause reading aloud", Hotkey("Space")),
    LISTEN_PREVIOUS(HotkeyCategory.LISTENING, "Read the previous sentence", Hotkey("A")),
    LISTEN_PREVIOUS_ARROW(HotkeyCategory.LISTENING, "Read the previous sentence (second key)", Hotkey("Left")),
    LISTEN_NEXT(HotkeyCategory.LISTENING, "Read the next sentence", Hotkey("D")),
    LISTEN_NEXT_ARROW(HotkeyCategory.LISTENING, "Read the next sentence (second key)", Hotkey("Right")),
    LISTEN_REPEAT(HotkeyCategory.LISTENING, "Read the current sentence again", Hotkey("S")),
    LISTEN_REPEAT_ARROW(HotkeyCategory.LISTENING, "Read the current sentence again (second key)", Hotkey("Down")),
    // More keys for the same toggle as Space, named as such, so the list does not seem to hold two actions.
    LISTEN_PAUSE(HotkeyCategory.LISTENING, "Play or pause reading aloud (second key)", Hotkey("W")),
    LISTEN_PAUSE_ARROW(HotkeyCategory.LISTENING, "Play or pause reading aloud (third key)", Hotkey("Up")),
    LISTEN_AUTO_PAUSE(HotkeyCategory.LISTENING, "Turn auto-pause on or off", Hotkey("Q")),

    STATUS_1(HotkeyCategory.STATUS, "Set status to 1", Hotkey("L")),
    STATUS_2(HotkeyCategory.STATUS, "Set status to 2", Hotkey("2")),
    STATUS_3(HotkeyCategory.STATUS, "Set status to 3", Hotkey("3")),
    STATUS_4(HotkeyCategory.STATUS, "Set status to 4", Hotkey("4")),
    STATUS_IGNORE(HotkeyCategory.STATUS, "Set status to Ignore", Hotkey("I")),
    STATUS_WELL_KNOWN(HotkeyCategory.STATUS, "Set status to Known", Hotkey("K")),
    STATUS_UP(HotkeyCategory.STATUS, "Bump the status up by 1", Hotkey("Up", ctrl = true)),
    STATUS_DOWN(HotkeyCategory.STATUS, "Bump the status down by 1", Hotkey("Down", ctrl = true)),
    DELETE_TERM(HotkeyCategory.STATUS, "Set status to Unknown", Hotkey("U")),

    MARK_READ(HotkeyCategory.PAGING, "Mark page as read", null),
    MARK_READ_WELL_KNOWN(HotkeyCategory.PAGING, "Set remaining unknown words to Known, mark page as read", null),

    TRANSLATE_SENTENCE(HotkeyCategory.TRANSLATE, "Translate the sentence of the current word", Hotkey("T")),
    TRANSLATE_PARAGRAPH(HotkeyCategory.TRANSLATE, "Translate the paragraph of the current word", Hotkey("T", shift = true)),
    TRANSLATE_PAGE(HotkeyCategory.TRANSLATE, "Translate the full page", null),

    TEXT_LARGER(HotkeyCategory.DISPLAY, "Make the text larger", Hotkey("Plus", ctrl = true)),
    TEXT_SMALLER(HotkeyCategory.DISPLAY, "Make the text smaller", Hotkey("Minus", ctrl = true)),
    LINES_FURTHER(HotkeyCategory.DISPLAY, "Increase the line height", Hotkey("Plus", shift = true, ctrl = true)),
    LINES_CLOSER(HotkeyCategory.DISPLAY, "Decrease the line height", Hotkey("Minus", shift = true, ctrl = true)),
    TEXT_RESET(HotkeyCategory.DISPLAY, "Text size back to 100%", Hotkey("0", ctrl = true)),
    LINES_RESET(HotkeyCategory.DISPLAY, "Line height back to the default", Hotkey("0", shift = true, ctrl = true)),

    COPY_SENTENCE(HotkeyCategory.COPY, "Copy the sentence of the current word", Hotkey("C")),
    COPY_PARAGRAPH(HotkeyCategory.COPY, "Copy the paragraph of the current word", Hotkey("C", shift = true)),
    COPY_PAGE(HotkeyCategory.COPY, "Copy the full page", null),

    PAGE_TERM_LIST(HotkeyCategory.MISC, "Show the term listing for the current page", null),
    TOGGLE_TERM_PANE(HotkeyCategory.MISC, "Show or hide the term pane of the selected word", Hotkey("E")),
    EDIT_PAGE(HotkeyCategory.MISC, "Edit the current page", null),
    NEXT_THEME(HotkeyCategory.MISC, "Change to the next theme", Hotkey("M")),
    SAVE_TERM(HotkeyCategory.MISC, "Save term in term form", Hotkey("Enter", ctrl = true)),

    FLASHCARDS_PREVIOUS(HotkeyCategory.FLASHCARDS, "Go back to the previous card", Hotkey("Z", ctrl = true)),
    FLASHCARDS_PREVIOUS_ARROW(HotkeyCategory.FLASHCARDS, "Go back to the previous card (second key)", Hotkey("Left")),
    // As in Anki, the key that shows the answer gives Good once it shows.
    FLASHCARDS_SHOW_ANSWER(HotkeyCategory.FLASHCARDS, "Show the answer, then answer Good", Hotkey("Space")),
    FLASHCARDS_SHOW_ANSWER_ENTER(HotkeyCategory.FLASHCARDS, "Show the answer, then answer Good (second key)", Hotkey("Enter")),
    FLASHCARDS_AGAIN(HotkeyCategory.FLASHCARDS, "Answer Again", Hotkey("1")),
    FLASHCARDS_HARD(HotkeyCategory.FLASHCARDS, "Answer Hard", Hotkey("2")),
    FLASHCARDS_GOOD(HotkeyCategory.FLASHCARDS, "Answer Good", Hotkey("3")),
    FLASHCARDS_EASY(HotkeyCategory.FLASHCARDS, "Answer Easy", Hotkey("4")),
    // With Ctrl, as they work while the word is typed, when a plain key would be part of it.
    FLASHCARDS_MODE_SHOW(HotkeyCategory.FLASHCARDS, "Answer by showing", Hotkey("1", ctrl = true)),
    FLASHCARDS_MODE_TYPE(HotkeyCategory.FLASHCARDS, "Answer by typing", Hotkey("2", ctrl = true)),
    FLASHCARDS_MODE_SPEAK(HotkeyCategory.FLASHCARDS, "Answer by speaking", Hotkey("3", ctrl = true)),
    FLASHCARDS_TRY_AGAIN(HotkeyCategory.FLASHCARDS, "Try a card typed or said wrongly again", Hotkey("T")),
    FLASHCARDS_LISTEN(HotkeyCategory.FLASHCARDS, "Listen to the card's sentence", Hotkey("R")),
    FLASHCARDS_EDIT(HotkeyCategory.FLASHCARDS, "Edit the flashcard", Hotkey("E")),
    FLASHCARDS_SUSPEND(HotkeyCategory.FLASHCARDS, "Suspend the card", Hotkey("S")),
    // Anki's key for burying a card.
    FLASHCARDS_SKIP(HotkeyCategory.FLASHCARDS, "Skip the card until tomorrow", Hotkey("Minus")),
    FLASHCARDS_DELETE(HotkeyCategory.FLASHCARDS, "Delete the card", Hotkey("D")),
    FLASHCARDS_BROWSE(HotkeyCategory.FLASHCARDS, "Browse flashcards", Hotkey("B"));

    /** Stable key used for persistence. */
    val settingKey: String get() = "hotkey_$name"

    companion object {
        val defaults: Map<HotkeyAction, Hotkey?> = entries.associateWith { it.default }

        val byCategory: Map<HotkeyCategory, List<HotkeyAction>> =
            HotkeyCategory.entries.associateWith { category -> entries.filter { it.category == category } }

        /**
         * Defaults that changed after people already had saved shortcuts, with the old key: a shortcut
         * still on its old default moves to the new one, once; one changed by hand stays as it is.
         */
        val changedDefaults: Map<HotkeyAction, Hotkey> = mapOf(
            PREV_WORD to Hotkey("Left"),
            NEXT_WORD to Hotkey("Right"),
            STATUS_UP to Hotkey("Up"),
            STATUS_DOWN to Hotkey("Down"),
        )

        /** Set to Unknown was given U after people already had saved shortcuts; applied once where still unassigned. */
        val unknownKeyDefaults: List<HotkeyAction> = listOf(DELETE_TERM)

        /** The Known status moved from W to K, which leaves W to pause and resume reading aloud. */
        val knownKeyChange: Map<HotkeyAction, Hotkey> = mapOf(STATUS_WELL_KNOWN to Hotkey("W"))

        /** Learning (status 1) moved from 1 to L, beside K for Known and U for Unknown. */
        val learningKeyChange: Map<HotkeyAction, Hotkey> = mapOf(STATUS_1 to Hotkey("1"))

        /**
         * The action for [pressed] among [hotkeys]. Keys shared by a word shortcut and a listening one
         * act on the word while one is [wordSelected], and on reading aloud otherwise (when [listening]
         * is available at all). The flashcards' shortcuts act on their own screen and are never the reader's.
         */
        fun resolve(hotkeys: Map<HotkeyAction, Hotkey?>, pressed: Hotkey, wordSelected: Boolean, listening: Boolean): HotkeyAction? {
            val matches = hotkeys.filter { (action, key) -> key == pressed && action.category != HotkeyCategory.FLASHCARDS }.keys
            val usable = if (listening) matches else matches.filter { it.category != HotkeyCategory.LISTENING }
            return usable.firstOrNull { (it.category == HotkeyCategory.LISTENING) != wordSelected } ?: usable.firstOrNull()
        }
    }
}
