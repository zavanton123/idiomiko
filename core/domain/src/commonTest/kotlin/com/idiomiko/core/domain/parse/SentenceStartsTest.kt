package com.idiomiko.core.domain.parse

import com.idiomiko.core.domain.book.SentenceBuilder
import com.idiomiko.core.domain.language.LanguageDefinitions
import com.idiomiko.core.domain.model.ZWS_STRING
import kotlin.test.Test
import kotlin.test.assertEquals

/** What opens a sentence (« “ ¿ ( — or a number) belongs to it, not to the sentence before. */
class SentenceStartsTest {

    private fun assertSentences(language: String, vararg sentences: String, separator: String = " ") {
        val text = sentences.joinToString(separator)
        val definition = LanguageDefinitions.all.first { it.name == language }.language
        assertEquals(sentences.toList(), SentenceBuilder.build(text, definition).map { it.text.replace(ZWS_STRING, "").trim() })
        assertEquals(text, definition.parseTokens(text).joinToString("") { it.token }, "nothing of the text is lost")
    }

    @Test
    fun spanishQuotesAndInvertedMarks() {
        assertSentences("Spanish", "La abuela trajo una caja vieja.", "«Hoy quiero enseñarte algo», le dijo.")
        assertSentences("Spanish", "Había un chico muy joven.", "«¿Quién es este chico?»,", "preguntó Hugo.", "«Es mi padre», respondió ella.")
        assertSentences("Spanish", "Hola.", "¿Qué tal?", "¡Muy bien!", "(Es broma.)", "Adiós.")
        assertSentences("Spanish", "Y gritó: «¡Ven aquí!»", "¡¿Qué?!", "Pero ¡qué frío!")
        assertSentences("Amharic", "ልጁ ገባ¡", "ቤቱ ትልቅ ነው።")
        assertSentences("Spanish", "—¿Vienes?", "—preguntó Ana.", "—Sí.")
    }

    @Test
    fun quotesThatOpenInOneLanguageAndCloseInAnother() {
        assertSentences("German", "Er kam spät.", "„Guten Tag.“", "„Wie geht es?“,", "fragte sie.", "»Gut.«", "»Schön.«", "Er ging.")
        assertSentences("Danish", "Hun kom.", "»Hej.«", "»Hvem er du?«", "spurgte han.")
        assertSentences("Swedish", "Hon kom.", "”Hej.”", "”Vem är du?”", "frågade han.")
        assertSentences("English", "She came.", "“Hello.”", "“Who are you?”", "he asked.")
    }

    @Test
    fun straightQuotesOpenAfterASpaceAndCloseBeforeOne() {
        assertSentences("English", "She came.", "\"Hello.\"", "\"Who are you?\"", "he asked.", "\"'Me' is a word.\"")
    }

    @Test
    fun frenchQuotesStandApartFromTheirWords() {
        assertSentences("French", "Elle arrive.", "«\u00A0Bonjour\u00A0!\u00A0»", "«\u00A0Qui es-tu\u00A0?\u00A0»,", "demande-t-il.", "« Moi ! »", "Il rit.")
    }

    @Test
    fun aDashBeginsWhatFollowsIt() {
        assertSentences("Russian", "— Привет!", "— сказал он.", "«Куда ты?»", "— «Домой».", "Он ушёл.")
    }

    @Test
    fun languagesWrittenWithoutSpaces() {
        assertSentences("Japanese", "彼は来た。", "「こんにちは。」", "「誰ですか？」", "と聞いた。", separator = "")
        assertSentences("Mandarin Chinese", "他来了。", "“你好。”", "“你是谁？”", "他问。", separator = "")
    }

    @Test
    fun aNumberAfterTheOpeningMarkStaysWithIt() {
        assertSentences("Spanish", "Pagó la cuenta.", "«3 euros», dijo.")
    }

    @Test
    fun aNumberBeginsItsSentence() {
        assertSentences("Basque", "Egun on, ni aktorea naiz.", "25 urte daramatzat lanean.")
        assertSentences("Uzbek", "U javob topdi.", "1868-yilda u keldi.")
        assertSentences("English", "It was cheap.", "£90 was the price.", "1,500 people came.", "Then they left.")
        assertSentences("English", "He was born in 1975.", "50 years passed.")
        assertSentences("Dutch", "Hij lachte altijd.”", "2 jaar lang werkte hij.")
        assertSentences("Bengali", "সে এসেছিল।", "২০০৯ সালের আগে আমি এখানে ছিলাম।")
    }

    @Test
    fun anOrdinalStaysInItsSentence() {
        assertSentences("Latvian", "Viņš dzimis 1940. gadā Rīgā.", "1991. gadā viņš atgriezās.")
        assertSentences("Czech", "Přišel 9. července.", "Bylo to na přelomu 18. a 19. století.")
        assertSentences("German", "Das war vom 16. bis zum Ende des Monats.", "Es endete 1999.", "Dann kam er.")
        assertSentences("Georgian", "ის დაიბადა 1968.", "შემდეგ წავიდა.")
    }

    @Test
    fun noSentenceIsMadeOfMarksAlone() {
        assertSentences("French", "Elle rit. «")
        assertSentences("Spanish", "Es así. (…)")
    }
}
