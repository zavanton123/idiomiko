package com.idiomiko.cli

import co.touchlab.kermit.LogWriter
import co.touchlab.kermit.Logger
import co.touchlab.kermit.Severity
import com.github.ajalt.clikt.core.CliktCommand
import com.github.ajalt.clikt.core.CliktError
import com.idiomiko.core.data.db.DatabaseDriverFactory
import com.idiomiko.core.data.files.FileImportException
import com.idiomiko.core.data.files.FileTextExtractor
import com.idiomiko.core.data.di.dataModule
import com.idiomiko.core.data.runtime.AppInstanceLock
import com.idiomiko.core.domain.account.AccountException
import com.idiomiko.core.domain.account.AccountProblem
import com.idiomiko.core.domain.backup.BackupException
import com.idiomiko.core.domain.courses.CourseValidationException
import com.idiomiko.core.domain.frequency.FrequencyLists
import com.idiomiko.core.domain.frequency.VocabularyLevelService
import com.idiomiko.core.domain.language.LanguageCodes
import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.repository.LanguageRepository
import com.idiomiko.core.domain.service.BookValidationException
import com.idiomiko.core.domain.service.LanguageValidationException
import com.idiomiko.core.domain.service.LearningLanguageService
import com.idiomiko.feature.frequency.ResourceFrequencyLists
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.KSerializer
import kotlinx.serialization.json.Json
import org.koin.core.Koin
import org.koin.dsl.koinApplication
import org.koin.dsl.module
import java.io.File

/** Exit codes, the same for every command; they are listed in `idiomiko --help`. */
object ExitCode {
    const val OK = 0
    /** Bad arguments, or an error nobody planned for. */
    const val ERROR = 1
    const val NOT_FOUND = 2
    /** The input was refused, such as an empty title or a file that is not a backup. */
    const val INVALID = 3
    /** The action would clash with something, such as restoring while the app is open. */
    const val CONFLICT = 4
}

/** A failure the command reports as its message on stderr and [statusCode] as the exit code. */
class CliFailure(message: String, statusCode: Int) : CliktError(message, statusCode = statusCode)

fun notFound(message: String): Nothing = throw CliFailure(message, ExitCode.NOT_FOUND)
fun invalid(message: String): Nothing = throw CliFailure(message, ExitCode.INVALID)

/** What every command shares: the options of `idiomiko` itself and the app's services, started on first use. */
class Cli(val json: Boolean, private val languageOption: String?, dataDir: File?, verbose: Boolean) {
    init {
        if (dataDir != null) System.setProperty(DatabaseDriverFactory.DATA_DIR_PROPERTY, dataDir.absolutePath)
        // Logs would mix with the output that agents and scripts read, so they go to stderr, and only warnings.
        Logger.setLogWriters(StderrLogWriter)
        Logger.setMinSeverity(if (verbose) Severity.Debug else Severity.Warn)
    }

    private val application = lazy {
        koinApplication {
            modules(
                dataModule,
                module {
                    single<FrequencyLists> { ResourceFrequencyLists() }
                    single { VocabularyLevelService(get(), get(), get()) }
                },
            )
        }
    }

    val koin: Koin get() = application.value.koin

    /**
     * Koin keeps single instances in the module objects, so a second command in the same process,
     * as in tests, would get this one's database and settings unless they are let go of here.
     */
    fun close() {
        if (application.isInitialized()) application.value.close()
    }

    inline fun <reified T : Any> get(): T = koin.get()

    /** The language named by `--language`, by name or ISO code, else the one being learned in the app. */
    suspend fun language(): Language {
        val languages = get<LanguageRepository>()
        val wanted = languageOption?.trim()
        if (wanted != null) {
            val all = languages.getAll()
            return all.firstOrNull { it.name.equals(wanted, ignoreCase = true) }
                ?: all.firstOrNull { LanguageCodes.codeFor(it.name).equals(wanted, ignoreCase = true) }
                ?: notFound("No language '$wanted'. `idiomiko languages list` shows them; `idiomiko languages add <name>` adds one.")
        }
        val id = get<LearningLanguageService>().ensure()
        return languages.getById(id) ?: notFound("No languages yet. Run `idiomiko init`, or add one with `idiomiko languages add <name>`.")
    }

    fun <T> encode(serializer: KSerializer<T>, value: T): String = JSON.encodeToString(serializer, value)

    companion object {
        val JSON = Json {
            prettyPrint = true
            encodeDefaults = true
        }
    }
}

/**
 * Runs a command's work: prints [value] as JSON with `--json`, else [human]'s text. Errors of the
 * app's services become exit codes, and a change made while the app is open gets a note that the
 * app shows it once reopened.
 */
fun <T> CliktCommand.respond(cli: Cli, serializer: KSerializer<T>, changes: Boolean = false, work: suspend () -> Output<T>) {
    val output = runBlocking {
        try {
            work()
        } catch (e: CliktError) {
            throw e
        } catch (e: NoSuchElementException) {
            notFound(e.message ?: "Not found")
        } catch (e: BookValidationException) {
            invalid(e.message ?: "Invalid book")
        } catch (e: CourseValidationException) {
            invalid(e.message ?: "Invalid course")
        } catch (e: LanguageValidationException) {
            invalid(e.message ?: "Invalid language")
        } catch (e: BackupException) {
            invalid(e.message ?: "Invalid backup")
        } catch (e: AccountException) {
            throw CliFailure(accountMessage(e), accountExitCode(e.problem))
        } catch (e: IllegalArgumentException) {
            invalid(e.message ?: "Invalid input")
        } catch (e: Exception) {
            Logger.d(e) { "Command failed" }
            throw CliFailure("${e::class.simpleName}: ${e.message}", ExitCode.ERROR)
        }
    }
    if (cli.json) echo(cli.encode(serializer, output.value)) else output.human?.let { if (it.isNotEmpty()) echo(it) }
    if (changes && AppInstanceLock.isAppOpen()) {
        echo("Note: Idiomiko is open; it shows this change after you close and reopen it.", err = true)
    }
}

/** A command's result, and how it reads for a person; null text prints nothing. */
class Output<T>(val value: T, val human: String?)

private object StderrLogWriter : LogWriter() {
    override fun log(severity: Severity, message: String, tag: String, throwable: Throwable?) {
        System.err.println("[$severity] $message")
        throwable?.printStackTrace(System.err)
    }
}

/** Text from `--text`, or from `--file`, where `-` reads stdin. */
fun readInput(text: String?, file: String?): String? = when {
    text != null -> text
    file == "-" -> System.`in`.bufferedReader().readText()
    file != null -> File(file).takeIf { it.isFile }?.let(::fileText) ?: notFound("No file $file")
    else -> null
}

/** A file's text: an e-book, document or web page is read as the app imports it, any other file as UTF-8 text. */
private fun fileText(file: File): String {
    if (file.extension.lowercase() !in FileTextExtractor.supportedExtensions || file.extension.lowercase() == "txt") return file.readText()
    return try {
        runBlocking { FileTextExtractor.extract(file.name, file.readBytes()).text }
    } catch (e: FileImportException) {
        invalid(e.message ?: "Could not read ${file.name}")
    }
}

/** Columns padded to line up, for the lists people read. */
fun table(headers: List<String>, rows: List<List<String>>): String {
    if (rows.isEmpty()) return ""
    val widths = headers.indices.map { i -> (rows.map { it[i].length } + headers[i].length).max().coerceAtMost(60) }
    fun line(cells: List<String>) = cells.mapIndexed { i, cell ->
        val clipped = if (cell.length > widths[i]) cell.take(widths[i] - 1) + "…" else cell
        if (i == cells.lastIndex) clipped else clipped.padEnd(widths[i])
    }.joinToString("  ").trimEnd()
    return (listOf(line(headers)) + rows.map(::line)).joinToString("\n")
}

private fun accountMessage(e: AccountException): String = when (e.problem) {
    AccountProblem.NOT_SET_UP -> "No account service is set up; set IDIOMIKO_API_URL to its address"
    AccountProblem.OFFLINE -> "The account service cannot be reached: ${e.message}"
    else -> e.message ?: e.problem.name
}

private fun accountExitCode(problem: AccountProblem): Int = when (problem) {
    AccountProblem.NOT_FOUND -> ExitCode.NOT_FOUND
    AccountProblem.EMAIL_TAKEN, AccountProblem.BAD_CREDENTIALS, AccountProblem.WRONG_CODE, AccountProblem.SUBSCRIPTION_REQUIRED,
    AccountProblem.EMAIL_UNCONFIRMED, AccountProblem.INVALID -> ExitCode.INVALID
    else -> ExitCode.ERROR
}
