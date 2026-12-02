package com.idiomiko.core.data.settings

import java.io.File
import java.nio.file.Files
import java.nio.file.attribute.PosixFilePermissions
import kotlin.test.AfterTest
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

/** Without libsecret the secrets are files in the data folder that only this user can open. */
class LinuxSecretStoreTest {
    private val root: File = Files.createTempDirectory("idiomiko-secure").toFile()
    private val dir = File(root, "secure")
    private val store = LinuxSecretStore(dir = dir, secretTool = false)
    private val posix = !System.getProperty("os.name").lowercase().contains("win")

    @AfterTest
    fun cleanUp() {
        root.deleteRecursively()
    }

    private fun permissions(file: File) = PosixFilePermissions.toString(Files.getPosixFilePermissions(file.toPath()))

    @Test
    fun aKeyWithAnAddressInItIsKeptInAFileOfItsOwn() {
        val key = "account.https://idiomiko.com.refresh"
        store.put(key, "token")
        assertEquals("token", store.get(key))
        assertEquals(listOf("account.https%3A%2F%2Fidiomiko.com.refresh"), dir.list()!!.toList())
        store.remove(key)
        assertNull(store.get(key))
    }

    @Test
    fun theFolderAndTheFilesAreClosedToOtherUsers() {
        if (!posix) return
        dir.mkdirs()
        Files.setPosixFilePermissions(dir.toPath(), PosixFilePermissions.fromString("rwxr-xr-x"))
        store.put("google_translate_api_key", "secret")
        assertEquals("rwx------", permissions(dir))
        assertEquals("rw-------", permissions(File(dir, "google_translate_api_key")))
    }

    @Test
    fun aValueAnEarlierVersionWroteIsStillRead() {
        File(dir.apply { mkdirs() }, "google_translate_api_key").writeText("old")
        assertEquals("old", store.get("google_translate_api_key"))
        store.put("google_translate_api_key", "new")
        assertEquals("new", store.get("google_translate_api_key"))
        assertEquals(listOf("google_translate_api_key"), dir.list()!!.toList())
    }

    @Test
    fun aKeyNeverNamesAFileOutsideTheFolder() {
        assertEquals(dir, store.file("../secrets").parentFile)
        assertEquals(dir, store.file("..").parentFile)
        assertEquals("%2E%2E", store.file("..").name)
    }
}
