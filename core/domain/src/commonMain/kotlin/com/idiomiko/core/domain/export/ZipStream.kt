package com.idiomiko.core.domain.export

import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.datetime.LocalDateTime

/** Where a [ZipStream] writes: a file being saved, a download being put together, or an entry of another zip. */
fun interface ByteSink {
    fun write(bytes: ByteArray, offset: Int, length: Int)
}

/** Gathers small writes into larger ones for [out]; [flush] passes on what is left. */
class BufferedByteSink(private val out: ByteSink, size: Int = 1 shl 18) : ByteSink {
    private val buffer = ByteArray(size)
    private var used = 0

    override fun write(bytes: ByteArray, offset: Int, length: Int) {
        if (length >= buffer.size) {
            flush()
            out.write(bytes, offset, length)
            return
        }
        if (used + length > buffer.size) flush()
        bytes.copyInto(buffer, used, offset, offset + length)
        used += length
    }

    fun flush() {
        if (used > 0) out.write(buffer, 0, used)
        used = 0
    }
}

/** Raw DEFLATE (RFC 1951, no header), as zip entries hold it; each platform brings its own. */
fun interface Deflater {
    suspend fun deflate(data: ByteArray): ByteArray
}

/** An archive too big for a zip without ZIP64: over 4 GiB, or more than 65,535 files. */
class ZipTooLargeException(message: String) : Exception(message)

/**
 * Writes a zip archive as its entries come, so that only the list of entries waits in memory for the end. An entry
 * is deflated when [deflater] makes it smaller, and stored otherwise. [entry] writes one whose size is not known
 * beforehand, such as a zip inside the zip, piece by piece. Entry names are UTF-8.
 */
class ZipStream(private val out: ByteSink, modified: LocalDateTime, private val deflater: Deflater? = null) {
    private val time = (modified.hour shl 11) or (modified.minute shl 5) or (modified.second / 2)
    private val date = ((modified.year - 1980).coerceAtLeast(0) shl 9) or ((modified.month.ordinal + 1) shl 5) or modified.day
    private val central = Bytes()
    private var offset = 0L
    private var count = 0
    private var open = false
    private var finished = false

    /** Adds [data] as the entry [name], deflated when that makes it smaller. */
    suspend fun add(name: String, data: ByteArray) {
        check(!open && !finished) { "An entry is still open, or the archive is finished" }
        // A stopped export stops between files.
        currentCoroutineContext().ensureActive()
        val crc = Crc32.of(data)
        val packed = deflater?.deflate(data)?.takeIf { it.size < data.size }
        val method = if (packed != null) DEFLATED else STORED
        val body = packed ?: data
        val nameBytes = name.encodeToByteArray()
        val start = offset
        write(Bytes().int(LOCAL).short(20).short(UTF8).short(method).short(time).short(date).int(crc).int(body.size).int(data.size)
            .short(nameBytes.size).short(0).bytes(nameBytes).toByteArray())
        write(body)
        record(nameBytes, method, UTF8, crc, body.size.toLong(), data.size.toLong(), start)
    }

    /**
     * Opens the entry [name], stored, for its bytes to be written as they come; it is complete once the sink's
     * [EntrySink.close] has run. The sizes and CRC follow its bytes, in a data descriptor.
     */
    fun entry(name: String): EntrySink {
        check(!open && !finished) { "An entry is still open, or the archive is finished" }
        open = true
        val nameBytes = name.encodeToByteArray()
        val start = offset
        write(Bytes().int(LOCAL).short(20).short(UTF8 or DESCRIPTOR).short(STORED).short(time).short(date).int(0).int(0).int(0)
            .short(nameBytes.size).short(0).bytes(nameBytes).toByteArray())
        return EntrySink(nameBytes, start)
    }

    inner class EntrySink internal constructor(private val nameBytes: ByteArray, private val start: Long) : ByteSink {
        private var crc = 0
        private var size = 0L
        private var closed = false

        override fun write(bytes: ByteArray, offset: Int, length: Int) {
            check(!closed) { "The entry is closed" }
            crc = Crc32.update(crc, bytes, offset, length)
            size += length
            this@ZipStream.write(bytes, offset, length)
        }

        fun close() {
            if (closed) return
            closed = true
            if (size > MAX_SIZE) throw ZipTooLargeException("A file of the export is over 4 GiB")
            write32Descriptor()
            record(nameBytes, STORED, UTF8 or DESCRIPTOR, crc, size, size, start)
            open = false
        }

        private fun write32Descriptor() = this@ZipStream.write(Bytes().int(DESCRIPTOR_SIGNATURE).int(crc).int(size.toInt()).int(size.toInt()).toByteArray())
    }

    /** Writes the list of entries that ends the archive. */
    fun finish() {
        check(!open) { "An entry is still open" }
        if (finished) return
        finished = true
        val centralStart = offset
        val list = central.toByteArray()
        write(list)
        write(Bytes().int(END).short(0).short(0).short(count).short(count).int(list.size).int(centralStart.toInt()).short(0).toByteArray())
    }

    private fun record(nameBytes: ByteArray, method: Int, flags: Int, crc: Int, packed: Long, size: Long, start: Long) {
        if (++count > MAX_ENTRIES) throw ZipTooLargeException("The export has more than $MAX_ENTRIES files")
        if (start > MAX_SIZE || packed > MAX_SIZE) throw ZipTooLargeException("The export is over 4 GiB")
        central.int(CENTRAL).short(20).short(20).short(flags).short(method).short(time).short(date).int(crc).int(packed.toInt()).int(size.toInt())
            .short(nameBytes.size).short(0).short(0).short(0).short(0).int(0).int(start.toInt()).bytes(nameBytes)
    }

    private fun write(bytes: ByteArray, from: Int = 0, length: Int = bytes.size) {
        out.write(bytes, from, length)
        offset += length
        if (offset > MAX_SIZE) throw ZipTooLargeException("The export is over 4 GiB")
    }

    /** A growing little-endian byte buffer. */
    private class Bytes {
        private var buffer = ByteArray(64)
        var size = 0
            private set

        fun bytes(data: ByteArray): Bytes {
            if (size + data.size > buffer.size) buffer = buffer.copyOf(maxOf(buffer.size * 2, size + data.size))
            data.copyInto(buffer, size)
            size += data.size
            return this
        }

        fun short(value: Int): Bytes = bytes(byteArrayOf(value.toByte(), (value shr 8).toByte()))

        fun int(value: Int): Bytes = bytes(byteArrayOf(value.toByte(), (value shr 8).toByte(), (value shr 16).toByte(), (value shr 24).toByte()))

        fun toByteArray(): ByteArray = buffer.copyOf(size)
    }

    private companion object {
        const val LOCAL = 0x04034b50
        const val CENTRAL = 0x02014b50
        const val END = 0x06054b50
        const val DESCRIPTOR_SIGNATURE = 0x08074b50
        const val STORED = 0
        const val DEFLATED = 8
        const val UTF8 = 0x0800
        const val DESCRIPTOR = 0x0008
        const val MAX_ENTRIES = 65_535
        const val MAX_SIZE = 0xFFFFFFFFL
    }
}
