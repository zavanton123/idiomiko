package com.idiomiko.core.data.db

import app.cash.sqldelight.async.coroutines.synchronous
import app.cash.sqldelight.db.SqlDriver
import app.cash.sqldelight.driver.jdbc.sqlite.JdbcSqliteDriver
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import java.io.File
import java.util.Properties

actual class DatabaseDriverFactory(private val databaseFile: File = defaultDatabaseFile()) {
    actual suspend fun createDriver(): SqlDriver {
        databaseFile.parentFile?.mkdirs()
        val properties = Properties().apply {
            put("foreign_keys", "true")
            // The app and the `idiomiko` command may use the database at the same time: WAL lets one read while the
            // other writes, and the timeout makes a writer wait for the other's write instead of failing.
            put("journal_mode", "WAL")
            put("busy_timeout", "5000")
        }
        return JdbcSqliteDriver("jdbc:sqlite:${databaseFile.absolutePath}", properties, IdiomikoDatabase.Schema.synchronous())
    }

    companion object {
        fun defaultDatabaseFile(): File = File(dataDirectory(), "idiomiko.db")

        /** Set by `idiomiko --data-dir`; the variable does the same for the app and the command. */
        const val DATA_DIR_PROPERTY = "idiomiko.dataDir"
        const val DATA_DIR_VARIABLE = "IDIOMIKO_DATA_DIR"

        /** The data folder chosen in place of the usual one, if any. */
        fun customDataDirectory(): File? =
            (System.getProperty(DATA_DIR_PROPERTY) ?: System.getenv(DATA_DIR_VARIABLE))?.takeIf { it.isNotBlank() }?.let(::File)

        fun dataDirectory(): File = customDataDirectory() ?: usualDataDirectory

        private val usualDataDirectory: File by lazy {
            val home = System.getProperty("user.home")
            val os = System.getProperty("os.name").lowercase()
            when {
                os.contains("mac") -> File(home, "Library/Application Support/Idiomiko")
                os.contains("win") -> File(System.getenv("APPDATA") ?: home, "Idiomiko")
                else -> File(System.getenv("XDG_DATA_HOME") ?: "$home/.local/share", "idiomiko")
            }
        }
    }
}

actual val databaseDispatcher: CoroutineDispatcher = Dispatchers.IO.limitedParallelism(1)
