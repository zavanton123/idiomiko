package com.idiomiko.core.domain.export

/** A readable export: [bytes] is a zip archive, [name] its file name without the extension. */
class ReadableExport(val name: String, val bytes: ByteArray)

/**
 * The user's data as files people can open without Idiomiko: a folder per language with CSV tables (words,
 * flashcards, reviews, daily activity, course progress, playlists) and Markdown notes (their own books and
 * the transcripts of their videos), a README that explains them, and a page that shows them in a browser.
 * It is made to be read, not restored; backups are what restore.
 */
fun interface ReadableExportRepository {
    suspend fun create(): ReadableExport
}
