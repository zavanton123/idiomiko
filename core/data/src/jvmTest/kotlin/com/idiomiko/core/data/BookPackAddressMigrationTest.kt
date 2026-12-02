package com.idiomiko.core.data

import com.idiomiko.core.data.db.DatabaseDriverFactory
import com.idiomiko.core.data.db.DatabaseProvider
import com.idiomiko.core.data.repository.BookRepositoryImpl
import com.idiomiko.core.data.repository.LanguageRepositoryImpl
import com.idiomiko.core.domain.model.Book
import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.repository.NewPage
import kotlinx.coroutines.runBlocking
import java.io.File
import java.sql.Connection
import java.sql.DriverManager
import kotlin.test.Test
import kotlin.test.assertEquals

/** A pack book's address moves from "tayra-books:" to "idiomiko-books:", and so does what sync keeps of it. */
class BookPackAddressMigrationTest {
    private val file: File = File.createTempFile("idiomiko-pack-address", ".db").also { it.delete() }

    @Test
    fun aPackBooksAddressAndItsSyncRowsMove() = runBlocking<Unit> {
        val (book, page) = DatabaseProvider(DatabaseDriverFactory(file)).let { provider ->
            val books = BookRepositoryImpl(provider)
            val language = LanguageRepositoryImpl(provider).save(Language(name = "Portuguese"))
            val book = books.insertBook(Book(languageId = language, title = "O lobo", sourceUri = "tayra-books://books-pt/pt-lobo"), listOf(NewPage("O lobo dorme.", 0)))
            book to books.getPage(book, 1)!!.id
        }
        sql {
            // The trigger as version 54 had it.
            val trigger = strings("SELECT sql FROM sqlite_master WHERE name = 'sync_page_bookmarks_delete'").single()
            createStatement().execute("DROP TRIGGER sync_page_bookmarks_delete")
            createStatement().execute(trigger.replace("idiomiko-books:", "tayra-books:"))
            createStatement().execute("UPDATE books SET updated_at = 5 WHERE id = $book")
            createStatement().execute("UPDATE sync_state SET full_push = 0")
            createStatement().execute("DELETE FROM sync_tombstones")
            createStatement().execute("INSERT INTO sync_tombstones(kind, scope, key, deleted_at) VALUES ('bookmark', 'uri:tayra-books://books-pt/pt-lobo', '1' || char(10) || '7', 9)")
            createStatement().execute(
                """INSERT INTO sync_pending(kind, key, record) VALUES ('page', 'uri:tayra-books://books-pt/pt-tia/2',
                   '{"key":"uri:tayra-books://books-pt/pt-tia/2","data":{"source":"tayra-books://books-pt/pt-tia"}}')""",
            )
            pretendVersion(54)
        }

        DatabaseProvider(DatabaseDriverFactory(file)).database()

        sql {
            assertEquals(listOf("idiomiko-books://books-pt/pt-lobo|5"), strings("SELECT source_uri || '|' || updated_at FROM books WHERE id = $book"), "not counted as an edit")
            assertEquals(listOf("uri:idiomiko-books://books-pt/pt-lobo"), strings("SELECT scope FROM sync_tombstones"))
            assertEquals(
                listOf("""uri:idiomiko-books://books-pt/pt-tia/2 {"key":"uri:idiomiko-books://books-pt/pt-tia/2","data":{"source":"idiomiko-books://books-pt/pt-tia"}}"""),
                strings("SELECT key || ' ' || record FROM sync_pending"),
            )
            assertEquals(listOf("0|1"), strings("SELECT applying || '|' || full_push FROM sync_state"), "everything is sent again")

            createStatement().execute("DELETE FROM sync_tombstones")
            createStatement().execute("INSERT INTO page_bookmarks(page_id, title, created_at) VALUES ($page, 'Capítulo 1', 7)")
            createStatement().execute("DELETE FROM page_bookmarks")
            assertEquals(listOf("uri:idiomiko-books://books-pt/pt-lobo"), strings("SELECT scope FROM sync_tombstones"), "a bookmark deleted later is named by the new address")
        }
    }

    private fun <T> sql(block: Connection.() -> T): T = DriverManager.getConnection("jdbc:sqlite:${file.absolutePath}").use(block)

    private fun Connection.strings(query: String): List<String> = createStatement().executeQuery(query).use { r ->
        buildList { while (r.next()) add(r.getString(1)) }
    }
}
