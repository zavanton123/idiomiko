package com.idiomiko.core.data.dictionary

import app.cash.sqldelight.db.SqlDriver
import app.cash.sqldelight.driver.worker.WebWorkerDriver
import com.idiomiko.core.domain.dictionary.DictionaryPack
import com.idiomiko.core.domain.dictionary.DictionaryPackStore
import kotlinx.coroutines.await
import org.w3c.dom.Worker
import kotlin.io.encoding.Base64
import kotlin.js.Promise

/** Packs keep their GitHub address as their key; the browser may not read GitHub's release downloads, so they come from the web app's mirror. */
internal fun cacheInstall(url: String): Promise<JsAny?> = cacheInstallFrom(url, mirrored(url))

private const val RELEASES = "https://github.com/zavanton123/idiomiko/releases/download/"
private const val MIRROR = "https://app.idiomiko.com/packs/"

internal fun mirrored(url: String): String = if (url.startsWith(RELEASES)) MIRROR + url.removePrefix(RELEASES) else url

private fun cacheInstallFrom(url: String, source: String): Promise<JsAny?> = js(
    """caches.open('idiomiko-dictionaries').then(function (cache) {
        return fetch(source).then(function (response) {
            if (!response.ok) throw new Error('Server answered ' + response.status);
            return cache.put(url, response);
        });
    }).then(function () { return null; })""",
)

internal fun cacheSize(url: String): Promise<JsAny?> = js(
    """caches.open('idiomiko-dictionaries').then(function (cache) { return cache.match(url); })
        .then(function (response) { return response ? response.blob().then(function (blob) { return blob.size; }) : null; })""",
)

internal fun cacheRemove(url: String): Promise<JsAny?> = js(
    """caches.open('idiomiko-dictionaries').then(function (cache) { return cache.delete(url); }).then(function () { return null; })""",
)

internal fun loadMessage(url: String): JsAny = js("({ action: 'load', url: url })")

/** Stores the base64 SQLite file under [url], gzip-compressed as the downloaded packs are, for the worker to open. */
internal fun cachePut(url: String, base64: String): Promise<JsAny?> = js(
    """(function () {
        var binary = atob(base64);
        var bytes = new Uint8Array(binary.length);
        for (var i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
        var packed = new Response(new Blob([bytes]).stream().pipeThrough(new CompressionStream('gzip')));
        return caches.open('idiomiko-dictionaries').then(function (cache) { return cache.put(url, packed); }).then(function () { return null; });
    })()""",
)

/**
 * Browsers have no file system, so packs live in the Cache API under their download URL and
 * are inflated into a sql.js worker (served by the web app as dictionary.worker.js) when opened.
 */
actual class DictionaryPackStorage : DictionaryPackStore {
    actual override suspend fun installedSize(pack: DictionaryPack): Long? =
        (cacheSize(pack.url).await<JsAny?>() as? JsNumber)?.toDouble()?.toLong()

    actual override suspend fun install(pack: DictionaryPack, onProgress: (Float?) -> Unit) {
        onProgress(null)
        cacheInstall(pack.url).await<JsAny?>()
    }

    actual override suspend fun installFile(pack: DictionaryPack, sqlite: ByteArray) {
        cachePut(pack.url, Base64.encode(sqlite)).await<JsAny?>()
    }

    actual override suspend fun remove(pack: DictionaryPack) {
        cacheRemove(pack.url).await<JsAny?>()
    }

    actual suspend fun openDriver(pack: DictionaryPack): SqlDriver? {
        if (installedSize(pack) == null) return null
        val worker = Worker("dictionary.worker.js")
        worker.postMessage(loadMessage(pack.url))
        return WebWorkerDriver(worker)
    }
}
