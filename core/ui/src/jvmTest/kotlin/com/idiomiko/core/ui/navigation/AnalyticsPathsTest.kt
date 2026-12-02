package com.idiomiko.core.ui.navigation

import kotlin.test.Test
import kotlin.test.assertEquals

/** Screens reach the usage counts by their route's name only: never an id from the route's arguments. */
class AnalyticsPathsTest {
    @Test
    fun aRouteBecomesItsNameInDashes() {
        assertEquals("/settings", analyticsPath("com.idiomiko.core.ui.navigation.Route.Settings"))
        assertEquals("/book-pages", analyticsPath("com.idiomiko.core.ui.navigation.Route.BookPages/{bookId}"))
        assertEquals("/read", analyticsPath("com.idiomiko.core.ui.navigation.Route.Read/{textId}?page={page}"))
        assertEquals("/flashcard-statistics", analyticsPath("com.idiomiko.core.ui.navigation.Route.FlashcardStatistics?language={language}"))
    }
}
