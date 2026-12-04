package com.idiomiko.core.data.export.readable

import app.cash.sqldelight.async.coroutines.await
import app.cash.sqldelight.db.QueryResult
import app.cash.sqldelight.db.SqlDriver
import com.idiomiko.core.data.db.DatabaseProvider
import com.idiomiko.core.data.db.databaseDispatcher
import com.idiomiko.core.data.export.platformDeflater
import com.idiomiko.core.domain.export.ByteSink
import com.idiomiko.core.domain.export.Deflater
import com.idiomiko.core.domain.export.ExportProgress
import com.idiomiko.core.domain.export.ZipStream
import com.idiomiko.core.domain.export.ReadableExportRepository
import com.idiomiko.core.domain.model.ReadingStage
import com.idiomiko.core.domain.courses.LessonQuestions
import com.idiomiko.core.data.repository.questionsOf
import kotlinx.coroutines.withContext
import kotlinx.datetime.TimeZone
import kotlinx.datetime.toLocalDateTime
import kotlin.time.Clock
import kotlin.time.Instant

/**
 * Reads everything a readable export holds in one transaction, so its files agree with each other the way a
 * backup's tables do, and zips the files [ExportFiles] makes of it. Every course on the device is exported with
 * its lessons' texts, started or not; a lesson opened in the app is a book too, which stays out of the books.
 */
class ReadableExportRepositoryImpl(
    private val provider: DatabaseProvider,
    private val decks: ExportDecks? = null,
    private val clock: Clock = Clock.System,
    private val timeZone: () -> TimeZone = { TimeZone.currentSystemDefault() },
    private val deflater: Deflater? = platformDeflater(),
) : ReadableExportRepository {

    override fun fileName(): String = ExportFiles.archiveName(clock.now(), timeZone())

    override suspend fun write(out: ByteSink, onProgress: (ExportProgress) -> Unit) {
        val now = clock.now()
        val zone = timeZone()
        val modified = now.toLocalDateTime(zone)
        val data = read()
        val zip = ZipStream(out, modified, deflater)
        ExportFiles(data, now, zone).write(add = zip::add) { language, path ->
            // The decks read the database through the app's repositories, so they are made once the snapshot's transaction is over.
            var entry: ZipStream.EntrySink? = null
            val made = decks?.deck(
                language.id,
                open = { ZipStream(zip.entry(path).also { entry = it }, modified, deflater) },
            ) { done, total -> onProgress(ExportProgress(language.name, done, total)) } ?: false
            entry?.close()
            made
        }
        zip.finish()
    }

    internal suspend fun read(): ExportData = withContext(databaseDispatcher) {
        val database = provider.database()
        val driver = provider.driver()
        database.transactionWithResult {
            val languages = driver.rows(3, "SELECT CAST(id AS TEXT), name, CAST(right_to_left AS TEXT) FROM languages ORDER BY name COLLATE NOCASE")
            ExportData(
                languages.map { (id, name, rtl) -> language(driver, id!!.toLong(), name!!, rtl == "1") }.filterNot { it.isEmpty },
            )
        }
    }

    private suspend fun language(driver: SqlDriver, id: Long, name: String, rightToLeft: Boolean): LanguageData {
        val lessonBooks = "SELECT book_id FROM course_lessons"
        val videoBooks = "SELECT book_id FROM videos"
        val parents = driver.rows(2, 
            "SELECT CAST(tp.term_id AS TEXT), p.text FROM term_parents tp JOIN terms p ON p.id = tp.parent_id " +
                "JOIN terms t ON t.id = tp.term_id WHERE t.language_id = $id ORDER BY p.text_lc",
        ).groupBy({ it[0]!! }, { it[1]!! })
        val words = driver.rows(10, 
            "SELECT CAST(id AS TEXT), text, CAST(status AS TEXT), translation, romanization, sentence, sentence_translation, " +
                "translation_language, CAST(created_at AS TEXT), CAST(status_changed_at AS TEXT) " +
                "FROM terms WHERE language_id = $id ORDER BY text_lc",
        ).map {
            ExportWord(
                text = it[1]!!, status = it[2]!!.toInt(), translation = it[3].blankToNull(), romanization = it[4].blankToNull(),
                parents = parents[it[0]!!].orEmpty(), sentence = it[5].blankToNull(), sentenceTranslation = it[6].blankToNull(),
                translationLanguage = it[7].blankToNull(), addedAt = instant(it[8])!!, statusChangedAt = instant(it[9])!!,
            )
        }
        val tags = driver.rows(2, 
            "SELECT CAST(m.book_id AS TEXT), t.text FROM book_tag_map m JOIN book_tags t ON t.id = m.tag_id ORDER BY t.text COLLATE NOCASE",
        ).groupBy({ it[0]!! }, { it[1]!! })
        val pages = driver.rows(5, 
            "SELECT CAST(p.book_id AS TEXT), CAST(p.id AS TEXT), p.text, CAST(p.start_date AS TEXT), CAST(p.read_date AS TEXT) " +
                "FROM pages p JOIN books b ON b.id = p.book_id WHERE b.language_id = $id ORDER BY p.book_id, p.page_order",
        ).groupBy { it[0]!! }
        val bookmarks = driver.rows(2, 
            "SELECT CAST(m.page_id AS TEXT), m.title FROM page_bookmarks m JOIN pages p ON p.id = m.page_id " +
                "JOIN books b ON b.id = p.book_id WHERE b.language_id = $id ORDER BY m.id",
        )
        val books = driver.rows(4, 
            "SELECT CAST(id AS TEXT), title, source_uri, CAST(archived AS TEXT) FROM books WHERE language_id = $id " +
                "AND id NOT IN ($lessonBooks) AND id NOT IN ($videoBooks) ORDER BY title COLLATE NOCASE",
        ).map { (bookId, title, source, archived) ->
            val bookPages = pages[bookId].orEmpty()
            val pageIndex = bookPages.withIndex().associate { (i, page) -> page[1]!! to i }
            ExportBook(
                title = title!!, source = source.blankToNull(), archived = archived == "1", tags = tags[bookId].orEmpty(),
                pages = bookPages.map { ExportPage(pageText(it[2]!!), instant(it[3]), instant(it[4])) },
                bookmarks = bookmarks.mapNotNull { (pageId, mark) -> pageIndex[pageId]?.let { it to mark!! } },
            )
        }
        val cues = driver.rows(5, 
            "SELECT CAST(c.book_id AS TEXT), CAST(c.begin_ms AS TEXT), CAST(c.end_ms AS TEXT), c.text, c.translation " +
                "FROM video_cues c JOIN books b ON b.id = c.book_id WHERE b.language_id = $id ORDER BY c.book_id, c.cue_order",
        ).groupBy({ it[0]!! }, { ExportCue(it[1]!!.toLong(), it[2]!!.toLong(), it[3]!!, it[4].blankToNull()) })
        val videos = driver.rows(8, 
            "SELECT CAST(v.book_id AS TEXT), b.title, v.kind, v.media, v.channel, CAST(v.duration_ms AS TEXT), " +
                "CAST(v.position_ms AS TEXT), CAST(v.created_at AS TEXT) FROM videos v JOIN books b ON b.id = v.book_id " +
                "WHERE b.language_id = $id ORDER BY b.title COLLATE NOCASE",
        ).map {
            ExportVideo(
                title = it[1]!!, url = videoUrl(it[2]!!, it[3]!!), channel = it[4].blankToNull(), durationMs = it[5]!!.toLong(),
                positionMs = it[6]!!.toLong(), addedAt = instant(it[7])!!, cues = cues[it[0]!!].orEmpty(),
            )
        }
        // Every course on the device, started or not; a lesson's progress is that of the book it was opened as.
        val courseTags = driver.rows(
            2, "SELECT m.course_id, t.text FROM course_tag_map m JOIN course_tags t ON t.id = m.tag_id ORDER BY t.text COLLATE NOCASE",
        ).groupBy({ it[0]!! }, { it[1]!! })
        val lessons = driver.rows(
            11,
            "SELECT l.course_id, CAST(l.position AS TEXT), l.title, l.summary, l.text, l.new_words, l.questions, " +
                "CAST(MIN(p.start_date) AS TEXT), " +
                "CAST(CASE WHEN COUNT(p.id) > 0 AND COUNT(p.id) = COUNT(p.read_date) THEN MAX(p.read_date) END AS TEXT), " +
                "CAST(MIN(p.stages) AS TEXT), CAST(COUNT(p.id) AS TEXT) " +
                "FROM lessons l JOIN courses c ON c.id = l.course_id " +
                "LEFT JOIN course_lessons cl ON cl.lesson_id = l.id LEFT JOIN pages p ON p.book_id = cl.book_id " +
                "WHERE c.language_id = $id GROUP BY l.id ORDER BY l.course_id, l.position",
        ).groupBy({ it[0]!! }, ::lesson)
        val courses = driver.rows(
            5, "SELECT id, title, level, topic, description FROM courses WHERE language_id = $id ORDER BY level, id",
        ).map { (courseId, title, level, topic, description) ->
            ExportCourse(title!!, level!!, topic.orEmpty(), description.orEmpty(), courseTags[courseId].orEmpty(), lessons[courseId].orEmpty())
        }
        val flashcards = driver.rows(8, 
            "SELECT t.text, CAST(f.state AS TEXT), CAST(f.due AS TEXT), CAST(f.interval_days AS TEXT), CAST(f.reps AS TEXT), " +
                "CAST(f.lapses AS TEXT), CAST(f.last_review AS TEXT), CAST(f.suspended AS TEXT) FROM flashcards f " +
                "JOIN terms t ON t.id = f.term_id WHERE t.language_id = $id ORDER BY f.due",
        ).map {
            ExportFlashcard(it[0]!!, it[1]!!.toInt(), instant(it[2])!!, it[3]!!.toInt(), it[4]!!.toInt(), it[5]!!.toInt(), instant(it[6]), it[7] == "1")
        }
        val reviews = driver.rows(5, 
            "SELECT t.text, CAST(r.reviewed_at AS TEXT), CAST(r.rating AS TEXT), CAST(r.interval_days AS TEXT), CAST(r.taken_ms AS TEXT) " +
                "FROM flashcard_reviews r JOIN terms t ON t.id = r.term_id WHERE t.language_id = $id ORDER BY r.reviewed_at",
        ).map { ExportReview(it[0]!!, instant(it[1])!!, it[2]!!.toInt(), it[3]!!.toInt(), it[4]?.toLong()) }
        val practice = driver.rows(6, 
            "SELECT t.text, CAST(p.level AS TEXT), CAST(p.streak AS TEXT), CAST(p.asked AS TEXT), CAST(p.right_answers AS TEXT), " +
                "CAST(p.last_practised AS TEXT) FROM practice_progress p JOIN terms t ON t.id = p.term_id " +
                "WHERE t.language_id = $id AND p.asked > 0 ORDER BY t.text_lc",
        ).map { ExportPractice(it[0]!!, it[1]!!.toInt(), it[2]!!.toInt(), it[3]!!.toInt(), it[4]!!.toInt(), instant(it[5])) }
        val wordsRead = driver.rows(2, "SELECT CAST(read_at AS TEXT), CAST(word_count AS TEXT) FROM words_read WHERE language_id = $id ORDER BY read_at")
            .map { instant(it[0])!! to it[1]!!.toInt() }
        val listening = driver.rows(2, "SELECT CAST(listened_at AS TEXT), CAST(duration_ms AS TEXT) FROM listening_time WHERE language_id = $id ORDER BY listened_at")
            .map { instant(it[0])!! to it[1]!!.toLong() }
        val items = driver.rows(4, 
            "SELECT CAST(i.playlist_id AS TEXT), b.title, CAST(b.id IN ($videoBooks) AS TEXT), CAST(i.finished_at AS TEXT) " +
                "FROM playlist_items i JOIN books b ON b.id = i.book_id ORDER BY i.playlist_id, i.position",
        ).groupBy({ it[0]!! }, { ExportPlaylistItem(it[1]!!, it[2] == "1", instant(it[3])) })
        val playlists = driver.rows(3, 
            "SELECT CAST(id AS TEXT), name, description FROM playlists WHERE language_id = $id ORDER BY name COLLATE NOCASE",
        ).map { (playlistId, playlist, description) -> ExportPlaylist(playlist!!, description.orEmpty(), items[playlistId].orEmpty()) }
        return LanguageData(id, name, rightToLeft, words, books, videos, courses, flashcards, reviews, practice, wordsRead, listening, playlists)
    }

    private companion object {
        /**
         * A lesson as the export shows it. Its questions are stored once the lesson is opened; until then they end
         * its text, and are split off the way the app does.
         */
        fun lesson(row: List<String?>): ExportLesson {
            val stored = questionsOf(row[6]).map { it.question to it.answer }
            val split = if (row[6] == null) LessonQuestions.split(row[4]!!) else null
            val questions = split?.questions?.map { it.question to it.answer } ?: stored
            val stages = ReadingStage.of(hasQuestions = questions.isNotEmpty())
            val opened = row[10]!!.toInt() > 0
            val done = row[9]?.toInt()?.takeIf { opened }?.let { bits -> stages.count { bits and it.bit != 0 } } ?: 0
            return ExportLesson(
                position = row[1]!!.toInt() + 1,
                title = row[2]!!,
                summary = row[3].orEmpty(),
                text = pageText(split?.text ?: row[4]!!),
                newWords = row[5].orEmpty().split(' ').filter { it.isNotBlank() },
                questions = questions,
                startedAt = instant(row[7]),
                finishedAt = instant(row[8]),
                stepsDone = done,
                steps = stages.size,
            )
        }

        fun instant(millis: String?): Instant? = millis?.toLongOrNull()?.let(Instant::fromEpochMilliseconds)

        fun String?.blankToNull(): String? = this?.takeIf { it.isNotBlank() }

        /** A page's text without the marks the reader keeps in it: zero-width spaces and paragraph signs. */
        fun pageText(text: String): String = text.replace("​", "").replace("¶", "").replace("\r\n", "\n").trim()

        fun videoUrl(kind: String, media: String): String = if (kind == "YOUTUBE") "https://www.youtube.com/watch?v=$media" else media

        /** The first [columns] columns of every row as text; the web driver cannot read other types, so queries cast to text. */
        suspend fun SqlDriver.rows(columns: Int, sql: String): List<List<String?>> =
            executeQuery(null, sql, { cursor ->
                QueryResult.Value(buildList { while (cursor.next().value) add((0 until columns).map { cursor.getString(it) }) })
            }, 0).await()
    }
}

/**
 * A language's flashcards as an Anki package, with audio and progress, written into the zip [open] starts as its
 * cards are made; [open] is not called for a language without cards, and then false is the answer.
 */
fun interface ExportDecks {
    suspend fun deck(languageId: Long, open: () -> ZipStream, onProgress: (done: Int, total: Int) -> Unit): Boolean
}
