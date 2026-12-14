package com.idiomiko.core.ui.theme

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.colorspace.ColorSpaces
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.graphics.luminance
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.atan2
import kotlin.math.cos
import kotlin.math.hypot
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin

/**
 * The floors a theme keeps so its text, panels and word statuses read. An editor scheme's own
 * colours stay where they pass and move only as far as they must where they do not.
 */
internal object Readability {
    /** Body text on the page: above the usual 7:1, so a highlight under it can stand clear of the page. */
    const val TEXT = 9f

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
    const val STATUS_HUE_GAP = 45f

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

    /** How far a highlight is lifted off a dark page, or sunk below a light one, in Oklab lightness. */
    private const val DARK_HIGHLIGHT_LIFT = 0.16f
    private const val LIGHT_HIGHLIGHT_SINK = 0.11f

    /**
     * [highlight] made clear: its hue (or [hueOf]'s) kept, at least [minChroma] of colour (as far as
     * sRGB allows), lifted off a dark [page] or sunk below a light one, then brought back toward the
     * page only as far as [text] needs to read on it.
     */
    fun vivid(highlight: Color, page: Color, text: Color, dark: Boolean, minChroma: Float, hueOf: Color = highlight): Color {
        val lab = highlight.convert(ColorSpaces.Oklab)
        val hue = hueOf.convert(ColorSpaces.Oklab).let { atan2(it.blue, it.green) }
        val pageLightness = page.convert(ColorSpaces.Oklab).red
        var chroma = max(hypot(lab.green, lab.blue), minChroma)
        var lightness = if (dark) max(lab.red, pageLightness + DARK_HIGHLIGHT_LIFT) else min(lab.red, pageLightness - LIGHT_HIGHLIGHT_SINK)
        var color = highlight
        repeat(250) {
            while (!inGamut(lightness, chroma * cos(hue), chroma * sin(hue)) && chroma > 0.01f) chroma *= 0.97f
            color = Color(lightness.coerceIn(0f, 1f), chroma * cos(hue), chroma * sin(hue), lab.alpha, ColorSpaces.Oklab).convert(ColorSpaces.Srgb)
            if (contrast(text, color) >= HIGHLIGHT_TEXT) return color
            lightness += if (dark) -0.004f else 0.004f
        }
        return color
    }

    /** Whether an Oklab colour falls inside sRGB, so it shows as it is and is not clipped. */
    private fun inGamut(l: Float, a: Float, b: Float): Boolean {
        val lc = (l + 0.3963377774f * a + 0.2158037573f * b).let { it * it * it }
        val mc = (l - 0.1055613458f * a - 0.0638541728f * b).let { it * it * it }
        val sc = (l - 0.0894841775f * a - 1.2914855480f * b).let { it * it * it }
        val red = 4.0767416621f * lc - 3.3077115913f * mc + 0.2309699292f * sc
        val green = -1.2684380046f * lc + 2.6097574011f * mc - 0.3413193965f * sc
        val blue = -0.0041960863f * lc - 0.7034186147f * mc + 1.7076147010f * sc
        return listOf(red, green, blue).all { it in -0.001f..1.001f }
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
