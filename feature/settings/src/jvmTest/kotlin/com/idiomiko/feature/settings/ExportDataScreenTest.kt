package com.idiomiko.feature.settings

import androidx.compose.ui.graphics.toAwtImage
import androidx.compose.ui.test.ComposeUiTest
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.isRoot
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.runDesktopComposeUiTest
import com.idiomiko.core.data.settings.SettingsRepositoryImpl
import com.idiomiko.core.domain.export.ExportProgress
import com.idiomiko.core.domain.export.ReadableExport
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.onNodeWithText
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import com.idiomiko.core.domain.export.ReadableExportRepository
import kotlinx.coroutines.awaitCancellation
import com.russhwolf.settings.MapSettings
import java.io.File
import javax.imageio.ImageIO
import kotlin.test.Test
import kotlin.test.assertTrue

/** Export my data is a settings page of its own, apart from the backups. */
@OptIn(ExperimentalTestApi::class)
class ExportDataScreenTest {

    @Test
    fun thePageSaysWhatTheExportHoldsAndReportsAFailure() = runDesktopComposeUiTest(width = 1586, height = 1000) {
        val settings = SettingsRepositoryImpl(MapSettings())
        val failing = ReadableExportRepository { _ -> error("disk is full") }
        setContent { Hosted(settings) { ExportDataScreen(onNavigate = {}, onBack = {}, viewModel = ExportDataViewModel(ExportDataRunner(failing))) } }

        waitUntil(timeoutMillis = 5_000) { onAllNodes(hasText("Spreadsheets (CSV)")).fetchSemanticsNodes().isNotEmpty() }
        assertTrue(onAllNodes(hasText("Export my data") and hasClickAction()).fetchSemanticsNodes().size >= 2, "the sidebar entry and the button")
        assertTrue(onAllNodes(hasText("Backups") and hasClickAction()).fetchSemanticsNodes().isNotEmpty(), "Backups stays its own page")
        System.getenv("EXPORT_SCREENSHOT")?.let { save(it) }

        onNodeWithTag("export-my-data").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodes(hasText("Could not export your data: disk is full")).fetchSemanticsNodes().isNotEmpty() }
    }

    @Test
    fun theAnkiDeckBeingMadeShowsHowFarItIs() = runDesktopComposeUiTest(width = 1586, height = 1000) {
        val settings = SettingsRepositoryImpl(MapSettings())
        val slow = ReadableExportRepository { progress -> progress(ExportProgress("Portuguese", 120, 400)); awaitCancellation() }
        val runner = ExportDataRunner(slow)
        var page by mutableStateOf(1)
        // Each page shown is a page of its own, as after going elsewhere and coming back.
        setContent { Hosted(settings) { key(page) { ExportDataScreen(onNavigate = {}, onBack = {}, viewModel = ExportDataViewModel(runner)) } } }
        waitUntil(timeoutMillis = 5_000) { onAllNodes(hasText("Anki deck")).fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("export-my-data").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodes(hasText("Making the Anki deck for Portuguese: 120 of 400 cards")).fetchSemanticsNodes().isNotEmpty() }

        page = 2
        waitForIdle()
        onNodeWithText("Making the Anki deck for Portuguese: 120 of 400 cards").assertExists()
        onNodeWithTag("export-my-data").assertIsNotEnabled()
        System.getenv("EXPORT_SCREENSHOT")?.let { save(it.replace(".png", "-deck.png")) }
    }

    @Test
    fun theExportRunsOnceAndWaitsForThePageWhenItIsDone() = runBlocking<Unit> {
        var runs = 0
        val gate = CompletableDeferred<Unit>()
        val runner = ExportDataRunner(ReadableExportRepository { _ -> runs++; gate.await(); ReadableExport("idiomiko-export", byteArrayOf(1)) })
        runner.start()
        runner.start()
        withTimeout(5_000) { while (!runner.state.value.working) delay(10) }
        gate.complete(Unit)
        val done = withTimeout(5_000) { runner.state.first { it.ready != null } }
        assertEquals(1, runs, "a second start while one runs starts nothing")
        assertEquals("idiomiko-export", done.ready?.name)
        assertFalse(done.working)
        assertFalse(done.offered, "nobody was asked where to save it yet")
    }

    @Test
    fun anExportDoneWhileAwayIsOfferedOnReturnAndStaysUntilSaved() = runDesktopComposeUiTest(width = 1586, height = 1000) {
        val settings = SettingsRepositoryImpl(MapSettings())
        val answers = ArrayDeque(listOf(false, true))
        val asked = mutableListOf<String>()
        val runner = ExportDataRunner(
            ReadableExportRepository { _ -> ReadableExport("idiomiko-export", byteArrayOf(1)) },
            saveFile = { asked += it.name; answers.removeFirst() },
        )
        // Started and finished with no page shown, as when the user went elsewhere meanwhile.
        runner.start()
        runBlocking { withTimeout(5_000) { runner.state.first { it.ready != null } } }
        assertEquals(emptyList(), asked, "no dialog opens over another page")

        setContent { Hosted(settings) { ExportDataScreen(onNavigate = {}, onBack = {}, viewModel = ExportDataViewModel(runner)) } }
        waitUntil(timeoutMillis = 5_000) { asked.size == 1 }
        // The dialog was closed, so the export stays, with a button to save it.
        waitUntil(timeoutMillis = 5_000) { onAllNodes(hasText("Your export is ready.")).fetchSemanticsNodes().isNotEmpty() }
        System.getenv("EXPORT_SCREENSHOT")?.let { save(it.replace(".png", "-ready.png")) }
        assertEquals(1, asked.size, "the dialog opens by itself once only")
        onNodeWithTag("save-export").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodes(hasText("Data exported")).fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("export-my-data").assertExists()
        assertEquals(2, asked.size)
    }

    @Test
    fun aPhoneHasThePageWithItsOwnTopBar() = runDesktopComposeUiTest(width = 400, height = 1100) {
        val settings = SettingsRepositoryImpl(MapSettings())
        setContent { Hosted(settings) { ExportDataScreen(onNavigate = {}, onBack = {}, viewModel = ExportDataViewModel(ExportDataRunner(ReadableExportRepository { _ -> error("unused") }))) } }
        waitUntil(timeoutMillis = 5_000) { onAllNodes(hasText("A page for your browser")).fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("export-my-data").assertExists()
        System.getenv("EXPORT_SCREENSHOT")?.let { save(it.replace(".png", "-phone.png")) }
    }

    private fun ComposeUiTest.save(path: String) {
        waitForIdle()
        ImageIO.write(onAllNodes(isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
    }
}
