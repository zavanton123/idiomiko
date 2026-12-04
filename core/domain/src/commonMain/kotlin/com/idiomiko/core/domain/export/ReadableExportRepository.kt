package com.idiomiko.core.domain.export

/** A readable export: [bytes] is a zip archive, [name] its file name without the extension. */
class ReadableExport(val name: String, val bytes: ByteArray)

/**
 * The user's data as files people can open without Idiomiko: a folder per language with CSV tables (words,
 * flashcards, reviews, daily activity, course progress, playlists), Markdown notes (courses, books, video
 * transcripts), the flashcards as an Anki deck with audio and progress, a README that explains them, and a
 * page that shows them in a browser. It is made to be read, not restored; backups are what restore.
 */
fun interface ReadableExportRepository {
    /** Makes the export; [onProgress] tells which language's Anki deck is being made and how far it is. */
    suspend fun create(onProgress: (ExportProgress) -> Unit): ReadableExport
}

/** An export at work: making [language]'s Anki deck, [done] of [total] cards. */
class ExportProgress(val language: String, val done: Int, val total: Int)
