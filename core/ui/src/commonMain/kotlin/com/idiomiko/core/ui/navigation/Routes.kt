package com.idiomiko.core.ui.navigation

import kotlinx.serialization.Serializable

/** Type-safe navigation destinations shared by all features. */
sealed interface Route {
    /** The start page: today's progress and the ways back into the courses, books and flashcards. */
    @Serializable
    data object Home : Route

    @Serializable
    data object Books : Route

    @Serializable
    data object ArchivedBooks : Route

    /** A new book from pasted text, a file or a web page; [fromWeb] opens on reading a page's address. */
    @Serializable
    data class NewBook(val fromWeb: Boolean = false) : Route

    /** The latest news in the language being learned, from news sites' feeds. */
    @Serializable
    data object News : Route

    /** The videos of the language being learned, watched with their subtitles as text. */
    @Serializable
    data object Videos : Route

    /** Adding a video: a file with its subtitles, or a YouTube link. */
    @Serializable
    data object NewVideo : Route

    /** Watching a video, whose transcript is the book [bookId]. */
    @Serializable
    data class Watch(val bookId: Long) : Route

    /** The playlists of the language being learned: texts to listen to one after another. */
    @Serializable
    data object Playlists : Route

    @Serializable
    data class Playlist(val playlistId: Long) : Route

    @Serializable
    data class EditPlaylist(val playlistId: Long) : Route

    /** Choosing texts of the library to add to a playlist. */
    @Serializable
    data class AddToPlaylist(val playlistId: Long) : Route

    /** What the playlist player is playing, with what comes next. */
    @Serializable
    data object Player : Route

    /** Free books from online libraries, for the language being learned. */
    @Serializable
    data object FindBooks : Route

    @Serializable
    data class EditBook(val bookId: Long) : Route

    @Serializable
    data class Read(val bookId: Long, val page: Int? = null) : Route

    /** A book's pages, each opening as a lesson of its own. */
    @Serializable
    data class BookPages(val bookId: Long) : Route

    /**
     * Exercises on the words being learned on a page, or in the whole book when [page] is null.
     * [setup] is a `PracticeSetup` as text, the default setup when empty; [kinds] are the kinds of
     * question earlier versions named, read only when there is no setup.
     */
    @Serializable
    data class Practice(val bookId: Long, val page: Int? = null, val kinds: List<String> = emptyList(), val setup: String = "") : Route

    /** Exercises on chosen words of the vocabulary; [setup] and [kinds] as for [Practice]. */
    @Serializable
    data class PracticeWords(val termIds: List<Long>, val kinds: List<String> = emptyList(), val setup: String = "") : Route
    @Serializable
    data class EditPage(val bookId: Long, val page: Int) : Route

    @Serializable
    data class Terms(val termIds: List<Long>? = null, val bookId: Long? = null, val page: Int? = null) : Route

    @Serializable
    data class EditTerm(val termId: Long) : Route

    /** The term with this text, or a new one for it. */
    @Serializable
    data class EditTermByText(val languageId: Long, val text: String) : Route

    @Serializable
    data object NewTerm : Route

    /** The most common words of the language being learned, by how often they are used. */
    @Serializable
    data object WordFrequency : Route

    /** The vocabulary level and other vocabulary settings. */
    @Serializable
    data object VocabularySettings : Route

    @Serializable
    data class Examples(val languageId: Long, val text: String) : Route


    /** The courses for the language being learned. */
    @Serializable
    data object Courses : Route
    /** A course and its lessons. */
    @Serializable
    data class Course(val courseId: String) : Route

    /** A new course of the reader's own, for the language being learned. */
    @Serializable
    data object NewCourse : Route

    @Serializable
    data class EditCourse(val courseId: String) : Route

    /** A new lesson at the end of one of the reader's courses. */
    @Serializable
    data class NewLesson(val courseId: String) : Route

    @Serializable
    data class EditLesson(val courseId: String, val lessonId: String) : Route
    /** Reviewing the flashcards of the language being learned; a [limit] stops a quick session after that many answers. */
    @Serializable
    data class Flashcards(val limit: Int? = null) : Route

    /** Every flashcard of the language being learned, to search, sort and manage; the browser of Anki. [termId] names a card to open on arrival. */
    @Serializable
    data class BrowseFlashcards(val termId: Long? = null) : Route

    @Serializable
    data object FlashcardSettings : Route
    /** Choosing the language being learned, on phones; wider windows choose it in a dialog. */
    @Serializable
    data object ChooseLanguage : Route

    @Serializable
    data object Languages : Route

    @Serializable
    data class ManageDictionaries(val languageId: Long) : Route

    @Serializable
    data object Settings : Route

    /** A phone's list of the settings pages, opened from the account menu; wide windows have the settings sidebar instead. */
    @Serializable
    data object SettingsMenu : Route

    @Serializable
    data object Shortcuts : Route

    /** The translation engine and its offline runtime, and the dictionaries the user imports. */
    @Serializable
    data object OfflineTranslation : Route

    /** Speech engines and their voices. */
    @Serializable
    data object Speech : Route

    /** Backups of all data and settings. */
    @Serializable
    data object Backups : Route

    /** All the user's data as files that open without the app: CSV tables, Markdown notes and a page for the browser. */
    @Serializable
    data object ExportData : Route

    /** The plans: Free, and Idiomiko Sync monthly or yearly, with the way to subscribe. */
    @Serializable
    data object Plans : Route

    /** The Idiomiko account: signing in, sync, the devices signed in. */
    @Serializable
    data object Account : Route

    @Serializable
    data object Stats : Route

    /** The flashcards of the language being learned in figures, as Anki's statistics give them. */
    @Serializable
    data object FlashcardStats : Route

    @Serializable
    data object About : Route

    /** Debug builds only: turning on features still being built. */
    @Serializable
    data object ExperimentalFeatures : Route

    /** Settings: removing everything the app keeps on the device. */
    @Serializable
    data object ClearData : Route

    /** Settings: the daily goal. */
    @Serializable
    data object Goals : Route

    /** Settings: the playlist player's pause between tracks, its end of a playlist and listening toward the goal. */
    @Serializable
    data object PlaylistSettings : Route

    /** Settings: the desktop app's version and its updates. */
    @Serializable
    data object Updates : Route
}
