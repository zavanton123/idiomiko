package com.idiomiko.core.ui.components

import androidx.compose.foundation.ScrollState
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp

@Composable
actual fun BoxScope.EdgeScrollbar(state: ScrollState, modifier: Modifier) = Unit

@Composable
actual fun BoxScope.EdgeScrollbar(state: LazyListState, modifier: Modifier) = Unit

@Composable
actual fun BoxScope.BottomEdgeScrollbar(state: ScrollState, modifier: Modifier) = Unit

@Composable
actual fun BoxScope.BottomEdgeScrollbar(state: LazyListState, modifier: Modifier) = Unit

actual val BottomScrollbarRoom: Dp = 0.dp
