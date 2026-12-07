package com.idiomiko.feature.videos

import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.platform.UriHandler
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.runDesktopComposeUiTest
import com.idiomiko.core.ui.media.VideoProblem
import com.idiomiko.core.ui.media.VideoSource
import com.idiomiko.core.ui.theme.IdiomikoTheme
import kotlin.test.Test
import kotlin.test.assertEquals

@OptIn(ExperimentalTestApi::class)
class VideoProblemNoticeTest {
    private class Opened : UriHandler {
        val uris = mutableListOf<String>()
        override fun openUri(uri: String) {
            uris += uri
        }
    }

    @Test
    fun aYouTubeVideoThatWillNotPlayOpensOnYouTube() = runDesktopComposeUiTest {
        val opened = Opened()
        setContent {
            IdiomikoTheme {
                CompositionLocalProvider(LocalUriHandler provides opened) {
                    VideoProblemNotice(VideoProblem.Failed("The video could not be played."), VideoSource.YouTube("z4Ur8yTwQ6I"), Modifier)
                }
            }
        }
        onNodeWithTag("watch-open-youtube").performClick()
        assertEquals(listOf("https://www.youtube.com/watch?v=z4Ur8yTwQ6I"), opened.uris)
    }

    @Test
    fun aLinkVideoThatWillNotPlayHasNoYouTubeButton() = runDesktopComposeUiTest {
        setContent {
            IdiomikoTheme {
                VideoProblemNotice(VideoProblem.Failed("The video could not be played."), VideoSource.Link("https://example.com/v.mp4"), Modifier)
            }
        }
        assertEquals(0, onAllNodesWithTag("watch-open-youtube").fetchSemanticsNodes().size)
    }
}
