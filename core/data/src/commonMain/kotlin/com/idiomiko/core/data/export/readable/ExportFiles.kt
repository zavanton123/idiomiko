package com.idiomiko.core.data.export.readable

import com.idiomiko.core.domain.flashcards.CardState
import com.idiomiko.core.domain.flashcards.Rating
import com.idiomiko.core.domain.model.TermStatus
import kotlinx.datetime.LocalDate
import kotlinx.datetime.LocalDateTime
import kotlinx.datetime.TimeZone
import kotlinx.datetime.toLocalDateTime
import kotlin.time.Instant

/**
 * The files of a readable export, under one top folder: README.md and Summary.md, then a folder per language
 * with its CSV tables, its books as Markdown notes and its videos as Markdown transcripts with WebVTT subtitles.
 * Times are local to [zone], written "2026-12-04 14:03" so spreadsheets read them as dates.
 */
internal class ExportFiles(
    private val data: ExportData,
    private val now: Instant,
    private val zone: TimeZone,
) {
    /** The languages whose Anki deck went into the export. */
    private val decks = mutableSetOf<Long>()

    private val root = "Idiomiko export ${date(now)}"

    /** A language with the names its folder, book notes and video notes have in the export. */
    internal class Placed(
        val language: LanguageData,
        val folder: String,
        val books: List<String>,
        val videos: List<String>,
        val courses: List<String>,
    )

    internal val placed: List<Placed> = UniqueNames().let { folders ->
        data.languages.map { language ->
            val books = UniqueNames()
            val videos = UniqueNames()
            val courses = UniqueNames()
            Placed(
                language,
                folders.next(language.name),
                language.books.map { books.next(it.title) },
                language.videos.map { videos.next(it.title) },
                language.courses.map { courses.next(it.title) },
            )
        }
    }

    /**
     * Hands each file to [add] as it is made, so that one is held at a time; [deck] writes a language's Anki deck at
     * the path it is given, and answers whether there was one. The viewer comes last, to show the decks made.
     */
    suspend fun write(add: suspend (path: String, bytes: ByteArray) -> Unit, deck: suspend (LanguageData, path: String) -> Boolean) {
        add("$root/README.md", readme().encodeToByteArray())
        add("$root/Summary.md", summary().encodeToByteArray())
        for (place in placed) {
            languageFiles(place, add)
            if (place.language.flashcards.isNotEmpty() && deck(place.language, "$root/${place.folder}/$DECK")) decks += place.language.id
        }
        add("$root/$VIEWER", ExportViewer(this).html().encodeToByteArray())
    }

    private suspend fun languageFiles(place: Placed, add: suspend (path: String, bytes: ByteArray) -> Unit) {
        val language = place.language
        val folder = "$root/${place.folder}"
        add("$folder/words.csv", Csv.write(WORD_COLUMNS, language.words.map(::wordRow)))
        add("$folder/flashcards.csv", Csv.write(FLASHCARD_COLUMNS, language.flashcards.map(::flashcardRow)))
        add("$folder/flashcard-reviews.csv", Csv.write(REVIEW_COLUMNS, language.reviews.map(::reviewRow)))
        add("$folder/practice.csv", Csv.write(PRACTICE_COLUMNS, language.practice.map(::practiceRow)))
        add("$folder/daily-activity.csv", Csv.write(ACTIVITY_COLUMNS, activity(language).map(::activityRow)))
        add("$folder/course-progress.csv", Csv.write(LESSON_COLUMNS, language.courses.flatMap { c -> c.lessons.map { lessonRow(c, it) } }))
        add("$folder/playlists.csv", Csv.write(PLAYLIST_COLUMNS, language.playlists.flatMap(::playlistRows)))
        language.courses.forEachIndexed { i, course ->
            add("$folder/Courses/${place.courses[i]}.md", courseNote(course, language.name).encodeToByteArray())
        }
        language.books.forEachIndexed { i, book -> add("$folder/Books/${place.books[i]}.md", bookNote(book, language.name).encodeToByteArray()) }
        language.videos.forEachIndexed { i, video ->
            val name = place.videos[i]
            add("$folder/Videos/$name.md", videoNote(video, language.name).encodeToByteArray())
            add("$folder/Videos/$name.vtt", subtitles(video).encodeToByteArray())
        }
    }

    private fun wordRow(w: ExportWord) = listOf(
        w.text, statusName(w.status), w.status.toString(), w.translation, w.romanization, w.parents.joinToString("; "),
        w.sentence, w.sentenceTranslation, w.translationLanguage, time(w.addedAt), time(w.statusChangedAt),
    )

    private fun flashcardRow(f: ExportFlashcard) = listOf(
        f.word, cardState(f.state), time(f.due), f.intervalDays.toString(), f.reviews.toString(), f.lapses.toString(),
        f.lastReview?.let(::time), if (f.suspended) "yes" else "no",
    )

    private fun reviewRow(r: ExportReview) = listOf(
        time(r.at), r.word, Rating.of(r.rating).label, r.intervalDays.toString(), r.takenMs?.let { seconds(it) },
    )

    private fun practiceRow(p: ExportPractice) = listOf(
        p.word, p.level.toString(), p.streak.toString(), p.asked.toString(), p.right.toString(), p.lastPractised?.let(::time),
    )

    private fun lessonRow(c: ExportCourse, l: ExportLesson) = listOf(
        c.title, c.level, l.position.toString(), l.title, l.startedAt?.let(::time), l.finishedAt?.let(::time), "${l.stepsDone} of ${l.steps}",
    )

    private fun playlistRows(p: ExportPlaylist) = p.items.mapIndexed { i, item ->
        listOf(p.name, (i + 1).toString(), item.title, if (item.isVideo) "video" else "text", item.finishedAt?.let(::time))
    }

    /** One row per day with any reading, listening, new words or flashcard reviews. */
    internal class Day(val date: LocalDate, var wordsRead: Int = 0, var listenedMs: Long = 0, var wordsAdded: Int = 0, var reviews: Int = 0)

    internal fun activity(language: LanguageData): List<Day> {
        val days = mutableMapOf<LocalDate, Day>()
        fun day(at: Instant) = at.toLocalDateTime(zone).date.let { days.getOrPut(it) { Day(it) } }
        for ((at, count) in language.wordsRead) day(at).wordsRead += count
        for ((at, ms) in language.listening) day(at).listenedMs += ms
        for (word in language.words) day(word.addedAt).wordsAdded++
        for (review in language.reviews) day(review.at).reviews++
        return days.values.sortedBy { it.date }
    }

    private fun activityRow(d: Day) = listOf(
        d.date.toString(), d.wordsRead.toString(), minutes(d.listenedMs), d.wordsAdded.toString(), d.reviews.toString(),
    )

    private fun bookNote(book: ExportBook, language: String): String = buildString {
        val read = book.pages.count { it.readAt != null }
        append(frontMatter(
            "title" to book.title,
            "language" to language,
            "source" to book.source,
            "tags" to book.tags,
            "pages" to book.pages.size,
            "pages read" to read,
            "started" to book.pages.mapNotNull { it.startedAt }.minOrNull()?.let(::time),
            "finished" to book.pages.takeIf { it.isNotEmpty() && read == it.size }?.mapNotNull { it.readAt }?.maxOrNull()?.let(::time),
            "archived" to book.archived,
        ))
        append("# ").append(Markdown.line(book.title)).append("\n\n")
        if (book.bookmarks.isNotEmpty()) {
            append("Bookmarks:\n\n")
            for ((page, title) in book.bookmarks) append("- [[#Page ${page + 1}]] ").append(Markdown.line(title)).append('\n')
            append('\n')
        }
        book.pages.forEachIndexed { i, page ->
            if (book.pages.size > 1) {
                append("## Page ${i + 1}\n\n")
                page.readAt?.let { append("*Read ${time(it)}*\n\n") }
            }
            append(Markdown.text(page.text)).append("\n\n")
        }
    }.trimEnd() + "\n"

    private fun courseNote(course: ExportCourse, language: String): String = buildString {
        val finished = course.lessons.count { it.finishedAt != null }
        append(frontMatter(
            "title" to course.title,
            "language" to language,
            "level" to course.level,
            "topic" to course.topic.ifBlank { null },
            "tags" to course.tags,
            "lessons" to course.lessons.size,
            "lessons finished" to finished,
            "started" to course.lessons.mapNotNull { it.startedAt }.minOrNull()?.let(::time),
        ))
        append("# ").append(Markdown.line(course.title)).append("\n\n")
        if (course.description.isNotBlank()) append(Markdown.text(course.description.trim())).append("\n\n")
        for (lesson in course.lessons) {
            append("## Lesson ${lesson.position}: ").append(Markdown.line(lesson.title)).append("\n\n")
            val progress = when {
                lesson.finishedAt != null -> "Finished ${time(lesson.finishedAt)}"
                lesson.startedAt != null -> "Started ${time(lesson.startedAt)}, ${lesson.stepsDone} of ${lesson.steps} steps done"
                else -> "Not started"
            }
            append('*').append(progress).append("*\n\n")
            if (lesson.summary.isNotBlank()) append("> ").append(Markdown.line(lesson.summary.trim())).append("\n\n")
            append(Markdown.text(lesson.text)).append("\n\n")
            if (lesson.newWords.isNotEmpty()) append("**New words:** ").append(Markdown.line(lesson.newWords.joinToString(", "))).append("\n\n")
            if (lesson.questions.isNotEmpty()) {
                append("**Questions**\n\n")
                lesson.questions.forEachIndexed { i, (question, answer) ->
                    append("${i + 1}. ").append(Markdown.line(question)).append("  \n   *").append(Markdown.line(answer)).append("*\n")
                }
                append('\n')
            }
        }
    }.trimEnd() + "\n"

    private fun videoNote(video: ExportVideo, language: String): String = buildString {
        append(frontMatter(
            "title" to video.title,
            "language" to language,
            "url" to video.url,
            "channel" to video.channel,
            "length" to clock(video.durationMs, millis = false),
            "watched up to" to clock(video.positionMs, millis = false),
            "added" to time(video.addedAt),
        ))
        append("# ").append(Markdown.line(video.title)).append("\n\n")
        append("[Watch](<").append(video.url).append(">)\n\n")
        for (cue in video.cues) {
            append("**").append(clock(cue.beginMs, millis = false)).append("** ").append(Markdown.line(cue.text))
            cue.translation?.let { append("  \n*").append(Markdown.line(it)).append('*') }
            append("\n\n")
        }
    }.trimEnd() + "\n"

    /** WebVTT, the subtitle format browsers, video players and YouTube read. */
    private fun subtitles(video: ExportVideo): String = buildString {
        append("WEBVTT\n\n")
        for (cue in video.cues) {
            append(clock(cue.beginMs, millis = true)).append(" --> ").append(clock(maxOf(cue.endMs, cue.beginMs), millis = true)).append('\n')
            append(cue.text.replace("-->", "->").lines().filter { it.isNotBlank() }.joinToString("\n").ifEmpty { " " }).append("\n\n")
        }
    }

    internal val exportedAt: String get() = time(now)

    internal fun hasDeck(language: LanguageData): Boolean = language.id in decks

    private fun summary(): String = buildString {
        append("# Idiomiko summary\n\nExported ${time(now)}.\n\n")
        if (data.languages.isEmpty()) {
            append("There is nothing to export yet.\n")
            return@buildString
        }
        append("| Language | Known words | Learning | Ignored | Books | Videos | Courses | Courses started | Lessons finished | Days active | Words read | Hours listened |\n")
        append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
        for (l in data.languages) {
            val statuses = l.words.map { TermStatus.fromValueOrNull(it.status) }
            val days = activity(l)
            append("| ").append(Markdown.cell(l.name))
            append(" | ").append(statuses.count { it == TermStatus.WELL_KNOWN })
            append(" | ").append(statuses.count { it?.isLearning == true })
            append(" | ").append(statuses.count { it == TermStatus.IGNORED })
            append(" | ").append(l.books.size)
            append(" | ").append(l.videos.size)
            append(" | ").append(l.courses.size)
            append(" | ").append(l.courses.count { c -> c.lessons.any { it.startedAt != null } })
            append(" | ").append(l.courses.sumOf { c -> c.lessons.count { it.finishedAt != null } })
            append(" | ").append(days.count { it.wordsRead > 0 || it.listenedMs > 0 || it.reviews > 0 })
            append(" | ").append(l.wordsRead.sumOf { it.second })
            append(" | ").append(hours(l.listening.sumOf { it.second }))
            append(" |\n")
        }
    }

    private fun readme(): String = README.replace("{date}", time(now)).replace("{zone}", zone.id)

    private fun frontMatter(vararg fields: Pair<String, Any?>): String = buildString {
        append("---\n")
        for ((key, value) in fields) {
            when (value) {
                null -> {}
                is List<*> -> if (value.isNotEmpty()) {
                    append(key).append(":\n")
                    for (item in value) append("  - ").append(Markdown.yaml(item.toString())).append('\n')
                }
                is String -> append(key).append(": ").append(Markdown.yaml(value)).append('\n')
                else -> append(key).append(": ").append(value).append('\n')
            }
        }
        append("---\n\n")
    }

    internal fun time(at: Instant): String = format(at.toLocalDateTime(zone))

    private fun date(at: Instant): String = at.toLocalDateTime(zone).date.toString()

    companion object {
        /** The page that shows the export in a browser. */
        const val VIEWER = "Open me.html"

        /** A language's flashcards as an Anki deck. */
        const val DECK = "flashcards.apkg"

        /** The CSV tables of each language folder, in the order the README lists them. */
        val TABLES = listOf(
            "words.csv", "flashcards.csv", "flashcard-reviews.csv", "practice.csv", "daily-activity.csv", "course-progress.csv", "playlists.csv",
        )

        /** The archive's file name, without ".zip": idiomiko-export-2026-12-04_14-03. */
        fun archiveName(now: Instant, zone: TimeZone): String {
            val t = now.toLocalDateTime(zone)
            return "idiomiko-export-${t.date}_${two(t.hour)}-${two(t.minute)}"
        }

        val WORD_COLUMNS = listOf(
            "word", "status", "status number", "translation", "reading", "parents", "sentence", "sentence translation",
            "translation language", "added", "status changed",
        )
        val FLASHCARD_COLUMNS = listOf("word", "state", "due", "interval days", "reviews", "lapses", "last review", "suspended")
        val REVIEW_COLUMNS = listOf("reviewed", "word", "rating", "interval days", "seconds taken")
        val PRACTICE_COLUMNS = listOf("word", "level", "streak", "asked", "right answers", "last practised")
        val ACTIVITY_COLUMNS = listOf("date", "words read", "minutes listened", "words added", "flashcard reviews")
        val LESSON_COLUMNS = listOf("course", "level", "lesson number", "lesson", "started", "finished", "steps done")
        val PLAYLIST_COLUMNS = listOf("playlist", "position", "title", "kind", "finished")

        fun statusName(value: Int): String = TermStatus.fromValueOrNull(value)?.label ?: value.toString()

        fun cardState(value: Int): String = when (CardState.of(value)) {
            CardState.NEW -> "New"
            CardState.LEARNING -> "Learning"
            CardState.REVIEW -> "Review"
            CardState.RELEARNING -> "Relearning"
        }

        fun format(t: LocalDateTime): String = "${t.date} ${two(t.hour)}:${two(t.minute)}"

        fun two(n: Int) = n.toString().padStart(2, '0')

        fun minutes(ms: Long): String = decimal(ms / 60_000.0)

        fun hours(ms: Long): String = decimal(ms / 3_600_000.0)

        fun seconds(ms: Long): String = decimal(ms / 1000.0)

        /** One decimal, without a trailing ".0". */
        fun decimal(value: Double): String {
            val tenths = kotlin.math.round(value * 10).toLong()
            return if (tenths % 10 == 0L) (tenths / 10).toString() else "${tenths / 10}.${kotlin.math.abs(tenths % 10)}"
        }

        /** 1:02:03 or 2:03; with [millis], the WebVTT form 00:02:03.450. */
        fun clock(ms: Long, millis: Boolean): String {
            val total = ms.coerceAtLeast(0) / 1000
            val h = total / 3600
            val m = (total % 3600) / 60
            val s = total % 60
            if (millis) return "${two(h.toInt())}:${two(m.toInt())}:${two(s.toInt())}.${(ms.coerceAtLeast(0) % 1000).toString().padStart(3, '0')}"
            return if (h > 0) "$h:${two(m.toInt())}:${two(s.toInt())}" else "$m:${two(s.toInt())}"
        }

        val README = """
            # Your Idiomiko data

            Exported {date}, times in your local time zone ({zone}).

            These files are a copy of your data that you can open without Idiomiko. They are for reading, keeping and
            using elsewhere; to move your data to another device, use a backup instead (Settings → Backups), which
            Idiomiko can restore.

            ## What is where

            - `Open me.html`: open it in your browser to look through everything below. It works offline and
              sends nothing anywhere.
            - `Summary.md`: every language at a glance.
            - A folder for each language you study, with:
              - `words.csv`: your words, their status, translation, reading, parent words and example sentence.
              - `flashcards.csv`: your flashcards and when each is due next.
              - `flashcard-reviews.csv`: every flashcard review, with your answer.
              - `flashcards.apkg`: your flashcards as an Anki deck, with audio, each card's progress and every
                review, so Anki picks up where you left off. In Anki choose File → Import.
              - `practice.csv`: how you did in word practice.
              - `daily-activity.csv`: each day's words read, minutes listened, words added and flashcard reviews.
              - `course-progress.csv`: every lesson of every course, and how far you got.
              - `playlists.csv`: your playlists and what is in them.
              - `Courses/`: every course on your device, started or not, one Markdown note per course with each
                lesson's text, new words and questions.
              - `Books/`: every book in your library, read or not, one Markdown note per book, page by page.
                News articles you opened are here too.
              - `Videos/`: the transcript of each video as a Markdown note, and its subtitles as a `.vtt` file.

            ## Opening the files

            - **CSV files** open in LibreOffice Calc, Google Sheets, Numbers and Excel. They are UTF-8, separated by
              commas. If Excel shows each row in a single column (it expects semicolons in some countries), use
              Data → From Text/CSV and choose "Comma" as the delimiter. A cell that would start with `=`, `+`, `-`
              or `@` starts with an apostrophe instead, so spreadsheets do not run it as a formula.
            - **Markdown notes** (`.md`) open in any text editor. To browse them as linked notes, open this folder as
              a vault in Obsidian: each note's details (title, source, tags, progress) show as its properties.
            - **Subtitles** (`.vtt`) open in video players such as VLC, next to the video.

            ## Word statuses

            | Status | Number | Meaning |
            |---|---:|---|
            | New | 0 | Seen, not being learned yet |
            | Learning 1 to Learning 4 | 1 to 4 | Being learned, from just met to almost known |
            | Known | 99 | Known well |
            | Ignored | 98 | Not to be learned: names, numbers, words of another language |

            ## Flashcards

            A card's state is New (never reviewed), Learning (in its first steps), Review (on longer intervals) or
            Relearning (forgotten, being learned again). A review's rating is Again, Hard, Good or Easy.
        """.trimIndent() + "\n"
    }
}

/** File and folder names that work on Windows, macOS, Linux, Android, iOS and in Obsidian links, each used once. */
internal class UniqueNames {
    private val used = mutableSetOf<String>()

    fun next(title: String): String {
        val base = safe(title)
        var name = base
        var n = 2
        while (!used.add(name.lowercase())) name = "$base (${n++})"
        return name
    }

    companion object {
        private val RESERVED = Regex("(?i)(con|prn|aux|nul|com[1-9]|lpt[1-9])")
        private const val MAX_LENGTH = 80

        fun safe(title: String): String {
            val cleaned = buildString {
                for (c in title) append(if (c < ' ' || c in "/\\:*?\"<>|#^[]" || c == '\u007F') ' ' else c)
            }.replace(Regex("\\s+"), " ").trim()
            var name = if (cleaned.length <= MAX_LENGTH) cleaned else cleaned.take(MAX_LENGTH).let {
                if (it.last().isHighSurrogate()) it.dropLast(1) else it
            }
            name = name.trimEnd('.', ' ').trimStart('.')
            if (name.isEmpty()) name = "Untitled"
            if (RESERVED.matches(name)) name += "_"
            return name
        }
    }
}

/** CSV as RFC 4180 has it, in UTF-8 with a byte-order mark so spreadsheets read non-Latin text right. */
internal object Csv {
    fun write(header: List<String>, rows: List<List<String?>>): ByteArray = buildString {
        append('\uFEFF')
        line(header)
        for (row in rows) line(row)
    }.encodeToByteArray()

    private fun StringBuilder.line(cells: List<String?>) {
        cells.forEachIndexed { i, cell ->
            if (i > 0) append(',')
            append(field(cell.orEmpty()))
        }
        append("\r\n")
    }

    fun field(value: String): String {
        val safe = if (startsLikeFormula(value)) "'$value" else value
        return if (safe.any { it == ',' || it == '"' || it == '\n' || it == '\r' } || safe != safe.trim()) {
            "\"" + safe.replace("\"", "\"\"") + "\""
        } else safe
    }

    /** A cell a spreadsheet would run: one starting with =, +, @ or a tab, or a minus that does not begin a word. */
    private fun startsLikeFormula(value: String): Boolean {
        val first = value.firstOrNull() ?: return false
        return first in "=+@\t\r" || (first == '-' && value.getOrNull(1)?.isLetter() != true)
    }
}

/** Plain text made safe to place in Markdown and YAML, so it shows as written. */
internal object Markdown {
    /** A paragraph of a page: blank lines kept, each line starting as text, not as a heading, list or quote. */
    fun text(text: String): String = text.lines().joinToString("\n") { line(it) }

    fun line(line: String): String {
        val escaped = line.replace("\\", "\\\\").replace("<", "\\<").replace("[[", "\\[\\[").replace("*", "\\*")
        val trimmed = escaped.trimStart()
        return when {
            trimmed.startsWith("#") || trimmed.startsWith(">") || trimmed.startsWith("|") -> "\\" + trimmed
            trimmed.startsWith("- ") || trimmed.startsWith("+ ") || trimmed == "-" || trimmed.startsWith("---") -> "\\" + trimmed
            Regex("^\\d+[.)] ").containsMatchIn(trimmed) -> trimmed.replaceFirst(Regex("^(\\d+)([.)])"), "$1\\\\$2")
            else -> escaped
        }
    }

    fun cell(text: String): String = line(text).replace("|", "\\|")

    /** A YAML value in double quotes, which needs only backslashes, quotes and line breaks escaped. */
    fun yaml(text: String): String =
        "\"" + text.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", "\\n").replace("\r", "").replace("\t", "\\t") + "\""
}
