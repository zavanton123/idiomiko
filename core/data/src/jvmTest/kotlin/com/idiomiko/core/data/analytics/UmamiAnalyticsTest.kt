package com.idiomiko.core.data.analytics

import com.idiomiko.core.data.settings.SettingsRepositoryImpl
import com.idiomiko.core.domain.analytics.AppBuild
import com.russhwolf.settings.MapSettings
import io.ktor.client.HttpClient
import io.ktor.client.engine.mock.MockEngine
import io.ktor.client.engine.mock.respondError
import io.ktor.client.engine.mock.respondOk
import io.ktor.http.HttpStatusCode
import io.ktor.http.content.TextContent
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long
import kotlin.test.AfterTest
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertTrue
import kotlin.time.Clock
import kotlin.time.Duration.Companion.days
import kotlin.time.Duration.Companion.hours
import kotlin.time.Instant

/** The usage counts as Umami gets them: in batches, with the device's id and versions, kept while offline, dropped when turned off. */
class UmamiAnalyticsTest {
    private val store = MapSettings()
    private val settings = SettingsRepositoryImpl(MapSettings())
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Unconfined)
    private val sent = mutableListOf<JsonArray>()
    private val agents = mutableListOf<String?>()
    private var online = true
    private var now = Instant.fromEpochSeconds(1_800_000_000)
    private val build = AppBuild()

    private val clock = object : Clock {
        override fun now() = this@UmamiAnalyticsTest.now
    }

    private fun analytics() = UmamiAnalytics(
        HttpClient(MockEngine { request ->
            if (!online) return@MockEngine respondError(HttpStatusCode.ServiceUnavailable)
            assertEquals("https://stats.example/api/batch", request.url.toString())
            agents += request.headers["User-Agent"]
            sent += Json.parseToJsonElement((request.body as TextContent).text).jsonArray
            respondOk()
        }),
        "https://stats.example", "site-1", build,
        { version -> AnalyticsClient("desktop-linux", "Mozilla/5.0 (X11; Linux x86_64) Idiomiko/$version", "1440x900") },
        store, settings, learning = { "pt" }, scope = scope, clock = clock, flushEvery = 24.hours,
    )

    @AfterTest
    fun stop() = scope.cancel()

    private val JsonObject.payload get() = getValue("payload").jsonObject
    private fun JsonObject.text(key: String) = payload[key]?.jsonPrimitive?.content

    @Test
    fun screensAndEventsGoInOneBatchAfterTheVisitIsNamed() = runBlocking {
        build.version = "0.18.0"
        val analytics = analytics()
        analytics.screen("/books")
        analytics.event("book_added", mapOf("from" to "own", "pages" to 3))
        analytics.flush()

        val batch = sent.single().map { it.jsonObject }
        assertEquals(listOf("identify", "event", "event"), batch.map { it.getValue("type").jsonPrimitive.content })
        val (identify, screen, event) = batch
        assertEquals(mapOf("version" to "0.18.0", "platform" to "desktop-linux", "learning" to "pt"), identify.payload.getValue("data").jsonObject.mapValues { it.value.jsonPrimitive.content })
        assertEquals("/books", screen.text("url"))
        assertNull(screen.text("name"))
        assertEquals("book_added", event.text("name"))
        assertEquals("/books", event.text("url"))
        assertEquals("3", event.payload.getValue("data").jsonObject.getValue("pages").jsonPrimitive.content)
        batch.forEach {
            assertEquals("site-1", it.text("website"))
            assertEquals(UmamiAnalytics.HOSTNAME, it.text("hostname"))
            assertEquals("1440x900", it.text("screen"))
            assertEquals(now.epochSeconds, it.payload.getValue("timestamp").jsonPrimitive.long)
        }
        assertEquals(1, batch.map { it.text("id") }.toSet().size, "one id for the device")
        assertEquals("Mozilla/5.0 (X11; Linux x86_64) Idiomiko/0.18.0", agents.single())

        analytics.screen("/news")
        analytics.flush()
        assertEquals(listOf("event"), sent[1].map { it.jsonObject.getValue("type").jsonPrimitive.content }, "the visit is named again only when something in it changed")
        assertEquals(batch.first().text("id"), sent[1].first().jsonObject.text("id"))
    }

    @Test
    fun offlineTheCountsWaitAndOldOnesAreDropped() = runBlocking {
        val analytics = analytics()
        online = false
        analytics.screen("/books")
        analytics.flush()
        now += 8.days
        analytics.screen("/read")
        analytics.flush()
        assertTrue(sent.isEmpty())

        online = true
        analytics.flush()
        val urls = sent.single().map { it.jsonObject }.filter { it.getValue("type").jsonPrimitive.content == "event" }.map { it.text("url") }
        assertEquals(listOf("/read"), urls, "a week-old screen is not sent")

        sent.clear()
        analytics.flush()
        assertTrue(sent.isEmpty(), "what was sent is not sent again")
    }

    @Test
    fun whatWaitsSurvivesARestart() = runBlocking {
        online = false
        analytics().screen("/books")
        online = true
        analytics().flush()
        assertTrue(sent.single().any { it.jsonObject.text("url") == "/books" })
    }

    @Test
    fun turningTheCountsOffDropsWhatWaitsAndForgetsTheId() = runBlocking {
        online = false
        val analytics = analytics()
        analytics.screen("/books")
        analytics.flush()
        assertNotNull(store.getStringOrNull("analytics_id"))

        settings.update { it.copy(shareUsageStatistics = false) }
        withTimeout(5_000) { while (store.getStringOrNull("analytics_id") != null) delay(10) }
        analytics.screen("/news")
        online = true
        analytics.flush()
        assertTrue(sent.isEmpty())

        settings.update { it.copy(shareUsageStatistics = true) }
        analytics.screen("/read")
        analytics.flush()
        assertEquals(listOf("/read"), sent.single().map { it.jsonObject }.filter { it.getValue("type").jsonPrimitive.content == "event" }.map { it.text("url") })
    }
}
