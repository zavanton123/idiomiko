package com.idiomiko.core.ui.components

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
import com.idiomiko.core.domain.courses.PictureService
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
        value = pictures.picture(itemId)?.let { DecodedPictures.decode(itemId, it.scene, it.bytes) }
    }
    return picture
}

/** The photo of the course or lesson with [itemId], cut to fill [modifier]'s size, or [fallback] while it has none. */
@Composable
fun ItemPicture(itemId: String, modifier: Modifier, shape: Shape = AppShapes.panel, fallback: @Composable () -> Unit = {}) {
    val picture = rememberPicture(itemId)
    if (picture != null) Image(picture, contentDescription = null, modifier = modifier.clip(shape), contentScale = ContentScale.Crop) else fallback()
}

/**
 * Photos decoded once for each scene, as lessons share them, and the latest scene each id showed, so a
 * list scrolled back shows its pictures at once. Only the most recent are kept.
 */
private object DecodedPictures {
    private const val KEPT = 96
    private val byScene = LinkedHashMap<String, ImageBitmap>()
    private val sceneOf = HashMap<String, String>()

    fun cached(itemId: String): ImageBitmap? = sceneOf[itemId]?.let { byScene[it] }

    fun decode(itemId: String, scene: String, bytes: ByteArray): ImageBitmap? {
        sceneOf[itemId] = scene
        byScene.remove(scene)?.let { byScene[scene] = it; return it }
        val bitmap = runCatching { bytes.decodeToImageBitmap() }.getOrNull() ?: return null
        byScene[scene] = bitmap
        if (byScene.size > KEPT) byScene.remove(byScene.keys.first())
        return bitmap
    }
}
