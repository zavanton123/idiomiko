package com.idiomiko.core.ui.files

import io.github.vinceglb.filekit.FileKit
import io.github.vinceglb.filekit.delete
import io.github.vinceglb.filekit.dialogs.openFileSaver
import io.github.vinceglb.filekit.sink
import kotlinx.io.Buffer

actual suspend fun openSaveTarget(baseName: String, extension: String): SaveTarget? {
    val file = FileKit.openFileSaver(suggestedName = baseName, defaultExtension = extension) ?: return null
    val sink = file.sink(append = false)
    return object : SaveTarget {
        private val buffer = Buffer()
        private var closed = false

        override fun write(bytes: ByteArray, offset: Int, length: Int) {
            buffer.write(bytes, offset, offset + length)
            sink.write(buffer, buffer.size)
        }

        override suspend fun close() {
            if (closed) return
            closed = true
            sink.flush()
            sink.close()
        }

        override suspend fun discard() {
            if (!closed) {
                closed = true
                runCatching { sink.close() }
            }
            runCatching { file.delete(mustExist = false) }
        }
    }
}
