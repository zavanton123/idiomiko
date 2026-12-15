package com.idiomiko.core.data

import com.idiomiko.core.domain.playlists.PlaylistEnd
import com.idiomiko.core.domain.settings.HotkeyAction
import com.idiomiko.core.domain.settings.Hotkey
import com.idiomiko.core.domain.flashcards.AnswerMode
import kotlin.time.Instant
import kotlinx.serialization.json.JsonObject
import com.idiomiko.core.data.repository.FlashcardRepositoryImpl
import com.idiomiko.core.domain.flashcards.PersonalParameters
import com.idiomiko.core.domain.flashcards.Fsrs
import com.russhwolf.settings.MapSettings
import com.idiomiko.core.data.db.DatabaseDriverFactory
import com.idiomiko.core.data.db.DatabaseProvider
import com.idiomiko.core.data.repository.LanguageRepositoryImpl
import com.idiomiko.core.data.repository.TermRepositoryImpl
import com.idiomiko.core.data.settings.SettingsRepositoryImpl
import com.idiomiko.core.data.sync.SyncEngine
import com.idiomiko.core.data.sync.libraryChanges
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeout
import com.idiomiko.core.data.sync.SyncTransport
import com.idiomiko.core.domain.account.AccountException
import com.idiomiko.core.domain.account.AccountProblem
import com.idiomiko.core.domain.account.SyncResult
import com.idiomiko.core.domain.account.SyncRunner
import com.idiomiko.core.domain.account.SyncPhase
import com.idiomiko.core.domain.account.SyncProgress
import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.model.Term
import com.idiomiko.core.domain.model.TermStatus
import com.idiomiko.sync.PullResponse
import com.idiomiko.sync.SyncKinds
import com.idiomiko.sync.ClearResponse
import com.idiomiko.sync.PushRequest
import com.idiomiko.sync.PushResponse
import com.idiomiko.sync.SyncMerge
import com.idiomiko.sync.SyncRecord
import kotlinx.coroutines.runBlocking
import java.io.File
import java.sql.Connection
import java.sql.DriverManager
import java.util.Properties
import com.idiomiko.core.domain.settings.UserSettings
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertTrue

/**
 * Two devices syncing through an account that merges as the service does: what one saves, changes
 * and deletes reaches the other, changes made on both are kept by the shared rules, and a sync that
 * fails partway changes nothing here.
 */
class SyncEngineTest {

    /** The service's side: each record kept merged, numbered by the change that last changed it. */
    private class Account : SyncTransport {
        val records = linkedMapOf<Pair<String, String>, Pair<SyncRecord, Long>>()
        var seq = 0L
        var account: String? = "http://localhost me@example.com"
        var failPullAfter = Int.MAX_VALUE
        var pushes = 0
        var failPush = false
        var pulls = 0
        var cleared = 0
        val sentCounts = mutableListOf<Int?>()

        override fun syncAccount(): String? = account

        override suspend fun push(request: PushRequest): PushResponse {
            pushes++
            sentCounts += request.cleared
            if (failPush) throw AccountException(AccountProblem.OFFLINE, "Gone")
            if (request.cleared != null && request.cleared != cleared) throw AccountException(AccountProblem.ACCOUNT_CLEARED, "Cleared")
            for (incoming in request.records) {
                val id = incoming.kind to incoming.key
                val stored = records[id]?.first
                val merged = if (stored == null) incoming else SyncMerge.merge(stored, incoming)
                if (merged != stored) records[id] = merged to ++seq
            }
            return PushResponse(seq, System.currentTimeMillis(), cleared)
        }

        override suspend fun clear(): ClearResponse {
            records.clear()
            return ClearResponse(seq, ++cleared)
        }

        override suspend fun pull(since: Long, limit: Int): PullResponse {
            if (pulls++ >= failPullAfter) throw AccountException(AccountProblem.OFFLINE, "Gone")
            val after = records.values.filter { it.second > since }.sortedBy { it.second }
            val page = after.take(limit)
            return PullResponse(page.map { it.first }, page.lastOrNull()?.second ?: since, more = after.size > limit, cleared = cleared)
        }

        fun get(kind: String, key: String) = records[kind to key]?.first
    }

    private class Device(account: Account) {
        val file: File = File.createTempFile("idiomiko-sync-device", ".db").also { it.delete() }
        val provider = DatabaseProvider(DatabaseDriverFactory(file))
        val languages = LanguageRepositoryImpl(provider)
        val terms = TermRepositoryImpl(provider)
        val settings = SettingsRepositoryImpl(MapSettings())
        val engine = SyncEngine(provider, account, MapSettings(), addLanguage = { code -> if (code == "pt") portuguese() }, userSettings = settings)

        fun <T> sql(block: Connection.() -> T): T =
            DriverManager.getConnection("jdbc:sqlite:${file.absolutePath}", Properties().apply { put("foreign_keys", "true") }).use(block)

        fun long(query: String): Long = sql { createStatement().executeQuery(query).use { it.next(); it.getLong(1) } }

        fun rows(query: String): List<String> = sql {
            createStatement().executeQuery(query).use { r -> buildList { while (r.next()) add((1..r.metaData.columnCount).joinToString("|") { r.getString(it) ?: "" }) } }
        }

        fun run(statements: String) = sql { statements.split(";").filter { it.isNotBlank() }.forEach { createStatement().execute(it) } }

        suspend fun portuguese(): Long = languages.getAll().firstOrNull { it.name == "Portuguese" }?.id ?: languages.save(Language(name = "Portuguese"))

        suspend fun word(text: String, status: TermStatus = TermStatus.NEW_1, translation: String? = null): Long =
            terms.save(Term(languageId = portuguese(), text = text, textLc = text.lowercase(), status = status, translation = translation))

        fun id(text: String) = long("SELECT coalesce((SELECT id FROM terms WHERE text_lc = '$text'), 0)")
    }

    private val account = Account()
    private val phone = Device(account)
    private val desktop = Device(account)

    @Test
    fun aWordWithEverythingKeptForItReachesTheOtherDevice() = runBlocking<Unit> {
        val casa = phone.word("casa", TermStatus.NEW_2, translation = "house")
        val casas = phone.word("casas", TermStatus.NEW_1)
        val pt = phone.portuguese()
        phone.run(
            """
            INSERT INTO term_parents(term_id, parent_id) VALUES ($casas, $casa);
            INSERT INTO level_terms(term_id) VALUES ($casa);
            INSERT INTO vocabulary_levels(language_id, level) VALUES ($pt, 2);
            INSERT INTO flashcards(term_id, state, due, stability, difficulty, interval_days, reps, last_review, seen_status, created_at) VALUES ($casa, 2, 5000, 3.5, 4.25, 3, 2, 4000, 2, 3500);
            INSERT INTO flashcard_reviews(term_id, reviewed_at, rating, state_before, interval_days, elapsed_days) VALUES ($casa, 4000, 3, 1, 3, 1);
            INSERT INTO practice_progress(term_id, level, streak, asked, right_answers, last_practised) VALUES ($casa, 2, 1, 3, 2, 4500);
            INSERT INTO practice_examples(term_id, sentence, translation, form, form_start, source, fetched_at) VALUES ($casa, 'A casa é azul.', 'The house is blue.', 'casa', 2, 'tatoeba', 100);
            UPDATE languages SET show_romanization = 1 WHERE id = $pt
            """,
        )

        val sent = phone.engine.syncNow()
        assertTrue(sent.sent >= 8, "the words, the card, its review, the progress, the example, the level and the language: $sent")
        val taken = desktop.engine.syncNow()
        assertTrue(taken.changed >= 8, "$taken")

        val copy = desktop.id("casa")
        assertEquals(listOf("casa|2|house"), desktop.rows("SELECT text, status, translation FROM terms WHERE id = $copy"))
        assertEquals(listOf("casa"), desktop.rows("SELECT p.text_lc FROM term_parents tp JOIN terms p ON p.id = tp.parent_id WHERE tp.term_id = ${desktop.id("casas")}"))
        assertEquals(1, desktop.long("SELECT count(*) FROM level_terms WHERE term_id = $copy"))
        assertEquals(listOf("2"), desktop.rows("SELECT level FROM vocabulary_levels"))
        assertEquals(listOf("2|5000|3.5|4.25|3|2|4000|2|3500"), desktop.rows("SELECT state, due, stability, difficulty, interval_days, reps, last_review, seen_status, created_at FROM flashcards WHERE term_id = $copy"))
        assertEquals(listOf("4000|3|1|3|1"), desktop.rows("SELECT reviewed_at, rating, state_before, interval_days, elapsed_days FROM flashcard_reviews WHERE term_id = $copy"))
        assertEquals(listOf("2|1|3|2|4500"), desktop.rows("SELECT level, streak, asked, right_answers, last_practised FROM practice_progress WHERE term_id = $copy"))
        assertEquals(listOf("A casa é azul.|The house is blue.|casa|2|tatoeba"), desktop.rows("SELECT sentence, translation, form, form_start, source FROM practice_examples WHERE term_id = $copy"))
        assertEquals(1, desktop.long("SELECT show_romanization FROM languages WHERE name = 'Portuguese'"))

        // What was taken is the account's, not the desktop's own change: it keeps the phone's times, leaves
        // no tombstones, and a second sync has nothing to do.
        assertEquals(phone.long("SELECT updated_at FROM terms WHERE id = $casa"), desktop.long("SELECT updated_at FROM terms WHERE id = $copy"))
        assertEquals(0, desktop.long("SELECT count(*) FROM sync_tombstones"))
        val seq = account.seq
        val again = desktop.engine.syncNow()
        assertEquals(0, again.changed)
        assertEquals(seq, account.seq, "sending back what came from the account changes nothing there")
    }

    /**
     * A device that synced before the account was cleared on another one neither sends nor takes anything until its
     * reader chooses; keeping its library sends all of it to the emptied account.
     */
    @Test
    fun aDeviceThatMissedAClearingWaitsForItsReader() = runBlocking<Unit> {
        phone.word("casa")
        phone.engine.syncNow()
        desktop.engine.syncNow()
        val tablet = Device(account)
        tablet.engine.syncNow()

        phone.engine.clearAccount()
        assertEquals(emptyMap(), account.records)
        desktop.word("lar")
        assertEquals(AccountProblem.ACCOUNT_CLEARED, assertFailsWith<AccountException> { desktop.engine.syncNow() }.problem)
        assertEquals(emptyMap(), account.records, "nothing of the desktop's was sent")
        // With nothing to send, the change number says it.
        assertEquals(AccountProblem.ACCOUNT_CLEARED, assertFailsWith<AccountException> { tablet.engine.syncNow() }.problem)

        desktop.engine.rejoinClearedAccount()
        desktop.engine.syncNow()
        assertTrue(account.get(SyncKinds.TERM, "pt/casa") != null && account.get(SyncKinds.TERM, "pt/lar") != null, "the desktop's whole library is the account's again")
        assertEquals(1, account.sentCounts.last())
    }

    /** The device that cleared the account syncs on with it, and a device new to the account joins it as it is. */
    @Test
    fun theClearingDeviceAndANewOneSyncOn() = runBlocking<Unit> {
        phone.word("casa")
        phone.engine.syncNow()
        phone.engine.clearAccount()
        phone.engine.syncNow()
        assertEquals(1, account.sentCounts.last())
        assertTrue(account.get(SyncKinds.TERM, "pt/casa") != null, "what the phone still holds is sent again")

        val newcomer = Device(account)
        newcomer.word("lar")
        newcomer.engine.syncNow()
        assertEquals(null, account.sentCounts.last(), "a device new to the account sends no count")
        newcomer.word("rua")
        newcomer.engine.syncNow()
        assertEquals(1, account.sentCounts.last(), "and then the count it took")
    }

    /** A sync stopped while taking the account's records goes on from the pages it kept, not from the start. */
    @Test
    fun aStoppedSyncGoesOnFromWhatItTook() = runBlocking<Unit> {
        val pt = phone.portuguese()
        phone.terms.insertAll((1..2_500).map { Term(languageId = pt, text = "palavra$it", textLc = "palavra$it", status = TermStatus.NEW_1) })
        phone.engine.syncNow()
        val pages = (account.seq + 999) / 1_000

        account.pulls = 0
        account.failPullAfter = 2
        assertFailsWith<AccountException> { desktop.engine.syncNow() }
        assertEquals(0, desktop.long("SELECT count(*) FROM terms WHERE text_lc LIKE 'palavra%'"), "nothing is applied before everything is taken")
        assertEquals(2_000, desktop.long("SELECT count(*) FROM sync_incoming"), "the two pages taken are kept")

        account.pulls = 0
        account.failPullAfter = Int.MAX_VALUE
        desktop.engine.syncNow()
        assertEquals(pages - 2, account.pulls.toLong(), "only the pages not taken yet")
        assertEquals(2_500, desktop.long("SELECT count(*) FROM terms WHERE text_lc LIKE 'palavra%'"))
        assertEquals(0, desktop.long("SELECT count(*) FROM sync_incoming"), "nothing is kept once it is applied")
    }

    /** A word applied in one chunk gets its parent applied in a later one. */
    @Test
    fun aWordGetsAParentAppliedInALaterChunk() = runBlocking<Unit> {
        val pt = phone.portuguese()
        phone.terms.insertAll((1..1_500).map { Term(languageId = pt, text = "m$it", textLc = "m$it", status = TermStatus.NEW_1) })
        val child = phone.word("aaa")
        val parent = phone.word("zzz")
        phone.run("INSERT INTO term_parents(term_id, parent_id) VALUES ($child, $parent)")
        phone.engine.syncNow()

        val steps = mutableListOf<SyncProgress>()
        desktop.engine.syncNow { steps += it }
        assertTrue(steps.all { it.total == null || it.done <= it.total!! }, "the links between words, made on the way, are not counted: ${steps.filter { it.phase == SyncPhase.APPLYING }}")
        assertEquals(listOf("zzz"), desktop.rows("SELECT p.text_lc FROM term_parents tp JOIN terms p ON p.id = tp.parent_id WHERE tp.term_id = ${desktop.id("aaa")}"))
    }

    @Test
    fun aSyncSaysHowFarItHasGot() = runBlocking<Unit> {
        repeat(3) { phone.word("palavra$it") }
        val sending = mutableListOf<SyncProgress>()
        val sent = phone.engine.syncNow { sending += it }
        assertEquals(SyncProgress(SyncPhase.SENDING, 0, sent.sent), sending.first())
        assertTrue(SyncProgress(SyncPhase.SENDING, sent.sent, sent.sent) in sending, "$sending")
        assertEquals(SyncPhase.APPLYING, sending.last().phase)

        val taking = mutableListOf<SyncProgress>()
        val taken = desktop.engine.syncNow { taking += it }
        val total = taking.last().total!!
        assertEquals(
            listOf(SyncProgress(SyncPhase.RECEIVING), SyncProgress(SyncPhase.RECEIVING, taken.received), SyncProgress(SyncPhase.APPLYING, 0, total)),
            taking.filter { it.phase != SyncPhase.SENDING }.take(3),
        )
        assertEquals(SyncProgress(SyncPhase.APPLYING, total, total), taking.last(), "applying says how far it is, a chunk at a time")
        assertTrue(taken.received >= 3, "$taken")
    }

    /** The word a card hides, chosen by hand, and the sentence's translation follow the word to the other device, and so does taking the choice back. */
    @Test
    fun theFormACardHidesTravelsWithItsWord() = runBlocking<Unit> {
        val temer = phone.word("temer")
        phone.engine.syncNow()
        desktop.engine.syncNow()

        phone.terms.updateCardForm(temer, "temia")
        phone.engine.syncNow()
        desktop.engine.syncNow()
        assertEquals(listOf("temia"), desktop.rows("SELECT card_form FROM terms WHERE text_lc = 'temer'"))

        phone.terms.updateSentence(temer, "Ele temia o mar.")
        phone.terms.updateSentenceTranslation(temer, "He feared the sea.")
        phone.engine.syncNow()
        desktop.engine.syncNow()
        assertEquals(listOf("Ele temia o mar.|He feared the sea."), desktop.rows("SELECT sentence, sentence_translation FROM terms WHERE text_lc = 'temer'"))

        phone.terms.updateCardForm(temer, null)
        phone.engine.syncNow()
        desktop.engine.syncNow()
        assertEquals(listOf(""), desktop.rows("SELECT card_form FROM terms WHERE text_lc = 'temer'"))
    }

    @Test
    fun aStatusSetOnOneDeviceAndATranslationEditedOnTheOtherBothStand() = runBlocking<Unit> {
        phone.word("casa", TermStatus.NEW_1, translation = "house")
        phone.engine.syncNow()
        desktop.engine.syncNow()

        val now = System.currentTimeMillis()
        phone.run("UPDATE terms SET status = 3, status_changed_at = $now WHERE text_lc = 'casa'")
        Thread.sleep(5)
        desktop.run("UPDATE terms SET translation = 'home' WHERE text_lc = 'casa'")

        phone.engine.syncNow()
        desktop.engine.syncNow()
        phone.engine.syncNow()
        for (device in listOf(phone, desktop)) {
            assertEquals(listOf("3|home"), device.rows("SELECT status, translation FROM terms WHERE text_lc = 'casa'"))
        }
    }

    @Test
    fun trainedParametersTravelWithTheLanguage() = runBlocking<Unit> {
        val pt = phone.portuguese()
        desktop.portuguese()
        val params = Fsrs.DEFAULT_PARAMETERS.map { it * 0.9 }
        FlashcardRepositoryImpl(phone.provider).saveParameters(PersonalParameters(pt, params, 812, Instant.fromEpochMilliseconds(1_790_000_000_000), 0.06))
        phone.engine.syncNow()
        desktop.engine.syncNow()
        val desktopPt = desktop.portuguese()
        assertEquals(PersonalParameters(desktopPt, params, 812, Instant.fromEpochMilliseconds(1_790_000_000_000), 0.06), FlashcardRepositoryImpl(desktop.provider).parameters(desktopPt))

        // A change of the language's other settings from a version that knows nothing of them leaves them be.
        Thread.sleep(5)
        desktop.run("UPDATE languages SET show_romanization = 1 WHERE id = $desktopPt")
        val record = account.records.values.first { it.first.kind == "language" }.first
        account.records[record.kind to record.key] = record.copy(data = JsonObject(record.data!!.filterKeys { it != "fsrs" }), updatedAt = record.updatedAt + 1) to ++account.seq
        phone.engine.syncNow()
        assertEquals(params, FlashcardRepositoryImpl(phone.provider).parameters(pt)?.parameters)

        // Gone back to the defaults on one, the other follows.
        FlashcardRepositoryImpl(phone.provider).clearParameters(pt)
        phone.engine.syncNow()
        desktop.engine.syncNow()
        assertEquals(null, FlashcardRepositoryImpl(desktop.provider).parameters(desktopPt))
    }

    @Test
    fun aLanguageSetUpLaterKeepsTheSettingsChosenElsewhere() = runBlocking<Unit> {
        phone.run("UPDATE languages SET show_romanization = 1 WHERE id = ${phone.portuguese()}")
        phone.engine.syncNow()
        Thread.sleep(5)
        // The desktop is installed afterwards: the catalog's defaults are no one's change.
        desktop.portuguese()
        assertEquals(0, desktop.long("SELECT updated_at FROM languages WHERE name = 'Portuguese'"))
        desktop.engine.syncNow()
        assertEquals(1, desktop.long("SELECT show_romanization FROM languages WHERE name = 'Portuguese'"))
    }

    @Test
    fun theLanguagesChosenAndTheLearningSetUpFollowTheAccount() = runBlocking<Unit> {
        val pt = phone.portuguese()
        phone.settings.update { it.copy(myLanguages = "$pt", flashcardNewPerDay = 35, themeId = "dark", uiLanguage = "de", statsSampleSize = 20) }
        phone.engine.syncNow()
        Thread.sleep(5)
        // The desktop, set up afterwards with the defaults, takes them; how it looks stays its own.
        desktop.engine.syncNow()
        val copy = desktop.portuguese()
        assertEquals("$copy", desktop.settings.current.myLanguages, "by this device's own id")
        assertEquals(35, desktop.settings.current.flashcardNewPerDay)
        assertEquals("de", desktop.settings.current.uiLanguage, "the interface's language follows too")
        assertEquals(20, desktop.settings.current.statsSampleSize)
        assertEquals(UserSettings.DEFAULT_THEME, desktop.settings.current.themeId)
        assertEquals(0, desktop.engine.syncNow().changed)

        Thread.sleep(5)
        desktop.settings.update { it.copy(flashcardNewPerDay = 10, flashcardAutoplay = false, flashcardAnswerMode = AnswerMode.TYPE) }
        desktop.engine.syncNow()
        phone.engine.syncNow()
        assertEquals(10, phone.settings.current.flashcardNewPerDay)
        assertEquals(false, phone.settings.current.flashcardAutoplay)
        assertEquals(AnswerMode.TYPE, phone.settings.current.flashcardAnswerMode)

        Thread.sleep(5)
        phone.settings.update { it.copy(playlistSpeed = 1.25f, playlistPauseBetweenTracks = false, playlistPauseSeconds = 12, playlistCountsTowardGoal = false, playlistEnd = PlaylistEnd.STOP) }
        phone.engine.syncNow()
        desktop.engine.syncNow()
        with(desktop.settings.current) {
            assertEquals(1.25f, playlistSpeed)
            assertEquals(false, playlistPauseBetweenTracks)
            assertEquals(12, playlistPauseSeconds)
            assertEquals(false, playlistCountsTowardGoal)
            assertEquals(PlaylistEnd.STOP, playlistEnd)
        }
        assertEquals("$pt", phone.settings.current.myLanguages)
    }

    /** A shortcut changed on one computer and another changed on a second both reach each; one cleared stays cleared. */
    @Test
    fun theShortcutsFollowTheAccountOneByOne() = runBlocking<Unit> {
        phone.settings.update { it.copy(hotkeys = it.hotkeys + (HotkeyAction.TRANSLATE_SENTENCE to Hotkey("Y", ctrl = true)) + (HotkeyAction.NEXT_WORD to null)) }
        phone.engine.syncNow()
        Thread.sleep(5)
        desktop.settings.update { it.copy(hotkeys = it.hotkeys + (HotkeyAction.PREV_WORD to Hotkey("J", alt = true))) }
        desktop.engine.syncNow()
        phone.engine.syncNow()
        for (device in listOf(phone, desktop)) {
            val keys = device.settings.current.hotkeys
            assertEquals(Hotkey("Y", ctrl = true), keys[HotkeyAction.TRANSLATE_SENTENCE])
            assertEquals(null, keys[HotkeyAction.NEXT_WORD], "cleared on the phone")
            assertEquals(Hotkey("J", alt = true), keys[HotkeyAction.PREV_WORD])
            assertEquals(HotkeyAction.START_HOVER.default, keys[HotkeyAction.START_HOVER], "untouched shortcuts keep their defaults")
        }
    }

    @Test
    fun onlyAFirstSyncOfTwoLibrariesNeedsCombining() = runBlocking<Unit> {
        phone.word("casa")
        assertEquals(false, phone.engine.needsCombining(), "the account holds nothing yet")
        phone.engine.syncNow()
        assertEquals(false, phone.engine.needsCombining(), "synced already")

        val fresh = Device(account)
        assertEquals(false, fresh.engine.needsCombining(), "a device with nothing of its own just takes the account's")
        desktop.word("lobo")
        assertEquals(true, desktop.engine.needsCombining())
        desktop.engine.syncNow()
        assertEquals(false, desktop.engine.needsCombining())
    }

    @Test
    fun aWordNeverSavedGivesWayToTheSavedOneAndOneSetBackToUnknownTravels() = runBlocking<Unit> {
        phone.word("casa", TermStatus.WELL_KNOWN, translation = "house")
        phone.engine.syncNow()
        Thread.sleep(5)
        // The desktop's reader made the word later without saving it.
        desktop.word("casa", TermStatus.UNKNOWN)
        desktop.word("lobo", TermStatus.UNKNOWN)
        desktop.engine.syncNow()
        phone.engine.syncNow()
        for (device in listOf(phone, desktop)) assertEquals(listOf("99|house"), device.rows("SELECT status, translation FROM terms WHERE text_lc = 'casa'"))
        assertEquals(null, account.get("term", "pt/lobo"), "a word never saved is not sent")

        Thread.sleep(5)
        desktop.terms.updateStatus(listOf(desktop.id("casa")), TermStatus.UNKNOWN)
        desktop.engine.syncNow()
        phone.engine.syncNow()
        assertEquals(listOf("0"), phone.rows("SELECT status FROM terms WHERE text_lc = 'casa'"), "set back to unknown on purpose")
    }

    /** Nothing reaches the account until the reader asks: not at start, after changes, on signing in, or as time passes. */
    @Test
    fun nothingSyncsUntilAsked() = runBlocking<Unit> {
        account.account = null
        val runner = SyncRunner(phone.engine)
        phone.word("casa")
        phone.settings.update { it.copy(dailyGoalMinutes = 25) }
        account.account = "http://localhost me@example.com"
        delay(1_500)
        assertEquals(0, account.pushes + account.pulls, "nothing went to the account on its own")
        assertEquals(listOf<String>(), phone.rows("SELECT 1 FROM sync_state WHERE last_push_at IS NOT NULL"))

        assertTrue(runner.syncNow() is SyncResult.Done)
        assertTrue(account.get("term", "pt/casa") != null)
        phone.word("lobo")
        delay(1_500)
        assertEquals(1, account.pushes, "nor after a sync")
    }

    /** What is not sent yet is known here: from a write until a sync sends it, through a sync that fails; what a sync takes is not. */
    @Test
    fun whatIsNotSentYetIsKnown() = runBlocking<Unit> {
        suspend fun unsent(device: Device) = withTimeout(5_000) { device.engine.unsent().first() }
        assertTrue(unsent(phone), "before the first sync everything is to send")
        phone.word("casa")
        phone.engine.syncNow()
        assertFalse(unsent(phone), "all sent")
        assertTrue(phone.engine.lastSynced() != null)

        val seen = MutableStateFlow<Boolean?>(null)
        val watching = launch(Dispatchers.Default) { phone.engine.unsent().collect { seen.value = it } }
        withTimeout(5_000) { seen.first { it == false } }
        phone.word("lobo")
        withTimeout(5_000) { seen.first { it == true } }

        account.failPush = true
        assertFailsWith<AccountException> { phone.engine.syncNow() }
        delay(1_000)
        assertEquals(true, seen.value, "a sync that failed sent nothing")
        account.failPush = false
        phone.engine.syncNow()
        withTimeout(5_000) { seen.first { it == false } }

        phone.settings.update { it.copy(dailyGoalMinutes = 25) }
        withTimeout(5_000) { seen.first { it == true } }
        phone.engine.syncNow()
        withTimeout(5_000) { seen.first { it == false } }
        watching.cancel()

        // The desktop takes all of it; what it took is not its own to send.
        Thread.sleep(5)
        desktop.engine.syncNow()
        assertEquals(listOf("casa", "lobo"), desktop.rows("SELECT text_lc FROM terms ORDER BY text_lc"))
        assertEquals(25, desktop.settings.current.dailyGoalMinutes)
        assertFalse(unsent(desktop), "pulled changes are not unsent")

        phone.word("gato", TermStatus.NEW_2)
        phone.engine.syncNow()
        Thread.sleep(5)
        desktop.engine.syncNow()
        assertFalse(unsent(desktop))
        desktop.terms.updateStatus(listOf(desktop.id("gato")), TermStatus.LEARNING_3)
        assertTrue(unsent(desktop), "a change of its own is")

        account.account = "http://localhost other@example.com"
        assertTrue(unsent(desktop), "nothing is sent to another account yet")
        assertEquals(null, desktop.engine.lastSynced())
    }

    @Test
    fun writingTheLibraryIsNoticed() = runBlocking<Unit> {
        val pt = phone.portuguese()
        val seen = Channel<Unit>(Channel.UNLIMITED)
        val watching = launch(Dispatchers.Default) { libraryChanges(phone.provider).collect { seen.send(Unit) } }
        delay(200)
        assertEquals(null, seen.tryReceive().getOrNull(), "not on its own")
        phone.word("casa")
        withTimeout(5_000) { seen.receive() }
        phone.languages.save(phone.languages.getById(pt)!!.copy(showRomanization = true))
        withTimeout(5_000) { seen.receive() }
        watching.cancel()
    }

    /** A card from a device that does not send when it was made is dated as a new card here, and keeps that date. */
    @Test
    fun aCardSentWithoutItsDateIsDatedHere() = runBlocking<Unit> {
        val lobo = phone.word("lobo", TermStatus.NEW_2)
        phone.run("INSERT INTO flashcards(term_id, due, seen_status) VALUES ($lobo, 1000, 2)")
        phone.engine.syncNow()
        desktop.engine.syncNow()
        val copy = desktop.id("lobo")
        val learning = desktop.long("SELECT status_changed_at FROM terms WHERE id = $copy")
        assertEquals(learning, desktop.long("SELECT created_at FROM flashcards WHERE term_id = $copy"))

        phone.run("UPDATE flashcards SET reps = 1, last_review = 2000 WHERE term_id = $lobo")
        phone.engine.syncNow()
        desktop.run("UPDATE terms SET status_changed_at = ${learning + 5000} WHERE id = $copy")
        desktop.engine.syncNow()
        assertEquals(listOf("1|$learning"), desktop.rows("SELECT reps, created_at FROM flashcards WHERE term_id = $copy"))
    }

    @Test
    fun aWordDeletedOnOneDeviceGoesOnTheOtherWithItsCard() = runBlocking<Unit> {
        val lobo = phone.word("lobo", TermStatus.NEW_2)
        phone.word("casa")
        phone.run("INSERT INTO flashcards(term_id, due, seen_status) VALUES ($lobo, 1000, 2)")
        phone.engine.syncNow()
        desktop.engine.syncNow()
        assertEquals(1, desktop.long("SELECT count(*) FROM flashcards"))

        phone.terms.delete(lobo)
        phone.engine.syncNow()
        assertEquals(0, phone.long("SELECT count(*) FROM sync_tombstones"), "a deletion sent is forgotten")
        assertTrue(account.get("term", "pt/lobo")!!.deleted)

        desktop.engine.syncNow()
        assertEquals(listOf("casa"), desktop.rows("SELECT text_lc FROM terms ORDER BY text_lc"))
        assertEquals(0, desktop.long("SELECT count(*) FROM flashcards"))
        assertEquals(0, desktop.long("SELECT count(*) FROM sync_tombstones"), "applying a deletion is not one to send")
    }

    @Test
    fun aLanguageRemovedOnOneDeviceTakesItsOlderWordsEverywhere() = runBlocking<Unit> {
        phone.word("casa")
        phone.engine.syncNow()
        desktop.engine.syncNow()

        // The phone removes Portuguese, as the app does: the language goes and comes back empty.
        val pt = phone.portuguese()
        phone.languages.delete(pt)
        phone.languages.save(Language(name = "Portuguese"))
        Thread.sleep(5)
        // Meanwhile the desktop saves a word the removal never saw.
        desktop.word("novo")

        phone.engine.syncNow()
        desktop.engine.syncNow()
        phone.engine.syncNow()
        assertEquals(listOf("novo"), desktop.rows("SELECT text_lc FROM terms ORDER BY text_lc"))
        assertEquals(listOf("novo"), phone.rows("SELECT text_lc FROM terms ORDER BY text_lc"))
    }

    @Test
    fun aSyncCutOffWhileTakingChangesAppliesNoneOfThem() = runBlocking<Unit> {
        (1..5).forEach { phone.word("palavra$it") }
        phone.engine.syncNow()

        account.failPullAfter = 0
        assertFailsWith<AccountException> { desktop.engine.syncNow() }
        assertEquals(0, desktop.long("SELECT count(*) FROM terms"))
        assertEquals(0, desktop.long("SELECT last_seq FROM sync_state"))

        account.failPullAfter = Int.MAX_VALUE
        assertEquals(5, desktop.engine.syncNow().changed)
        assertEquals(account.seq, desktop.long("SELECT last_seq FROM sync_state"))
    }

    @Test
    fun anotherAccountGetsTheWholeLibrary() = runBlocking<Unit> {
        (1..3).forEach { phone.word("palavra$it") }
        Thread.sleep(2)
        assertEquals(3, phone.engine.syncNow().sent)
        assertEquals(0, phone.engine.syncNow().sent, "nothing changed since")

        account.account = "http://localhost someone@example.com"
        assertEquals(3, phone.engine.syncNow().sent)

        account.account = null
        assertFailsWith<AccountException> { phone.engine.syncNow() }
    }
}
