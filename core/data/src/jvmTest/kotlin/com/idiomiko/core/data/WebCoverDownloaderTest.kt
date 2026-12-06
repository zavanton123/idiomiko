package com.idiomiko.core.data

import com.idiomiko.core.data.covers.WebCoverDownloader
import io.ktor.client.HttpClient
import io.ktor.client.engine.mock.MockEngine
import io.ktor.client.engine.mock.respond
import io.ktor.http.HttpHeaders
import io.ktor.http.headersOf
import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertNull

class WebCoverDownloaderTest {
    private fun html(head: String) = "<html><head>$head</head><body><meta property=\"og:image\" content=\"/body.jpg\"></body></html>"

    private val client = HttpClient(MockEngine { request ->
        val html = headersOf(HttpHeaders.ContentType, "text/html; charset=utf-8")
        when (request.url.encodedPath) {
            "/gutenberg" -> respond(html("""<meta property="og:image" content="https://www.gutenberg.org/cache/epub/1/pg1.cover.medium.jpg&amp;x=1">"""), headers = html)
            "/relative" -> respond(html("""<meta content="/covers/a.png" name="twitter:image">"""), headers = html)
            "/none" -> respond(html("<title>No picture</title>"), headers = html)
            "/cover.jpg" -> respond(byteArrayOf(9, 9), headers = headersOf(HttpHeaders.ContentType, "image/jpeg"))
            "/notimage" -> respond("text", headers = headersOf(HttpHeaders.ContentType, "text/plain"))
            else -> respond("", headers = html)
        }
    })
    private val downloader = WebCoverDownloader(client)

    @Test
    fun aPageNamesItsSharePictureInItsHead() = runTest {
        assertEquals("https://www.gutenberg.org/cache/epub/1/pg1.cover.medium.jpg&x=1", downloader.pageImageUrl("https://site.example/gutenberg"))
        assertEquals("https://site.example/covers/a.png", downloader.pageImageUrl("https://site.example/relative"), "relative to the page, either attribute first")
        assertNull(downloader.pageImageUrl("https://site.example/none"), "only the head counts")
    }

    @Test
    fun onlyAPictureIsKept() = runTest {
        assertContentEquals(byteArrayOf(9, 9), downloader.image("https://site.example/cover.jpg"))
        assertNull(downloader.image("https://site.example/notimage"))
    }
}
