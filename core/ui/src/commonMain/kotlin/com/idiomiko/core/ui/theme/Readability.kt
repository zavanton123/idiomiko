package com.idiomiko.core.ui.theme

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.colorspace.ColorSpaces
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.graphics.luminance
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.hypot
import kotlin.math.min

/**
 * The floors a theme keeps so its text, panels and word statuses read. An editor scheme's own
 * colours stay where they pass and move only as far as they must where they do not.
 */
internal object Readability {
    /** Body text on the page. */
    const val TEXT = 7f

    /** Hints and labels on the page. */
    const val HINT = 4.5f

    /** Links, and the accent on buttons, on the page. */
    const val LINK = 4.5f

    /** Text on a word's status highlight. */
    const val HIGHLIGHT_TEXT = 4.5f

    /** Panel borders against the page, where they are all that marks a panel off. */
    const val DARK_BORDER = 1.3f
    const val LIGHT_BORDER = 1.2f

    /** How far apart in hue, in degrees, learning and known words keep. */
    const val STATUS_HUE_GAP = 40f

    /** Below this chroma a colour is a grey, whose hue says nothing. */
    private const val GREY_CHROMA = 0.02f

    fun contrast(a: Color, b: Color): Float {
        val (light, dark) = listOf(a.luminance(), b.luminance()).sortedDescending()
        return (light + 0.05f) / (dark + 0.05f)
    }

    /** [color] moved toward white on a dark page, black on a light one, until it reaches [target] on [page]. */
    fun reach(color: Color, page: Color, target: Float): Color {
        if (contrast(color, page) >= target) return color
        val toward = if (page.luminance() < 0.5f) Color.White else Color.Black
        return (1..100).asSequence().map { lerp(color, toward, it / 100f) }.firstOrNull { contrast(it, page) >= target } ?: toward
    }

    /** [highlight] darkened on a dark theme, lightened on a light one, its hue kept, until [text] reads on it. */
    fun under(text: Color, highlight: Color, dark: Boolean): Color {
        if (contrast(text, highlight) >= HIGHLIGHT_TEXT) return highlight
        val lab = highlight.convert(ColorSpaces.Oklab)
        var lightness = lab.red
        var shaded = highlight
        repeat(80) {
            lightness = if (dark) lightness * 0.985f else min(1f, lightness + 0.006f)
            shaded = Color(lightness, lab.green, lab.blue, lab.alpha, ColorSpaces.Oklab).convert(ColorSpaces.Srgb)
            if (contrast(text, shaded) >= HIGHLIGHT_TEXT) return shaded
        }
        return shaded
    }

    /** The difference in hue of two colours, or 180 when either is a grey. */
    fun hueGap(a: Color, b: Color): Float {
        val (x, y) = a.convert(ColorSpaces.Oklab) to b.convert(ColorSpaces.Oklab)
        if (hypot(x.green, x.blue) < GREY_CHROMA || hypot(y.green, y.blue) < GREY_CHROMA) return 180f
        val degrees = abs(atan2(x.blue, x.green) - atan2(y.blue, y.green)) * 180f / PI.toFloat() % 360f
        return min(degrees, 360f - degrees)
    }

    /** The grey of [color]'s lightness. */
    fun neutral(color: Color): Color {
        val lab = color.convert(ColorSpaces.Oklab)
        return Color(lab.red, 0f, 0f, lab.alpha, ColorSpaces.Oklab).convert(ColorSpaces.Srgb)
    }
}
