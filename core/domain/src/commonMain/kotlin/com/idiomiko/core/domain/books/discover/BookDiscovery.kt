package com.idiomiko.core.domain.books.discover

import com.idiomiko.core.domain.books.BookCovers
import com.idiomiko.core.domain.language.LanguageCodes
import com.idiomiko.core.domain.model.BookDraft
import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.model.TermStatus
import com.idiomiko.core.domain.parse.isSupported
import com.idiomiko.core.domain.repository.BookRepository
import com.idiomiko.core.domain.service.BookService
import com.idiomiko.core.domain.service.ReadingService
import com.idiomiko.core.domain.stats.StudyTime
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.channelFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

/**
 * A free library online to find books in. [judgedOnSight] libraries have a cheap sample of each
 * book, so their books are judged as they are listed; the others only when the reader asks.
 * [languages] holds the ISO codes of the languages a library of one or a few languages serves,
 * null for one with books in every language; [tag] marks the books added from it, and [host] is
 * in the address of every book's page there.
 */
enum class BookSource(val libraryName: String, val shortName: String, val judgedOnSight: Boolean, val tag: String, val host: String, val languages: Set<String>? = null) {
    /** Project Gutenberg's public-domain classics. */
    GUTENBERG("Project Gutenberg", "Gutenberg", judgedOnSight = true, tag = "gutenberg", host = "gutenberg.org"),

    /** Wikisource's volunteer transcriptions of public-domain and freely licensed texts, one wiki per language. */
    WIKISOURCE("Wikisource", "Wikisource", judgedOnSight = true, tag = "wikisource", host = "wikisource.org"),

    /** The Global Digital Library's openly licensed early-grade readers, StoryWeaver's among them. */
    GDL("Global Digital Library", "GDL", judgedOnSight = false, tag = "gdl", host = "digitallibrary.io"),

    /** Global Storybooks' short illustrated stories for children, in scores of languages. */
    STORYBOOKS("Global Storybooks", "Storybooks", judgedOnSight = true, tag = "storybooks", host = "github.com/global-asp"),

    /**
     * Pratham Books' StoryWeaver picture books, graded by level, from Kolibri Studio's copy; the
     * languages tools/build_storyweaver_index.py found books in whose text reads cleanly.
     */
    STORYWEAVER("StoryWeaver", "StoryWeaver", judgedOnSight = false, tag = "storyweaver", host = "learningequality.org", languages = STORYWEAVER_LANGUAGES),

    /** Wolne Lektury's Polish school readings and classics. */
    WOLNE_LEKTURY("Wolne Lektury", "Wolne Lektury", judgedOnSight = true, tag = "wolnelektury", host = "wolnelektury.pl", languages = setOf("pl")),

    /** Aozora Bunko's Japanese works out of copyright. */
    AOZORA("Aozora Bunko", "Aozora Bunko", judgedOnSight = true, tag = "aozora", host = "aozora.gr.jp", languages = setOf("ja")),

    /** Litteraturbanken's Swedish e-texts released under CC0. */
    LITTERATURBANKEN("Litteraturbanken", "Litteraturbanken", judgedOnSight = false, tag = "litteraturbanken", host = "litteraturbanken.se", languages = setOf("sv")),

    /** Project Ben-Yehuda's Hebrew works in the public domain. */
    BEN_YEHUDA("Project Ben-Yehuda", "Ben-Yehuda", judgedOnSight = true, tag = "benyehuda", host = "benyehuda.org", languages = setOf("he")),

    /** Arkiv for Dansk Litteratur's older Danish literature, at the Royal Danish Library. */
    ADL("Arkiv for Dansk Litteratur", "ADL", judgedOnSight = false, tag = "adl", host = "tekster.kb.dk", languages = setOf("da")),

    /** Ganjoor's classical Persian poems and stories. */
    GANJOOR("Ganjoor", "Ganjoor", judgedOnSight = true, tag = "ganjoor", host = "ganjoor.net", languages = setOf("fa")),

    /** Projecto Adamastor's Portuguese classics in today's spelling. */
    ADAMASTOR("Projecto Adamastor", "Adamastor", judgedOnSight = false, tag = "adamastor", host = "projectoadamastor.org", languages = setOf("pt")),

    /** Ebooks libres et gratuits' French classics, free for non-commercial use. */
    ELG("Ebooks libres et gratuits", "Ebooks libres", judgedOnSight = false, tag = "ebooksgratuits", host = "ebooksgratuits.com", languages = setOf("fr")),

    /** The TextGrid Repository's German literature, a tale, poem or novel to a text. */
    TEXTGRID("TextGrid Digitale Bibliothek", "TextGrid", judgedOnSight = true, tag = "textgrid", host = "textgridrep.org", languages = setOf("de")),

    /** Liber Liber's Italian classics. */
    LIBER_LIBER("Liber Liber", "Liber Liber", judgedOnSight = false, tag = "liberliber", host = "liberliber.it", languages = setOf("it")),

    /** Elejandría's Spanish books in the public domain or under open licences. */
    ELEJANDRIA("Elejandría", "Elejandría", judgedOnSight = false, tag = "elejandria", host = "elejandria.com", languages = setOf("es")),
    ;

    fun serves(languageCode: String): Boolean = languages == null || languageCode in languages
}

/** The languages data/storyweaver/ has a list of books for. */
private val STORYWEAVER_LANGUAGES = setOf<String>("af", "ca", "cs", "da", "de", "el", "en", "eo", "es", "fi", "fr", "hr", "hu", "id", "it", "ja", "ko", "nl", "no", "pl", "pt", "ro", "ru", "sk", "sq", "sv", "sw", "tl", "tr", "vi", "yue", "zh")

enum class Difficulty { EASY, MEDIUM, HARD }

/** A book a free library offers, before it is added to the reader's own. */
data class FoundBook(
    val source: BookSource,
    val id: String,
    val title: String,
    /** Its authors, or its publisher when the library names no author. */
    val authors: List<String>,
    val description: String,
    val subjects: List<String>,
    /** The library's own reading level ("Level 2"), for libraries that grade their books. */
    val level: String? = null,
    /** How hard the library's grading makes the book, without looking at its words. */
    val levelDifficulty: Difficulty? = null,
    /** "Public domain", "CC-BY-4.0"... */
    val license: String,
    /** The book's page in the library; it marks the book once it is in the reader's library. */
    val pageUrl: String,
    val downloadUrl: String,
    val coverUrl: String? = null,
)

/** One page of a catalog's books; [total] counts the books on every page, null where the catalog does not say. */
data class CatalogPage(val books: List<FoundBook>, val hasMore: Boolean, val total: Int? = null)

/** A free library's catalog: what it has in a language, and the texts of its books. */
interface BookCatalog {
    val source: BookSource

    /** The books in the language with the ISO 639-1 [languageCode], matching [query] unless it is blank; [page] counts from 1. */
    suspend fun search(languageCode: String, query: String, page: Int): CatalogPage

    /** The opening of the book's text, enough to judge how hard it is; cheaper than the whole text where the library allows. */
    suspend fun sample(book: FoundBook): String

    /** The book's whole text, one paragraph per line. */
    suspend fun text(book: FoundBook): String

    /** The book's whole text and its licence, which some libraries give only in the text itself. */
    suspend fun licensedText(book: FoundBook): LicensedText = LicensedText(text(book), book.license)

    /** Whether [sample] gives the whole text, so that judging a book also tells its length. */
    val sampleIsWholeText: Boolean get() = false
}

/** A book's text, and the licence it is under. */
data class LicensedText(val text: String, val license: String)

/**
 * How much of a text the reader knows: its running words, each counted where it stands. [wholeWords]
 * is the running words of the whole text, where the sample judged was the whole of it; [newWords] the
 * different words in it the reader has not met, where they were counted.
 */
data class TextCoverage(val words: Int, val known: Int, val wholeWords: Int? = null, val newWords: Int? = null) {
    val percent: Int get() = if (words == 0) 0 else 100 * known / words

    /** The minutes the whole text takes at the app's reading pace, where its length is known. */
    val minutes: Int? get() = wholeWords?.let(StudyTime::readingMinutes)

    /** At 95% of the words known a text reads comfortably; below 85% it is hard going. */
    val difficulty: Difficulty
        get() = when {
            percent >= 95 -> Difficulty.EASY
            percent >= 85 -> Difficulty.MEDIUM
            else -> Difficulty.HARD
        }
}

/**
 * Free books to read, found in online libraries and judged by the words the reader knows; one of
 * them added to the library becomes a book like any other, with its source as its source URI.
 * What the libraries answered and how each book was judged are kept for the session, so a page
 * already seen comes back at once.
 */
class BookDiscoveryService(
    private val catalogs: List<BookCatalog>,
    private val readingService: ReadingService,
    private val bookService: BookService,
    private val books: BookRepository,
    /** Keeps the cover the catalog names for a book added, to show it in the library. */
    private val covers: BookCovers? = null,
) {
    private val lock = Mutex()
    private val pages = HashMap<PageKey, CatalogPage>()
    private val coverages = HashMap<CoverageKey, TextCoverage>()

    private data class PageKey(val source: BookSource, val languageCode: String, val query: String, val page: Int)
    private data class CoverageKey(val languageId: Long, val source: BookSource, val bookId: String)

    val sources: List<BookSource> get() = catalogs.map { it.source }

    /** The libraries with books in [language]: those of every language, then those of it alone. */
    fun sources(language: Language): List<BookSource> {
        val code = LanguageCodes.codeFor(language.name) ?: return emptyList()
        return catalogs.map { it.source }.filter { it.serves(code) }.sortedBy { if (it.languages == null) 0 else 1 }
    }

    /** The books of [source] in [language]; nothing for a language the app has no code for. */
    suspend fun search(source: BookSource, language: Language, query: String, page: Int): CatalogPage {
        val code = LanguageCodes.codeFor(language.name) ?: return CatalogPage(emptyList(), hasMore = false, total = 0)
        val key = PageKey(source, code, query.trim(), page)
        lock.withLock { pages[key] }?.let { return it }
        val found = catalog(source).search(code, key.query, page)
        lock.withLock { pages[key] = found }
        return found
    }

    /**
     * The first page of [query] in every library of [language] at once, each as it answers, so a slow
     * or broken library holds up none of the others; one that fails says why in its result.
     */
    fun searchAll(language: Language, query: String): Flow<LibraryResult> = channelFlow {
        for (source in sources(language)) launch { send(searchOne(source, language, query)) }
    }

    private suspend fun searchOne(source: BookSource, language: Language, query: String): LibraryResult =
        try {
            LibraryResult(source, search(source, language, query, 1), null)
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            LibraryResult(source, null, e)
        }

    /** How much of the book's opening the reader knows; null for a language the app cannot split into words. */
    suspend fun coverage(book: FoundBook, language: Language): TextCoverage? {
        if (!language.isSupported) return null
        cachedCoverage(book, language)?.let { return it }
        val catalog = catalog(book.source)
        val sample = catalog.sample(book)
        val opening = opening(sample)
        val words = readingService.renderItems(opening, language).filter { it.isWord && it.tokenCount == 1 }
        // A whole text longer than the opening is reckoned at the opening's words to a character.
        val whole = if (!catalog.sampleIsWholeText) null else if (opening.length == sample.length) words.size else (words.size.toLong() * sample.length / opening.length.coerceAtLeast(1)).toInt()
        val coverage = TextCoverage(words.size, words.count { it.status != TermStatus.UNKNOWN }, whole)
        lock.withLock { coverages[CoverageKey(language.id, book.source, book.id)] = coverage }
        return coverage
    }

    /** How much of the book the reader was found to know earlier in the session, if it was judged. */
    suspend fun cachedCoverage(book: FoundBook, language: Language): TextCoverage? = lock.withLock { coverages[CoverageKey(language.id, book.source, book.id)] }

    /** Adds the book to [language]'s library, its [attribution] the last line, and returns its id. */
    suspend fun addToLibrary(book: FoundBook, language: Language, attribution: (FoundBook) -> String): Long {
        val (text, license) = catalog(book.source).licensedText(book)
        val tags = listOfNotNull(book.level, book.source.tag)
        val last = attribution(book.copy(license = license))
        val id = bookService.create(BookDraft(languageId = language.id, title = book.title, text = "$text\n\n$last", sourceUri = book.pageUrl, tags = tags))
        book.coverUrl?.let { covers?.remember(id, it) }
        return id
    }

    /** The reader's books found in a library, by their page there. */
    suspend fun libraryBooks(): Map<String, Long> =
        books.getBooks().mapNotNull { book -> book.sourceUri?.takeIf { uri -> BookSource.entries.any { it.host in uri } }?.let { it to book.id } }.toMap()

    private fun catalog(source: BookSource): BookCatalog = catalogs.first { it.source == source }

    private companion object {
        /** Enough words to judge a text by, without parsing a whole novel. */
        const val SAMPLE_CHARACTERS = 15_000

        /** The opening of [text] up to a paragraph's end. */
        fun opening(text: String): String =
            if (text.length <= SAMPLE_CHARACTERS) text
            else text.substring(0, SAMPLE_CHARACTERS).substringBeforeLast('\n').ifEmpty { text.substring(0, SAMPLE_CHARACTERS) }
    }
}
