package com.idiomiko.core.data

import com.idiomiko.core.data.db.DatabaseDriverFactory
import com.idiomiko.core.data.db.DatabaseProvider
import com.idiomiko.core.data.repository.SentenceTranslationCacheImpl
import kotlinx.coroutines.runBlocking
import java.io.File
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

/** Pruning the stored sentence translations drops old ones from online services and keeps the offline translator's. */
class SentenceTranslationCacheTest {
    private val cache = SentenceTranslationCacheImpl(DatabaseProvider(DatabaseDriverFactory(File.createTempFile("idiomiko-translations", ".db").also { it.delete() })))

    @Test
    fun theOfflineTranslatorsAreKept() = runBlocking {
        cache.put("O lobo dorme.", "argos:ru", "Волк спит.", createdAt = 1)
        cache.put("O lobo dorme.", "google:ru", "Волк спит.", createdAt = 1)
        cache.prune(cutoff = 1_000)
        assertEquals("Волк спит.", cache.get("O lobo dorme.", "argos:ru", notBefore = 0))
        assertNull(cache.get("O lobo dorme.", "google:ru", notBefore = 0))
    }
}
