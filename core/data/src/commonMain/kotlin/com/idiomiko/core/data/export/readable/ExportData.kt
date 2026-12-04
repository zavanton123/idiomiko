package com.idiomiko.core.data.export.readable

import kotlin.time.Instant

/** What a readable export holds, read from the database in one go and written out as files and as the viewer's data. */
internal class ExportData(val languages: List<LanguageData>)

internal class LanguageData(
    val id: Long,
    val name: String,
    val rightToLeft: Boolean,
    val words: List<ExportWord>,
    val books: List<ExportBook>,
    val videos: List<ExportVideo>,
    val courses: List<ExportCourse>,
    val flashcards: List<ExportFlashcard>,
    val reviews: List<ExportReview>,
    val practice: List<ExportPractice>,
    val wordsRead: List<Pair<Instant, Int>>,
    val listening: List<Pair<Instant, Long>>,
    val playlists: List<ExportPlaylist>,
) {
    val isEmpty: Boolean
        get() = words.isEmpty() && books.isEmpty() && videos.isEmpty() && courses.isEmpty() && wordsRead.isEmpty() &&
            listening.isEmpty() && playlists.isEmpty()
}

internal class ExportWord(
    val text: String,
    val status: Int,
    val translation: String?,
    val romanization: String?,
    val parents: List<String>,
    val sentence: String?,
    val sentenceTranslation: String?,
    val translationLanguage: String?,
    val addedAt: Instant,
    val statusChangedAt: Instant,
)

internal class ExportBook(
    val title: String,
    val source: String?,
    val archived: Boolean,
    val tags: List<String>,
    val pages: List<ExportPage>,
    /** Page index (from 0) to the bookmark's title. */
    val bookmarks: List<Pair<Int, String>>,
)

internal class ExportPage(val text: String, val startedAt: Instant?, val readAt: Instant?)

internal class ExportVideo(
    val title: String,
    val url: String,
    val channel: String?,
    val durationMs: Long,
    val positionMs: Long,
    val addedAt: Instant,
    val cues: List<ExportCue>,
)

internal class ExportCue(val beginMs: Long, val endMs: Long, val text: String, val translation: String?)

/** A course on the device, started or not, with every lesson's text. */
internal class ExportCourse(
    val title: String,
    val level: String,
    val topic: String,
    val description: String,
    val tags: List<String>,
    val lessons: List<ExportLesson>,
)

/** A lesson, [position] counted from 1; [startedAt] is null for lessons not opened yet. */
internal class ExportLesson(
    val position: Int,
    val title: String,
    val summary: String,
    val text: String,
    val newWords: List<String>,
    val questions: List<Pair<String, String>>,
    val startedAt: Instant?,
    val finishedAt: Instant?,
    val stepsDone: Int,
    val steps: Int,
)

internal class ExportFlashcard(
    val word: String,
    val state: Int,
    val due: Instant,
    val intervalDays: Int,
    val reviews: Int,
    val lapses: Int,
    val lastReview: Instant?,
    val suspended: Boolean,
)

internal class ExportReview(val word: String, val at: Instant, val rating: Int, val intervalDays: Int, val takenMs: Long?)

internal class ExportPractice(val word: String, val level: Int, val streak: Int, val asked: Int, val right: Int, val lastPractised: Instant?)

internal class ExportPlaylist(val name: String, val description: String, val items: List<ExportPlaylistItem>)

internal class ExportPlaylistItem(val title: String, val isVideo: Boolean, val finishedAt: Instant?)
