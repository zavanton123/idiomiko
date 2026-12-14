package com.idiomiko.core.data

import com.idiomiko.core.data.backup.BackupFiles
import com.idiomiko.core.data.backup.BackupRepositoryImpl
import com.idiomiko.core.data.db.DatabaseDriverFactory
import com.idiomiko.core.data.db.DatabaseProvider
import com.idiomiko.core.data.repository.BookRepositoryImpl
import com.idiomiko.core.data.repository.LanguageRepositoryImpl
import com.idiomiko.core.data.settings.SettingsRepositoryImpl
import com.idiomiko.core.data.sync.SyncEngine
import com.idiomiko.core.data.sync.SyncTransport
import com.idiomiko.core.domain.model.Book
import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.repository.NewPage
import com.idiomiko.sync.PullResponse
import com.idiomiko.sync.PushRequest
import com.idiomiko.sync.PushResponse
import com.idiomiko.sync.SyncKinds
import com.idiomiko.sync.SyncRecord
import com.russhwolf.settings.MapSettings
import kotlinx.coroutines.runBlocking
import kotlinx.datetime.TimeZone
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import java.io.File
import java.nio.file.Files
import java.sql.Connection
import java.sql.DriverManager
import kotlin.test.Test
import kotlin.test.assertEquals

/**
 * A backup made before pack books moved to "idiomiko-books:" brings back "tayra-books:" when restored,
 * and the account keeps the records sent under it. Neither may stop a sync.
 */
class RestoredPackAddressTest {
    private val file: File = File.createTempFile("idiomiko-restored-pack", ".db").also { it.delete() }
    private val account = "https://idiomiko.com me"

    private fun packBook(provider: DatabaseProvider): Long = runBlocking {
        val language = LanguageRepositoryImpl(provider).save(Language(name = "Portuguese"))
        BookRepositoryImpl(provider).insertBook(
            Book(languageId = language, title = "O lobo", sourceUri = "idiomiko-books://books-pt/pt-lobo"),
            listOf(NewPage("O lobo dorme.", 0), NewPage("O lobo acorda.", 1)),
        )
    }

    @Test
    fun theMoveIsMadeAgainForALibraryRestoredFromBeforeIt() {
        val book = packBook(DatabaseProvider(DatabaseDriverFactory(file)))
        sql {
            createStatement().execute("UPDATE books SET source_uri = 'tayra-books://books-pt/pt-lobo' WHERE id = $book")
            createStatement().execute("UPDATE books SET updated_at = 5 WHERE id = $book")
            createStatement().execute("UPDATE sync_state SET full_push = 0")
            for (address in listOf("tayra-books", "idiomiko-books")) {
                createStatement().execute(
                    """INSERT INTO sync_pending(kind, key, record) VALUES ('book', 'uri:$address://books-pt/pt-lobo', '{"key":"uri:$address://books-pt/pt-lobo"}')""",
                )
            }
            pretendVersion(56)
        }

        runBlocking { DatabaseProvider(DatabaseDriverFactory(file)).database() }

        sql {
            assertEquals(listOf("idiomiko-books://books-pt/pt-lobo|5"), strings("SELECT source_uri || '|' || updated_at FROM books WHERE id = $book"), "not counted as an edit")
            assertEquals(listOf("uri:idiomiko-books://books-pt/pt-lobo"), strings("SELECT key FROM sync_pending"), "the two waiting versions are one")
            assertEquals(listOf("0|1"), strings("SELECT applying || '|' || full_push FROM sync_state"), "everything is sent again")
        }
    }

    @Test
    fun restoringABackupFromBeforeTheMoveMovesItsPackBooks() = runBlocking<Unit> {
        val provider = DatabaseProvider(DatabaseDriverFactory(file))
        val book = packBook(provider)
        sql { createStatement().execute("UPDATE books SET source_uri = 'tayra-books://books-pt/pt-lobo' WHERE id = $book") }
        val backups = BackupRepositoryImpl(provider, SettingsRepositoryImpl(MapSettings()), BackupFiles(Files.createTempDirectory("idiomiko-backups").toFile()), timeZone = { TimeZone.UTC })

        backups.restore(backups.create().name)

        sql { assertEquals(listOf("idiomiko-books://books-pt/pt-lobo"), strings("SELECT source_uri FROM books")) }
    }

    @Test
    fun aRecordTheAccountKeepsUnderTheFormerAddressReachesItsBook() = runBlocking<Unit> {
        val provider = DatabaseProvider(DatabaseDriverFactory(file))
        val book = packBook(provider)
        val former = SyncRecord(SyncKinds.BOOK, "uri:tayra-books://books-pt/pt-lobo", updatedAt = 9_000_000_000_000, data = buildJsonObject {
            put("language", "pt")
            put("archived", true)
            put("currentPage", 2)
        }, deviceId = "phone")
        val transport = object : SyncTransport {
            override fun syncAccount(): String = account
            override suspend fun push(request: PushRequest) = PushResponse(0, 0)
            override suspend fun pull(since: Long, limit: Int) = PullResponse(if (since == 0L) listOf(former) else emptyList(), 1, more = false)
        }

        SyncEngine(provider, transport, MapSettings("sync.account" to account)).syncNow { }

        sql { assertEquals(listOf("1"), strings("SELECT archived FROM books WHERE id = $book"), "taken as the book's own record") }
    }

    private fun <T> sql(block: Connection.() -> T): T = DriverManager.getConnection("jdbc:sqlite:${file.absolutePath}").use(block)

    private fun Connection.strings(query: String): List<String> = createStatement().executeQuery(query).use { r ->
        buildList { while (r.next()) add(r.getString(1)) }
    }
}
