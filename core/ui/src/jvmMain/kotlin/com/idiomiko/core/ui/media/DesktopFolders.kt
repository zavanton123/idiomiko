package com.idiomiko.core.ui.media

import java.io.File
import java.nio.file.Files
import java.nio.file.LinkOption
import java.nio.file.attribute.PosixFileAttributeView
import java.nio.file.attribute.PosixFilePermissions

/** Folders of this user's own, for what Chromium keeps; Linux's temporary folder is the shared /tmp. */
internal object DesktopFolders {
    private val OWNER_ONLY = PosixFilePermissions.fromString("rwx------")

    /** The app's folder in the desktop's per-user cache. */
    fun cache(): File {
        val home = System.getProperty("user.home")
        val os = System.getProperty("os.name").lowercase()
        return when {
            os.contains("mac") -> File(home, "Library/Caches/Idiomiko")
            os.contains("win") -> File(System.getenv("LOCALAPPDATA") ?: File(home, "AppData/Local").path, "Idiomiko/Cache")
            else -> File(System.getenv("XDG_CACHE_HOME")?.takeIf { it.isNotBlank() } ?: "$home/.cache", "idiomiko")
        }
    }

    /**
     * [dir] created for this user alone, or, when it is there already, checked to be a folder (not a
     * link) of this user's and closed to others. Where files have no POSIX permissions (Windows) it is only created.
     */
    fun privateFolder(dir: File): File {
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
