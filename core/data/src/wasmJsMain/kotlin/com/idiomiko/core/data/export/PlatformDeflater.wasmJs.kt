package com.idiomiko.core.data.export

import com.idiomiko.core.domain.export.Deflater
import kotlinx.coroutines.await
import kotlin.io.encoding.Base64
import kotlin.io.encoding.ExperimentalEncodingApi
import kotlin.js.Promise

/** The base64 bytes deflated by the browser's CompressionStream, as base64. */
private fun deflateRaw(base64: String): Promise<JsAny?> = js(
    """(async () => {
        const binary = atob(base64);
        const bytes = new Uint8Array(binary.length);
        for (let i = 0; i < binary.length; i++) bytes[i] = binary.charCodeAt(i);
        const stream = new Blob([bytes]).stream().pipeThrough(new CompressionStream('deflate-raw'));
        const out = new Uint8Array(await new Response(stream).arrayBuffer());
        let text = '';
        for (let i = 0; i < out.length; i += 0x8000) text += String.fromCharCode.apply(null, out.subarray(i, i + 0x8000));
        return btoa(text);
    })()""",
)

@OptIn(ExperimentalEncodingApi::class)
internal actual fun platformDeflater(): Deflater = Deflater { data ->
    Base64.decode(deflateRaw(Base64.encode(data)).await<JsAny?>().toString())
}
