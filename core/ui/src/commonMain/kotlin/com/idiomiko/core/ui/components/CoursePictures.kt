package com.idiomiko.core.ui.components

import kotlinx.coroutines.withContext
import kotlinx.coroutines.Dispatchers
import androidx.compose.foundation.Image
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.produceState
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.layout.ContentScale
import com.idiomiko.core.domain.books.BookCovers
import com.idiomiko.core.domain.courses.PictureService
import kotlinx.coroutines.flow.MutableStateFlow
import com.idiomiko.core.ui.theme.AppShapes
import org.jetbrains.compose.resources.decodeToImageBitmap

/** The courses' and lessons' photos; the app provides them, previews and tests go without. */
val LocalPictures = staticCompositionLocalOf<PictureService?> { null }

/** The photo of the course or lesson with [itemId], or null while there is none on this device. */
@Composable
fun rememberPicture(itemId: String): ImageBitmap? {
    val pictures = LocalPictures.current ?: return null
    val version by pictures.version.collectAsState()
    val picture by produceState(DecodedPictures.cached(itemId), itemId, version) {
        val found = pictures.picture(itemId)
        value = when {
            found == null -> null
            else -> DecodedPictures.ofScene(itemId, found.scene)
                // Decoded off the screen's thread, which a list of photos would otherwise hold up; the cache stays on it.
                ?: withContext(Dispatchers.Default) { runCatching { found.bytes.decodeToImageBitmap() }.getOrNull() }
                    ?.also { DecodedPictures.keep(itemId, found.scene, it) }
        }
    }
    return picture
}

/** Books' covers from their libraries; the app provides them, previews and tests go without. */
val LocalBookCovers = staticCompositionLocalOf<BookCovers?> { null }

/** The cover of the book with [bookId] and [sourceUri], or null while it has none on this device. */
@Composable
fun rememberBookCover(bookId: Long, sourceUri: String?): ImageBitmap? {
    val covers = LocalBookCovers.current ?: return null
    // A pack book's photo comes with its language's pictures, which may arrive after the book is shown.
    val version by (LocalPictures.current?.version ?: NO_VERSION).collectAsState()
    val itemId = "book-$bookId"
    val cover by produceState(DecodedPictures.cached(itemId), bookId, sourceUri, version) {
        val found = covers.cover(bookId, sourceUri)
        value = when {
            found == null -> null
            else -> DecodedPictures.ofScene(itemId, found.scene)
                ?: withContext(Dispatchers.Default) { runCatching { found.bytes.decodeToImageBitmap() }.getOrNull() }
                    ?.also { DecodedPictures.keep(itemId, found.scene, it) }
        }
    }
    return cover
}

private val NO_VERSION = MutableStateFlow(0)

/** The picture of the text with [bookId], as a playlist shows it: its lesson's photo or its book's cover; null while it has none. */
@Composable
fun rememberTextPicture(bookId: Long): ImageBitmap? {
    val covers = LocalBookCovers.current ?: return null
    val version by (LocalPictures.current?.version ?: NO_VERSION).collectAsState()
    val itemId = "text-$bookId"
    val picture by produceState(DecodedPictures.cached(itemId), bookId, version) {
        val found = covers.ofText(bookId)
        value = when {
            found == null -> null
            else -> DecodedPictures.ofScene(itemId, found.scene)
                ?: withContext(Dispatchers.Default) { runCatching { found.bytes.decodeToImageBitmap() }.getOrNull() }
                    ?.also { DecodedPictures.keep(itemId, found.scene, it) }
        }
    }
    return picture
}

/** The cover at a catalog's address [url], for a book not in the library yet; null while there is none. */
@Composable
fun rememberCoverAt(url: String?): ImageBitmap? {
    val covers = LocalBookCovers.current ?: return null
    if (url == null) return null
    val cover by produceState(DecodedPictures.cached(url), url) {
        val found = covers.imageAt(url)
        value = when {
            found == null -> null
            else -> DecodedPictures.ofScene(url, found.scene)
                ?: withContext(Dispatchers.Default) { runCatching { found.bytes.decodeToImageBitmap() }.getOrNull() }
                    ?.also { DecodedPictures.keep(url, found.scene, it) }
        }
    }
    return cover
}

/** The photo of the course or lesson with [itemId], cut to fill [modifier]'s size, or [fallback] while it has none. */
@Composable
fun ItemPicture(itemId: String, modifier: Modifier, shape: Shape = AppShapes.panel, fallback: @Composable () -> Unit = {}) {
    val picture = rememberPicture(itemId)
    if (picture != null) Image(picture, contentDescription = null, modifier = modifier.clip(shape), contentScale = ContentScale.Crop) else fallback()
}

/**
 * Photos decoded once for each scene, as lessons share them, and the latest scene each id showed, so a
 * list scrolled back shows its pictures at once. Only the most recent are kept. Used from the screen's thread only.
 */
private object DecodedPictures {
    private const val KEPT = 96
    private val byScene = LinkedHashMap<String, ImageBitmap>()
    private val sceneOf = HashMap<String, String>()

    fun cached(itemId: String): ImageBitmap? = sceneOf[itemId]?.let { byScene[it] }

    /** The scene's photo if it is decoded already, marked as just used. */
    fun ofScene(itemId: String, scene: String): ImageBitmap? {
        sceneOf[itemId] = scene
        return byScene.remove(scene)?.also { byScene[scene] = it }
    }

    fun keep(itemId: String, scene: String, bitmap: ImageBitmap) {
        sceneOf[itemId] = scene
        byScene[scene] = bitmap
        if (byScene.size > KEPT) byScene.remove(byScene.keys.first())
    }
}
