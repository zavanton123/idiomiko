package com.idiomiko.core.data

import com.idiomiko.core.data.db.DatabaseDriverFactory
import com.idiomiko.core.data.db.DatabaseProvider
import com.idiomiko.core.data.repository.BookRepositoryImpl
import com.idiomiko.core.data.repository.LanguageRepositoryImpl
import com.idiomiko.core.domain.model.Book
import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.repository.NewPage
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import java.io.File
import java.sql.DriverManager
import kotlin.test.Test
import kotlin.test.assertEquals

/** Books no longer have bookmarks: theirs go, every device told through sync, while a video's lines bookmarked stay. */
class BookBookmarksMigrationTest {
    private val file: File = File.createTempFile("idiomiko-bookmarks", ".db").also { it.delete() }

    @Test
    fun aBooksBookmarksGoAndAVideosStay() = runBlocking<Unit> {
        val (book, video) = DatabaseProvider(DatabaseDriverFactory(file)).let { provider ->
            val books = BookRepositoryImpl(provider)
            val language = LanguageRepositoryImpl(provider).save(Language(name = "Portuguese"))
            val book = books.insertBook(Book(languageId = language, title = "Livro"), listOf(NewPage("O lobo dorme.", 0)))
            val video = books.insertBook(Book(languageId = language, title = "Vídeo"), listOf(NewPage("Olá a todos.", 0)))
            books.addBookmark(books.getPage(book, 1)!!.id, "Capítulo 1")
            books.addBookmark(books.getPage(video, 1)!!.id, "0:05 Olá a todos.")
            book to video
        }
        DriverManager.getConnection("jdbc:sqlite:${file.absolutePath}").use {
            it.createStatement().execute("INSERT INTO videos(book_id, kind, media, subtitle_kind, created_at) VALUES ($video, 'YOUTUBE', 'abc', 'YOUTUBE', 0)")
            it.createStatement().execute("DELETE FROM sync_tombstones")
            it.pretendVersion(52)
        }

        val books = BookRepositoryImpl(DatabaseProvider(DatabaseDriverFactory(file)))
        assertEquals(emptyList(), books.observeBookmarks(book).first().map { it.title })
        assertEquals(listOf("0:05 Olá a todos."), books.observeBookmarks(video).first().map { it.title })
        val tombstones = DriverManager.getConnection("jdbc:sqlite:${file.absolutePath}").use { c ->
            c.createStatement().executeQuery("SELECT count(*) FROM sync_tombstones WHERE kind = 'bookmark'").use { it.getInt(1) }
        }
        assertEquals(1, tombstones, "the other devices are told")
    }
}
