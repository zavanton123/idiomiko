package com.idiomiko.desktop

import co.touchlab.kermit.LogWriter
import co.touchlab.kermit.Logger
import co.touchlab.kermit.Severity
import com.idiomiko.core.data.db.DatabaseDriverFactory
import java.io.File
import java.io.PrintWriter
import java.time.LocalTime

/**
 * Keeps the app's log of this run in logs/idiomiko.log in the data folder, and the run before as idiomiko.1.log,
 * so what happened, and how long starting took, can be read after the app is closed. Info and up only.
 */
object AppLogFile {
    fun start() {
        runCatching {
            val folder = File(DatabaseDriverFactory.dataDirectory(), "logs").apply { mkdirs() }
            val file = File(folder, "idiomiko.log")
            if (file.exists()) file.renameTo(File(folder, "idiomiko.1.log"))
            val out = PrintWriter(file.bufferedWriter(), true)
            Logger.addLogWriter(object : LogWriter() {
                override fun isLoggable(tag: String, severity: Severity) = severity >= Severity.Info

                override fun log(severity: Severity, message: String, tag: String, throwable: Throwable?) {
                    synchronized(out) {
                        out.println("${LocalTime.now()} ${severity.name.first()} $tag: $message")
                        throwable?.printStackTrace(out)
                    }
                }
            })
        }
    }
}
