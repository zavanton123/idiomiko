package com.idiomiko.core.domain.book

import com.idiomiko.core.domain.language.LanguageDefinitions
import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class PageSplitterStepsTest {
    /** Long enough for several stretches, with blank lines, a forced page break and a paragraph longer than a stretch. */
    private fun long(sentence: String) = buildString {
        repeat(60) { append(sentence).append(if (it % 7 == 0) "\n\n" else "\n") }
        append("---\n")
        repeat(80) { append(sentence) }
        append("\n").append(sentence)
    }

    @Test
    fun `a book read in steps has the pages and the words of one read whole`() = runTest {
        for ((name, sentence) in listOf("Spanish" to "Hola, ¿qué tal? Son las 2.5 de la tarde.  ", "Japanese" to "私は寿司を食べました。「そうですか。」", "Korean" to "책 3개를 샀어요. 좋아요! ")) {
            val language = LanguageDefinitions.all.first { it.name == name }.language
            val pages = PageSplitter.splitInSteps(long(sentence), language, 50)
            assertTrue(pages.size > 5, name)
            assertEquals(PageSplitter.split(long(sentence), language, 50), pages.map { it.text }, name)
            assertEquals(pages.map { SentenceBuilder.wordCount(it.text, language) }, pages.map { it.words }, name)
        }
    }
}
