package com.idiomiko.core.ui.media

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** Only http and https addresses are played or opened in a browser. */
class WebLinksTest {
    @Test
    fun aVideoLinkIsAnHttpOrHttpsAddressWithAHost() {
        assertEquals("https://example.com/v/clip.mp4?t=1#x", WebLinks.webAddress("  https://example.com/v/clip.mp4?t=1#x "))
        assertEquals("HTTP://cdn.example.org:8080/live.m3u8", WebLinks.webAddress("HTTP://cdn.example.org:8080/live.m3u8"))
        assertEquals("https://example.com/caf%C3%A9.mp4", WebLinks.webAddress("https://example.com/caf%C3%A9.mp4"))
    }

    @Test
    fun anythingElseIsRefused() {
        listOf(
            "https://a.co/</script><script>alert(1)</script>",
            "https://a.co/a b.mp4",
            "https://a.co/\"onload=x",
            "https://a.co\\@evil.com/",
            "javascript://a.co/%0Aalert(1)",
            "file:///etc/passwd",
            "file://server/share/video.mp4",
            "intent://a.co/#Intent;scheme=http;end",
            "ftp://a.co/video.mp4",
            "https:a.co/video.mp4",
            "https:///video.mp4",
            "https://localhost/video.mp4",
            "a.co/video.mp4",
            "",
        ).forEach { assertNull(WebLinks.webAddress(it), it) }
    }

    @Test
    fun onlyWebSchemesWithAHostOpenInTheBrowser() {
        assertTrue(WebLinks.isWeb("https", "example.com"))
        assertTrue(WebLinks.isWeb("HTTP", "example.com"))
        assertFalse(WebLinks.isWeb("https", ""))
        assertFalse(WebLinks.isWeb("https", null))
        assertFalse(WebLinks.isWeb(null, "example.com"))
        listOf("file", "intent", "javascript", "market", "idiomiko", "smb").forEach { assertFalse(WebLinks.isWeb(it, "example.com"), it) }
    }
}
