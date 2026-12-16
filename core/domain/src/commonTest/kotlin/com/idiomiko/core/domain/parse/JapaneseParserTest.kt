package com.idiomiko.core.domain.parse

import com.idiomiko.core.domain.language.LanguageDefinitions
import com.idiomiko.core.domain.morphology.Morphology
import com.idiomiko.core.domain.morphology.tentenDeinflectCases
import kotlin.test.AfterTest
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class JapaneseParserTest {
    private val japanese = LanguageDefinitions.all.first { it.name == "Japanese" }.language

    @AfterTest
    fun forget() = Lexicons.set("ja", null)

    @Test
    fun inflectionsOfTheLexiconsWordsAreOneWord() {
        Lexicons.set("ja", Lexicon(listOf("私", "は", "寿司", "を", "食べる", "ラーメン")))
        val words = japanese.parseTokens("私は寿司を食べました。ラーメンが").filter { it.isWord }.map { it.token }
        assertEquals(listOf("私", "は", "寿司", "を", "食べました", "ラーメン", "が"), words)
    }

    @Test
    fun anEndingWithAKanjiIsTakenOffToo() {
        Lexicons.set("ja", Lexicon(listOf("食べる", "申し込む", "友だち", "する")))
        fun words(text: String) = japanese.parseTokens(text).filter { it.isWord }.map { it.token }
        assertEquals(listOf("食べ過ぎました", "友だち"), words("食べ過ぎました友だち"))
        assertEquals(listOf("申し込みました", "出来ました"), words("申し込みました出来ました"))
        assertEquals(listOf("食べました", "友だち", "申し込んで"), words("食べました友だち申し込んで"))
    }

    /** The parser turns most stretches down before it tries the rules on them; none that is an inflection may be among those. */
    @Test
    fun everyInflectionTheRulesKnowIsCutAsOneWord() {
        val morphology = Morphology.forLanguage("ja")!!
        val cases = tentenDeinflectCases.filter { (form, word) ->
            form != word && form.last() in '\u3040'..'\u30FF' && form.length <= word.length + 10 && morphology.candidates(form).any { it.text == word }
        }
        assertTrue(cases.size > 100)
        assertEquals(emptyList(), cases.filter { (form, word) -> JapaneseParser().segment(form, Lexicon(listOf(word))) != listOf(form) })
    }
}
