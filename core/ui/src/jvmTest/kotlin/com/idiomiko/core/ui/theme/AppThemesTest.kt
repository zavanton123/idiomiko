package com.idiomiko.core.ui.theme

import com.idiomiko.core.domain.settings.UserSettings
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue
import androidx.compose.ui.graphics.luminance

/** GitHub Light is the theme the app starts in, first in the list; the old default stays as Classic. */
class AppThemesTest {

    @Test
    fun gitHubLightIsTheDefaultAndFirst() {
        assertEquals("github_light", AppThemes.default.id)
        assertEquals(AppThemes.default, AppThemes.all.first())
        assertEquals(AppThemes.default, AppThemes.byId(UserSettings.DEFAULT_THEME))
        assertEquals(1, AppThemes.all.count { it.id == "github_light" }, "listed once")
    }

    @Test
    fun theOldDefaultMovesToGitHubLightAndStaysAsClassic() {
        assertEquals(AppThemes.default, AppThemes.byId("default"), "those who never chose a theme get the new default")
        assertEquals("Classic", AppThemes.byId("classic").englishLabel)
        assertEquals(AppThemes.classic, AppThemes.all[1])
    }

    @Test
    fun gitHubLightChecksInABrighterGreen() {
        assertTrue(AppThemes.default.checkAccent.luminance() > AppAccents.green.luminance())
        assertEquals(AppAccents.green, AppThemes.classic.checkAccent, "the other themes keep the app's own")
    }

    /** Solarized's own body grey was the dimmest text of all the dark themes. */
    @Test
    fun solarizedDarkTextAndLinksReadOnItsPage() {
        val theme = AppThemes.byId("solarized_dark")
        val page = theme.colorScheme.background
        assertTrue(contrast(theme.colorScheme.onBackground, page) >= 7f, "body text")
        assertTrue(contrast(theme.colorScheme.onSurfaceVariant, page) >= 4.5f, "hints")
        assertTrue(contrast(theme.colorScheme.primary, page) >= 4.5f, "links")
        assertTrue(contrast(theme.colorScheme.onBackground, theme.colorScheme.onSurfaceVariant) >= 1.5f, "text stands apart from hints")
    }

    private fun contrast(a: androidx.compose.ui.graphics.Color, b: androidx.compose.ui.graphics.Color): Float {
        val (light, dark) = listOf(a.luminance(), b.luminance()).sortedDescending()
        return (light + 0.05f) / (dark + 0.05f)
    }
}
