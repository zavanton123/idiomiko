package com.idiomiko.core.domain.books

import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertNull
import kotlin.time.Duration.Companion.days
import kotlin.time.Instant

class BookCoversTest {
    private class Store : BookCoverStore {
        val saved = mutableMapOf<Long, StoredCover>()
        override suspend fun cover(bookId: Long) = saved[bookId]
        override suspend fun save(bookId: Long, cover: StoredCover) { saved[bookId] = cover }
    }

    private class Web(val pages: Map<String, String>, val images: Map<String, ByteArray>) : CoverDownloader {
        val asked = mutableListOf<String>()
        override suspend fun pageImageUrl(pageUrl: String) = pages[pageUrl].also { asked += pageUrl }
        override suspend fun image(url: String) = images[url].also { asked += url }
    }

    private var now = Instant.fromEpochMilliseconds(1_800_000_000_000)
    private val gutenberg = "https://www.gutenberg.org/ebooks/1513"
    private val cover = "https://www.gutenberg.org/cache/epub/1513/pg1513.cover.medium.jpg"

    @Test
    fun aBooksPageNamesItsCoverWhichIsFetchedOnceAndKept() = runTest {
        val store = Store()
        val web = Web(mapOf(gutenberg to cover), mapOf(cover to byteArrayOf(1, 2)))
        val covers = BookCovers(store, web, now = { now })
        assertContentEquals(byteArrayOf(1, 2), covers.cover(7, gutenberg)!!.bytes)
        assertContentEquals(byteArrayOf(1, 2), covers.cover(7, gutenberg)!!.bytes)
        assertEquals(listOf(gutenberg, cover), web.asked, "the second time it comes from the device")
    }

    @Test
    fun aCatalogsCoverIsUsedWithoutLookingAtThePage() = runTest {
        val store = Store()
        val web = Web(emptyMap(), mapOf("https://story/c.jpg" to byteArrayOf(3)))
        val covers = BookCovers(store, web, now = { now })
        covers.remember(8, "https://story/c.jpg")
        assertContentEquals(byteArrayOf(3), covers.cover(8, "https://story/book.pdf")!!.bytes)
        assertEquals(listOf("https://story/c.jpg"), web.asked)
    }

    @Test
    fun aCoverNotFoundIsLookedForAgainOnlyAfterAWeek() = runTest {
        val store = Store()
        val web = Web(emptyMap(), emptyMap())
        val covers = BookCovers(store, web, now = { now })
        assertNull(covers.cover(9, "https://example/page"))
        assertNull(covers.cover(9, "https://example/page"))
        assertEquals(1, web.asked.size)
        now += 8.days
        assertNull(covers.cover(9, "https://example/page"))
        assertEquals(2, web.asked.size)
        assertNull(covers.cover(10, null), "a book without a source has no cover")
        assertNull(covers.cover(11, "file:///book.epub"))
        assertEquals(2, web.asked.size)
    }

    @Test
    fun aPackBookIsKnownByItsIdInThePack() {
        assertEquals("pt-dom-casmurro", BookCovers.packBookId("idiomiko-books://books-pt/pt-dom-casmurro"))
        assertEquals("pt-helena", BookCovers.packBookId("tayra-books://books-pt/pt-helena"))
        assertNull(BookCovers.packBookId("https://www.gutenberg.org/ebooks/1513"))
        assertNull(BookCovers.packBookId(null))
    }
}
