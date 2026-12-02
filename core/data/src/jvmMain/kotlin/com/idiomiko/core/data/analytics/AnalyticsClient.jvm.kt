package com.idiomiko.core.data.analytics

import java.awt.GraphicsEnvironment
import java.awt.Toolkit

internal actual fun analyticsClient(version: String): AnalyticsClient {
    val os = System.getProperty("os.name").orEmpty().lowercase()
    val (platform, system) = when {
        "mac" in os -> "desktop-mac" to "Macintosh; Intel Mac OS X 10_15_7"
        "win" in os -> "desktop-windows" to "Windows NT 10.0; Win64; x64"
        else -> "desktop-linux" to "X11; Linux x86_64"
    }
    val screen = if (GraphicsEnvironment.isHeadless()) null else runCatching { Toolkit.getDefaultToolkit().screenSize.let { "${it.width}x${it.height}" } }.getOrNull()
    return AnalyticsClient(platform, "Mozilla/5.0 ($system) Idiomiko/$version", screen)
}
