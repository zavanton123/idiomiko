package com.idiomiko.core.data.sync

import co.touchlab.kermit.Logger
import kotlinx.serialization.json.JsonNull
import app.cash.sqldelight.async.coroutines.awaitAsList
import app.cash.sqldelight.async.coroutines.awaitAsOne
import app.cash.sqldelight.async.coroutines.awaitAsOneOrNull
import com.russhwolf.settings.Settings
import com.idiomiko.core.data.db.DatabaseProvider
import com.idiomiko.core.data.db.Practice_progress
import com.idiomiko.core.data.db.Sync_tombstones
import com.idiomiko.core.data.db.IdiomikoDatabase
import com.idiomiko.core.data.db.databaseDispatcher
import com.idiomiko.core.data.settings.SettingsRepositoryImpl
import com.idiomiko.core.data.settings.SyncedSettings
import com.idiomiko.core.data.settings.SyncedValue
import com.idiomiko.core.domain.account.AccountException
import com.idiomiko.core.domain.account.AccountProblem
import com.idiomiko.core.domain.account.LibrarySync
import com.idiomiko.core.domain.account.SyncPhase
import com.idiomiko.core.domain.account.SyncProgress
import com.idiomiko.core.domain.account.SyncSummary
import com.idiomiko.core.domain.language.LanguageCodes
import com.idiomiko.sync.ClearResponse
import com.idiomiko.sync.PullResponse
import com.idiomiko.sync.PushRequest
import com.idiomiko.sync.PushResponse
import com.idiomiko.sync.SyncKeys
import com.idiomiko.sync.SyncJson
import com.idiomiko.sync.SyncKinds
import com.idiomiko.sync.SyncMerge
import com.idiomiko.sync.SyncRecord
import app.cash.sqldelight.coroutines.asFlow
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.FlowPreview
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.debounce
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.drop
import kotlinx.coroutines.flow.emitAll
import kotlinx.coroutines.flow.emptyFlow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.merge
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlin.coroutines.cancellation.CancellationException
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.add
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import kotlin.time.Clock
import kotlin.time.Duration.Companion.milliseconds
import kotlin.time.Instant

/** The account's side of sync: sending records, and taking the ones changed after a change number. */
interface SyncTransport {
    /** The account signed in to, with the service it is on; null when none is. */
    fun syncAccount(): String?

    suspend fun push(request: PushRequest): PushResponse

    suspend fun pull(since: Long, limit: Int): PullResponse

    /** Empties the account's synced data. */
    suspend fun clear(): ClearResponse = throw AccountException(AccountProblem.NOT_SET_UP, "Accounts are not available")
}

/**
 * Sync of the vocabulary: words with their parents and vocabulary-level mark, flashcards and their
 * reviews, practice progress and examples, vocabulary levels, the languages' own settings, and the
 * removal of a language.
 *
 * A sync sends the records changed since the last one (all of them after a restore or a wipe) and the
 * deletions, then takes every record changed in the account since its last change number and applies
 * them in one transaction, each merged with this device's version by the shared rules, the triggers
 * told the writes are not this device's own. A failure leaves the library and the change number as
 * they were, so the next sync takes it all again.
 *
 * Before the records are applied, the packs the account has and this device lacks are downloaded,
 * and the lessons read elsewhere get their texts, so the reading of them lands at once. A pack that
 * cannot be downloaded now leaves its records waiting for the next sync.
 */
class SyncEngine(
    private val provider: DatabaseProvider,
    private val transport: SyncTransport,
    private val settings: Settings,
    /** Makes the catalog's language with the code, which a device that never set it up lacks. */
    private val addLanguage: suspend (code: String) -> Unit = {},
    /** The settings that follow the account; none when null. */
    private val userSettings: SettingsRepositoryImpl? = null,
    /** The packs chosen here, which follow the account with [installer]; none when either is null. */
    private val packs: SyncedPacks? = null,
    private val installer: PackInstaller? = null,
    /** Makes the text of a lesson, as opening it does, so the reading of it from another device has a text to land on. */
    private val openLesson: suspend (courseId: String, lessonId: String) -> Unit = { _, _ -> },
    private val clock: Clock = Clock.System,
) : LibrarySync {
    private val running = Mutex()

    override suspend fun needsCombining(): Boolean = withContext(Dispatchers.Default) { running.withLock {
        val account = transport.syncAccount() ?: throw AccountException(AccountProblem.SIGNED_OUT, "Not signed in")
        val db = provider.database()
        val synced = settings.getStringOrNull(ACCOUNT) == account && withContext(databaseDispatcher) { db.syncQueries.state().awaitAsOne() }.last_seq > 0
        if (synced) return@withLock false
        withContext(databaseDispatcher) { db.syncRecordsQueries.hasOwnLibrary().awaitAsOne() } && transport.pull(0, 1).records.isNotEmpty()
    } }

    /**
     * A failure that is not the account's answer, such as a record this device cannot apply, goes to the log too: the app
     * only says the sync failed. The sync runs off the thread it is asked from, which is the UI's: reading the account's
     * answers and merging what they hold takes seconds on a phone.
     */
    override suspend fun syncNow(progress: (SyncProgress) -> Unit): SyncSummary = try {
        withContext(Dispatchers.Default) { syncOnce(progress) }
    } catch (e: CancellationException) {
        throw e
    } catch (e: AccountException) {
        throw e
    } catch (e: Exception) {
        Logger.e(e) { "Sync failed" }
        throw e
    }

    private suspend fun syncOnce(progress: (SyncProgress) -> Unit): SyncSummary = running.withLock {
        val account = transport.syncAccount() ?: throw AccountException(AccountProblem.SIGNED_OUT, "Not signed in")
        val db = provider.database()
        // The clearings of the account this device saw; none from a device new to the account, which may join it as it is.
        val cleared = if (settings.getStringOrNull(ACCOUNT) == account) settings.getIntOrNull(CLEARED) ?: 0 else null
        // What this device sent and took went to another account: the one now gets all of it.
        if (settings.getStringOrNull(ACCOUNT) != account) {
            settings.remove(CLEARED)
            withContext(databaseDispatcher) {
                db.syncQueries.startOver().await()
                db.syncRecordsQueries.clearPending()
            }
            settings.remove(LAST_SYNCED)
            settings.putString(ACCOUNT, account)
        }
        val state = withContext(databaseDispatcher) { db.syncQueries.state().awaitAsOne() }
        val device = state.device_id
        val startedAt = clock.now().toEpochMilliseconds()
        val since = if (state.full_push != 0L) -1L else state.last_push_at ?: -1L

        // Read first, so packs installed before their choices were kept are sent too.
        val installed = installer?.takeIf { packs != null }?.let { quietly { it.installed() } }
        val outgoing = withContext(databaseDispatcher) { Reader(db, device).changedSince(since) }
            .let { o -> Outgoing(o.records + settingRecords(db, since, device) + packRecords(since, device), o.tombstones) }
        var sent = 0
        progress(SyncProgress(SyncPhase.SENDING, sent, outgoing.records.size))
        for (batch in outgoing.records.chunked(BATCH)) {
            transport.push(PushRequest(device, batch, cleared))
            sent += batch.size
            progress(SyncProgress(SyncPhase.SENDING, sent, outgoing.records.size))
        }
        withContext(databaseDispatcher) {
            db.transaction {
                // A change made in the millisecond the sync started may have come after the reading: it goes again.
                db.syncRecordsQueries.pushed(startedAt - 1)
                for (t in outgoing.tombstones) db.syncRecordsQueries.forgetTombstones(t.kind, t.scope, t.key, startedAt)
            }
        }

        // What the account holds after this device's change number is kept here page by page as it comes: a sync that
        // stops on the way goes on from the last page kept, and applies what it kept, instead of taking it all again.
        val q = db.syncRecordsQueries
        var seq = withContext(databaseDispatcher) { q.downloadedTo().awaitAsOneOrNull() } ?: state.last_seq
        // What waited for a text this device did not have goes again, before what the account has newer, as it came before it.
        val waiting = withContext(databaseDispatcher) { q.pendingRecords().awaitAsList() }
            .mapNotNull { runCatching { SyncJson.decodeFromString(SyncRecord.serializer(), it) }.getOrNull()?.let(::underCurrentAddress) }
        keep(db, waiting, seq = null)
        var received = 0
        progress(SyncProgress(SyncPhase.RECEIVING))
        var clearings = cleared ?: 0
        do {
            val page = transport.pull(seq, BATCH)
            // Cleared on another device since this one synced: what it holds is neither sent nor merged unasked.
            if (cleared != null && page.cleared != cleared) throw AccountException(AccountProblem.ACCOUNT_CLEARED, "The account's data was cleared on another device")
            clearings = page.cleared
            keep(db, page.records.map(::underCurrentAddress), page.seq)
            received += page.records.size
            seq = page.seq
            progress(SyncProgress(SyncPhase.RECEIVING, received))
        } while (page.more)

        // The texts, packs, settings and removals of languages are few, and applied together at the end.
        val last = withContext(databaseDispatcher) { q.incomingFrom(BOOK_RANK).awaitAsList() }.map(::decoded)
        val total = withContext(databaseDispatcher) { q.incomingCount(PARENTS).awaitAsOne() }.toInt()
        progress(SyncProgress(SyncPhase.APPLYING, 0, total))
        val have = withContext(databaseDispatcher) { q.languageNames().awaitAsList().mapNotNull { LanguageCodes.codeFor(it.name) }.toSet() }
        val wanted = withContext(databaseDispatcher) { q.incomingLanguages().awaitAsList().filterNotNull() } +
            last.filter { it.kind == SyncKinds.SETTING && it.key == SyncedSettings.MY_LANGUAGES }.flatMap { codes(it.data?.string("value")) }
        for (code in wanted.toSet() - have) addLanguage(code)

        // The vocabulary a chunk at a time, each in a transaction of its own, which the screens' reading waits for no
        // longer than that: what a chunk applied leaves the kept records with it, so a sync stopped in between goes on.
        val writer = Writer(db, device)
        var changed = withContext(databaseDispatcher) {
            db.transactionWithResult<Int> {
                db.syncQueries.setApplying(1)
                writer.start(last.filter { it.kind == LANGUAGE_REMOVED }).also { db.syncQueries.setApplying(0) }
            }
        }
        var applied = 0
        var checkedAt = clock.now().toEpochMilliseconds()
        while (true) {
            val chunk = withContext(databaseDispatcher) {
                db.transactionWithResult<Pair<Int, Int>?> {
                    val rows = q.incomingBelow(BOOK_RANK, CHUNK.toLong()).awaitAsList()
                    if (rows.isEmpty()) null else {
                        // Changed here between two chunks: what the writer read of this device's library is read again.
                        if (q.changedHereSince(checkedAt - 1).awaitAsOne()) writer.reload()
                        db.syncQueries.setApplying(1)
                        val done = writer.applyChunk(rows.map { decoded(it.record) })
                        db.syncQueries.setApplying(0)
                        for (links in done.parents) {
                            q.putIncoming(keptId(PARENTS, links.key), PARENTS, rankOf(PARENTS), null, SyncJson.encodeToString(SyncRecord.serializer(), links), 0)
                        }
                        val end = rows.last()
                        q.dropIncomingUpTo(BOOK_RANK, end.rank, end.id)
                        rows.count { it.rank != rankOf(PARENTS) } to done.changed
                    }
                }
            } ?: break
            checkedAt = clock.now().toEpochMilliseconds()
            applied += chunk.first
            changed += chunk.second
            progress(SyncProgress(SyncPhase.APPLYING, applied, total))
        }

        // After the words, which are many but soon in: packs are downloaded, and the lessons read elsewhere made from
        // them, which takes minutes on a phone. Both come before the texts and reading, which need them.
        val packsApplied = applyPacks(db, last, installed, device, progress)
        openLessons(db, last, progress)
        changed += withContext(databaseDispatcher) {
            db.transactionWithResult<Int> {
                if (q.changedHereSince(checkedAt - 1).awaitAsOne()) writer.reload()
                db.syncQueries.setApplying(1)
                val books = writer.finish(last.filter { it.kind in BOOK_KINDS })
                db.syncQueries.setApplying(0)
                q.pulled(seq)
                q.clearPending()
                for (r in books.deferred + packsApplied.waiting) q.addPending(r.kind, r.key, SyncJson.encodeToString(SyncRecord.serializer(), r))
                q.clearIncoming().await()
                books.changed + packsApplied.changed
            }
        }
        progress(SyncProgress(SyncPhase.APPLYING, total, total))
        val settingsChanged = applySettings(db, last.filter { it.kind == SyncKinds.SETTING }, device)
        settings.putLong(LAST_SYNCED, clock.now().toEpochMilliseconds())
        settings.putInt(CLEARED, clearings)
        SyncSummary(sent = outgoing.records.size, received = received, changed = changed + settingsChanged)
    }

    /**
     * Keeps [records] taken from the account to be applied, each merged with the version kept already, and that the
     * account's records up to [seq] are kept, when it is given.
     */
    private suspend fun keep(db: IdiomikoDatabase, records: List<SyncRecord>, seq: Long?) = withContext(databaseDispatcher) {
        val q = db.syncRecordsQueries
        db.transaction {
            val versions = records.groupBy { keptId(it.kind, it.key) }
            val kept = versions.keys.chunked(MAX_ARGUMENTS).flatMap { q.incomingOf(it).awaitAsList() }.associate { it.id to decoded(it.record) }
            var arrived = q.lastArrived().awaitAsOne()
            for ((id, mine) in versions) {
                val merged = (mine + listOfNotNull(kept[id])).reduce(SyncMerge::merge)
                q.putIncoming(id, merged.kind, rankOf(merged.kind), languageCodeOf(merged), SyncJson.encodeToString(SyncRecord.serializer(), merged), ++arrived)
            }
            if (seq != null) q.setDownloadedTo(seq)
        }
    }

    private fun decoded(record: String): SyncRecord = SyncJson.decodeFromString(SyncRecord.serializer(), record)

    override suspend fun clearAccount() = withContext(Dispatchers.Default) { running.withLock {
        val account = transport.syncAccount() ?: throw AccountException(AccountProblem.SIGNED_OUT, "Not signed in")
        val done = transport.clear()
        settings.putString(ACCOUNT, account)
        settings.putInt(CLEARED, done.cleared)
        startOver()
    } }

    override suspend fun rejoinClearedAccount() = withContext(Dispatchers.Default) { running.withLock {
        val account = transport.syncAccount() ?: throw AccountException(AccountProblem.SIGNED_OUT, "Not signed in")
        // Only the count is wanted: nothing is past the last change number there can be.
        val clearings = transport.pull(Long.MAX_VALUE, 1).cleared
        settings.putString(ACCOUNT, account)
        settings.putInt(CLEARED, clearings)
        startOver()
    } }

    /** The next sync sends all this device holds and takes all the account has. */
    private suspend fun startOver() {
        val db = provider.database()
        withContext(databaseDispatcher) {
            db.syncQueries.startOver().await()
            db.syncRecordsQueries.clearPending()
        }
    }

    override fun lastSynced(): Instant? {
        if (!syncedWithThisAccount()) return null
        return settings.getLongOrNull(LAST_SYNCED)?.let(Instant::fromEpochMilliseconds)
    }

    /**
     * Read again a moment after the library, the settings that follow the account or the packs chosen
     * change, and after each sync notes what it sent. What a sync takes from the account keeps the time
     * it was changed at elsewhere, before this sync began, so it is not counted.
     */
    @OptIn(FlowPreview::class)
    override fun unsent(): Flow<Boolean> =
        merge(
            libraryChanges(provider).onStart { emit(Unit) },
            userSettings?.stamped?.map { } ?: emptyFlow(),
            packs?.changes?.map { } ?: emptyFlow(),
        ).debounce(SETTLE).map { unsentOrUnknown() }.distinctUntilChanged()

    /** A library that cannot be read now counts as holding changes. */
    private suspend fun unsentOrUnknown(): Boolean = try {
        hasUnsent()
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        true
    }

    private fun syncedWithThisAccount(): Boolean {
        val account = transport.syncAccount() ?: return false
        return settings.getStringOrNull(ACCOUNT) == account
    }

    /** Whether the next sync would send anything: what [syncNow] reads, without making it into records to send. */
    private suspend fun hasUnsent(): Boolean {
        if (!syncedWithThisAccount()) return true
        val db = provider.database()
        val state = withContext(databaseDispatcher) { db.syncQueries.state().awaitAsOne() }
        val since = state.last_push_at?.takeIf { state.full_push == 0L } ?: return true
        if (userSettings?.synced().orEmpty().any { it.at > since && it.at > 0 }) return true
        if (packs?.choices().orEmpty().any { it.at > since }) return true
        return withContext(databaseDispatcher) { Reader(db, state.device_id).changedSince(since) }.records.isNotEmpty()
    }

    /** The settings that follow the account changed here since [since]; the languages being learned by code. */
    private suspend fun settingRecords(db: IdiomikoDatabase, since: Long, device: String): List<SyncRecord> {
        val values = userSettings?.synced() ?: return emptyList()
        val langs = withContext(databaseDispatcher) { Languages(db.syncRecordsQueries.languageNames().awaitAsList().map { it.id to it.name }) }
        return values.filter { it.at > since && it.at > 0 }.map { settingRecord(it, langs, device) }
    }

    private fun settingRecord(value: SyncedValue, langs: Languages, device: String): SyncRecord {
        val text = if (value.name == SyncedSettings.MY_LANGUAGES) {
            value.value.split(',').mapNotNull { it.trim().toLongOrNull()?.let(langs.codeOfId::get) }.joinToString(",")
        } else value.value
        return SyncRecord(SyncKinds.SETTING, value.name, value.at, data = buildJsonObject { put("value", text) }, deviceId = device)
    }

    /** Takes the settings from the account that are newer than this device's; how many changed. */
    private suspend fun applySettings(db: IdiomikoDatabase, records: List<SyncRecord>, device: String): Int {
        val settings = userSettings ?: return 0
        if (records.isEmpty()) return 0
        val langs = withContext(databaseDispatcher) { Languages(db.syncRecordsQueries.languageNames().awaitAsList().map { it.id to it.name }) }
        val mine = settings.synced().associateBy { it.name }
        val taken = records.mapNotNull { remote ->
            val here = mine[remote.key] ?: return@mapNotNull null
            val local = settingRecord(here, langs, device).takeIf { here.at > 0 }
            val merged = if (local == null) remote else SyncMerge.merge(local, remote)
            if (merged.deleted || (local != null && merged.updatedAt == local.updatedAt && merged.data == local.data)) return@mapNotNull null
            val text = merged.data?.string("value") ?: return@mapNotNull null
            val value = if (remote.key == SyncedSettings.MY_LANGUAGES) codes(text).mapNotNull { langs.idOf[it] }.joinToString(",") else text
            SyncedValue(remote.key, value, merged.updatedAt)
        }
        if (taken.isNotEmpty()) settings.applySynced(taken)
        return taken.size
    }

    /** The packs chosen here since [since]. */
    private fun packRecords(since: Long, device: String): List<SyncRecord> =
        packs?.choices().orEmpty().filter { it.at > since }.map { it.record(device) }

    private class PacksApplied(val changed: Int, val waiting: List<SyncRecord>)

    /**
     * Installs the packs the account has and this device lacks, and removes the ones removed since
     * elsewhere, keeping each choice with its own time. Versions that send no packs still send the
     * reading of their texts: the pack of a lesson or pack book read there and missing here is
     * installed too, unless it was removed on purpose. A pack that fails to download waits.
     */
    private suspend fun applyPacks(db: IdiomikoDatabase, records: List<SyncRecord>, installed: Set<String>?, device: String, progress: (SyncProgress) -> Unit): PacksApplied {
        val choices = packs
        val installer = installer
        // Without knowing what is here, nothing is downloaded over it: the records wait.
        if (choices == null || installer == null || installed == null) return PacksApplied(0, records.filter { it.kind == SyncKinds.PACK })
        val mine = choices.choices().associateBy { it.pack }
        var changed = 0
        val waiting = mutableListOf<SyncRecord>()
        val asked = records.filter { it.kind == SyncKinds.PACK }.map { remote ->
            val local = mine[remote.key]?.record(device)
            Triple(remote, local, if (local == null) remote else SyncMerge.merge(local, remote))
        }
        val removed = mine.values.filter { !it.installed }.map { it.pack }.toSet()
        val ofTexts = textPacksMissing(db, records) - installed - asked.map { it.first.key }.toSet() - removed
        val downloads = asked.count { (remote, _, merged) -> !merged.deleted && remote.key !in installed } + ofTexts.size
        var downloading = 0
        suspend fun install(pack: String): Boolean {
            progress(SyncProgress(SyncPhase.DOWNLOADING_PACKS, ++downloading, downloads))
            return installer.install(pack)
        }
        for ((remote, local, merged) in asked) {
            val news = local == null || merged.updatedAt != local.updatedAt || merged.deleted != local.deleted
            val here = remote.key in installed
            val acted = if ((!merged.deleted && !here) || (merged.deleted && here && news)) {
                val done = quietly {
                    if (!merged.deleted) install(remote.key) else {
                        installer.remove(remote.key)
                        true
                    }
                } == true
                if (!done) {
                    waiting += merged
                    continue
                }
                true
            } else false
            if (acted) changed++
            // Installing and removing note the choice as made now: it keeps the time it was made at.
            if (news || acted) choices.take(PackChoice(remote.key, !merged.deleted, merged.updatedAt))
        }
        for (pack in ofTexts) if (quietly { install(pack) } == true) changed++
        return PacksApplied(changed, waiting)
    }

    /** What [action] gives, or null when it failed: a pack that cannot be had now does not fail the sync. */
    private suspend fun <T> quietly(action: suspend () -> T): T? = try {
        action()
    } catch (e: CancellationException) {
        throw e
    } catch (e: Exception) {
        null
    }

    /** The packs of the lessons and pack books [records] read that this device does not have. */
    private suspend fun textPacksMissing(db: IdiomikoDatabase, records: List<SyncRecord>): Set<String> = withContext(databaseDispatcher) {
        val texts = records.filter { !it.deleted }.flatMap { r -> textKeysOf(r).map { it to textLanguageOf(r) } }
        texts.groupBy({ it.first }, { it.second }).mapNotNull { (key, languages) ->
            val missing = when {
                key.startsWith("lesson:") -> db.coursesQueries.selectLesson(key.removePrefix("lesson:")).awaitAsOneOrNull() == null
                key.startsWith("uri:") -> db.syncBooksQueries.bookOfSource(key.removePrefix("uri:"), ::BookRow).awaitAsOneOrNull() == null
                else -> false
            }
            if (missing) packOfText(key, languages.firstOrNull { it != null }) else null
        }.toSet()
    }

    /** Makes the texts of the lessons [records] read that this device has but never opened. */
    private suspend fun openLessons(db: IdiomikoDatabase, records: List<SyncRecord>, progress: (SyncProgress) -> Unit) {
        val lessons = records.filter { !it.deleted }.flatMap(::textKeysOf).filter { it.startsWith("lesson:") }.map { it.removePrefix("lesson:") }.toSet()
        val unopened = withContext(databaseDispatcher) {
            lessons.mapNotNull { lessonId ->
                if (db.syncBooksQueries.bookOfLesson(lessonId, ::BookRow).awaitAsOneOrNull() != null) null
                else db.coursesQueries.selectLesson(lessonId).awaitAsOneOrNull()?.let { it.course_id to lessonId }
            }
        }
        unopened.forEachIndexed { i, (course, lessonId) ->
            progress(SyncProgress(SyncPhase.PREPARING_LESSONS, i + 1, unopened.size))
            openLesson(course, lessonId)
        }
    }

    private fun codes(text: String?): List<String> = text.orEmpty().split(',').map { it.trim() }.filter { it.isNotEmpty() }

    private class Outgoing(val records: List<SyncRecord>, val tombstones: List<Sync_tombstones>)

    private class Reader(private val db: IdiomikoDatabase, private val device: String) {
        suspend fun changedSince(since: Long): Outgoing {
            val q = db.syncRecordsQueries
            val langs = Languages(q.languageNames().awaitAsList().map { it.id to it.name })
            val records = mutableListOf<SyncRecord>()
            fun code(language: String) = langs.codeOf[language]
            q.changedLanguages(since, ::LanguageRow).awaitAsList().forEach { row ->
                val c = code(row.name) ?: return@forEach
                records += languageRecord(row, q.dictionariesOf(row.id, ::DictionaryRow).awaitAsList(), c, device, q.fsrsOf(row.id, ::FsrsRow).awaitAsOneOrNull())
            }
            q.changedTerms(since, ::TermRow).awaitAsList().forEach { r -> code(r.language)?.let { r.record(it, device) }?.let { records += it } }
            q.changedFlashcards(since, ::FlashcardRow).awaitAsList().forEach { r -> code(r.language)?.let { records += r.record(it, device) } }
            q.changedReviews(since, ::ReviewRow).awaitAsList().forEach { r -> code(r.language)?.let { records += r.record(it, device) } }
            q.changedProgress(since, ::ProgressRow).awaitAsList().forEach { r -> code(r.language)?.let { records += r.record(it, device) } }
            q.changedExamples(since, ::ExampleRow).awaitAsList().forEach { r -> code(r.language)?.let { records += r.record(it, device) } }
            q.changedLevels(since, ::LevelRow).awaitAsList().forEach { r -> code(r.language)?.let { records += r.record(it, device) } }
            val books = BookReader(db, device) { langs.codeOf[it] }
            records += books.changedSince(since)

            val tombstones = q.tombstonesSince(since).awaitAsList().filter { it.kind in VOCABULARY_TOMBSTONES || it.kind in BOOK_TOMBSTONES }
            for (t in tombstones) {
                val record = (if (t.kind in BOOK_TOMBSTONES) books.deletion(t) else deletion(t, langs)) ?: continue
                records += record
            }
            return Outgoing(records, tombstones)
        }

        private fun deletion(t: Sync_tombstones, langs: Languages): SyncRecord? {
            val code = langs.codeOf[t.scope] ?: LanguageCodes.codeFor(t.scope) ?: return null
            fun deleted(kind: String, key: String) = SyncRecord(kind, key, t.deleted_at, deleted = true, deviceId = device)
            return when (t.kind) {
                "term" -> deleted(SyncKinds.TERM, SyncKeys.term(code, t.key))
                "flashcard" -> deleted(SyncKinds.FLASHCARD, SyncKeys.ofTerm(code, t.key))
                "practice_progress" -> deleted(SyncKinds.PRACTICE_PROGRESS, SyncKeys.ofTerm(code, t.key))
                "review" -> {
                    val (at, textLc) = t.key.split(':', limit = 2).takeIf { it.size == 2 } ?: return null
                    deleted(SyncKinds.REVIEW, SyncKeys.review(code, textLc, at.toLongOrNull() ?: return null))
                }
                "practice_example" -> {
                    val (textLc, sentence) = t.key.split('\n', limit = 2).takeIf { it.size == 2 } ?: return null
                    deleted(SyncKinds.PRACTICE_EXAMPLE, SyncKeys.practiceExample(code, textLc, sentence))
                }
                "vocabulary_level" -> deleted(SyncKinds.VOCABULARY_LEVEL, SyncKeys.language(code))
                // A removal is a time, not a deletion: records of the language older than it lose to it.
                "language" -> SyncRecord(LANGUAGE_REMOVED, SyncKeys.language(code), t.deleted_at, data = JsonObject(emptyMap()), deviceId = device)
                else -> null
            }
        }
    }

    /**
     * Applies pulled records: languages first, then words, then what belongs to words. Each language's
     * words and their cards, reviews and practice are read once, and only writes go to the database
     * record by record, which the web app's database, behind a worker, needs to keep a first sync short.
     */
    private class Writer(private val db: IdiomikoDatabase, private val device: String) {
        private val q = db.syncRecordsQueries
        private lateinit var langs: Languages
        private lateinit var tombstones: Map<Triple<String, String, String>, Long>
        private val locals = mutableMapOf<Long, Local>()

        class Applied(val changed: Int, val deferred: List<SyncRecord>)

        /** One language's words, by their lower-case text, and what belongs to them, by word. */
        private class Local(
            val terms: Map<String, TermRow>,
            val ids: MutableMap<String, Long>,
            val flashcards: Map<Long, FlashcardRow>,
            val progress: Map<Long, ProgressRow>,
            val reviews: Map<Pair<Long, Long>, ReviewRow>,
            val examples: Map<Pair<Long, String>, ExampleRow>,
        )

        private suspend fun local(languageId: Long): Local = locals[languageId] ?: run {
            val terms = q.termsOfLanguage(languageId, ::TermRow).awaitAsList().associateBy { it.textLc }
            Local(
                terms,
                terms.mapValuesTo(mutableMapOf()) { it.value.id },
                q.flashcardsOfLanguage(languageId, ::FlashcardRow).awaitAsList().associateBy { it.termId },
                q.progressOfLanguage(languageId, ::ProgressRow).awaitAsList().associateBy { it.termId },
                q.reviewsOfLanguage(languageId, ::ReviewRow).awaitAsList().associateBy { it.termId to it.reviewedAt },
                q.examplesOfLanguage(languageId, ::ExampleRow).awaitAsList().associateBy { it.termId to it.sentence },
            ).also { locals[languageId] = it }
        }

        /** What a chunk changed, and the parents its words are to get once every word is in. */
        class Chunk(val changed: Int, val parents: List<SyncRecord>)

        /** The latest removal of each language: its records from before it are stale. */
        private var removedAt: Map<String, Long> = emptyMap()

        /** Reads this device's languages and deletions, and carries out the account's removals of languages; how many. */
        suspend fun start(removals: List<SyncRecord>): Int {
            reload()
            removedAt = removals.filter { it.kind == LANGUAGE_REMOVED && !it.deleted }.groupBy { it.key }.mapValues { (_, v) -> v.maxOf { it.updatedAt } }
            var changed = 0
            for ((code, at) in removedAt) {
                val id = langs.idOf[code] ?: continue
                q.removeTermsBefore(id, at)
                q.removeLevelBefore(id, at)
                q.removeBooksBefore(id, at)
                changed++
            }
            return changed
        }

        /** Reads again what this device holds, as after it changed its library between two chunks. */
        suspend fun reload() {
            langs = Languages(q.languageNames().awaitAsList().map { it.id to it.name })
            tombstones = q.tombstonesSince(-1).awaitAsList().associate { Triple(it.kind, it.scope, it.key) to it.deleted_at }
            locals.clear()
        }

        /** Applies [records], in the order they are kept in: languages, then words, then what belongs to words. */
        suspend fun applyChunk(records: List<SyncRecord>): Chunk {
            val parents = mutableListOf<Parents>()
            var changed = 0
            for (record in records) {
                if (record.kind == PARENTS) {
                    link(record)
                    continue
                }
                val code = languageCodeOf(record) ?: continue
                val removal = removedAt[code]
                if (removal != null && record.updatedAt < removal) continue
                if (applyOne(record, parents)) changed++
            }
            return Chunk(changed, parents.map { p ->
                SyncRecord(PARENTS, p.termId.toString(), 0, data = buildJsonObject {
                    put("language", p.languageId)
                    put("had", p.had)
                    put("texts", buildJsonArray { p.texts.forEach { add(it) } })
                })
            })
        }

        /** Gives a word the parents it came with, now that every word of the sync is in. */
        private suspend fun link(record: SyncRecord) {
            val d = record.data ?: return
            val termId = record.key.toLongOrNull() ?: return
            val languageId = d.long("language") ?: return
            if (d.bool("had") == true) q.clearParents(termId)
            val ids = local(languageId).ids
            for (parent in d.strings("texts")) ids[parent]?.let { q.addParent(termId, it) }
        }

        /** Applies the texts and reading, after the vocabulary. */
        suspend fun finish(books: List<SyncRecord>): Applied {
            val written = BookWriter(db, device) { langs.idOf[it] }.apply(books)
            return Applied(written.changed, written.deferred)
        }

        /** The parents to give a word once all words are in; [had] when it may have had some before. */
        private class Parents(val termId: Long, val languageId: Long, val texts: List<String>, val had: Boolean)

        /** Merges [remote] with this device's version and writes the result if it differs; whether it did. */
        private suspend fun applyOne(remote: SyncRecord, parents: MutableList<Parents>): Boolean {
            if (remote.kind == LANGUAGE_REMOVED) return false
            val code = languageCodeOf(remote) ?: return false
            val languageId = langs.idOf[code] ?: return false
            val languageName = langs.nameOf.getValue(code)
            return when (remote.kind) {
                SyncKinds.LANGUAGE -> {
                    val row = q.languageSettings(languageId, ::LanguageRow).awaitAsOne()
                    val local = languageRecord(row, q.dictionariesOf(languageId, ::DictionaryRow).awaitAsList(), code, device, q.fsrsOf(languageId, ::FsrsRow).awaitAsOneOrNull()).takeIf { row.updatedAt > 0 }
                    write(local, remote) { m ->
                        val data = m.data ?: return@write
                        q.setLanguageSettings(data.bool("showRomanization") ?: false, m.updatedAt, languageId)
                        q.clearDictionaries(languageId)
                        for (d in data.objects("dictionaries")) {
                            q.addDictionary(languageId, d.string("useFor") ?: continue, d.string("dictType") ?: continue, d.string("url") ?: continue, d.bool("active") ?: true, d.long("order") ?: 0)
                        }
                        val script = data.string("script")
                        if (script != null) q.setScript(languageId, script) else q.clearScript(languageId)
                        // A record from before trained parameters, without the field, leaves those here as they are.
                        when (val f = data["fsrs"]) {
                            is JsonObject -> q.setFsrs(languageId, f.string("parameters") ?: "", f.long("reviews") ?: 0, f.long("trainedAt") ?: 0, f.double("gain") ?: 0.0)
                            JsonNull -> q.clearFsrs(languageId)
                            else -> {}
                        }
                    }
                }
                SyncKinds.VOCABULARY_LEVEL -> {
                    val local = q.levelOf(languageId, ::LevelRow).awaitAsOneOrNull()?.record(code, device) ?: tombstoned(remote, "vocabulary_level", languageName, "")
                    write(local, remote) { m ->
                        if (m.deleted) q.deleteLevel(languageId) else q.upsertLevel(languageId, m.data?.long("level") ?: return@write, m.updatedAt)
                    }
                }
                SyncKinds.TERM -> {
                    val textLc = SyncKeys.termParts(remote.key)!!.second
                    val here = local(languageId)
                    val row = here.terms[textLc]?.takeIf { here.ids[textLc] == it.id }
                    val local = row?.record(code, device) ?: tombstoned(remote, "term", languageName, textLc)
                    write(local, remote) { m ->
                        if (m.deleted) {
                            row?.let { q.deleteTerm(it.id) }
                            here.ids.remove(textLc)
                            return@write
                        }
                        val d = m.data ?: return@write
                        val text = d.string("text") ?: return@write
                        val status = d.long("status") ?: return@write
                        val statusChangedAt = d.long("statusChangedAt") ?: m.updatedAt
                        // Older versions send no card form or sentence translation: the ones here stay.
                        val cardForm = if ("cardForm" in d) d.string("cardForm") else row?.cardForm
                        val sentenceTranslation = if ("sentenceTranslation" in d) d.string("sentenceTranslation") else row?.sentenceTranslation
                        val id = if (row != null) {
                            q.updateTerm(text, status, d.string("translation"), d.string("romanization"), d.long("tokenCount") ?: 1, d.string("flashMessage"),
                                d.long("createdAt") ?: m.updatedAt, statusChangedAt, d.string("translationLanguage"), d.string("sentence"), m.updatedAt, cardForm, sentenceTranslation, row.id)
                            row.id
                        } else {
                            q.insertTerm(languageId, text, textLc, status, d.string("translation"), d.string("romanization"), d.long("tokenCount") ?: 1, d.string("flashMessage"),
                                d.long("createdAt") ?: m.updatedAt, statusChangedAt, d.string("translationLanguage"), d.string("sentence"), m.updatedAt, cardForm, sentenceTranslation)
                            q.lastInsertId().awaitAsOne().also { here.ids[textLc] = it }
                        }
                        val texts = d.strings("parents")
                        if (texts.isNotEmpty() || row?.parents?.isNotEmpty() == true) parents += Parents(id, languageId, texts, had = row != null)
                        val level = d.bool("level") == true
                        if (level && row?.level != true) q.addLevelTerm(id) else if (!level && row?.level == true) q.removeLevelTerm(id)
                    }
                }
                SyncKinds.FLASHCARD, SyncKinds.PRACTICE_PROGRESS -> {
                    val textLc = SyncKeys.termParts(remote.key)!!.second
                    val here = local(languageId)
                    val termId = here.ids[textLc] ?: return false
                    val tombKind = if (remote.kind == SyncKinds.FLASHCARD) "flashcard" else "practice_progress"
                    val local = (if (remote.kind == SyncKinds.FLASHCARD) here.flashcards[termId]?.record(code, device)
                        else here.progress[termId]?.record(code, device)) ?: tombstoned(remote, tombKind, languageName, textLc)
                    write(local, remote) { m ->
                        val d = m.data
                        if (remote.kind == SyncKinds.FLASHCARD) {
                            if (m.deleted || d == null) q.deleteFlashcard(termId)
                            else q.upsertFlashcard(termId, d.long("state") ?: 0, d.long("due") ?: 0, d.double("stability"), d.double("difficulty"), d.long("intervalDays") ?: 0,
                                d.long("remainingSteps") ?: 0, d.long("reps") ?: 0, d.long("lapses") ?: 0, d.long("lastReview"), d.bool("suspended") ?: false, d.long("seenStatus") ?: 0, m.updatedAt, d.long("createdAt"))
                        } else {
                            if (m.deleted || d == null) q.deleteProgress(termId)
                            else q.upsertProgress(Practice_progress(termId, d.long("level") ?: 0, d.long("streak") ?: 0, d.long("asked") ?: 0, d.long("rightAnswers") ?: 0, d.long("lastPractised"), m.updatedAt))
                        }
                    }
                }
                SyncKinds.REVIEW -> {
                    val reviewedAt = remote.key.substringBefore('/').toLongOrNull() ?: return false
                    val textLc = SyncKeys.termParts(remote.key.substringAfter('/'))?.second ?: return false
                    val here = local(languageId)
                    val termId = here.ids[textLc] ?: return false
                    val local = here.reviews[termId to reviewedAt]?.record(code, device) ?: tombstoned(remote, "review", languageName, "$reviewedAt:$textLc")
                    write(local, remote) { m ->
                        val d = m.data
                        if (m.deleted || d == null) q.deleteReview(termId, reviewedAt)
                        else if (local == null || local.deleted) q.insertReview(termId, reviewedAt, d.long("rating") ?: 0, d.long("stateBefore") ?: 0, d.long("intervalDays") ?: 0, d.long("elapsedDays") ?: 0, m.updatedAt, d.long("answeredBy") ?: 0, d.long("takenMs"))
                    }
                }
                SyncKinds.PRACTICE_EXAMPLE -> {
                    val termKey = remote.key.substringBefore('\n')
                    val sentence = remote.key.substringAfter('\n')
                    val textLc = SyncKeys.termParts(termKey)?.second ?: return false
                    val here = local(languageId)
                    val termId = here.ids[textLc] ?: return false
                    val local = here.examples[termId to sentence]?.record(code, device) ?: tombstoned(remote, "practice_example", languageName, "$textLc\n$sentence")
                    write(local, remote) { m ->
                        val d = m.data
                        if (m.deleted || d == null) q.deleteExample(termId, sentence)
                        else q.upsertExample(termId, sentence, d.string("translation"), d.string("form") ?: return@write, d.long("formStart") ?: 0, d.string("source") ?: return@write, d.string("sourceId"), d.long("fetchedAt") ?: m.updatedAt, m.updatedAt)
                    }
                }
                else -> false
            }
        }

        /** This device's deletion of the record, when it has one; null when it never had the record. */
        private fun tombstoned(remote: SyncRecord, kind: String, scope: String, key: String): SyncRecord? =
            tombstones[Triple(kind, scope, key)]?.let { SyncRecord(remote.kind, remote.key, it, deleted = true, deviceId = device) }

        /** Writes the merge of [local] and [remote] when it is not what is here already. */
        private suspend fun write(local: SyncRecord?, remote: SyncRecord, put: suspend (SyncRecord) -> Unit): Boolean {
            val merged = if (local == null) remote else SyncMerge.merge(local, remote)
            if (local != null && merged.updatedAt == local.updatedAt && merged.deleted == local.deleted && merged.data == local.data) return false
            if (local == null && merged.deleted) return false
            put(merged)
            return true
        }
    }

    private companion object {
        /** The records a chunk applies, each chunk in a transaction of its own: about 0.15 s on a laptop, longer on a phone. */
        const val CHUNK = 500
        /** The most ids a query is given at once: older Android SQLite takes 999 arguments. */
        const val MAX_ARGUMENTS = 500
        /** The parents a word is to get, kept as a record of its own until every word is in. */
        const val PARENTS = "sync_parents"
        /** Ranks from here on, the texts', packs' and settings', are applied together at the end. */
        const val BOOK_RANK = 100L
        const val LAST_RANK = 200L

        /** The order a kind's records are applied in; see sync_incoming. */
        fun rankOf(kind: String): Long = when {
            kind == PARENTS -> ORDER.size + 1L
            kind in BOOK_KINDS -> BOOK_RANK
            kind == SyncKinds.PACK || kind == SyncKinds.SETTING || kind == LANGUAGE_REMOVED -> LAST_RANK
            else -> ORDER.indexOf(kind).let { if (it < 0) ORDER.size.toLong() else it.toLong() }
        }

        /** A kept record's id: its kind and its key. */
        fun keptId(kind: String, key: String) = "$kind\n$key"

        const val ACCOUNT = "sync.account"
        /** When this device last finished a sync with that account, in epoch milliseconds. */
        const val LAST_SYNCED = "sync.last_synced"
        /** How many times that account's data had been cleared when this device last synced with it. */
        const val CLEARED = "sync.cleared"
        /** How long the changes are let settle before what is unsent is read again. */
        val SETTLE = 300.milliseconds
        const val BATCH = 1_000
        /** The order pulled records are applied in: what others refer to first. */
        val ORDER = listOf(SyncKinds.LANGUAGE, SyncKinds.VOCABULARY_LEVEL, SyncKinds.TERM, SyncKinds.FLASHCARD, SyncKinds.PRACTICE_PROGRESS, SyncKinds.PRACTICE_EXAMPLE, SyncKinds.REVIEW)
        val VOCABULARY_TOMBSTONES = setOf("term", "flashcard", "review", "practice_progress", "practice_example", "vocabulary_level", "language")
    }
}

/** The key of the text a book, page or bookmark record belongs to. */
private fun textKeyOf(record: SyncRecord): String? = when (record.kind) {
    SyncKinds.BOOK -> record.key
    SyncKinds.PAGE -> pageParts(record.key)?.first
    SyncKinds.BOOKMARK -> pageParts(record.key.substringBefore('\n'))?.first
    else -> null
}

/** The keys of the texts a record belongs to or holds: a playlist's are those of its tracks. */
private fun textKeysOf(record: SyncRecord): List<String> =
    if (record.kind == SyncKinds.PLAYLIST) record.data?.objects("items").orEmpty().mapNotNull { it.string("book") } else listOfNotNull(textKeyOf(record))

/** The language a record's texts are in, where it says: a book's own, a playlist's. */
private fun textLanguageOf(record: SyncRecord): String? =
    if (record.kind == SyncKinds.BOOK || record.kind == SyncKinds.PLAYLIST) record.data?.string("language") else null

/** The code of the language a record belongs to. */
private fun languageCodeOf(record: SyncRecord): String? = when (record.kind) {
    SyncKinds.LANGUAGE, SyncKinds.VOCABULARY_LEVEL, LANGUAGE_REMOVED -> record.key
    SyncKinds.REVIEW -> SyncKeys.termParts(record.key.substringAfter('/'))?.first
    SyncKinds.PRACTICE_EXAMPLE -> SyncKeys.termParts(record.key.substringBefore('\n'))?.first
    SyncKinds.TERM, SyncKinds.FLASHCARD, SyncKinds.PRACTICE_PROGRESS -> SyncKeys.termParts(record.key)?.first
    SyncKinds.BOOK, SyncKinds.PLAYLIST -> record.data?.string("language")
    SyncKinds.WORDS_READ -> record.key.substringBefore('/')
    else -> null
}

/** The languages by the code they travel as, and back. */
internal class Languages(rows: List<Pair<Long, String>>) {
    val codeOf: Map<String, String> = rows.mapNotNull { (_, name) -> LanguageCodes.codeFor(name)?.let { name to it } }.toMap()
    val idOf: Map<String, Long> = rows.mapNotNull { (id, name) -> LanguageCodes.codeFor(name)?.let { it to id } }.toMap()
    val nameOf: Map<String, String> = rows.mapNotNull { (_, name) -> LanguageCodes.codeFor(name)?.let { it to name } }.toMap()
    val codeOfId: Map<Long, String> = rows.mapNotNull { (id, name) -> LanguageCodes.codeFor(name)?.let { id to it } }.toMap()
}

/** Emits whenever anything sync sends is written, or a sync notes what it sent. */
fun libraryChanges(provider: DatabaseProvider): Flow<Unit> = flow {
    emitAll(provider.database().syncRecordsQueries.changeSignal().asFlow().drop(1).map { })
}
