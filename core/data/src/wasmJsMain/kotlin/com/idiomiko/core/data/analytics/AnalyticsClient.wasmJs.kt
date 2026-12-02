package com.idiomiko.core.data.analytics

import kotlinx.browser.window

// The browser sends its own agent, which Umami reads the system from; a page may not set another.
internal actual fun analyticsClient(version: String): AnalyticsClient =
    AnalyticsClient(platform = "web", userAgent = null, screen = "${window.screen.width}x${window.screen.height}")
