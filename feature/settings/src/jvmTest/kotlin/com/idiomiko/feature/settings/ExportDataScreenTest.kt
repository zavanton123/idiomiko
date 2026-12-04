package com.idiomiko.feature.settings

import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.graphics.toAwtImage
import androidx.compose.ui.test.ComposeUiTest
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.captureToImage
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.isRoot
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.runDesktopComposeUiTest
import com.idiomiko.core.data.settings.SettingsRepositoryImpl
import com.idiomiko.core.domain.export.ByteSink
import com.idiomiko.core.domain.export.ExportProgress
import com.idiomiko.core.domain.export.ReadableExportRepository
import com.idiomiko.core.ui.files.SaveTarget
import com.russhwolf.settings.MapSettings
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import java.io.ByteArrayOutputStream
import java.io.File
import javax.imageio.ImageIO
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

/** Export my data is a settings page of its own: it saves into a file chosen first, can be stopped, and runs on when the page is left. */
@OptIn(ExperimentalTestApi::class)
class ExportDataScreenTest {

    private fun export(write: suspend (ByteSink, (ExportProgress) -> Unit) -> Unit) = object : ReadableExportRepository {
        override fun fileName() = "idiomiko-export-2026-12-04_14-03"
        override suspend fun write(out: ByteSink, onProgress: (ExportProgress) -> Unit) = write(out, onProgress)
    }

    /** A file being saved, as the user chose it. */
    private class Target : SaveTarget {
        val bytes = ByteArrayOutputStream()
        var closed = false
        var discarded = false
        override fun write(bytes: ByteArray, offset: Int, length: Int) = this.bytes.write(bytes, offset, length)
        override suspend fun close() { closed = true }
        override suspend fun discard() { discarded = true }
    }

    @Test
    fun thePageSaysWhatTheExportHoldsAndReportsAFailure() = runDesktopComposeUiTest(width = 1586, height = 1000) {
        val settings = SettingsRepositoryImpl(MapSettings())
        val target = Target()
        val runner = ExportDataRunner(export { _, _ -> error("disk is full") }, openTarget = { target })
        setContent { Hosted(settings) { ExportDataScreen(onNavigate = {}, onBack = {}, viewModel = ExportDataViewModel(runner)) } }

        waitUntil(timeoutMillis = 5_000) { onAllNodes(hasText("Spreadsheets (CSV)")).fetchSemanticsNodes().isNotEmpty() }
        assertTrue(onAllNodes(hasText("Export my data") and hasClickAction()).fetchSemanticsNodes().size >= 2, "the sidebar entry and the button")
        assertTrue(onAllNodes(hasText("Backups") and hasClickAction()).fetchSemanticsNodes().isNotEmpty(), "Backups stays its own page")
        System.getenv("EXPORT_SCREENSHOT")?.let { save(it) }

        onNodeWithTag("export-my-data").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodes(hasText("Could not export your data: disk is full")).fetchSemanticsNodes().isNotEmpty() }
        assertTrue(target.discarded, "a failed export leaves no half-written file")
        assertEquals("Could not export your data: disk is full", runner.state.value.notice?.text)
    }

    @Test
    fun theExportShowsHowFarItIsOnComingBackAndCanBeCancelled() = runDesktopComposeUiTest(width = 1586, height = 1000) {
        val settings = SettingsRepositoryImpl(MapSettings())
        val target = Target()
        val runner = ExportDataRunner(
            export { out, progress ->
                out.write(byteArrayOf(1, 2, 3), 0, 3)
                progress(ExportProgress("Portuguese", 120, 400))
                awaitCancellation()
            },
            openTarget = { target },
        )
        var page by mutableStateOf(1)
        // Each page shown is a page of its own, as after going elsewhere and coming back.
        setContent { Hosted(settings) { key(page) { ExportDataScreen(onNavigate = {}, onBack = {}, viewModel = ExportDataViewModel(runner)) } } }
        waitUntil(timeoutMillis = 5_000) { onAllNodes(hasText("Anki deck")).fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("export-my-data").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodes(hasText("Making the Anki deck for Portuguese: 120 of 400 cards")).fetchSemanticsNodes().isNotEmpty() }

        page = 2
        waitForIdle()
        onNodeWithText("Making the Anki deck for Portuguese: 120 of 400 cards").assertExists()
        System.getenv("EXPORT_SCREENSHOT")?.let { save(it.replace(".png", "-deck.png")) }

        onNodeWithTag("cancel-export").performClick()
        waitUntil(timeoutMillis = 5_000) { runner.state.value.notice != null }
        waitForIdle()
        onNodeWithTag("export-my-data").assertIsEnabled()
        assertTrue(target.discarded, "the part written is removed")
        assertEquals("Export cancelled", runner.state.value.notice?.text)
    }

    @Test
    fun theExportIsWrittenIntoTheChosenFileOnceAndTold() = runBlocking<Unit> {
        var runs = 0
        val gate = CompletableDeferred<Unit>()
        val target = Target()
        var asked = 0
        val runner = ExportDataRunner(
            export { out, _ -> runs++; gate.await(); out.write("zip".encodeToByteArray(), 0, 3) },
            openTarget = { name -> asked++; assertEquals("idiomiko-export-2026-12-04_14-03", name); target },
        )
        runner.start()
        runner.start()
        withTimeout(5_000) { while (runs == 0) delay(10) }
        gate.complete(Unit)
        val done = withTimeout(5_000) { runner.state.first { !it.working && it.notice != null } }
        assertEquals(1, runs, "a second start while one runs starts nothing")
        assertEquals(1, asked)
        assertEquals("zip", target.bytes.toString())
        assertTrue(target.closed)
        assertEquals("Data exported", done.notice?.text)
    }

    @Test
    fun closingTheSaveDialogStartsNothing() = runBlocking<Unit> {
        var runs = 0
        val runner = ExportDataRunner(export { _, _ -> runs++ }, openTarget = { null })
        runner.start()
        assertEquals(0, runs)
        assertEquals(ExportDataState(), runner.state.value)
    }

    @Test
    fun aPhoneHasThePageWithItsOwnTopBar() = runDesktopComposeUiTest(width = 400, height = 1100) {
        val settings = SettingsRepositoryImpl(MapSettings())
        val runner = ExportDataRunner(export { _, _ -> error("unused") }, openTarget = { null })
        setContent { Hosted(settings) { ExportDataScreen(onNavigate = {}, onBack = {}, viewModel = ExportDataViewModel(runner)) } }
        waitUntil(timeoutMillis = 5_000) { onAllNodes(hasText("A page for your browser")).fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("export-my-data").assertExists()
        System.getenv("EXPORT_SCREENSHOT")?.let { save(it.replace(".png", "-phone.png")) }
    }

    private fun ComposeUiTest.save(path: String) {
        waitForIdle()
        ImageIO.write(onAllNodes(isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
    }
}
