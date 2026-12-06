package com.idiomiko.core.data.coursepack

import app.cash.sqldelight.async.coroutines.awaitAsList
import co.touchlab.kermit.Logger
import kotlinx.coroutines.Dispatchers
import com.idiomiko.core.domain.courses.CoursePack
import com.idiomiko.core.domain.courses.PictureCredit
import com.idiomiko.core.domain.courses.PictureSet
import com.idiomiko.core.domain.courses.PicturePack
import com.idiomiko.core.domain.courses.PictureStore
import kotlinx.coroutines.withContext

/**
 * Picture packs are kept and opened as course packs are, in the same folder and at the same format:
 * their file is a course pack's database with only the picture tables filled.
 */
class PicturePackRepository(private val files: CoursePackFiles) : PictureStore {
    override suspend fun installedSize(pack: PicturePack): Long? = files.installedSize(pack.asFile())

    override suspend fun install(pack: PicturePack, onProgress: (Float?) -> Unit) = files.install(pack.asFile(), onProgress)

    override suspend fun remove(pack: PicturePack) = files.remove(pack.asFile())

    override suspend fun read(pack: PicturePack): PictureSet? = withPack(pack) { db ->
        PictureSet(
            scenes = db.picturePackQueries.selectPictureItems().awaitAsList().associate { it.item_id to it.scene },
            images = db.picturePackQueries.selectPictureImages().awaitAsList().associate { it.scene to it.image },
        )
    }

    override suspend fun credits(pack: PicturePack): List<PictureCredit> = withPack(pack) { db ->
        db.picturePackQueries.selectPictureCredits().awaitAsList().map { PictureCredit(it.title, it.author, it.license, it.license_url, it.source_url) }
    }.orEmpty()

    private fun PicturePack.asFile() = CoursePack(fileId, languageCode, title = id, summary = "", url = url, downloadSize = downloadSize)

    // Its own file, read off the database's single thread, which the app's own queries would wait behind.
    private suspend fun <T> withPack(pack: PicturePack, block: suspend (CoursePackDatabase) -> T): T? = withContext(Dispatchers.Default) {
        val driver = try {
            files.openDriver(pack.asFile())
        } catch (e: Exception) {
            Logger.w(e) { "Could not open picture pack ${pack.id}" }
            null
        } ?: return@withContext null
        try {
            block(CoursePackDatabase(driver))
        } catch (e: Exception) {
            Logger.w(e) { "Picture pack ${pack.id} is not readable" }
            null
        } finally {
            driver.close()
        }
    }
}
