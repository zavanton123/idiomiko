package com.idiomiko.core.data.export

import com.idiomiko.core.domain.export.Deflater

/** The platform's raw DEFLATE, for the entries of the zips the app writes. */
internal expect fun platformDeflater(): Deflater
