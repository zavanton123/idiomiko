package com.idiomiko.core.data.covers

import com.idiomiko.core.data.network.HtmlText
import com.idiomiko.core.domain.books.CoverDownloader
import io.ktor.client.HttpClient
import io.ktor.client.request.get
import io.ktor.client.statement.bodyAsBytes
import io.ktor.client.statement.bodyAsText
import io.ktor.http.HttpHeaders
import io.ktor.http.URLBuilder
import io.ktor.http.takeFrom
import io.ktor.http.isSuccess

/** Fetches covers from the libraries' own sites: the share picture a page names, and the picture itself. */
class WebCoverDownloader(private val client: HttpClient) : CoverDownloader {
    override suspend fun pageImageUrl(pageUrl: String): String? {
        val response = client.get(pageUrl)
        if (!response.status.isSuccess()) return null
        val type = response.headers[HttpHeaders.ContentType].orEmpty()
        if (!type.startsWith("text/html")) return null
        val head = response.bodyAsText().substringBefore("</head>")
        return SHARE_IMAGE.firstNotNullOfOrNull { it.find(head)?.groupValues?.get(1) }
            ?.let(HtmlText::toPlainText)?.trim()?.takeIf { it.isNotEmpty() }?.let { absolute(pageUrl, it) }
    }

    override suspend fun image(url: String): ByteArray? {
        val response = client.get(url)
        if (!response.status.isSuccess()) return null
        if (!response.headers[HttpHeaders.ContentType].orEmpty().startsWith("image/")) return null
        response.headers[HttpHeaders.ContentLength]?.toLongOrNull()?.let { if (it > MAX_BYTES) return null }
        return response.bodyAsBytes().takeIf { it.size in 1..MAX_BYTES }
    }

    /** The picture's address as the page means it, where the page gives it relative to itself. */
    private fun absolute(pageUrl: String, address: String): String = URLBuilder(pageUrl).takeFrom(address).buildString()

    private companion object {
        /** Covers are shown small; a larger picture is not worth keeping on the device. */
        const val MAX_BYTES = 1_500_000

        /** og:image and twitter:image, with their attributes in either order. */
        val SHARE_IMAGE = listOf("og:image", "twitter:image").flatMap { name ->
            listOf(
                Regex("""<meta[^>]+(?:property|name)=["']$name["'][^>]*content=["']([^"']+)["']""", RegexOption.IGNORE_CASE),
                Regex("""<meta[^>]+content=["']([^"']+)["'][^>]*(?:property|name)=["']$name["']""", RegexOption.IGNORE_CASE),
            )
        }
    }
}
