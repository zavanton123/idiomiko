package com.idiomiko.core.ui.media

import java.io.File
import java.nio.file.Files
import java.nio.file.attribute.PosixFilePermissions
import kotlin.test.AfterTest
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

/** The folder Chromium keeps its profile in is this user's alone. */
class DesktopFoldersTest {
    private val root: File = Files.createTempDirectory("idiomiko-folders").toFile()
    private val posix = !System.getProperty("os.name").lowercase().contains("win")

    @AfterTest
    fun cleanUp() {
        root.deleteRecursively()
    }

    private fun permissions(file: File) = PosixFilePermissions.toString(Files.getPosixFilePermissions(file.toPath()))

    @Test
    fun aNewFolderIsMadeForThisUserAlone() {
        if (!posix) return
        val dir = DesktopFolders.privateFolder(File(root, "cache/chromium"))
        assertEquals("rwx------", permissions(dir))
    }

    @Test
    fun aFolderOthersCouldWriteToIsClosedToThem() {
        if (!posix) return
        val dir = File(root, "chromium").apply { mkdirs() }
        Files.setPosixFilePermissions(dir.toPath(), PosixFilePermissions.fromString("rwxrwxrwx"))
        DesktopFolders.privateFolder(dir)
        assertEquals("rwx------", permissions(dir))
    }

    @Test
    fun aLinkInThePlaceOfTheFolderIsNotUsed() {
        if (!posix) return
        val elsewhere = File(root, "elsewhere").apply { mkdirs() }
        val link = Files.createSymbolicLink(File(root, "chromium").toPath(), elsewhere.toPath()).toFile()
        assertFailsWith<IllegalStateException> { DesktopFolders.privateFolder(link) }
    }
}
