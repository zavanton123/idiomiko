package com.idiomiko.core.ui.components

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.GenericShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.idiomiko.core.domain.language.LanguageCodes
import com.idiomiko.core.ui.theme.AppShapes
import org.jetbrains.compose.resources.DrawableResource
import org.jetbrains.compose.resources.painterResource
import idiomiko.core.ui.generated.resources.Res
import idiomiko.core.ui.generated.resources.flag_af
import idiomiko.core.ui.generated.resources.flag_al
import idiomiko.core.ui.generated.resources.flag_am
import idiomiko.core.ui.generated.resources.flag_az
import idiomiko.core.ui.generated.resources.flag_ba
import idiomiko.core.ui.generated.resources.flag_bd
import idiomiko.core.ui.generated.resources.flag_bg
import idiomiko.core.ui.generated.resources.flag_br
import idiomiko.core.ui.generated.resources.flag_by
import idiomiko.core.ui.generated.resources.flag_cn
import idiomiko.core.ui.generated.resources.flag_cz
import idiomiko.core.ui.generated.resources.flag_de
import idiomiko.core.ui.generated.resources.flag_dk
import idiomiko.core.ui.generated.resources.flag_ee
import idiomiko.core.ui.generated.resources.flag_eg
import idiomiko.core.ui.generated.resources.flag_es
import idiomiko.core.ui.generated.resources.flag_es_ct
import idiomiko.core.ui.generated.resources.flag_es_ga
import idiomiko.core.ui.generated.resources.flag_es_pv
import idiomiko.core.ui.generated.resources.flag_et
import idiomiko.core.ui.generated.resources.flag_fi
import idiomiko.core.ui.generated.resources.flag_fo
import idiomiko.core.ui.generated.resources.flag_fr
import idiomiko.core.ui.generated.resources.flag_gb
import idiomiko.core.ui.generated.resources.flag_gb_sct
import idiomiko.core.ui.generated.resources.flag_gb_wls
import idiomiko.core.ui.generated.resources.flag_ge
import idiomiko.core.ui.generated.resources.flag_gr
import idiomiko.core.ui.generated.resources.flag_hk
import idiomiko.core.ui.generated.resources.flag_hr
import idiomiko.core.ui.generated.resources.flag_hu
import idiomiko.core.ui.generated.resources.flag_id
import idiomiko.core.ui.generated.resources.flag_ie
import idiomiko.core.ui.generated.resources.flag_il
import idiomiko.core.ui.generated.resources.flag_im
import idiomiko.core.ui.generated.resources.flag_in
import idiomiko.core.ui.generated.resources.flag_ir
import idiomiko.core.ui.generated.resources.flag_is
import idiomiko.core.ui.generated.resources.flag_it
import idiomiko.core.ui.generated.resources.flag_jp
import idiomiko.core.ui.generated.resources.flag_ke
import idiomiko.core.ui.generated.resources.flag_kh
import idiomiko.core.ui.generated.resources.flag_kr
import idiomiko.core.ui.generated.resources.flag_kz
import idiomiko.core.ui.generated.resources.flag_lb
import idiomiko.core.ui.generated.resources.flag_la
import idiomiko.core.ui.generated.resources.flag_lk
import idiomiko.core.ui.generated.resources.flag_lt
import idiomiko.core.ui.generated.resources.flag_lv
import idiomiko.core.ui.generated.resources.flag_mk
import idiomiko.core.ui.generated.resources.flag_mm
import idiomiko.core.ui.generated.resources.flag_mn
import idiomiko.core.ui.generated.resources.flag_mt
import idiomiko.core.ui.generated.resources.flag_mx
import idiomiko.core.ui.generated.resources.flag_my
import idiomiko.core.ui.generated.resources.flag_ne
import idiomiko.core.ui.generated.resources.flag_ng
import idiomiko.core.ui.generated.resources.flag_ng
import idiomiko.core.ui.generated.resources.flag_nl
import idiomiko.core.ui.generated.resources.flag_no
import idiomiko.core.ui.generated.resources.flag_np
import idiomiko.core.ui.generated.resources.flag_ph
import idiomiko.core.ui.generated.resources.flag_pk
import idiomiko.core.ui.generated.resources.flag_pl
import idiomiko.core.ui.generated.resources.flag_pt
import idiomiko.core.ui.generated.resources.flag_ro
import idiomiko.core.ui.generated.resources.flag_rs
import idiomiko.core.ui.generated.resources.flag_ru
import idiomiko.core.ui.generated.resources.flag_sa
import idiomiko.core.ui.generated.resources.flag_se
import idiomiko.core.ui.generated.resources.flag_si
import idiomiko.core.ui.generated.resources.flag_so
import idiomiko.core.ui.generated.resources.flag_sk
import idiomiko.core.ui.generated.resources.flag_sy
import idiomiko.core.ui.generated.resources.flag_th
import idiomiko.core.ui.generated.resources.flag_tr
import idiomiko.core.ui.generated.resources.flag_tz
import idiomiko.core.ui.generated.resources.flag_ua
import idiomiko.core.ui.generated.resources.flag_us
import idiomiko.core.ui.generated.resources.flag_uz
import idiomiko.core.ui.generated.resources.flag_va
import idiomiko.core.ui.generated.resources.flag_vn
import idiomiko.core.ui.generated.resources.flag_za

/**
 * The flag shown for a language: the country most associated with it, a region where the
 * language is that region's own (Catalonia, Galicia, the Basque Country, Wales), or the Vatican
 * for Latin. A language with two major countries (English, Portuguese, Spanish, Arabic, Swahili)
 * shows both, split along the diagonal, the first above it. Languages of no country (Esperanto, Toki
 * Pona, Gothic, Tibetan) have none. The flags
 * are PNGs rendered from flag-icons (MIT, licence in composeResources/files/licenses).
 */
private val flags: Map<String, List<DrawableResource>> by lazy {
    mapOf(
        "af" to listOf(Res.drawable.flag_za),
        "ain" to listOf(Res.drawable.flag_jp),
        "sq" to listOf(Res.drawable.flag_al),
        "am" to listOf(Res.drawable.flag_et),
        "ar" to listOf(Res.drawable.flag_sa, Res.drawable.flag_eg),
        "hy" to listOf(Res.drawable.flag_am),
        "az" to listOf(Res.drawable.flag_az),
        "eu" to listOf(Res.drawable.flag_es_pv),
        "be" to listOf(Res.drawable.flag_by),
        "bn" to listOf(Res.drawable.flag_bd),
        "bs" to listOf(Res.drawable.flag_ba),
        "br" to listOf(Res.drawable.flag_fr),
        "bg" to listOf(Res.drawable.flag_bg),
        "ca" to listOf(Res.drawable.flag_es_ct),
        "ceb" to listOf(Res.drawable.flag_ph),
        "zh" to listOf(Res.drawable.flag_cn),
        "hr" to listOf(Res.drawable.flag_hr),
        "cs" to listOf(Res.drawable.flag_cz),
        "da" to listOf(Res.drawable.flag_dk),
        "nl" to listOf(Res.drawable.flag_nl),
        "en" to listOf(Res.drawable.flag_us, Res.drawable.flag_gb),
        "et" to listOf(Res.drawable.flag_ee),
        "fo" to listOf(Res.drawable.flag_fo),
        "fa" to listOf(Res.drawable.flag_ir),
        "fi" to listOf(Res.drawable.flag_fi),
        "fr" to listOf(Res.drawable.flag_fr),
        "gl" to listOf(Res.drawable.flag_es_ga),
        "ka" to listOf(Res.drawable.flag_ge),
        "de" to listOf(Res.drawable.flag_de),
        "el" to listOf(Res.drawable.flag_gr),
        "he" to listOf(Res.drawable.flag_il),
        "hi" to listOf(Res.drawable.flag_in),
        "mr" to listOf(Res.drawable.flag_in),
        "hu" to listOf(Res.drawable.flag_hu),
        "is" to listOf(Res.drawable.flag_is),
        "id" to listOf(Res.drawable.flag_id),
        "it" to listOf(Res.drawable.flag_it),
        "ja" to listOf(Res.drawable.flag_jp),
        "kk" to listOf(Res.drawable.flag_kz),
        "km" to listOf(Res.drawable.flag_kh),
        "ko" to listOf(Res.drawable.flag_kr),
        "la" to listOf(Res.drawable.flag_va),
        "lv" to listOf(Res.drawable.flag_lv),
        "lt" to listOf(Res.drawable.flag_lt),
        "mk" to listOf(Res.drawable.flag_mk),
        "my" to listOf(Res.drawable.flag_mm),
        "ms" to listOf(Res.drawable.flag_my),
        "nah" to listOf(Res.drawable.flag_mx),
        "nv" to listOf(Res.drawable.flag_us),
        "ne" to listOf(Res.drawable.flag_np),
        "no" to listOf(Res.drawable.flag_no),
        "ryu" to listOf(Res.drawable.flag_jp),
        "pl" to listOf(Res.drawable.flag_pl),
        "ps" to listOf(Res.drawable.flag_af, Res.drawable.flag_pk),
        "pt" to listOf(Res.drawable.flag_pt, Res.drawable.flag_br),
        "pa" to listOf(Res.drawable.flag_in),
        "ro" to listOf(Res.drawable.flag_ro),
        "ru" to listOf(Res.drawable.flag_ru),
        "sa" to listOf(Res.drawable.flag_in),
        "sr" to listOf(Res.drawable.flag_rs),
        "sk" to listOf(Res.drawable.flag_sk),
        "sl" to listOf(Res.drawable.flag_si),
        "si" to listOf(Res.drawable.flag_lk),
        "so" to listOf(Res.drawable.flag_so),
        "es" to listOf(Res.drawable.flag_es, Res.drawable.flag_mx),
        "sw" to listOf(Res.drawable.flag_tz, Res.drawable.flag_ke),
        "sv" to listOf(Res.drawable.flag_se),
        "th" to listOf(Res.drawable.flag_th),
        "tr" to listOf(Res.drawable.flag_tr),
        "uk" to listOf(Res.drawable.flag_ua),
        "ur" to listOf(Res.drawable.flag_pk),
        "zu" to listOf(Res.drawable.flag_za),
        "uz" to listOf(Res.drawable.flag_uz),
        "yo" to listOf(Res.drawable.flag_ng),
        "vi" to listOf(Res.drawable.flag_vn),
        "cy" to listOf(Res.drawable.flag_gb_wls),
        "ga" to listOf(Res.drawable.flag_ie),
        "grc" to listOf(Res.drawable.flag_gr),
        "kw" to listOf(Res.drawable.flag_gb),
        "arz" to listOf(Res.drawable.flag_eg),
        "apc" to listOf(Res.drawable.flag_sy, Res.drawable.flag_lb),
        "haw" to listOf(Res.drawable.flag_us),
        "ha" to listOf(Res.drawable.flag_ng, Res.drawable.flag_ne),
        "kn" to listOf(Res.drawable.flag_in),
        "ta" to listOf(Res.drawable.flag_in),
        "te" to listOf(Res.drawable.flag_in),
        "gu" to listOf(Res.drawable.flag_in),
        "lo" to listOf(Res.drawable.flag_la),
        "mt" to listOf(Res.drawable.flag_mt),
        "gv" to listOf(Res.drawable.flag_im),
        "mn" to listOf(Res.drawable.flag_mn),
        "sga" to listOf(Res.drawable.flag_ie),
        "gd" to listOf(Res.drawable.flag_gb_sct),
        "tl" to listOf(Res.drawable.flag_ph),
        "yue" to listOf(Res.drawable.flag_hk),
    )
}

/** The language's flag at [height] (4:3), two flags split along the diagonal, or its letter badge when it has no flag. */
@Composable
fun LanguageFlag(languageName: String, height: Dp, modifier: Modifier = Modifier) {
    // Chinese offered in each script has China's flag either way.
    val found = (if (languageName in chineseScripts) "zh" else LanguageCodes.codeFor(languageName))?.let { flags[it] }
    val width = height * 4 / 3
    if (found == null) {
        // As wide as a flag, so names beside it line up with the others.
        Box(modifier.size(width = width, height = height), contentAlignment = Alignment.Center) { LanguageCodeBadge(languageName, height) }
        return
    }
    val shape = AppShapes.tiny
    // A hairline keeps white edges (Japan, Poland) visible against light backgrounds.
    Box(modifier.size(width = width, height = height).clip(shape).border(0.5.dp, MaterialTheme.colorScheme.outlineVariant, shape)) {
        Image(painterResource(found[0]), contentDescription = null, contentScale = ContentScale.Crop, modifier = Modifier.matchParentSize())
        found.getOrNull(1)?.let { second ->
            Image(painterResource(second), contentDescription = null, contentScale = ContentScale.Crop, modifier = Modifier.matchParentSize().clip(LowerRightTriangle))
            // A thin light line marks where one flag ends and the other begins.
            Canvas(Modifier.matchParentSize()) {
                drawLine(Color.White.copy(alpha = 0.9f), Offset(size.width, 0f), Offset(0f, size.height), strokeWidth = 1.2.dp.toPx())
            }
        }
    }
}

private val chineseScripts = setOf("Chinese (Simplified)", "Chinese (Traditional)")

/** The half below the diagonal from the top-right corner to the bottom-left one. */
private val LowerRightTriangle = GenericShape { size, _ ->
    moveTo(size.width, 0f)
    lineTo(size.width, size.height)
    lineTo(0f, size.height)
    close()
}
