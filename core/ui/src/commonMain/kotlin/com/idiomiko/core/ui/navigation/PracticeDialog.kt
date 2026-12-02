package com.idiomiko.core.ui.navigation

import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.staticCompositionLocalOf
import com.idiomiko.core.ui.components.LocalWindowWidth

/**
 * Shows a practice, [Route.Practice] or [Route.PracticeWords], in a dialog over the page that starts
 * it, calling back when it is closed. Null where the app does not provide it, and the practice
 * opens as a page of its own.
 */
val LocalPracticeDialog = staticCompositionLocalOf<(@Composable (route: Route, onClose: () -> Unit) -> Unit)?> { null }

/**
 * The reader's button that checks the stage a dialog over it belongs to, for the dialog to show beside its close button;
 * given the dialog's own close, which it calls first. Null in a dialog opened for anything else.
 */
val LocalStageCheck = staticCompositionLocalOf<(@Composable (onClose: () -> Unit) -> Unit)?> { null }

/** A lesson's words being learned, whose flashcards alone are gone over; [onDone] is told once every one is answered. */
class LessonCards(val termIds: List<Long>, val onDone: () -> Unit)

/** Shows a lesson's flashcards in a dialog over its text, calling back when it is closed; null where the app does not provide it. */
val LocalFlashcardsDialog = staticCompositionLocalOf<(@Composable (cards: LessonCards, onClose: () -> Unit) -> Unit)?> { null }

/**
 * A lesson's flashcards filling the space they are put in, as a phone's lesson shows them between its bar and its
 * stages, leaving by [onClose] for what they open; null where the app does not provide them.
 */
val LocalFlashcardsPanel = staticCompositionLocalOf<(@Composable (cards: LessonCards, onClose: () -> Unit) -> Unit)?> { null }

/**
 * The way to start a practice from this page: on a window wider than a phone, in the
 * [LocalPracticeDialog] shown here over the page, with [check] as its [LocalStageCheck]; on a phone, or without one, by [onNavigate].
 */
@Composable
fun rememberPracticeOpener(onNavigate: (Route) -> Unit, check: (@Composable (onClose: () -> Unit) -> Unit)? = null): (Route) -> Unit {
    val dialog = LocalPracticeDialog.current?.takeIf { !LocalWindowWidth.current.isCompact }
    var open by remember { mutableStateOf<Route?>(null) }
    open?.let { route -> CompositionLocalProvider(LocalStageCheck provides check) { dialog?.invoke(route) { open = null } } }
    return { route -> if (dialog != null) open = route else onNavigate(route) }
}
