package com.idiomiko.core.data.analytics

import android.content.res.Resources
import android.os.Build

internal actual fun analyticsClient(version: String): AnalyticsClient {
    val metrics = Resources.getSystem().displayMetrics
    return AnalyticsClient(
        platform = "android",
        userAgent = "Mozilla/5.0 (Linux; Android ${Build.VERSION.RELEASE}; ${Build.MODEL}) Idiomiko/$version Mobile",
        screen = "${metrics.widthPixels}x${metrics.heightPixels}",
    )
}
