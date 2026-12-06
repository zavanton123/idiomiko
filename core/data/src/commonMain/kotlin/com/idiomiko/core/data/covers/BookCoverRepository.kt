package com.idiomiko.core.data.covers

import app.cash.sqldelight.async.coroutines.awaitAsOneOrNull
import com.idiomiko.core.data.db.DatabaseProvider
import com.idiomiko.core.data.db.databaseDispatcher
import com.idiomiko.core.domain.books.BookCoverStore
import com.idiomiko.core.domain.books.StoredCover
import kotlinx.coroutines.withContext
import kotlin.time.Instant

class BookCoverRepository(private val provider: DatabaseProvider) : BookCoverStore {
    override suspend fun cover(bookId: Long): StoredCover? = withContext(databaseDispatcher) {
        provider.database().bookCoversQueries.selectBookCover(bookId).awaitAsOneOrNull()
            ?.let { StoredCover(it.image_url, it.image, Instant.fromEpochMilliseconds(it.checked_at)) }
    }

    override suspend fun save(bookId: Long, cover: StoredCover) = withContext(databaseDispatcher) {
        // A book deleted meanwhile has no row to keep a cover for.
        runCatching { provider.database().bookCoversQueries.saveBookCover(bookId, cover.imageUrl, cover.image, cover.checkedAt.toEpochMilliseconds()) }
        Unit
    }
}
