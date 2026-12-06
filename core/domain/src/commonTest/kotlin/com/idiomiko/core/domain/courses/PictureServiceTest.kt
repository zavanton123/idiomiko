package com.idiomiko.core.domain.courses

import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertContentEquals
import kotlin.test.assertEquals
import kotlin.test.assertNull

class PictureServiceTest {
    private class FakeStore(var failing: Boolean = false) : PictureStore {
        val installed = mutableSetOf<String>()
        var downloads = 0
        var reads = 0
        override suspend fun installedSize(pack: PicturePack): Long? = if (pack.fileId in installed) 1_000 else null
        override suspend fun install(pack: PicturePack, onProgress: (Float?) -> Unit) {
            downloads++
            if (failing) error("offline")
            installed += pack.fileId
        }
        override suspend fun remove(pack: PicturePack) { installed -= pack.fileId }
        override suspend fun read(pack: PicturePack): PictureSet {
            reads++
            return PictureSet(mapOf("pt-mini-0100" to "home", "pt-mini-0100-01" to "home", "pt-mini-0100-02" to "cat"), mapOf("home" to byteArrayOf(1), "cat" to byteArrayOf(2)))
        }
        override suspend fun credits(pack: PicturePack) = listOf(PictureCredit("Cat", "Ana", "CC BY 2.0", "", "https://example/cat"))
    }

    @Test
    fun aLessonShowsItsScenesPhotoOnceThePackIsHere() = runTest {
        val store = FakeStore()
        val pictures = PictureService(store)
        assertNull(pictures.picture("pt-mini-0100-02"), "no pack yet")

        pictures.ensureInstalled("pt")
        assertEquals(1, pictures.version.value, "pictures shown are looked up again")
        val cat = pictures.picture("pt-mini-0100-02")!!
        assertEquals("cat", cat.scene)
        assertContentEquals(byteArrayOf(2), cat.bytes)
        assertEquals("home", pictures.picture("pt-mini-0100-01")?.scene, "a course and its lesson can share a scene")
        assertNull(pictures.picture("pt-mini-0100-03"), "a lesson without a scene has no picture")
        assertEquals(1, store.reads, "the pack is read once")

        pictures.ensureInstalled("pt")
        assertEquals(1, store.downloads, "a pack already here is not downloaded again")
        pictures.ensureInstalled("xx")
        assertEquals(1, store.downloads, "a language without pictures downloads nothing")
        assertEquals(listOf("Cat"), pictures.credits().map { it.title })

        pictures.remove("pt")
        assertNull(pictures.picture("pt-mini-0100-02"))
    }

    @Test
    fun aRebuiltPackReplacesTheEarlierOne() = runTest {
        val store = FakeStore()
        val pack = PicturePacks.forLanguage("pt")!!
        store.installed += pack.earlier.map { it.fileId }
        PictureService(store).ensureInstalled("pt")
        assertEquals(setOf(pack.fileId), store.installed.toSet(), "the earlier versions are deleted once the new one is here")
    }

        @Test
    fun aFailedDownloadOnlyLeavesThePicturesOut() = runTest {
        val pictures = PictureService(FakeStore(failing = true))
        pictures.ensureInstalled("pt")
        assertNull(pictures.picture("pt-mini-0100-02"))
        assertEquals(0, pictures.version.value)
    }
}
