package com.idiomiko.core.domain.books

import kotlinx.coroutines.flow.first
import com.idiomiko.core.domain.repository.BookRepository
import kotlinx.coroutines.sync.withPermit
import kotlinx.coroutines.sync.Semaphore
import com.idiomiko.core.domain.courses.Picture
import com.idiomiko.core.domain.courses.PictureService
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlin.time.Clock
import kotlin.time.Duration.Companion.days
import kotlin.time.Instant

/** A book's cover as kept on the device: where it is, and the picture, or when it was looked for in vain. */
data class StoredCover(val imageUrl: String?, val image: ByteArray?, val checkedAt: Instant)

/** The covers kept on this device, by book; never synced, as each device can find them again. */
interface BookCoverStore {
    suspend fun cover(bookId: Long): StoredCover?
    suspend fun save(bookId: Long, cover: StoredCover)
}

/** Fetches covers from the libraries themselves. */
interface CoverDownloader {
    /** The picture a book's page names for sharing (its og:image), or null. */
    suspend fun pageImageUrl(pageUrl: String): String?
    /** The picture at [url], or null when it is not one or too large to keep. */
    suspend fun image(url: String): ByteArray?
}

/**
 * Books' covers. A book from a library has its library's cover: the one its catalog named when it was added,
 * or else the picture its page names for sharing, fetched once and kept on the device; one that was not found
 * is looked for again after a while. A book of the app's own book packs shows its pack's photo instead.
 */
class BookCovers(
    private val store: BookCoverStore,
    private val downloader: CoverDownloader,
    private val pictures: PictureService? = null,
    /** The library's texts, for the picture of a text known only by its id, as a playlist's are. */
    private val books: BookRepository? = null,
    private val now: () -> Instant = { Clock.System.now() },
) {
    /** The picture of the text with [bookId]: its lesson's photo for a lesson's text, else the book's cover. */
    suspend fun ofText(bookId: Long): Picture? {
        val library = books ?: return null
        val lessonId = library.observeLessonBooks().first().values.firstOrNull { it.bookId == bookId }?.lessonId
        if (lessonId != null) return pictures?.picture(lessonId)
        val book = library.getBook(bookId) ?: return null
        return cover(bookId, book.sourceUri)
    }

    // One download at a time: the libraries are free services, and a list shows many books at once.
    private val fetching = Mutex()

    // A catalog's covers, only while the app runs: a shelf of books not added yet, a few at a time.
    private val browsing = Semaphore(BROWSING_AT_ONCE)
    private val seen = LinkedHashMap<String, ByteArray?>()
    private val seenLock = Mutex()

    /** The picture at a catalog's cover address [url], fetched once while the app runs; null where there is none. */
    suspend fun imageAt(url: String): Picture? {
        seenLock.withLock { if (url in seen) return seen[url]?.let { Picture(url, it) } }
        val image = browsing.withPermit {
            try {
                downloader.image(url)
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
                null
            }
        }
        seenLock.withLock {
            seen[url] = image
            if (seen.size > BROWSING_KEPT) seen.remove(seen.keys.first())
        }
        return image?.let { Picture(url, it) }
    }

    /** Notes the cover a catalog named for a book just added, to fetch when the book is first shown. */
    suspend fun remember(bookId: Long, imageUrl: String) = store.save(bookId, StoredCover(imageUrl, null, Instant.DISTANT_PAST))

    /** The cover of the book with [bookId] and [sourceUri], or null when it has none. */
    suspend fun cover(bookId: Long, sourceUri: String?): Picture? {
        packBookId(sourceUri)?.let { return pictures?.picture(it) }
        val key = "book-$bookId"
        store.cover(bookId)?.let { stored -> if (stored.image != null) return Picture(key, stored.image) }
        val pageUrl = sourceUri?.takeIf { it.startsWith("https://") || it.startsWith("http://") }
        return fetching.withLock {
            val stored = store.cover(bookId)
            when {
                stored?.image != null -> Picture(key, stored.image)
                stored != null && now() - stored.checkedAt < RETRY_AFTER -> null
                stored?.imageUrl == null && pageUrl == null -> null
                else -> fetch(bookId, stored?.imageUrl, pageUrl)?.let { Picture(key, it) }
            }
        }
    }

    private suspend fun fetch(bookId: Long, known: String?, pageUrl: String?): ByteArray? {
        val (url, image) = try {
            val url = known ?: pageUrl?.let { downloader.pageImageUrl(it) }
            url to url?.let { downloader.image(it) }
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            known to null
        }
        store.save(bookId, StoredCover(url, image, now()))
        return image
    }

    companion object {
        private val RETRY_AFTER = 7.days
        private const val BROWSING_AT_ONCE = 4
        private const val BROWSING_KEPT = 150
        private val PACK_PREFIXES = listOf("idiomiko-books://", "tayra-books://")

        /** The pack book a book was installed from, by its id in the pack ("pt-dom-casmurro"), or null for any other book. */
        fun packBookId(sourceUri: String?): String? =
            sourceUri?.takeIf { uri -> PACK_PREFIXES.any { uri.startsWith(it) } }?.substringAfterLast('/')?.takeIf { it.isNotBlank() }
    }
}
