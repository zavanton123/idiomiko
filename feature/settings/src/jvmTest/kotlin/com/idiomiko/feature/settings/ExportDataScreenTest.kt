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
        setContent { Hosted(settings) { ExportDataScreen(onNavigate = {}, onBack = {}, viewModel = ExportDataViewModel(failing)) } }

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
        setContent { Hosted(settings) { ExportDataScreen(onNavigate = {}, onBack = {}, viewModel = ExportDataViewModel(slow)) } }
        waitUntil(timeoutMillis = 5_000) { onAllNodes(hasText("Anki deck")).fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("export-my-data").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodes(hasText("Making the Anki deck for Portuguese: 120 of 400 cards")).fetchSemanticsNodes().isNotEmpty() }
        System.getenv("EXPORT_SCREENSHOT")?.let { save(it.replace(".png", "-deck.png")) }
    }

    @Test
    fun aPhoneHasThePageWithItsOwnTopBar() = runDesktopComposeUiTest(width = 400, height = 1100) {
        val settings = SettingsRepositoryImpl(MapSettings())
        setContent { Hosted(settings) { ExportDataScreen(onNavigate = {}, onBack = {}, viewModel = ExportDataViewModel { _ -> error("unused") }) } }
        waitUntil(timeoutMillis = 5_000) { onAllNodes(hasText("A page for your browser")).fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("export-my-data").assertExists()
        System.getenv("EXPORT_SCREENSHOT")?.let { save(it.replace(".png", "-phone.png")) }
    }

    private fun ComposeUiTest.save(path: String) {
        waitForIdle()
        ImageIO.write(onAllNodes(isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
    }
}
