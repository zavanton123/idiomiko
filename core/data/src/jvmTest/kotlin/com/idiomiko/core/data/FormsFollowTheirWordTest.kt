package com.idiomiko.core.data

import com.idiomiko.core.data.db.DatabaseDriverFactory
import com.idiomiko.core.data.db.DatabaseProvider
import com.idiomiko.core.data.repository.LanguageRepositoryImpl
import com.idiomiko.core.data.repository.TermRepositoryImpl
import com.idiomiko.core.data.repository.VocabularyLevelRepositoryImpl
import com.idiomiko.core.domain.frequency.FrequencyList
import com.idiomiko.core.domain.frequency.FrequencyLists
import com.idiomiko.core.domain.frequency.VocabularyLevelService
import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.model.Term
import com.idiomiko.core.domain.model.TermStatus
import kotlinx.coroutines.runBlocking
import java.io.File
import java.sql.Connection
import java.sql.DriverManager
import kotlin.test.Test
import kotlin.test.assertEquals

/** The forms of a word the vocabulary level saved go with the word's status until the reader changes them; others keep their own. */
class FormsFollowTheirWordTest {
    private val file: File = File.createTempFile("idiomiko-forms", ".db").also { it.delete() }
    private val provider = DatabaseProvider(DatabaseDriverFactory(file))
    private val languages = LanguageRepositoryImpl(provider)
    private val terms = TermRepositoryImpl(provider)
    private val list = FrequencyList.parse(
        """
        # source: test
        encontrar	encontra encontrou encontrar
        ser	foi é era
        """.trimIndent(),
    )
    private val levels = VocabularyLevelService(object : FrequencyLists {
        override suspend fun list(languageCode: String) = list.takeIf { languageCode == "pt" }
    }, VocabularyLevelRepositoryImpl(provider), languages)

    private suspend fun term(language: Long, text: String) = terms.findByTextLc(language, text)!!

    @Test
    fun theFormsALevelSavedGoWithTheirWord() = runBlocking {
        val pt = languages.save(Language(name = "Portuguese"))
        levels.setLevel(pt, 2)
        // The reader changed one form on its own.
        terms.updateStatus(listOf(term(pt, "encontrou").id), TermStatus.LEARNING_3)

        terms.updateStatus(listOf(term(pt, "encontrar").id), TermStatus.NEW_1)
        assertEquals(TermStatus.NEW_1, term(pt, "encontra").status)
        assertEquals(TermStatus.LEARNING_3, term(pt, "encontrou").status, "a form the reader changed keeps its status")
        assertEquals(TermStatus.WELL_KNOWN, term(pt, "foi").status, "another word's forms stay")

        // From the word's own pane, which saves the whole word.
        terms.save(term(pt, "encontrar").copy(status = TermStatus.NEW_2))
        assertEquals(TermStatus.NEW_2, term(pt, "encontra").status)
        assertEquals(TermStatus.LEARNING_3, term(pt, "encontrou").status)
        terms.updateStatus(listOf(term(pt, "encontrar").id), TermStatus.WELL_KNOWN)
        assertEquals(TermStatus.WELL_KNOWN, term(pt, "encontra").status)
    }

    @Test
    fun aFormLinkedByHandKeepsItsOwnStatus() = runBlocking {
        val pt = languages.save(Language(name = "Portuguese"))
        val casa = terms.save(Term(languageId = pt, text = "casa", textLc = "casa", status = TermStatus.WELL_KNOWN))
        val casas = terms.save(Term(languageId = pt, text = "casas", textLc = "casas", status = TermStatus.WELL_KNOWN))
        terms.setParents(casas, listOf(casa))
        terms.updateStatus(listOf(casa), TermStatus.NEW_1)
        assertEquals(TermStatus.WELL_KNOWN, terms.getById(casas)!!.status)
    }

    @Test
    fun formsLeftKnownBeforeTakeTheirWordsStatus() {
        runBlocking {
            val pt = languages.save(Language(name = "Portuguese"))
            levels.setLevel(pt, 2)
            terms.updateStatus(listOf(term(pt, "encontrou").id), TermStatus.LEARNING_3)
        }
        // As before the forms went with their word: the word changed alone.
        sql {
            createStatement().execute("UPDATE terms SET status = 2 WHERE text_lc = 'encontrar'")
            createStatement().execute("UPDATE terms SET status = 1 WHERE text_lc = 'ser'")
            createStatement().execute("UPDATE terms SET status = 3, status_changed_at = created_at + 1 WHERE text_lc = 'era'")
            pretendVersion(57)
        }
        runBlocking { DatabaseProvider(DatabaseDriverFactory(file)).database() }
        sql {
            assertEquals(
                listOf("encontra|2", "encontrar|2", "encontrou|3", "era|3", "foi|1", "ser|1", "é|1"),
                strings("SELECT text_lc || '|' || status FROM terms ORDER BY text_lc"),
                "a form the reader changed keeps its status",
            )
            assertEquals(listOf("0"), strings("SELECT count(*) FROM terms WHERE status_changed_at != created_at AND text_lc IN ('encontra', 'foi', 'é')"), "their own time of change stays")
        }
    }

    private fun <T> sql(block: Connection.() -> T): T = DriverManager.getConnection("jdbc:sqlite:${file.absolutePath}").use(block)

    private fun Connection.strings(query: String): List<String> = createStatement().executeQuery(query).use { r ->
        buildList { while (r.next()) add(r.getString(1)) }
    }
}
