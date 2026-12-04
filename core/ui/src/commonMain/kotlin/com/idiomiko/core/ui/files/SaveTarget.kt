package com.idiomiko.core.ui.files

import com.idiomiko.core.domain.export.ByteSink

/** A file being saved as it is made: written piece by piece, then closed, or thrown away when the making stops. */
interface SaveTarget : ByteSink {
    /** Ends the file. In the browser this is when the download starts. */
    suspend fun close()

    /** Stops writing and removes what was written. */
    suspend fun discard()
}

/**
 * Asks where to save a file, as [saveBinaryFile] does, but before its bytes exist, so that it can be written as it is
 * made; null when the user chose no place. In the browser nothing is asked: the file downloads once closed.
 */
expect suspend fun openSaveTarget(baseName: String, extension: String): SaveTarget?
