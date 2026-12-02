package com.idiomiko.core.ui.navigation

import androidx.compose.runtime.staticCompositionLocalOf
import com.idiomiko.core.domain.analytics.Analytics
import com.idiomiko.core.domain.analytics.NoAnalytics

/** The anonymous usage counts, for screens to report a tab or panel opened inside them; nothing in tests. */
val LocalAnalytics = staticCompositionLocalOf<Analytics> { NoAnalytics }

/**
 * A destination's path for the usage counts: its route's name without the arguments, in lower case with
 * dashes ("com.idiomiko.core.ui.navigation.Route.BookPages/{bookId}" → "/book-pages"), so no id is ever sent.
 */
fun analyticsPath(route: String): String {
    val name = route.substringBefore('/').substringBefore('?').substringBefore('{').substringAfterLast('.')
    return "/" + name.replace(Regex("([a-z0-9])([A-Z])"), "$1-$2").lowercase()
}
