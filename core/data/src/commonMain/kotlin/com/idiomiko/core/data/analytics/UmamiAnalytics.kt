package com.idiomiko.core.data.analytics

import co.touchlab.kermit.Logger
import com.idiomiko.core.domain.analytics.Analytics
import com.idiomiko.core.domain.analytics.AppBuild
import com.idiomiko.core.domain.settings.SettingsRepository
import com.russhwolf.settings.Settings
import io.ktor.client.HttpClient
import io.ktor.client.request.header
import io.ktor.client.request.post
import io.ktor.client.request.setBody
import io.ktor.http.ContentType
import io.ktor.http.contentType
import io.ktor.http.isSuccess
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.serialization.Serializable
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import kotlin.time.Clock
import kotlin.time.Duration
import kotlin.time.Duration.Companion.days
import kotlin.time.Duration.Companion.seconds
import kotlin.uuid.ExperimentalUuidApi
import kotlin.uuid.Uuid

/**
 * What a device tells the analytics about itself: [platform] ("android", "ios", "desktop-mac", "web"…), a
 * browser-like [userAgent] Umami reads the system from (null in a browser, which sends its own), and the
 * [screen] size in pixels, "1440x900".
 */
data class AnalyticsClient(val platform: String, val userAgent: String?, val screen: String?)

/**
 * Anonymous usage counts sent to Umami at [server] for its website [site]: screens as page views, events by
 * name. They wait on the device and go in one batch every [flushEvery], or as soon as [BATCH] wait, each with
 * the time it happened; offline they keep waiting, up to [MAX_WAITING] of them and [MAX_AGE] old. Each visit
 * names the app's version, the platform and the language being learned (as its ISO code). An id made on the
 * device at random, never the account's, lets visits be told apart; turning the counts off drops what waits
 * and forgets the id.
 */
class UmamiAnalytics(
    private val http: HttpClient,
    private val server: String,
    private val site: String,
    private val build: AppBuild,
    /** This device for the analytics, at an app version. */
    private val clientAt: (String) -> AnalyticsClient,
    private val store: Settings,
    private val settings: SettingsRepository,
    /** The ISO code of the language being learned; null when there is none. */
    private val learning: suspend () -> String?,
    private val scope: CoroutineScope = CoroutineScope(SupervisorJob() + Dispatchers.Default),
    private val clock: Clock = Clock.System,
    private val flushEvery: Duration = 30.seconds,
) : Analytics {
    @Serializable
    private data class Waiting(val url: String, val name: String? = null, val data: JsonObject? = null, val at: Long, val identify: Boolean = false)

    private val lock = Mutex()
    /** One batch at a time: what was sent is dropped from the front of [waiting] once Umami took it. */
    private val sending = Mutex()
    private val waiting = ArrayDeque<Waiting>(load())
    private var path = "/"
    private var identified: String? = null
    private var client: AnalyticsClient? = null
    private var clientVersion: String? = null

    /** This device at the app's version now, made again only when the version is first known. */
    private fun device(): AnalyticsClient {
        val version = build.version
        client?.takeIf { clientVersion == version }?.let { return it }
        return clientAt(version).also { client = it; clientVersion = version }
    }

    private val enabled: Boolean get() = settings.current.shareUsageStatistics

    init {
        scope.launch {
            settings.settings.map { it.shareUsageStatistics }.distinctUntilChanged().collect { on -> if (!on) forget() }
        }
        scope.launch {
            while (true) {
                delay(flushEvery)
                flush()
            }
        }
    }

    override fun screen(path: String) {
        this.path = path
        add(Waiting(url = path, at = now()))
    }

    override fun event(name: String, data: Map<String, Any?>) {
        add(Waiting(url = path, name = name, data = JsonObject(data.mapValues { (_, v) -> json(v) }), at = now()))
    }

    /** Sends what waits now, as one batch; what Umami takes is dropped from the device. */
    suspend fun flush() = sending.withLock {
        if (!enabled) return@withLock
        lock.withLock {
            val oldest = now() - MAX_AGE.inWholeSeconds
            if (waiting.any { it.at < oldest && it.identify }) identified = null
            waiting.removeAll { it.at < oldest }
        }
        identifyIfChanged()
        val batch = lock.withLock { waiting.take(MAX_BATCH) }
        if (batch.isEmpty()) return@withLock
        val id = installId()
        val device = device()
        val body = buildJsonArray {
            batch.forEach { add(message(it, id, device)) }
        }
        val sent = runCatching {
            http.post("$server/api/batch") {
                device.userAgent?.let { header("User-Agent", it) }
                contentType(ContentType.Application.Json)
                setBody(body.toString())
            }.status.isSuccess()
        }.onFailure { Logger.d { "Usage counts not sent yet: ${it.message}" } }.getOrDefault(false)
        if (!sent) return@withLock
        lock.withLock {
            repeat(batch.size) { if (waiting.isNotEmpty()) waiting.removeFirst() }
            save()
        }
    }

    private fun add(item: Waiting) {
        if (!enabled) return
        scope.launch {
            val full = lock.withLock {
                waiting.addLast(item)
                while (waiting.size > MAX_WAITING) {
                    if (waiting.removeFirst().identify) identified = null
                }
                save()
                waiting.size >= BATCH
            }
            if (full) flush()
        }
    }

    /** Names the visit's version, platform and language being learned again when one of them changed. */
    private suspend fun identifyIfChanged() {
        val learned = runCatching { learning() }.getOrNull()
        val version = build.version
        val platform = device().platform
        val key = "$version|$platform|$learned"
        if (key == identified) return
        identified = key
        val data = buildJsonObject {
            put("version", version)
            put("platform", platform)
            put("learning", learned ?: "none")
        }
        lock.withLock {
            waiting.addFirst(Waiting(url = path, data = data, at = now(), identify = true))
            save()
        }
    }

    private fun message(item: Waiting, id: String, client: AnalyticsClient) = buildJsonObject {
        put("type", if (item.identify) "identify" else "event")
        put(
            "payload",
            buildJsonObject {
                put("website", site)
                put("hostname", HOSTNAME)
                put("url", item.url)
                put("language", settings.current.uiLanguage)
                client.screen?.let { put("screen", it) }
                put("id", id)
                put("timestamp", item.at)
                item.name?.let { put("name", it) }
                item.data?.takeIf { it.isNotEmpty() }?.let { put("data", it) }
            },
        )
    }

    @OptIn(ExperimentalUuidApi::class)
    private fun installId(): String = store.getStringOrNull(ID_KEY) ?: Uuid.random().toString().also { store.putString(ID_KEY, it) }

    private suspend fun forget() {
        lock.withLock {
            waiting.clear()
            save()
        }
        store.remove(ID_KEY)
        identified = null
    }

    private fun load(): List<Waiting> = runCatching {
        store.getStringOrNull(QUEUE_KEY)?.let { JSON.decodeFromString(ListSerializer(Waiting.serializer()), it) }
    }.getOrNull().orEmpty()

    private fun save() = store.putString(QUEUE_KEY, JSON.encodeToString(ListSerializer(Waiting.serializer()), waiting.toList()))

    private fun now() = clock.now().epochSeconds

    private fun json(value: Any?): JsonElement = when (value) {
        null -> JsonNull
        is Number -> JsonPrimitive(value)
        is Boolean -> JsonPrimitive(value)
        else -> JsonPrimitive(value.toString())
    }

    companion object {
        /** What the apps call themselves to Umami, as a website its host. */
        const val HOSTNAME = "idiomiko-app"
        const val BATCH = 20
        const val MAX_BATCH = 200
        const val MAX_WAITING = 500
        val MAX_AGE = 7.days
        private const val QUEUE_KEY = "analytics_waiting"
        private const val ID_KEY = "analytics_id"
        private val JSON = Json { ignoreUnknownKeys = true }
    }
}
