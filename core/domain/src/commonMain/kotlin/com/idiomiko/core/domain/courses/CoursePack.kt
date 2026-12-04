package com.idiomiko.core.domain.courses

import com.idiomiko.core.domain.dictionary.PackState

/**
 * The sample courses of one language as one downloadable file: a gzip-compressed SQLite file
 * written by tools/build_courses.py. Its courses are written into the database once installed.
 */
data class CoursePack(
    val id: String,
    /** ISO 639-1 code of the language the courses teach. */
    val languageCode: String,
    val title: String,
    val summary: String,
    val url: String,
    /** Size of the compressed file, shown before it is downloaded. */
    val downloadSize: Long,
) {
    companion object {
        /** The layout of the pack files, matching the "format" row of their meta table and PRAGMA user_version. */
        const val FORMAT = 2
    }
}

/** The course packs the app knows how to download. */
object CoursePacks {
    private const val BASE_URL = "https://github.com/zavanton123/idiomiko/releases/download/courses-v1"

    val all: List<CoursePack> = listOf(
        CoursePack(
            id = "courses-pt",
            languageCode = "pt",
            title = "Portuguese (Brazil)",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-pt.sqlite.gzip",
            downloadSize = 1_196_510,
        ),
        CoursePack(
            id = "courses-en",
            languageCode = "en",
            title = "English",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-en.sqlite.gzip",
            downloadSize = 1_156_031,
        ),
        CoursePack(
            id = "courses-de",
            languageCode = "de",
            title = "German",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-de.sqlite.gzip",
            downloadSize = 1_270_981,
        ),
        CoursePack(
            id = "courses-fr",
            languageCode = "fr",
            title = "French",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-fr.sqlite.gzip",
            downloadSize = 1_185_601,
        ),
        CoursePack(
            id = "courses-es",
            languageCode = "es",
            title = "Spanish",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-es.sqlite.gzip",
            downloadSize = 1_203_414,
        ),
        CoursePack(
            id = "courses-ru",
            languageCode = "ru",
            title = "Russian",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-ru.sqlite.gzip",
            downloadSize = 1_420_606,
        ),
        CoursePack(
            id = "courses-it",
            languageCode = "it",
            title = "Italian",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-it.sqlite.gzip",
            downloadSize = 1_203_497,
        ),
        CoursePack(
            id = "courses-sr",
            languageCode = "sr",
            title = "Serbian",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-sr.sqlite.gzip",
            downloadSize = 1_144_990,
        ),
        CoursePack(
            id = "courses-nl",
            languageCode = "nl",
            title = "Dutch",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-nl.sqlite.gzip",
            downloadSize = 1_150_781,
        ),
        CoursePack(
            id = "courses-da",
            languageCode = "da",
            title = "Danish",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-da.sqlite.gzip",
            downloadSize = 1_103_743,
        ),
        CoursePack(
            id = "courses-no",
            languageCode = "no",
            title = "Norwegian",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-no.sqlite.gzip",
            downloadSize = 1_109_330,
        ),
        CoursePack(
            id = "courses-sv",
            languageCode = "sv",
            title = "Swedish",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-sv.sqlite.gzip",
            downloadSize = 1_106_013,
        ),
        CoursePack(
            id = "courses-el",
            languageCode = "el",
            title = "Greek",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-el.sqlite.gzip",
            downloadSize = 1_461_869,
        ),
        CoursePack(
            id = "courses-zh",
            languageCode = "zh",
            title = "Mandarin Chinese",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-zh.sqlite.gzip",
            downloadSize = 1_185_267,
        ),
        CoursePack(
            id = "courses-ja",
            languageCode = "ja",
            title = "Japanese",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-ja.sqlite.gzip",
            downloadSize = 1_139_309,
        ),
        CoursePack(
            id = "courses-tr",
            languageCode = "tr",
            title = "Turkish",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-tr.sqlite.gzip",
            downloadSize = 1_180_050,
        ),
        CoursePack(
            id = "courses-uk",
            languageCode = "uk",
            title = "Ukrainian",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-uk.sqlite.gzip",
            downloadSize = 1_397_472,
        ),
        CoursePack(
            id = "courses-pl",
            languageCode = "pl",
            title = "Polish",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-pl.sqlite.gzip",
            downloadSize = 1_332_528,
        ),
        CoursePack(
            id = "courses-cs",
            languageCode = "cs",
            title = "Czech",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-cs.sqlite.gzip",
            downloadSize = 1_295_340,
        ),
        CoursePack(
            id = "courses-ko",
            languageCode = "ko",
            title = "Korean",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-ko.sqlite.gzip",
            downloadSize = 1_227_284,
        ),
        CoursePack(
            id = "courses-hu",
            languageCode = "hu",
            title = "Hungarian",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-hu.sqlite.gzip",
            downloadSize = 1_147_187,
        ),
        CoursePack(
            id = "courses-ca",
            languageCode = "ca",
            title = "Catalan",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-ca.sqlite.gzip",
            downloadSize = 1_166_887,
        ),
        CoursePack(
            id = "courses-id",
            languageCode = "id",
            title = "Indonesian",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-id.sqlite.gzip",
            downloadSize = 1_143_665,
        ),
        CoursePack(
            id = "courses-ar",
            languageCode = "ar",
            title = "Arabic",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-ar.sqlite.gzip",
            downloadSize = 1_163_057,
        ),
        CoursePack(
            id = "courses-sk",
            languageCode = "sk",
            title = "Slovak",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-sk.sqlite.gzip",
            downloadSize = 1_299_474,
        ),
        CoursePack(
            id = "courses-gl",
            languageCode = "gl",
            title = "Galician",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-gl.sqlite.gzip",
            downloadSize = 1_151_350,
        ),
        CoursePack(
            id = "courses-ro",
            languageCode = "ro",
            title = "Romanian",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-ro.sqlite.gzip",
            downloadSize = 1_176_099,
        ),
        CoursePack(
            id = "courses-mk",
            languageCode = "mk",
            title = "Macedonian",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-mk.sqlite.gzip",
            downloadSize = 1_353_799,
        ),
        CoursePack(
            id = "courses-hr",
            languageCode = "hr",
            title = "Croatian",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-hr.sqlite.gzip",
            downloadSize = 1_231_387,
        ),
        CoursePack(
            id = "courses-bg",
            languageCode = "bg",
            title = "Bulgarian",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-bg.sqlite.gzip",
            downloadSize = 1_423_473,
        ),
        CoursePack(
            id = "courses-bs",
            languageCode = "bs",
            title = "Bosnian",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-bs.sqlite.gzip",
            downloadSize = 1_222_892,
        ),
        CoursePack(
            id = "courses-sl",
            languageCode = "sl",
            title = "Slovene",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-sl.sqlite.gzip",
            downloadSize = 1_240_720,
        ),
        CoursePack(
            id = "courses-eo",
            languageCode = "eo",
            title = "Esperanto",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-eo.sqlite.gzip",
            downloadSize = 1_179_788,
        ),
        CoursePack(
            id = "courses-fi",
            languageCode = "fi",
            title = "Finnish",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-fi.sqlite.gzip",
            downloadSize = 1_196_080,
        ),
        CoursePack(
            id = "courses-lt",
            languageCode = "lt",
            title = "Lithuanian",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-lt.sqlite.gzip",
            downloadSize = 1_223_909,
        ),
        CoursePack(
            id = "courses-et",
            languageCode = "et",
            title = "Estonian",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-et.sqlite.gzip",
            downloadSize = 1_158_896,
        ),
        CoursePack(
            id = "courses-is",
            languageCode = "is",
            title = "Icelandic",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-is.sqlite.gzip",
            downloadSize = 1_222_579,
        ),
        CoursePack(
            id = "courses-la",
            languageCode = "la",
            title = "Latin",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-la.sqlite.gzip",
            downloadSize = 1_164_257,
        ),
        CoursePack(
            id = "courses-tl",
            languageCode = "tl",
            title = "Tagalog",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-tl.sqlite.gzip",
            downloadSize = 1_133_825,
        ),
        CoursePack(
            id = "courses-ga",
            languageCode = "ga",
            title = "Irish",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-ga.sqlite.gzip",
            downloadSize = 1_162_579,
        ),
        CoursePack(
            id = "courses-cy",
            languageCode = "cy",
            title = "Welsh",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-cy.sqlite.gzip",
            downloadSize = 1_092_492,
        ),
        CoursePack(
            id = "courses-yue",
            languageCode = "yue",
            title = "Cantonese",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, in everyday written Cantonese.",
            url = "$BASE_URL/courses-yue.sqlite.gzip",
            downloadSize = 1_180_182,
        ),
        CoursePack(
            id = "courses-gd",
            languageCode = "gd",
            title = "Scottish Gaelic",
            summary = "71 courses, 710 lessons: graded mini stories from A1 to C1, built on the 7,100 most common words.",
            url = "$BASE_URL/courses-gd.sqlite.gzip",
            downloadSize = 728_768,
        ),
        CoursePack(
            id = "courses-hi",
            languageCode = "hi",
            title = "Hindi",
            summary = "96 courses, 960 lessons: graded mini stories from A1 to C2, built on the 9,600 most common words.",
            url = "$BASE_URL/courses-hi.sqlite.gzip",
            downloadSize = 1_397_523,
        ),
        CoursePack(
            id = "courses-fa",
            languageCode = "fa",
            title = "Farsi",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-fa.sqlite.gzip",
            downloadSize = 1_302_738,
        ),
        CoursePack(
            id = "courses-th",
            languageCode = "th",
            title = "Thai",
            summary = "81 courses, 810 lessons: graded mini stories from A1 to C2, built on the 8,100 most common words.",
            url = "$BASE_URL/courses-th.sqlite.gzip",
            downloadSize = 1_113_195,
        ),
        CoursePack(
            id = "courses-hy",
            languageCode = "hy",
            title = "Armenian",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-hy.sqlite.gzip",
            downloadSize = 1_445_798,
        ),
        CoursePack(
            id = "courses-ka",
            languageCode = "ka",
            title = "Georgian",
            summary = "100 courses, 1,000 lessons: graded mini stories from A1 to C2, built on the 10,000 most common words.",
            url = "$BASE_URL/courses-ka.sqlite.gzip",
            downloadSize = 1_458_233,
        ),
        CoursePack(
            id = "courses-he",
            languageCode = "he",
            title = "Hebrew",
            summary = "84 courses, 840 lessons: graded mini stories from A1 to C2, built on the 8,400 most common words.",
            url = "$BASE_URL/courses-he.sqlite.gzip",
            downloadSize = 1_012_899,
        ),
        CoursePack(
            id = "courses-tok",
            languageCode = "tok",
            title = "Toki Pona",
            summary = "2 courses, 20 lessons: mini stories that teach the whole language, about 180 words.",
            url = "$BASE_URL/courses-tok.sqlite.gzip",
            downloadSize = 7_556,
        ),
        CoursePack(
            id = "courses-arz",
            languageCode = "arz",
            title = "Egyptian Arabic",
            summary = "6 courses, 60 lessons: graded mini stories in everyday Cairene Arabic, built on the 595 most common words.",
            url = "$BASE_URL/courses-arz.sqlite.gzip",
            downloadSize = 35_371,
        ),
        CoursePack(
            id = "courses-grc",
            languageCode = "grc",
            title = "Ancient Greek",
            summary = "49 courses, 490 lessons: graded mini stories from A1 to C1, built on the 4,865 most common words.",
            url = "$BASE_URL/courses-grc.sqlite.gzip",
            downloadSize = 656_580,
        ),
        CoursePack(
            id = "courses-haw",
            languageCode = "haw",
            title = "Hawaiian",
            summary = "16 courses, 160 lessons: graded mini stories from A1 to B1, built on the 1,576 most common words.",
            url = "$BASE_URL/courses-haw.sqlite.gzip",
            downloadSize = 111_539,
        ),
        CoursePack(
            id = "courses-so",
            languageCode = "so",
            title = "Somali",
            summary = "11 courses, 110 lessons: graded mini stories from A1 to B1, built on the 1,080 most common words.",
            url = "$BASE_URL/courses-so.sqlite.gzip",
            downloadSize = 85_241,
        ),
        CoursePack(
            id = "courses-vi",
            languageCode = "vi",
            title = "Vietnamese",
            summary = "58 courses, 580 lessons: graded mini stories from A1 to C1, built on the 5,523 most common syllables.",
            url = "$BASE_URL/courses-vi.sqlite.gzip",
            downloadSize = 640_967,
        ),
        CoursePack(
            id = "courses-zu",
            languageCode = "zu",
            title = "Zulu",
            summary = "23 courses, 230 lessons: graded mini stories from A1 to B2, built on the 2,248 most common words.",
            url = "$BASE_URL/courses-zu.sqlite.gzip",
            downloadSize = 224_978,
        ),
        CoursePack(
            id = "courses-lo",
            languageCode = "lo",
            title = "Lao",
            summary = "51 courses, 505 lessons: graded mini stories from A1 to C1, built on the 5,018 most common words.",
            url = "$BASE_URL/courses-lo.sqlite.gzip",
            downloadSize = 666_599,
        ),
        CoursePack(
            id = "courses-am",
            languageCode = "am",
            title = "Amharic",
            summary = "29 courses, 290 lessons: graded mini stories from A1 to B2, built on the 2,890 most common words.",
            url = "$BASE_URL/courses-am.sqlite.gzip",
            downloadSize = 377_421,
        ),
        CoursePack(
            id = "courses-uz",
            languageCode = "uz",
            title = "Uzbek",
            summary = "100 courses, 1000 lessons: graded mini stories from A1 to C2, built on the 9,289 most common words.",
            url = "$BASE_URL/courses-uz.sqlite.gzip",
            downloadSize = 1_338_700,
        ),
        CoursePack(
            id = "courses-bn",
            languageCode = "bn",
            title = "Bengali",
            summary = "100 courses, 1000 lessons: graded mini stories from A1 to C2, built on the 9,216 most common words.",
            url = "$BASE_URL/courses-bn.sqlite.gzip",
            downloadSize = 1_547_779,
        ),
        CoursePack(
            id = "courses-be",
            languageCode = "be",
            title = "Belarusian",
            summary = "100 courses, 1000 lessons: graded mini stories from A1 to C2, built on the 9,193 most common words.",
            url = "$BASE_URL/courses-be.sqlite.gzip",
            downloadSize = 1_545_002,
        ),
        CoursePack(
            id = "courses-mr",
            languageCode = "mr",
            title = "Marathi",
            summary = "100 courses, 1000 lessons: graded mini stories from A1 to C2, built on the 9,085 most common words.",
            url = "$BASE_URL/courses-mr.sqlite.gzip",
            downloadSize = 1_406_448,
        ),
        CoursePack(
            id = "courses-mt",
            languageCode = "mt",
            title = "Maltese",
            summary = "100 courses, 1000 lessons: graded mini stories from A1 to C2, built on the 9,018 most common words.",
            url = "$BASE_URL/courses-mt.sqlite.gzip",
            downloadSize = 1_285_852,
        ),
        CoursePack(
            id = "courses-pa",
            languageCode = "pa",
            title = "Punjabi",
            summary = "73 courses, 725 lessons: graded mini stories from A1 to C1, built on the 6,584 most common words.",
            url = "$BASE_URL/courses-pa.sqlite.gzip",
            downloadSize = 1_065_704,
        ),
        CoursePack(
            id = "courses-my",
            languageCode = "my",
            title = "Burmese",
            summary = "72 courses, 713 lessons: graded mini stories from A1 to C1, built on the 6,411 most common words.",
            url = "$BASE_URL/courses-my.sqlite.gzip",
            downloadSize = 992_544,
        ),
        CoursePack(
            id = "courses-km",
            languageCode = "km",
            title = "Khmer",
            summary = "70 courses, 696 lessons: graded mini stories from A1 to C1, built on the 6,239 most common words.",
            url = "$BASE_URL/courses-km.sqlite.gzip",
            downloadSize = 1_042_229,
        ),
        CoursePack(
            id = "courses-te",
            languageCode = "te",
            title = "Telugu",
            summary = "69 courses, 682 lessons: graded mini stories from A1 to C1, built on the 6,151 most common words.",
            url = "$BASE_URL/courses-te.sqlite.gzip",
            downloadSize = 959_244,
        ),
    )

    fun forLanguage(code: String): List<CoursePack> = all.filter { it.languageCode == code }
}

data class CoursePackStatus(val pack: CoursePack, val state: PackState)

/** Keeps downloaded course packs on the device and reads their courses. */
interface CoursePackStore {
    /** Size of the installed pack in bytes, or null when it is not installed. */
    suspend fun installedSize(pack: CoursePack): Long?
    /** Downloads and stores the pack, reporting progress 0..1 (or null when unknown). Throws when the download fails. */
    suspend fun install(pack: CoursePack, onProgress: (Float?) -> Unit)
    suspend fun remove(pack: CoursePack)
    /** The ids of the installed pack's courses; empty when it is not installed or not readable. */
    suspend fun courseIds(pack: CoursePack): Set<String>
    /** The installed pack's courses with their lessons, in order; empty when it is not installed or not readable. */
    suspend fun courses(pack: CoursePack): List<Course>
}

/** The sample courses are the ones in the installed packs. */
class InstalledCoursePacks(private val store: CoursePackStore) : SampleCourseSource {
    override suspend fun courseIds(languageCode: String): Set<String> =
        CoursePacks.forLanguage(languageCode).flatMap { store.courseIds(it) }.toSet()

    override suspend fun courses(languageCode: String): List<Course> =
        CoursePacks.forLanguage(languageCode).flatMap { store.courses(it) }
}
