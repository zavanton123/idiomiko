package com.idiomiko.feature.flashcards

import androidx.navigation.NavController
import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
import androidx.navigation.toRoute
import com.idiomiko.core.ui.navigation.Route
import org.koin.core.module.dsl.viewModel
import org.koin.dsl.module

val flashcardsModule = module {
    viewModel { params -> FlashcardsViewModel(get(), get(), get(), get(), get(), get(), get(), books = get(), sentences = get(), speech = getOrNull(), lesson = params.getOrNull(), analytics = get(), reading = get()) }
    viewModel { BrowseFlashcardsViewModel(get(), get(), get(), get(), deckExport = get(), sentences = get()) }
}

fun NavGraphBuilder.flashcardsGraph(navController: NavController) {
    composable<Route.Flashcards> { entry ->
        FlashcardsScreen(onNavigate = { navController.navigate(it) }, onBack = { navController.popBackStack() }, limit = entry.toRoute<Route.Flashcards>().limit)
    }
    composable<Route.BrowseFlashcards> { entry ->
        BrowseFlashcardsScreen(termId = entry.toRoute<Route.BrowseFlashcards>().termId, onNavigate = { navController.navigate(it) }, onBack = { navController.popBackStack() })
    }
}
