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
import com.idiomiko.core.domain.export.ReadableExportRepository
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
        val failing = ReadableExportRepository { error("disk is full") }
        setContent { Hosted(settings) { ExportDataScreen(onNavigate = {}, onBack = {}, viewModel = ExportDataViewModel(failing)) } }

        waitUntil(timeoutMillis = 5_000) { onAllNodes(hasText("Spreadsheets (CSV)")).fetchSemanticsNodes().isNotEmpty() }
        assertTrue(onAllNodes(hasText("Export my data") and hasClickAction()).fetchSemanticsNodes().size >= 2, "the sidebar entry and the button")
        assertTrue(onAllNodes(hasText("Backups") and hasClickAction()).fetchSemanticsNodes().isNotEmpty(), "Backups stays its own page")
        System.getenv("EXPORT_SCREENSHOT")?.let { save(it) }

        onNodeWithTag("export-my-data").performClick()
        waitUntil(timeoutMillis = 5_000) { onAllNodes(hasText("Could not export your data: disk is full")).fetchSemanticsNodes().isNotEmpty() }
    }

    @Test
    fun aPhoneHasThePageWithItsOwnTopBar() = runDesktopComposeUiTest(width = 400, height = 1100) {
        val settings = SettingsRepositoryImpl(MapSettings())
        setContent { Hosted(settings) { ExportDataScreen(onNavigate = {}, onBack = {}, viewModel = ExportDataViewModel { error("unused") }) } }
        waitUntil(timeoutMillis = 5_000) { onAllNodes(hasText("A page for your browser")).fetchSemanticsNodes().isNotEmpty() }
        onNodeWithTag("export-my-data").assertExists()
        System.getenv("EXPORT_SCREENSHOT")?.let { save(it.replace(".png", "-phone.png")) }
    }

    private fun ComposeUiTest.save(path: String) {
        waitForIdle()
        ImageIO.write(onAllNodes(isRoot())[0].captureToImage().toAwtImage(), "png", File(path))
    }
}
