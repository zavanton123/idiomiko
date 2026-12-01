package com.idiomiko.core.ui.components

import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.ScrollState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

/**
 * A scrollbar for [state] along the right edge of the Box, on the desktop, where a long page
 * gives no other sign of how far it goes; nothing on the other platforms. It lies over the
 * content's edge, so content keeps its usual padding there. [modifier] insets it.
 */
@Composable
expect fun BoxScope.EdgeScrollbar(state: ScrollState, modifier: Modifier = Modifier)

@Composable
expect fun BoxScope.EdgeScrollbar(state: LazyListState, modifier: Modifier = Modifier)

/** A scrollbar for [state] along the bottom edge of the Box, for content wider than its viewport; on the desktop only, as [EdgeScrollbar]. */
@Composable
expect fun BoxScope.BottomEdgeScrollbar(state: ScrollState, modifier: Modifier = Modifier)

@Composable
expect fun BoxScope.BottomEdgeScrollbar(state: LazyListState, modifier: Modifier = Modifier)

/** The height [BottomEdgeScrollbar] needs under a row so it doesn't cover the row's items; nothing where there is no bar. */
expect val BottomScrollbarRoom: Dp

/**
 * A row that scrolls sideways, with [BottomEdgeScrollbar] under it while it is wider than its
 * viewport. [modifier] frames the whole; [viewportModifier] goes on the row outside the
 * scrolling, as a fade at its edges; [contentModifier] inside it, where padding belongs.
 */
@Composable
fun ScrollRow(
    modifier: Modifier = Modifier,
    state: ScrollState = rememberScrollState(),
    viewportModifier: Modifier = Modifier,
    contentModifier: Modifier = Modifier,
    horizontalArrangement: Arrangement.Horizontal = Arrangement.Start,
    verticalAlignment: Alignment.Vertical = Alignment.Top,
    content: @Composable RowScope.() -> Unit,
) {
    Box(modifier) {
        Row(
            viewportModifier.horizontalScroll(state).then(contentModifier).padding(bottom = if (state.maxValue > 0) BottomScrollbarRoom else 0.dp),
            horizontalArrangement,
            verticalAlignment,
            content,
        )
        BottomEdgeScrollbar(state)
    }
}

/**
 * A column that scrolls, with [EdgeScrollbar] beside it. [modifier] frames the whole;
 * [contentModifier] goes on the column inside the scrolling, where padding belongs;
 * [scrollbarModifier] insets the bar, as inside a rounded border.
 */
@Composable
fun ScrollColumn(
    modifier: Modifier = Modifier,
    state: ScrollState = rememberScrollState(),
    contentModifier: Modifier = Modifier,
    verticalArrangement: Arrangement.Vertical = Arrangement.Top,
    horizontalAlignment: Alignment.Horizontal = Alignment.Start,
    scrollbarModifier: Modifier = Modifier,
    content: @Composable ColumnScope.() -> Unit,
) {
    Box(modifier) {
        Column(Modifier.fillMaxWidth().verticalScroll(state).then(contentModifier), verticalArrangement, horizontalAlignment, content)
        EdgeScrollbar(state, scrollbarModifier)
    }
}

/** A [LazyColumn] with [EdgeScrollbar] beside it. [modifier] frames the whole; [listModifier] goes on the list. */
@Composable
fun ScrollList(
    modifier: Modifier = Modifier,
    state: LazyListState = rememberLazyListState(),
    contentPadding: PaddingValues = PaddingValues(0.dp),
    verticalArrangement: Arrangement.Vertical = Arrangement.Top,
    listModifier: Modifier = Modifier,
    scrollbarModifier: Modifier = Modifier,
    content: LazyListScope.() -> Unit,
) {
    Box(modifier) {
        LazyColumn(Modifier.fillMaxSize().then(listModifier), state, contentPadding, verticalArrangement = verticalArrangement, content = content)
        EdgeScrollbar(state, scrollbarModifier)
    }
}
