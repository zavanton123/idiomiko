package com.idiomiko.feature.settings

import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.runDesktopComposeUiTest
import androidx.compose.ui.graphics.toAwtImage
import com.idiomiko.core.data.db.DatabaseDriverFactory
import com.idiomiko.core.data.db.DatabaseProvider
import com.idiomiko.core.data.repository.BookRepositoryImpl
import com.idiomiko.core.data.repository.LanguageRepositoryImpl
import com.idiomiko.core.data.settings.SettingsRepositoryImpl
import com.idiomiko.core.domain.account.AccountClearing
import com.idiomiko.core.domain.account.AccountProblem
import com.idiomiko.core.domain.account.SyncRunner
import com.idiomiko.core.domain.model.BookDraft
import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.service.BookService
import com.russhwolf.settings.MapSettings
import kotlinx.coroutines.runBlocking
import java.io.File
import kotlin.test.Test
import kotlin.test.assertEquals

/** A sync that finds the account cleared on another device asks what to do with this one's library. */
@OptIn(ExperimentalTestApi::class)
class AccountClearedDialogTest {
    private class Device {
        val provider = DatabaseProvider(DatabaseDriverFactory(File.createTempFile("idiomiko-cleared", ".db").also { it.delete() }))
        val books = BookRepositoryImpl(provider)
        val settings = SettingsRepositoryImpl(MapSettings())
        val sync = FixtureSync(refusal = AccountProblem.ACCOUNT_CLEARED)
        val runner = SyncRunner(sync)
        val viewModel = AccountClearedViewModel(runner, AccountClearing(sync, runner, clearDataService(provider, settings)))

        init {
            runBlocking {
                val languages = LanguageRepositoryImpl(provider)
                BookService(books, languages).create(BookDraft(languageId = languages.save(Language(name = "Portuguese")), title = "O lobo", text = "O lobo dorme."))
            }
        }

        fun syncFails() = runBlocking { runCatching { runner.syncNow() } }
    }

    @Test
    fun keepingTheLibrarySendsItToTheAccount() = runDesktopComposeUiTest(width = 900, height = 700) {
        val device = Device()
        setContent { Hosted(device.settings) { AccountClearedPrompt(device.viewModel) } }
        onNodeWithTag("account-cleared-dialog").assertDoesNotExist()
        device.syncFails()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTagCount("account-cleared-dialog") == 1 }
        System.getenv("CLEARED_SCREENSHOT")?.let { path ->
            waitForIdle()
            javax.imageio.ImageIO.write(onAllNodes(androidx.compose.ui.test.isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
        }
        onNodeWithTag("account-cleared-keep").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTagCount("account-cleared-dialog") == 0 }
        assertEquals(1, device.sync.rejoins)
        assertEquals(1, device.sync.syncs)
        assertEquals(1, runBlocking { device.books.getBooks() }.size, "the library stays")
    }

    @Test
    fun clearingThisDeviceTooEmptiesIt() = runDesktopComposeUiTest(width = 900, height = 700) {
        val device = Device()
        setContent { Hosted(device.settings) { AccountClearedPrompt(device.viewModel) } }
        device.syncFails()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTagCount("account-cleared-dialog") == 1 }
        onNodeWithTag("account-cleared-clear").performClick()
        waitUntil(timeoutMillis = 10_000) { onAllNodesWithTagCount("account-cleared-dialog") == 0 }
        assertEquals(emptyList(), runBlocking { device.books.getBooks() })
        assertEquals(1, device.sync.syncs)
    }

    @Test
    fun putOffItIsAskedAgainAtTheNextSync() = runDesktopComposeUiTest(width = 900, height = 700) {
        val device = Device()
        setContent { Hosted(device.settings) { AccountClearedPrompt(device.viewModel) } }
        device.syncFails()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTagCount("account-cleared-dialog") == 1 }
        onNodeWithTag("account-cleared-later").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTagCount("account-cleared-dialog") == 0 }
        device.syncFails()
        waitUntil(timeoutMillis = 5_000) { onAllNodesWithTagCount("account-cleared-dialog") == 1 }
        assertEquals(0, device.sync.rejoins)
    }
}

@OptIn(ExperimentalTestApi::class)
private fun androidx.compose.ui.test.ComposeUiTest.onAllNodesWithTagCount(tag: String) =
    onAllNodes(androidx.compose.ui.test.hasTestTag(tag)).fetchSemanticsNodes().size
