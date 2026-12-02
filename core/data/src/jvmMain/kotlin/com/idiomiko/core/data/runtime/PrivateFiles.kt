package com.idiomiko.core.data.runtime

import java.io.File
import java.nio.file.Files
import java.nio.file.LinkOption
import java.nio.file.attribute.PosixFileAttributeView
import java.nio.file.attribute.PosixFilePermissions

/**
 * Files only this user can reach. On Linux the temporary folder is the shared /tmp, where a fixed
 * name can be taken first by another user; Java's temporary folders get a random name and 0700.
 */
internal object PrivateFiles {
    private val OWNER_ONLY = PosixFilePermissions.fromString("rwx------")

    /** A new folder in the temporary one that only this user can open. */
    fun temporaryFolder(prefix: String): File = Files.createTempDirectory(prefix).toFile()

    /** [bytes] as [name] in a new temporary folder of its own, both removed when the app ends. */
    fun temporaryFile(prefix: String, name: String, bytes: ByteArray): File {
        val folder = temporaryFolder(prefix).apply { deleteOnExit() }
        return File(folder, name).apply {
            writeBytes(bytes)
            deleteOnExit()
        }
    }

    /**
     * [dir] created for this user alone, or, when it is there already, checked to be a folder (not a
     * link) of this user's and closed to others. Where files have no POSIX permissions (Windows) it is only created.
     */
    fun folder(dir: File): File {
        val path = dir.toPath()
        if (!Files.exists(path, LinkOption.NOFOLLOW_LINKS)) Files.createDirectories(path)
        val view = Files.getFileAttributeView(path, PosixFileAttributeView::class.java, LinkOption.NOFOLLOW_LINKS) ?: return dir
        val attributes = view.readAttributes()
        check(attributes.isDirectory && !attributes.isSymbolicLink) { "$dir is not a folder" }
        val me = path.fileSystem.userPrincipalLookupService.lookupPrincipalByName(System.getProperty("user.name"))
        check(attributes.owner() == me) { "$dir belongs to another user" }
        if (attributes.permissions() != OWNER_ONLY) view.setPermissions(OWNER_ONLY)
        return dir
    }
}
