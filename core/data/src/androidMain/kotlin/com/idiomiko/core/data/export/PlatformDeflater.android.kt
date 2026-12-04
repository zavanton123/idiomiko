package com.idiomiko.core.data.export

import com.idiomiko.core.domain.export.Deflater
import java.io.ByteArrayOutputStream

internal actual fun platformDeflater(): Deflater = Deflater { data ->
    val deflater = java.util.zip.Deflater(java.util.zip.Deflater.DEFAULT_COMPRESSION, true)
    try {
        deflater.setInput(data)
        deflater.finish()
        val out = ByteArrayOutputStream(maxOf(64, data.size / 2))
        val buffer = ByteArray(64 * 1024)
        while (!deflater.finished()) out.write(buffer, 0, deflater.deflate(buffer))
        out.toByteArray()
    } finally {
        deflater.end()
    }
}
