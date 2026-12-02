package com.idiomiko.core.data.analytics

import platform.UIKit.UIDevice
import platform.UIKit.UIUserInterfaceIdiomPad

internal actual fun analyticsClient(version: String): AnalyticsClient {
    val device = UIDevice.currentDevice
    val system = device.systemVersion.replace('.', '_')
    val model = if (device.userInterfaceIdiom == UIUserInterfaceIdiomPad) "iPad; CPU OS $system like Mac OS X" else "iPhone; CPU iPhone OS $system like Mac OS X"
    // The screen is left to the system named in the agent: UIKit's screen is not to be read off the main thread.
    return AnalyticsClient(platform = "ios", userAgent = "Mozilla/5.0 ($model) Idiomiko/$version Mobile", screen = null)
}
