package com.idiomiko.core.data

import app.cash.sqldelight.driver.jdbc.sqlite.JdbcSqliteDriver
import com.idiomiko.core.data.coursepack.CoursePackFiles
import com.idiomiko.core.data.coursepack.PicturePackRepository
import com.idiomiko.core.data.dictionary.DictionaryDownloader
import com.idiomiko.core.domain.courses.PictureService
import io.ktor.client.HttpClient
import io.ktor.client.engine.mock.MockEngine
import io.ktor.client.engine.mock.respond
import io.ktor.client.engine.mock.respondError
import io.ktor.http.HttpStatusCode
import kotlinx.coroutines.test.runTest
import java.io.ByteArrayOutputStream
import java.io.File
import java.nio.file.Files
import java.util.zip.GZIPOutputStream
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** A language's picture pack is downloaded, kept with the course packs, and read for its courses' and lessons' photos. */
class PicturePackTest {
    private val photo = byteArrayOf(82, 73, 70, 70, 1, 2, 3)

    /** Builds a gzip-compressed pack the way tools/build_pictures.py lays it out. */
    private fun buildPack(): ByteArray {
        val file = File.createTempFile("idiomiko-pictures-src", ".sqlite").also { it.delete() }
        val driver = JdbcSqliteDriver("jdbc:sqlite:${file.absolutePath}")
        listOf(
            "CREATE TABLE meta (key TEXT NOT NULL PRIMARY KEY, value TEXT NOT NULL)",
            "CREATE TABLE pictures (scene TEXT NOT NULL PRIMARY KEY, image BLOB NOT NULL, title TEXT NOT NULL, author TEXT NOT NULL, license TEXT NOT NULL, license_url TEXT NOT NULL, source_url TEXT NOT NULL)",
            "CREATE TABLE picture_items (item_id TEXT NOT NULL PRIMARY KEY, scene TEXT NOT NULL)",
            "INSERT INTO meta VALUES ('format', '2'), ('kind', 'pictures'), ('language', 'pt')",
            "INSERT INTO picture_items VALUES ('pt-mini-0100', 'family-at-home'), ('pt-mini-0100-01', 'family-at-home')",
            "PRAGMA user_version = 2",
        ).forEach { driver.execute(null, it, 0) }
        driver.execute(null, "INSERT INTO pictures VALUES ('family-at-home', ?, 'A family', 'Ana', 'CC BY 2.0', 'https://creativecommons.org/licenses/by/2.0/', 'https://example/family')", 1) { bindBytes(0, photo) }
        driver.close()
        val packed = ByteArrayOutputStream()
        GZIPOutputStream(packed).use { it.write(file.readBytes()) }
        file.delete()
        return packed.toByteArray()
    }

    private fun service(body: ByteArray?, directory: File): PictureService {
        val client = HttpClient(MockEngine { if (body == null) respondError(HttpStatusCode.NotFound) else respond(body) })
        return PictureService(PicturePackRepository(CoursePackFiles(DictionaryDownloader(client), directory)))
    }

    @Test
    fun aDownloadedPackGivesTheCoursesAndLessonsTheirPhotos() = runTest {
        val directory = Files.createTempDirectory("idiomiko-pictures").toFile()
        val pictures = service(buildPack(), directory)
        assertNull(pictures.picture("pt-mini-0100-01"))

        pictures.ensureInstalled("pt")
        val picture = pictures.picture("pt-mini-0100-01")!!
        assertEquals("family-at-home", picture.scene)
        assertContentEquals(photo, picture.bytes)
        assertEquals("family-at-home", pictures.picture("pt-mini-0100")?.scene, "the course shows the same scene")
        assertNull(pictures.picture("pt-mini-0100-02"))
        assertEquals(listOf("A family by Ana, CC BY 2.0"), pictures.credits().map { "${it.title} by ${it.author}, ${it.license}" })

        pictures.remove("pt")
        assertNull(pictures.picture("pt-mini-0100-01"))
        assertTrue(directory.listFiles().orEmpty().none { it.name.startsWith("pictures-pt.sqlite") }, "the file is deleted")
    }

    @Test
    fun aFailedDownloadLeavesThePicturesOut() = runTest {
        val pictures = service(null, Files.createTempDirectory("idiomiko-pictures").toFile())
        pictures.ensureInstalled("pt")
        assertNull(pictures.picture("pt-mini-0100-01"))
        assertEquals(emptyList(), pictures.credits())
    }

    /** PICTURE_PACK names a pack built by tools/build_pictures.py, to check the real file reads as the app expects. */
    @Test
    fun aBuiltPackReads() = runTest {
        val path = System.getenv("PICTURE_PACK") ?: return@runTest
        val pictures = service(File(path).readBytes(), Files.createTempDirectory("idiomiko-pictures").toFile())
        pictures.ensureInstalled("pt")
        val picture = pictures.picture("pt-mini-0100-01")!!
        println("pt-mini-0100-01 -> ${picture.scene}, ${picture.bytes.size} bytes; ${pictures.credits().size} credits")
        assertTrue(picture.bytes.size > 1000)
    }
}
