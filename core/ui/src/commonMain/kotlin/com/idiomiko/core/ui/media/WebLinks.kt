package com.idiomiko.core.ui.media

import io.ktor.http.parseUrl

/** The addresses the app plays from or hands to a browser: http and https ones with a host, never file:, intent:, javascript: or an app's own scheme. */
object WebLinks {
    /** Whether an address whose [scheme] and [host] the platform's own parser read may be opened. */
    fun isWeb(scheme: String?, host: String?): Boolean =
        (scheme.equals("http", ignoreCase = true) || scheme.equals("https", ignoreCase = true)) && !host.isNullOrBlank()

    /** [text] as an http(s) address with a dotted host, or null; one holding what a URI may not, such as `<` or a space, is refused. */
    fun webAddress(text: String): String? {
        val address = text.trim()
        if (address.any { it.isWhitespace() || it.isISOControl() || it in "<>\"{}|\\^`" }) return null
        val url = parseUrl(address) ?: return null
        val scheme = url.protocol.name
        // Ktor, as browsers do, reads a host past extra slashes (https:///a.co); such an address is refused.
        val written = address.startsWith("$scheme://", ignoreCase = true) && !address.startsWith("$scheme:///", ignoreCase = true)
        return address.takeIf { written && isWeb(scheme, url.host) && '.' in url.host }
    }
}
