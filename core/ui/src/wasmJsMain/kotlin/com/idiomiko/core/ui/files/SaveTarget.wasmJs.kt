package com.idiomiko.core.ui.files

import kotlin.io.encoding.Base64

/** A new list of pieces of a download, kept by the browser. */
private fun newParts(): JsAny = js("[]")

/** Adds the base64 bytes to [parts] as one piece. */
private fun addPart(parts: JsAny, base64: String): Unit = js(
    """{
        const binary = atob(base64);
        const bytes = new Uint8Array(binary.length);
        for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
        parts.push(bytes);
    }""",
)

/** Downloads the pieces as one file; the browser keeps large ones on disk rather than in the page's memory. */
private fun downloadParts(parts: JsAny, fileName: String): Unit = js(
    """{
        const url = URL.createObjectURL(new Blob(parts, { type: 'application/octet-stream' }));
        const a = document.createElement('a');
        a.href = url;
        a.download = fileName;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        setTimeout(() => URL.revokeObjectURL(url), 60000);
    }""",
)

/** The file is put together by the browser piece by piece, and downloads when closed. */
actual suspend fun openSaveTarget(baseName: String, extension: String): SaveTarget? {
    var parts: JsAny? = newParts()
    return object : SaveTarget {
        override fun write(bytes: ByteArray, offset: Int, length: Int) {
            val into = parts ?: return
            addPart(into, Base64.encode(bytes, offset, offset + length))
        }

        override suspend fun close() {
            val all = parts ?: return
            parts = null
            downloadParts(all, "$baseName.$extension")
        }

        override suspend fun discard() {
            parts = null
        }
    }
}
