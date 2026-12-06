package com.idiomiko.core.domain.courses

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

/**
 * The photos of one language's courses and lessons: a gzip-compressed SQLite file written by
 * tools/build_pictures.py. Each course and lesson id points at a scene, and each scene has one small
 * photo, shared by every lesson about it. Pictures are looked up by id, so courses installed before
 * the pictures existed get them too.
 */
data class PicturePack(
    val id: String,
    /** ISO 639-1 code of the language whose courses the pictures are for. */
    val languageCode: String,
    val url: String,
    val downloadSize: Long,
    /** Goes up when the pack is rebuilt, so devices with the earlier one download it again. */
    val version: Int = 1,
) {
    /** The name it is kept under on the device; each version has its own. */
    val fileId: String get() = if (version == 1) id else "$id-v$version"

    /** The same pack's earlier versions, to delete once this one is here. */
    val earlier: List<PicturePack> get() = (1 until version).map { copy(version = it) }
}

/** The picture packs the app knows how to download, one per language that has them. */
object PicturePacks {
    private const val BASE_URL = "https://github.com/zavanton123/idiomiko/releases/download/courses-v1"

    val all: List<PicturePack> = listOf(
        PicturePack("pictures-pt", "pt", "$BASE_URL/pictures-pt-v2.sqlite.gzip", downloadSize = 7893173, version = 2),
    )

    fun forLanguage(code: String): PicturePack? = all.firstOrNull { it.languageCode == code }
}

/** Who took a photo and under which licence, for the credits. */
data class PictureCredit(
    val title: String,
    val author: String,
    val license: String,
    val licenseUrl: String,
    val sourceUrl: String,
)

/** A course's or lesson's photo: [scene] names it, as photos are shared between lessons. */
class Picture(val scene: String, val bytes: ByteArray)

/** A pack's photos by scene, and the scene of each course and lesson id. */
class PictureSet(val scenes: Map<String, String>, val images: Map<String, ByteArray>)

/** Keeps downloaded picture packs on the device and reads them. */
interface PictureStore {
    suspend fun installedSize(pack: PicturePack): Long?
    suspend fun install(pack: PicturePack, onProgress: (Float?) -> Unit)
    suspend fun remove(pack: PicturePack)
    /** The pack's photos and which one each course and lesson id shows, read at once. */
    suspend fun read(pack: PicturePack): PictureSet?
    suspend fun credits(pack: PicturePack): List<PictureCredit>
}

/**
 * The courses' and lessons' photos. A language's pack is downloaded with its course pack, and for
 * courses already installed when the app starts; a failed download only leaves the pictures out.
 */
class PictureService(private val store: PictureStore) {
    // A pack is a few megabytes, read once: opening it for each picture would cost more, the web app's most.
    private val sets = mutableMapOf<String, PictureSet>()
    private val lock = Mutex()
    private val _version = MutableStateFlow(0)

    /** Goes up each time a pack is installed or removed, so pictures shown are looked up again. */
    val version: StateFlow<Int> = _version.asStateFlow()

    /** The photo of the course or lesson with [itemId], or null when it has none on this device. */
    suspend fun picture(itemId: String): Picture? {
        for (pack in PicturePacks.all) {
            val set = setOf(pack)
            val scene = set.scenes[itemId] ?: continue
            return set.images[scene]?.let { Picture(scene, it) }
        }
        return null
    }

    /** Downloads the pictures of the language with [languageCode], unless there are none or they are here. */
    suspend fun ensureInstalled(languageCode: String) {
        val pack = PicturePacks.forLanguage(languageCode) ?: return
        try {
            if (store.installedSize(pack) != null) return
            store.install(pack) {}
            pack.earlier.forEach { store.remove(it) }
            lock.withLock { sets.remove(pack.id) }
            _version.update { it + 1 }
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            // Without the pack the courses show their topic icons; the next start tries again.
        }
    }

    suspend fun remove(languageCode: String) {
        val pack = PicturePacks.forLanguage(languageCode) ?: return
        (pack.earlier + pack).forEach { store.remove(it) }
        lock.withLock { sets.remove(pack.id) }
        _version.update { it + 1 }
    }

    /** The credits of every photo on this device, one per photo, by title. */
    suspend fun credits(): List<PictureCredit> =
        PicturePacks.all.filter { store.installedSize(it) != null }.flatMap { store.credits(it) }.distinctBy { it.sourceUrl }.sortedBy { it.title.lowercase() }

    private suspend fun setOf(pack: PicturePack): PictureSet = lock.withLock {
        sets.getOrPut(pack.id) { (if (store.installedSize(pack) != null) store.read(pack) else null) ?: EMPTY }
    }

    private companion object {
        val EMPTY = PictureSet(emptyMap(), emptyMap())
    }
}
