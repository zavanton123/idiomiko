package com.idiomiko.core.data

import com.idiomiko.core.data.db.DatabaseDriverFactory
import com.idiomiko.core.data.db.DatabaseProvider
import com.idiomiko.core.data.export.readable.Csv
import com.idiomiko.core.data.export.readable.ExportFiles
import com.idiomiko.core.data.export.readable.Markdown
import com.idiomiko.core.data.export.readable.ReadableExportRepositoryImpl
import com.idiomiko.core.data.export.readable.UniqueNames
import com.idiomiko.core.data.repository.BookRepositoryImpl
import com.idiomiko.core.data.repository.CourseRepositoryImpl
import app.cash.sqldelight.async.coroutines.await
import com.idiomiko.core.data.repository.FlashcardRepositoryImpl
import com.idiomiko.core.data.repository.LanguageRepositoryImpl
import com.idiomiko.core.data.repository.TermRepositoryImpl
import com.idiomiko.core.data.settings.SettingsRepositoryImpl
import com.idiomiko.core.domain.flashcards.FlashcardService
import com.idiomiko.core.domain.flashcards.Rating
import com.idiomiko.core.domain.model.BookDraft
import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.model.TermStatus
import com.idiomiko.core.domain.service.BookService
import com.idiomiko.core.domain.service.TermService
import com.russhwolf.settings.MapSettings
import kotlinx.coroutines.runBlocking
import kotlinx.datetime.TimeZone
import java.io.File
import java.util.zip.ZipFile
import java.io.ByteArrayOutputStream
import com.idiomiko.core.domain.export.ExportProgress
import com.idiomiko.core.domain.export.ReadableExportRepository
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue
import kotlin.time.Clock
import kotlin.time.Instant

/** The readable export: a folder per language of CSV tables and Markdown notes that open without Idiomiko. */
class ReadableExportTest {

    private class Fixed(val at: Instant) : Clock {
        override fun now(): Instant = at
    }

    private class Env {
        val provider = DatabaseProvider(DatabaseDriverFactory(File.createTempFile("idiomiko-export", ".db").also { it.delete() }))
        val languages = LanguageRepositoryImpl(provider)
        val books = BookRepositoryImpl(provider)
        val terms = TermRepositoryImpl(provider)
        val service = TermService(terms, languages)
        val settings = SettingsRepositoryImpl(MapSettings())
        val export = ReadableExportRepositoryImpl(provider, clock = Fixed(Instant.parse("2026-12-04T14:03:00Z")), timeZone = { TimeZone.UTC })
    }

    /** The export as it is written into a file. */
    private suspend fun ReadableExportRepository.bytes(onProgress: (ExportProgress) -> Unit = {}): ByteArray {
        val out = ByteArrayOutputStream()
        write({ bytes, offset, length -> out.write(bytes, offset, length) }, onProgress)
        return out.toByteArray()
    }

    /** The files of a zip, read through its central directory as unzip tools read it. */
    private fun entries(bytes: ByteArray): Map<String, ByteArray> {
        val file = File.createTempFile("idiomiko-export", ".zip").apply { writeBytes(bytes); deleteOnExit() }
        return ZipFile(file).use { zip -> zip.entries().toList().associate { it.name to zip.getInputStream(it).readBytes() } }
    }

    private fun unzip(bytes: ByteArray): Map<String, String> = entries(bytes).mapValues { it.value.decodeToString() }

    @Test
    fun theExportHasAFolderPerLanguageWithItsWordsBooksAndFlashcards() = runBlocking<Unit> {
        val env = Env()
        val portuguese = env.languages.save(Language(name = "Portuguese"))
        env.languages.save(Language(name = "Spanish"))
        BookService(env.books, env.languages).create(BookDraft(languageId = portuguese, title = "Lobo: parte 1/2", text = "O lobo d'água dorme.\n\n# Não é um título."))
        val lobo = env.service.save(
            env.service.findOrNew(portuguese, "lobo").copy(status = TermStatus.NEW_1, statusExplicitlySet = true, translation = "wolf, the animal"),
            sentence = "O lobo d'água dorme.",
        )
        env.service.save(env.service.findOrNew(portuguese, "água").copy(status = TermStatus.WELL_KNOWN, statusExplicitlySet = true))
        val flashcards = FlashcardService(FlashcardRepositoryImpl(env.provider), env.terms, env.settings)
        flashcards.answer(flashcards.next(portuguese).card!!, Rating.GOOD)

        assertEquals("idiomiko-export-2026-12-04_14-03", env.export.fileName())
        val zipped = env.export.bytes()
        val files = unzip(zipped)
        assertTrue(zipped.size < files.values.sumOf { it.length }, "the text files are compressed")
        val root = "Idiomiko export 2026-12-04"
        assertEquals(
            setOf(
                "$root/README.md", "$root/Summary.md", "$root/Open me.html",
                "$root/Portuguese/words.csv", "$root/Portuguese/flashcards.csv", "$root/Portuguese/flashcard-reviews.csv",
                "$root/Portuguese/practice.csv", "$root/Portuguese/daily-activity.csv", "$root/Portuguese/course-progress.csv",
                "$root/Portuguese/playlists.csv", "$root/Portuguese/Books/Lobo parte 1 2.md",
            ),
            files.keys,
            "Spanish has no data, so it has no folder",
        )

        val words = files.getValue("$root/Portuguese/words.csv")
        assertTrue(words.startsWith("﻿word,status,status number,translation,"), words)
        val lines = words.removePrefix("﻿").split("\r\n")
        assertTrue(lines.any { it.startsWith("água,Known,99,") }, words)
        assertTrue(lines.any { Regex("""lobo,Learning \d,\d,"wolf, the animal",.*""").matches(it) }, words)
        assertTrue(lobo > 0)

        val reviews = files.getValue("$root/Portuguese/flashcard-reviews.csv")
        assertTrue(reviews.contains(",lobo,Good,"), reviews)
        assertTrue(files.getValue("$root/Portuguese/flashcards.csv").contains("lobo,"))
        assertTrue(files.getValue("$root/Portuguese/daily-activity.csv").contains("\r\n2026-"))

        val book = files.getValue("$root/Portuguese/Books/Lobo parte 1 2.md")
        assertTrue(book.startsWith("---\ntitle: \"Lobo: parte 1/2\"\nlanguage: \"Portuguese\"\n"), book)
        assertTrue(book.contains("# Lobo: parte 1/2\n\nO lobo d'água dorme.\n\n\\# Não é um título.\n"), book)

        val summary = files.getValue("$root/Summary.md")
        assertTrue(summary.contains("| Portuguese | 1 | 1 | 0 | 1 | 0 | 0 | 0 | 0 |"), summary)
        assertFalse(summary.contains("Spanish"))
        assertTrue(files.getValue("$root/README.md").contains("Exported 2026-12-04 14:03"))
    }

    @Test
    fun everyCourseIsExportedWithItsLessonTextsStartedOrNot() = runBlocking<Unit> {
        val env = Env()
        val portuguese = env.languages.save(Language(name = "Portuguese"))
        CourseRepositoryImpl(env.provider).seedSamples(portuguese, TestCourses.ALL)
        // A lesson not opened yet keeps its questions at the end of its text; they are split off as the app does.
        env.provider.driver().execute(
            null,
            "UPDATE lessons SET questions = NULL, text = text || char(10) || char(10) || 'Perguntas:' || char(10) || 'Quem é a Ana?' || char(10) || 'Uma menina.' " +
                "WHERE id = 'pt-test-a1-1'",
            0,
        ).await()

        val files = unzip(env.export.bytes())
        val root = "Idiomiko export 2026-12-04/Portuguese"
        assertEquals(
            setOf("$root/Courses/Primeiros passos.md", "$root/Courses/A vida na cidade.md", "$root/Courses/Histórias curtas.md"),
            files.keys.filter { "/Courses/" in it }.toSet(),
        )
        val course = files.getValue("$root/Courses/Primeiros passos.md")
        assertTrue(course.startsWith("---\ntitle: \"Primeiros passos\"\nlanguage: \"Portuguese\"\nlevel: \"A1\"\n"), course)
        assertTrue(course.contains("lessons: 5\nlessons finished: 0\n"), course)
        assertTrue(
            course.contains("## Lesson 1: Lição 1\n\n*Not started*\n\n> Lesson 1\n\nOlá! Eu sou a Ana.\n\n**Questions**\n\n1. Quem é a Ana?  \n   *Uma menina.*\n"),
            course,
        )
        assertFalse(course.contains("Perguntas:"), "the questions' header stays out of the story")
        assertTrue(course.contains("## Lesson 5: Lição 5\n\n*Not started*\n\n> Lesson 5\n\nUm café, por favor."), course)

        val progress = files.getValue("$root/course-progress.csv").removePrefix("\uFEFF").trim().split("\r\n")
        assertEquals(1 + 9, progress.size, "a header and every lesson of the three courses")
        assertEquals("Primeiros passos,A1,1,Lição 1,,,0 of 8", progress[1])
        assertTrue(files.getValue("Idiomiko export 2026-12-04/Summary.md").contains("| Portuguese | 0 | 0 | 0 | 0 | 0 | 3 | 0 | 0 |"))
        val html = files.getValue("Idiomiko export 2026-12-04/Open me.html")
        System.getenv("READABLE_EXPORT_COURSES_SAMPLE")?.let { File(it).writeText(html) }
        assertTrue(html.contains("\"file\":\"Courses/Primeiros passos.md\""))
        assertTrue(html.contains("Um café, por favor."))
    }

    @Test
    fun theViewerCarriesTheDataWithoutLettingTextOutOfItsScript() = runBlocking<Unit> {
        val env = Env()
        val portuguese = env.languages.save(Language(name = "Portuguese"))
        val title = "</script><script>alert(1)</script>"
        BookService(env.books, env.languages).create(BookDraft(languageId = portuguese, title = title, text = "Um <b>texto</b> com o lobo."))
        env.service.save(env.service.findOrNew(portuguese, "lobo").copy(status = TermStatus.NEW_1, statusExplicitlySet = true, translation = "wolf"))
        val html = unzip(env.export.bytes()).getValue("Idiomiko export 2026-12-04/Open me.html")
        System.getenv("READABLE_EXPORT_SAMPLE")?.let { File(it).writeText(html) }
        assertEquals(2, html.split("</script>").size - 1, "only the page's own two scripts close")
        assertFalse(html.contains("<b>texto"), "text from books goes in as data, never as markup")
        assertTrue(html.contains("\\u003c/script>\\u003cscript>alert(1)"), "the title is kept, escaped")
        assertTrue(html.contains("\"words\":[[\"lobo\",\"Learning 1\",1,\"wolf\""), html.substringAfter("application/json\">").take(300))
        assertTrue(html.contains("\"file\":\"Books/script script alert(1) script.md\""))
    }

    @Test
    fun eachLanguageWithFlashcardsGetsItsAnkiDeck() = runBlocking<Unit> {
        val env = Env()
        val portuguese = env.languages.save(Language(name = "Portuguese"))
        val german = env.languages.save(Language(name = "German"))
        env.service.save(env.service.findOrNew(portuguese, "lobo").copy(status = TermStatus.NEW_1, statusExplicitlySet = true, translation = "wolf"), sentence = "O lobo dorme.")
        env.service.save(env.service.findOrNew(german, "Hund").copy(status = TermStatus.WELL_KNOWN, statusExplicitlySet = true))
        val flashcards = FlashcardService(FlashcardRepositoryImpl(env.provider), env.terms, env.settings)
        flashcards.answer(flashcards.next(portuguese).card!!, Rating.GOOD)
        val asked = mutableListOf<Long>()
        val export = ReadableExportRepositoryImpl(
            env.provider,
            decks = { id, open, progress ->
                asked += id
                progress(1, 1)
                open().apply { add("deck.txt", "APKG $id".encodeToByteArray()); finish() }
                true
            },
            clock = Fixed(Instant.parse("2026-12-04T14:03:00Z")),
            timeZone = { TimeZone.UTC },
        )
        val seen = mutableListOf<String>()
        val zipped = export.bytes { seen += "${it.language} ${it.done}/${it.total}" }
        val files = unzip(zipped)
        assertEquals(listOf(portuguese), asked, "German has words but no flashcards")
        assertEquals(listOf("Portuguese 1/1"), seen)
        val deck = entries(entries(zipped).getValue("Idiomiko export 2026-12-04/Portuguese/flashcards.apkg"))
        assertEquals("APKG $portuguese", deck.getValue("deck.txt").decodeToString(), "the deck is a zip of its own, inside the export")
        assertFalse("Idiomiko export 2026-12-04/German/flashcards.apkg" in files)
        assertTrue(files.getValue("Idiomiko export 2026-12-04/Open me.html").contains("\"deck\":true"))
        assertTrue(files.getValue("Idiomiko export 2026-12-04/README.md").contains("`flashcards.apkg`"))
    }

    @Test
    fun nothingToExportStillMakesTheReadmeAndSummary() = runBlocking<Unit> {
        val files = unzip(Env().export.bytes())
        assertEquals(
            setOf("Idiomiko export 2026-12-04/README.md", "Idiomiko export 2026-12-04/Summary.md", "Idiomiko export 2026-12-04/Open me.html"),
            files.keys,
        )
    }

    @Test
    fun csvCellsAreQuotedAndFormulasDisarmed() {
        assertEquals("plain", Csv.field("plain"))
        assertEquals("\"a, b\"", Csv.field("a, b"))
        assertEquals("\"say \"\"hi\"\"\"", Csv.field("say \"hi\""))
        assertEquals("\"two\nlines\"", Csv.field("two\nlines"))
        assertEquals("'=SUM(A1)", Csv.field("=SUM(A1)"))
        assertEquals("'+1", Csv.field("+1"))
        assertEquals("'-5", Csv.field("-5"))
        assertEquals("-ing", Csv.field("-ing"), "a suffix is a word, not a formula")
    }

    @Test
    fun fileNamesWorkEverywhereAndAreUsedOnce() {
        val names = UniqueNames()
        assertEquals("Lobo parte 1 2", names.next("Lobo: parte 1/2"))
        assertEquals("lobo PARTE 1 2 (2)", names.next("lobo: PARTE 1/2"), "names differing only in case clash on macOS and Windows")
        assertEquals("Untitled", names.next("..."))
        assertEquals("CON_", names.next("CON"))
        assertEquals("Hello", UniqueNames.safe("Hello."))
        assertTrue(UniqueNames.safe("x".repeat(200)).length <= 80)
    }

    @Test
    fun markdownShowsTextAsWritten() {
        assertEquals("\\# not a heading", Markdown.line("# not a heading"))
        assertEquals("\\- Hola, dijo.", Markdown.line("- Hola, dijo."))
        assertEquals("1\\. Not a list", Markdown.line("1. Not a list"))
        assertEquals("2 \\* 3 \\<b>", Markdown.line("2 * 3 <b>"))
        assertEquals("\"say \\\"hi\\\"\"", Markdown.yaml("say \"hi\""))
    }

    @Test
    fun timesAreWrittenForPeopleAndPlayers() {
        assertEquals("1:02:03", ExportFiles.clock(3_723_000, millis = false))
        assertEquals("2:03", ExportFiles.clock(123_000, millis = false))
        assertEquals("00:02:03.450", ExportFiles.clock(123_450, millis = true))
        assertEquals("1.5", ExportFiles.decimal(1.5))
        assertEquals("2", ExportFiles.decimal(2.0))
    }
}
