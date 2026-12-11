package com.idiomiko.core.data

import com.idiomiko.core.data.db.DatabaseDriverFactory
import com.idiomiko.core.data.db.DatabaseProvider
import com.idiomiko.core.data.repository.LanguageRepositoryImpl
import com.idiomiko.core.data.repository.TermRepositoryImpl
import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.model.Term
import com.idiomiko.core.domain.model.TermStatus
import kotlinx.coroutines.runBlocking
import java.io.File
import java.sql.DriverManager
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** The sentences kept with words lose the marks that open the next sentence, and nothing else. */
class OpeningMarksMigrationTest {
    private val file: File = File.createTempFile("idiomiko-opening-marks", ".db").also { it.delete() }

    private val mended = mapOf(
        "La abuela trajo una caja vieja. «" to "La abuela trajo una caja vieja.",
        "Un chico muy joven. «¿" to "Un chico muy joven.",
        "Он пришёл. — " to "Он пришёл.",
        "„Guten Tag.“ „" to "„Guten Tag.“",
        "Elle arrive. « " to "Elle arrive.",
        "She came. \"" to "She came.",
    )

    private val kept = listOf(
        "«Es mi padre», respondió ella.", "»Hej.«", "\"Hello.\"", "« Oui ! »", "« Oui ! »", "‘Me.’", "(Es broma.)", "Pero yo —", "Hola",
    )

    @Test
    fun theMarksOfTheNextSentenceGo() = runBlocking<Unit> {
        val sentences = mended.keys + kept
        val ids = DatabaseProvider(DatabaseDriverFactory(file)).let { provider ->
            val language = LanguageRepositoryImpl(provider).save(Language(name = "Spanish"))
            val terms = TermRepositoryImpl(provider)
            sentences.mapIndexed { i, sentence ->
                sentence to terms.save(Term(languageId = language, text = "palabra$i", textLc = "palabra$i", status = TermStatus.NEW_1, sentence = sentence))
            }.toMap()
        }
        DriverManager.getConnection("jdbc:sqlite:${file.absolutePath}").use { c ->
            c.createStatement().execute("UPDATE terms SET sentence_translation = 'made before', updated_at = 5")
            c.createStatement().execute("UPDATE terms SET updated_at = 5")
            for (id in ids.values) {
                c.createStatement().execute(
                    "INSERT INTO practice_examples(term_id, sentence, form, form_start, source, fetched_at) SELECT id, sentence, text, 0, 'courses', 0 FROM terms WHERE id = $id",
                )
            }
            c.pretendVersion(56)
        }

        val terms = TermRepositoryImpl(DatabaseProvider(DatabaseDriverFactory(file)))
        for ((before, id) in ids) {
            val term = terms.getById(id)!!
            assertEquals(mended[before] ?: before, term.sentence)
        }
        DriverManager.getConnection("jdbc:sqlite:${file.absolutePath}").use { c ->
            fun one(sql: String) = c.createStatement().executeQuery(sql).use { if (it.next()) it.getString(1) else null }
            for ((before, id) in ids) {
                val translation = one("SELECT sentence_translation FROM terms WHERE id = $id")
                if (before in mended) assertNull(translation) else assertEquals("made before", translation)
                assertEquals(before in mended, one("SELECT updated_at FROM terms WHERE id = $id") != "5", "only those mended are sent to other devices: $before")
            }
            assertEquals(kept.toSet(), c.createStatement().executeQuery("SELECT sentence FROM practice_examples").use { r -> buildSet { while (r.next()) add(r.getString(1)) } })
            assertTrue(one("SELECT count(*) FROM sync_tombstones WHERE kind = 'practice_example'")!!.toInt() == mended.size)
        }
    }
}
