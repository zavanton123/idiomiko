package com.idiomiko.feature.settings

import com.idiomiko.core.data.backup.BackupFiles
import com.idiomiko.core.data.backup.BackupRepositoryImpl
import com.idiomiko.core.data.db.DatabaseDriverFactory
import com.idiomiko.core.data.db.DatabaseProvider
import com.idiomiko.core.data.repository.LanguageRepositoryImpl
import com.idiomiko.core.data.repository.TermRepositoryImpl
import com.idiomiko.core.data.settings.SettingsRepositoryImpl
import com.idiomiko.core.data.sync.SyncEngine
import com.idiomiko.core.data.sync.SyncTransport
import com.idiomiko.core.domain.account.AccountClearing
import com.idiomiko.core.domain.account.AccountException
import com.idiomiko.core.domain.account.AccountProblem
import com.idiomiko.core.domain.account.SyncRunner
import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.model.Term
import com.idiomiko.core.domain.model.TermStatus
import com.idiomiko.sync.ClearResponse
import com.idiomiko.sync.PullResponse
import com.idiomiko.sync.PushRequest
import com.idiomiko.sync.PushResponse
import com.idiomiko.sync.SyncMerge
import com.idiomiko.sync.SyncRecord
import com.russhwolf.settings.MapSettings
import kotlinx.coroutines.runBlocking
import java.io.File
import java.nio.file.Files
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

/** Which library sync keeps: the account's in place of a device's, a device's in place of the account's, or both. */
class LibraryChoicesTest {
    private class Account : SyncTransport {
        val records = linkedMapOf<Pair<String, String>, Pair<SyncRecord, Long>>()
        var seq = 0L
        var cleared = 0
        override fun syncAccount() = "http://localhost me@example.com"
        override suspend fun push(request: PushRequest): PushResponse {
            if (request.cleared != null && request.cleared != cleared) throw AccountException(AccountProblem.ACCOUNT_CLEARED, "Cleared")
            for (r in request.records) {
                val id = r.kind to r.key
                val stored = records[id]?.first
                val merged = if (stored == null) r else SyncMerge.merge(stored, r)
                if (merged != stored) records[id] = merged to ++seq
            }
            return PushResponse(seq, System.currentTimeMillis(), cleared)
        }
        override suspend fun pull(since: Long, limit: Int): PullResponse {
            val after = records.values.filter { it.second > since }.sortedBy { it.second }
            val page = after.take(limit)
            return PullResponse(page.map { it.first }, page.lastOrNull()?.second ?: since, more = after.size > limit, cleared = cleared)
        }
        override suspend fun clear(): ClearResponse {
            records.clear()
            return ClearResponse(seq, ++cleared)
        }
        fun words() = records.values.map { it.first }.filter { it.kind == "term" && !it.deleted }.map { it.key.substringAfter('/') }.sorted()
    }

    private class Device(account: Account, name: String) {
        val provider = DatabaseProvider(DatabaseDriverFactory(File.createTempFile("idiomiko-$name", ".db").also { it.delete() }))
        val languages = LanguageRepositoryImpl(provider)
        val terms = TermRepositoryImpl(provider)
        val settings = SettingsRepositoryImpl(MapSettings())
        val engine = SyncEngine(provider, account, MapSettings(), addLanguage = { if (it == "pt") portuguese() })
        val runner = SyncRunner(engine)
        val backups = BackupRepositoryImpl(provider, settings, BackupFiles(Files.createTempDirectory("idiomiko-$name-backups").toFile()))
        val clearing = AccountClearing(engine, runner, clearDataService(provider, settings), backups)

        suspend fun portuguese(): Long = languages.getAll().firstOrNull { it.name == "Portuguese" }?.id ?: languages.save(Language(name = "Portuguese"))
        suspend fun word(text: String) = terms.save(Term(languageId = portuguese(), text = text, textLc = text, status = TermStatus.NEW_1))
        suspend fun words() = terms.findByTextLcs(portuguese(), listOf("casa", "lar", "rua")).map { it.textLc }.sorted()
    }

    private val account = Account()
    private val phone = Device(account, "phone")
    private val desktop = Device(account, "desktop")

    @Test
    fun theAccountsLibraryReplacesThisDevicesAfterABackup() = runBlocking<Unit> {
        phone.word("casa")
        phone.engine.syncNow()
        desktop.word("lar")

        desktop.clearing.useAccountLibrary()
        assertEquals(listOf("casa"), desktop.words(), "the account's words, and none of the desktop's own")
        assertEquals(listOf("casa"), account.words(), "nothing of the desktop's reached the account")
        assertEquals(1, desktop.backups.list().size, "the desktop was backed up first")
    }

    @Test
    fun thisDevicesLibraryReplacesTheAccountsAndTheOthersAreAsked() = runBlocking<Unit> {
        phone.word("casa")
        phone.engine.syncNow()
        desktop.word("lar")

        desktop.clearing.useDeviceLibrary()
        assertEquals(listOf("lar"), account.words())
        assertEquals(listOf("lar"), desktop.words(), "the desktop keeps its own")

        // The phone is asked; taking the account's library, it has the desktop's.
        assertEquals(AccountProblem.ACCOUNT_CLEARED, assertFailsWith<AccountException> { phone.engine.syncNow() }.problem)
        phone.clearing.useAccountLibrary()
        assertEquals(listOf("lar"), phone.words())
        assertEquals(listOf("lar"), account.words())
    }

    @Test
    fun anotherDeviceMayAddItsLibraryToTheReplacedOne() = runBlocking<Unit> {
        phone.word("casa")
        phone.engine.syncNow()
        desktop.word("lar")
        desktop.clearing.useDeviceLibrary()

        assertFailsWith<AccountException> { phone.engine.syncNow() }
        phone.clearing.addDeviceLibrary()
        assertEquals(listOf("casa", "lar"), account.words())
        assertEquals(listOf("casa", "lar"), phone.words())
    }
}
