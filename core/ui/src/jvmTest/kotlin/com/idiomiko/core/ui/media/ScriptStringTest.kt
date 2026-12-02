package com.idiomiko.core.ui.media

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonPrimitive
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse

/** A video link put in the desktop player's page stays a string in its script, whatever it holds. */
class ScriptStringTest {
    @Test
    fun aLinkCannotEndThePagesScript() {
        val url = "https://a.co/</script><script>alert('x')</script>?a=1&b= "
        val quoted = scriptString(url)
        assertFalse('<' in quoted || '>' in quoted || '&' in quoted || ' ' in quoted, quoted)
        assertEquals(url, Json.parseToJsonElement(quoted).jsonPrimitive.content)
    }

    @Test
    fun anOrdinaryLinkIsWrittenAsItIs() {
        assertEquals("\"https://example.com/video.m3u8?token=a\\\"b\"", scriptString("https://example.com/video.m3u8?token=a\"b"))
    }
}
