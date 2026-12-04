package com.idiomiko.core.domain.export

/**
 * The user's data as files people can open without Idiomiko: a folder per language with CSV tables (words,
 * flashcards, reviews, daily activity, course progress, playlists), Markdown notes (courses, books, video
 * transcripts), the flashcards as an Anki deck with audio and progress, a README that explains them, and a
 * page that shows them in a browser. It is made to be read, not restored; backups are what restore.
 */
interface ReadableExportRepository {
    /** The file name the export would have now, without ".zip": idiomiko-export-2026-12-04_14-03. */
    fun fileName(): String

    /**
     * Writes the export, a zip, into [out] as it is made, so that no more than one of its files is held at a time.
     * [onProgress] tells which language's Anki deck is being made and how far it is.
     */
    suspend fun write(out: ByteSink, onProgress: (ExportProgress) -> Unit)
}

/** An export at work: making [language]'s Anki deck, [done] of [total] cards. */
class ExportProgress(val language: String, val done: Int, val total: Int)
