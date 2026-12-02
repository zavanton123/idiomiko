package com.idiomiko.feature.news

import androidx.navigation.NavController
import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
import com.idiomiko.core.ui.navigation.Route
import org.koin.core.module.dsl.viewModel
import org.koin.dsl.module

val newsModule = module {
    viewModel { NewsViewModel(get(), get(), get(), analytics = get()) }
    viewModel { WikipediaViewModel(get(), get(), get(), analytics = get()) }
    viewModel { MyArticlesViewModel(get(), get(), get(), get()) }
}

fun NavGraphBuilder.newsGraph(navController: NavController) {
    composable<Route.News> { NewsScreen(onNavigate = { navController.navigate(it) }) }
}
