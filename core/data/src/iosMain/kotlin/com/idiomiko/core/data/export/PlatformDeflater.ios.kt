package com.idiomiko.core.data.export

import com.idiomiko.core.domain.export.Deflater
import kotlinx.cinterop.ExperimentalForeignApi
import kotlinx.cinterop.addressOf
import kotlinx.cinterop.alloc
import kotlinx.cinterop.memScoped
import kotlinx.cinterop.ptr
import kotlinx.cinterop.reinterpret
import kotlinx.cinterop.sizeOf
import kotlinx.cinterop.usePinned
import platform.zlib.Z_DEFAULT_COMPRESSION
import platform.zlib.Z_DEFAULT_STRATEGY
import platform.zlib.Z_DEFLATED
import platform.zlib.Z_FINISH
import platform.zlib.Z_OK
import platform.zlib.Z_STREAM_END
import platform.zlib.ZLIB_VERSION
import platform.zlib.deflate
import platform.zlib.deflateEnd
import platform.zlib.deflateInit2_
import platform.zlib.z_stream

/** zlib with negative window bits: a raw DEFLATE stream, as zip entries hold it. */
@OptIn(ExperimentalForeignApi::class)
internal actual fun platformDeflater(): Deflater = Deflater { data ->
    memScoped {
        val stream = alloc<z_stream>()
        check(deflateInit2_(stream.ptr, Z_DEFAULT_COMPRESSION, Z_DEFLATED, -15, 8, Z_DEFAULT_STRATEGY, ZLIB_VERSION, sizeOf<z_stream>().toInt()) == Z_OK) {
            "zlib could not start deflating"
        }
        val chunks = mutableListOf<ByteArray>()
        try {
            val input = if (data.isEmpty()) ByteArray(1) else data
            input.usePinned { pinnedInput ->
                stream.next_in = pinnedInput.addressOf(0).reinterpret()
                stream.avail_in = data.size.toUInt()
                val buffer = ByteArray(1 shl 16)
                while (true) {
                    val status = buffer.usePinned { pinnedOut ->
                        stream.next_out = pinnedOut.addressOf(0).reinterpret()
                        stream.avail_out = buffer.size.toUInt()
                        deflate(stream.ptr, Z_FINISH)
                    }
                    check(status == Z_OK || status == Z_STREAM_END) { "zlib deflate failed with status $status" }
                    val produced = buffer.size - stream.avail_out.toInt()
                    if (produced > 0) chunks += buffer.copyOf(produced)
                    if (status == Z_STREAM_END) break
                }
            }
        } finally {
            deflateEnd(stream.ptr)
        }
        val output = ByteArray(chunks.sumOf { it.size })
        var offset = 0
        for (chunk in chunks) {
            chunk.copyInto(output, offset)
            offset += chunk.size
        }
        output
    }
}
