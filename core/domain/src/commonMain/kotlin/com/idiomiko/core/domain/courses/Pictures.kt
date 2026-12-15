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
        PicturePack("pictures-af", "af", "$BASE_URL/pictures-af.sqlite.gzip", downloadSize = 5745359),
        PicturePack("pictures-am", "am", "$BASE_URL/pictures-am.sqlite.gzip", downloadSize = 3681377),
        PicturePack("pictures-apc", "apc", "$BASE_URL/pictures-apc.sqlite.gzip", downloadSize = 3499699),
        PicturePack("pictures-ar", "ar", "$BASE_URL/pictures-ar.sqlite.gzip", downloadSize = 6379934),
        PicturePack("pictures-arz", "arz", "$BASE_URL/pictures-arz.sqlite.gzip", downloadSize = 1449967),
        PicturePack("pictures-az", "az", "$BASE_URL/pictures-az.sqlite.gzip", downloadSize = 6073583),
        PicturePack("pictures-be", "be", "$BASE_URL/pictures-be.sqlite.gzip", downloadSize = 6049575),
        PicturePack("pictures-bg", "bg", "$BASE_URL/pictures-bg.sqlite.gzip", downloadSize = 6066995),
        PicturePack("pictures-bn", "bn", "$BASE_URL/pictures-bn.sqlite.gzip", downloadSize = 5990614),
        PicturePack("pictures-br", "br", "$BASE_URL/pictures-br.sqlite.gzip", downloadSize = 6052915),
        PicturePack("pictures-bs", "bs", "$BASE_URL/pictures-bs.sqlite.gzip", downloadSize = 6397861),
        PicturePack("pictures-ca", "ca", "$BASE_URL/pictures-ca.sqlite.gzip", downloadSize = 6459081),
        PicturePack("pictures-cs", "cs", "$BASE_URL/pictures-cs.sqlite.gzip", downloadSize = 6315786),
        PicturePack("pictures-cy", "cy", "$BASE_URL/pictures-cy.sqlite.gzip", downloadSize = 6448920),
        PicturePack("pictures-da", "da", "$BASE_URL/pictures-da.sqlite.gzip", downloadSize = 6433906),
        PicturePack("pictures-de", "de", "$BASE_URL/pictures-de.sqlite.gzip", downloadSize = 6691382),
        PicturePack("pictures-el", "el", "$BASE_URL/pictures-el.sqlite.gzip", downloadSize = 6640725),
        PicturePack("pictures-en", "en", "$BASE_URL/pictures-en.sqlite.gzip", downloadSize = 6880222),
        PicturePack("pictures-eo", "eo", "$BASE_URL/pictures-eo.sqlite.gzip", downloadSize = 6316401),
        PicturePack("pictures-es", "es", "$BASE_URL/pictures-es.sqlite.gzip", downloadSize = 6797848),
        PicturePack("pictures-et", "et", "$BASE_URL/pictures-et.sqlite.gzip", downloadSize = 5988172),
        PicturePack("pictures-eu", "eu", "$BASE_URL/pictures-eu.sqlite.gzip", downloadSize = 6399114),
        PicturePack("pictures-fa", "fa", "$BASE_URL/pictures-fa.sqlite.gzip", downloadSize = 6234947),
        PicturePack("pictures-fi", "fi", "$BASE_URL/pictures-fi.sqlite.gzip", downloadSize = 5948759),
        PicturePack("pictures-fr", "fr", "$BASE_URL/pictures-fr.sqlite.gzip", downloadSize = 6458401),
        PicturePack("pictures-ga", "ga", "$BASE_URL/pictures-ga.sqlite.gzip", downloadSize = 6547855),
        PicturePack("pictures-gd", "gd", "$BASE_URL/pictures-gd.sqlite.gzip", downloadSize = 5631722),
        PicturePack("pictures-gl", "gl", "$BASE_URL/pictures-gl.sqlite.gzip", downloadSize = 6636071),
        PicturePack("pictures-grc", "grc", "$BASE_URL/pictures-grc.sqlite.gzip", downloadSize = 4269914),
        PicturePack("pictures-gu", "gu", "$BASE_URL/pictures-gu.sqlite.gzip", downloadSize = 5983208),
        PicturePack("pictures-gv", "gv", "$BASE_URL/pictures-gv.sqlite.gzip", downloadSize = 5493822),
        PicturePack("pictures-ha", "ha", "$BASE_URL/pictures-ha.sqlite.gzip", downloadSize = 4213899),
        PicturePack("pictures-haw", "haw", "$BASE_URL/pictures-haw.sqlite.gzip", downloadSize = 2719835),
        PicturePack("pictures-he", "he", "$BASE_URL/pictures-he.sqlite.gzip", downloadSize = 6407357),
        PicturePack("pictures-hi", "hi", "$BASE_URL/pictures-hi.sqlite.gzip", downloadSize = 6387445),
        PicturePack("pictures-hr", "hr", "$BASE_URL/pictures-hr.sqlite.gzip", downloadSize = 6281965),
        PicturePack("pictures-hu", "hu", "$BASE_URL/pictures-hu.sqlite.gzip", downloadSize = 6380041),
        PicturePack("pictures-hy", "hy", "$BASE_URL/pictures-hy.sqlite.gzip", downloadSize = 6461820),
        PicturePack("pictures-id", "id", "$BASE_URL/pictures-id.sqlite.gzip", downloadSize = 6768356),
        PicturePack("pictures-is", "is", "$BASE_URL/pictures-is.sqlite.gzip", downloadSize = 6100288),
        PicturePack("pictures-it", "it", "$BASE_URL/pictures-it.sqlite.gzip", downloadSize = 6445446),
        PicturePack("pictures-ja", "ja", "$BASE_URL/pictures-ja.sqlite.gzip", downloadSize = 6296279),
        PicturePack("pictures-ka", "ka", "$BASE_URL/pictures-ka.sqlite.gzip", downloadSize = 6278406),
        PicturePack("pictures-kk", "kk", "$BASE_URL/pictures-kk.sqlite.gzip", downloadSize = 5294668),
        PicturePack("pictures-km", "km", "$BASE_URL/pictures-km.sqlite.gzip", downloadSize = 5358884),
        PicturePack("pictures-kn", "kn", "$BASE_URL/pictures-kn.sqlite.gzip", downloadSize = 6160095),
        PicturePack("pictures-ko", "ko", "$BASE_URL/pictures-ko.sqlite.gzip", downloadSize = 6245037),
        PicturePack("pictures-kw", "kw", "$BASE_URL/pictures-kw.sqlite.gzip", downloadSize = 5405873),
        PicturePack("pictures-la", "la", "$BASE_URL/pictures-la.sqlite.gzip", downloadSize = 6238942),
        PicturePack("pictures-lo", "lo", "$BASE_URL/pictures-lo.sqlite.gzip", downloadSize = 4734264),
        PicturePack("pictures-lt", "lt", "$BASE_URL/pictures-lt.sqlite.gzip", downloadSize = 6292807),
        PicturePack("pictures-lv", "lv", "$BASE_URL/pictures-lv.sqlite.gzip", downloadSize = 5814834),
        PicturePack("pictures-mk", "mk", "$BASE_URL/pictures-mk.sqlite.gzip", downloadSize = 6190785),
        PicturePack("pictures-mn", "mn", "$BASE_URL/pictures-mn.sqlite.gzip", downloadSize = 4204408),
        PicturePack("pictures-mr", "mr", "$BASE_URL/pictures-mr.sqlite.gzip", downloadSize = 6838675),
        PicturePack("pictures-ms", "ms", "$BASE_URL/pictures-ms.sqlite.gzip", downloadSize = 6092676),
        PicturePack("pictures-mt", "mt", "$BASE_URL/pictures-mt.sqlite.gzip", downloadSize = 5893434),
        PicturePack("pictures-my", "my", "$BASE_URL/pictures-my.sqlite.gzip", downloadSize = 5534366),
        PicturePack("pictures-ne", "ne", "$BASE_URL/pictures-ne.sqlite.gzip", downloadSize = 4908147),
        PicturePack("pictures-nl", "nl", "$BASE_URL/pictures-nl.sqlite.gzip", downloadSize = 6537557),
        PicturePack("pictures-no", "no", "$BASE_URL/pictures-no.sqlite.gzip", downloadSize = 6299593),
        PicturePack("pictures-pa", "pa", "$BASE_URL/pictures-pa.sqlite.gzip", downloadSize = 5129055),
        PicturePack("pictures-pl", "pl", "$BASE_URL/pictures-pl.sqlite.gzip", downloadSize = 6420739),
        PicturePack("pictures-ps", "ps", "$BASE_URL/pictures-ps.sqlite.gzip", downloadSize = 4255304),
        PicturePack("pictures-pt", "pt", "$BASE_URL/pictures-pt-v2.sqlite.gzip", downloadSize = 7893173, version = 2),
        PicturePack("pictures-ro", "ro", "$BASE_URL/pictures-ro.sqlite.gzip", downloadSize = 5953111),
        PicturePack("pictures-ru", "ru", "$BASE_URL/pictures-ru.sqlite.gzip", downloadSize = 6291903),
        PicturePack("pictures-si", "si", "$BASE_URL/pictures-si.sqlite.gzip", downloadSize = 6284379),
        PicturePack("pictures-sk", "sk", "$BASE_URL/pictures-sk.sqlite.gzip", downloadSize = 5894370),
        PicturePack("pictures-sl", "sl", "$BASE_URL/pictures-sl.sqlite.gzip", downloadSize = 6155646),
        PicturePack("pictures-so", "so", "$BASE_URL/pictures-so.sqlite.gzip", downloadSize = 1957769),
        PicturePack("pictures-sq", "sq", "$BASE_URL/pictures-sq.sqlite.gzip", downloadSize = 5190586),
        PicturePack("pictures-sr", "sr", "$BASE_URL/pictures-sr.sqlite.gzip", downloadSize = 6149845),
        PicturePack("pictures-sv", "sv", "$BASE_URL/pictures-sv.sqlite.gzip", downloadSize = 6205962),
        PicturePack("pictures-sw", "sw", "$BASE_URL/pictures-sw.sqlite.gzip", downloadSize = 5274662),
        PicturePack("pictures-ta", "ta", "$BASE_URL/pictures-ta.sqlite.gzip", downloadSize = 5257853),
        PicturePack("pictures-te", "te", "$BASE_URL/pictures-te.sqlite.gzip", downloadSize = 5749742),
        PicturePack("pictures-th", "th", "$BASE_URL/pictures-th.sqlite.gzip", downloadSize = 6143517),
        PicturePack("pictures-tl", "tl", "$BASE_URL/pictures-tl.sqlite.gzip", downloadSize = 6318917),
        PicturePack("pictures-tok", "tok", "$BASE_URL/pictures-tok.sqlite.gzip", downloadSize = 500305),
        PicturePack("pictures-tr", "tr", "$BASE_URL/pictures-tr.sqlite.gzip", downloadSize = 6504962),
        PicturePack("pictures-uk", "uk", "$BASE_URL/pictures-uk.sqlite.gzip", downloadSize = 6346474),
        PicturePack("pictures-ur", "ur", "$BASE_URL/pictures-ur.sqlite.gzip", downloadSize = 5488118),
        PicturePack("pictures-uz", "uz", "$BASE_URL/pictures-uz.sqlite.gzip", downloadSize = 5978242),
        PicturePack("pictures-vi", "vi", "$BASE_URL/pictures-vi.sqlite.gzip", downloadSize = 5819451),
        PicturePack("pictures-yi", "yi", "$BASE_URL/pictures-yi.sqlite.gzip", downloadSize = 5097367),
        PicturePack("pictures-yo", "yo", "$BASE_URL/pictures-yo.sqlite.gzip", downloadSize = 3780960),
        PicturePack("pictures-yue", "yue", "$BASE_URL/pictures-yue.sqlite.gzip", downloadSize = 6317127),
        PicturePack("pictures-zh", "zh", "$BASE_URL/pictures-zh.sqlite.gzip", downloadSize = 6131540),
        PicturePack("pictures-zu", "zu", "$BASE_URL/pictures-zu.sqlite.gzip", downloadSize = 3423586),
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
    /** One download or removal at a time: the app's start and a course pack just installed may ask for the same pack. */
    private val changing = Mutex()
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
            changing.withLock {
                if (store.installedSize(pack) != null) return
                store.install(pack) {}
                pack.earlier.forEach { store.remove(it) }
                lock.withLock { sets.remove(pack.id) }
            }
            _version.update { it + 1 }
        } catch (e: CancellationException) {
            throw e
        } catch (_: Exception) {
            // Without the pack the courses show their topic icons; the next start tries again.
        }
    }

    suspend fun remove(languageCode: String) {
        val pack = PicturePacks.forLanguage(languageCode) ?: return
        changing.withLock {
            (pack.earlier + pack).forEach { store.remove(it) }
            lock.withLock { sets.remove(pack.id) }
        }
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
