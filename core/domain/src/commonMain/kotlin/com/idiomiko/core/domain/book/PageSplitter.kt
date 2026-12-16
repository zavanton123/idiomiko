package com.idiomiko.core.domain.book

import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.parse.Breaks
import com.idiomiko.core.domain.parse.PARAGRAPH_MARK
import com.idiomiko.core.domain.parse.ParsedToken
import com.idiomiko.core.domain.parse.parseTokens

/**
 * Splits a book's full text into pages of roughly [wordsPerPage] words: a page ends at the first
 * end of a sentence (or paragraph) after it passes that many words. Lines consisting only of
 * `---` force a page break.
 */
object PageSplitter {

    /** A page's text and how many words it has. */
    data class Page(val text: String, val words: Int)

    fun split(text: String, language: Language, wordsPerPage: Int): List<String> =
        splitAtPageBreaks(text).flatMap { pages(language.parseTokens(it), wordsPerPage) }.map { it.text }

    /**
     * The pages [split] gives, with their words counted, read a stretch of paragraphs at a time: a long book
     * takes seconds, and between stretches the browser, whose page has a single thread, gets to do the rest.
     */
    suspend fun splitInSteps(text: String, language: Language, wordsPerPage: Int): List<Page> {
        val breaks = Breaks()
        return splitAtPageBreaks(text).flatMap { segment ->
            val tokens = mutableListOf<ParsedToken>()
            for (stretch in stretches(segment)) {
                if (tokens.isNotEmpty()) tokens += ParsedToken(PARAGRAPH_MARK, isWord = false, isEndOfSentence = true)
                tokens += language.parseTokens(stretch)
                breaks.take()
            }
            pages(tokens, wordsPerPage)
        }
    }

    private fun pages(tokens: List<ParsedToken>, wordsPerPage: Int): List<Page> = groupTokens(tokens, wordsPerPage).mapNotNull { group ->
        val pageText = group.joinToString("") { it.token }
            .replace("\r", "")
            .replace(PARAGRAPH_MARK, "\n")
            .trim()
        if (pageText.isEmpty()) null else Page(pageText, group.count { it.isWord })
    }

    /** [text] cut at ends of lines into pieces of at least [STRETCH] characters, which joined by line ends give it back. */
    private fun stretches(text: String): List<String> {
        val pieces = mutableListOf<String>()
        var start = 0
        while (true) {
            val end = text.indexOf('\n', minOf(start + STRETCH, text.length))
            if (end < 0) break
            pieces += text.substring(start, end)
            start = end + 1
        }
        return pieces + text.substring(start)
    }

    /** Breaks the full text at lines consisting of `---` only. */
    fun splitAtPageBreaks(text: String): List<String> {
        val segments = mutableListOf<String>()
        val current = StringBuilder()
        for (line in text.split("\n")) {
            if (line.trim() == "---") {
                segments.add(current.toString().trim())
                current.clear()
            } else {
                current.append(line).append('\n')
            }
        }
        if (current.isNotEmpty()) segments.add(current.toString().trim())
        return segments
    }

    /** Groups whole sentences, each group holding more than [threshold] word tokens (except possibly the last). */
    fun groupTokens(tokens: List<ParsedToken>, threshold: Int): List<List<ParsedToken>> {
        val groups = mutableListOf<List<ParsedToken>>()
        var currentGroup = mutableListOf<ParsedToken>()
        var buffer = mutableListOf<ParsedToken>()

        fun isDelimiter(token: ParsedToken) = token.isEndOfSentence || token.isEndOfParagraph

        for (token in tokens) {
            buffer.add(token)
            if (isDelimiter(token)) {
                currentGroup.addAll(buffer)
                buffer = mutableListOf()
                val wordCount = currentGroup.count { it.isWord }
                if (wordCount > threshold) {
                    groups.add(trimParagraphMarks(currentGroup))
                    currentGroup = mutableListOf()
                }
            }
        }
        if (buffer.isNotEmpty()) currentGroup.addAll(buffer)
        val last = trimParagraphMarks(currentGroup)
        if (last.isNotEmpty()) groups.add(last)
        return groups
    }

    private fun trimParagraphMarks(tokens: List<ParsedToken>): List<ParsedToken> =
        tokens.dropWhile { it.isEndOfParagraph }.dropLastWhile { it.isEndOfParagraph }

    private const val STRETCH = 1000
}
