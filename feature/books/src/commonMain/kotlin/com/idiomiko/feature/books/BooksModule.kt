package com.idiomiko.feature.books

import androidx.navigation.NavDestination.Companion.hasRoute
import androidx.navigation.NavController
import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
import androidx.navigation.toRoute
import com.idiomiko.core.ui.navigation.Route
import org.koin.core.module.dsl.viewModel
import org.koin.dsl.module

val booksModule = module {
    viewModel { (archived: Boolean) -> BooksViewModel(archived, get(), get(), get(), get(), get(), get(), analytics = get()) }
    viewModel { (bookId: Long?) -> BookFormViewModel(bookId, get(), get(), get(), get(), get(), getOrNull(), analytics = get()) }
    viewModel { (bookId: Long) -> BookPagesViewModel(bookId, get(), get(), get()) }
    viewModel { FindBooksViewModel(get(), get(), get(), analytics = get()) }
    viewModel { (bookId: Long, page: Int) -> PageEditViewModel(bookId, page, get(), get(), get()) }
}

fun NavGraphBuilder.booksGraph(navController: NavController) {
    val navigate: (Route) -> Unit = { navController.navigate(it) }
    composable<Route.Books> {
        BooksScreen(archived = false, onNavigate = navigate)
    }
    composable<Route.ArchivedBooks> {
        BooksScreen(archived = true, onNavigate = navigate, onBack = { navController.popBackStack() })
    }
    composable<Route.FindBooks> { FindBooksScreen(onNavigate = navigate, onBack = { navController.popBackStack() }) }
    composable<Route.NewBook> { entry ->
        BookFormScreen(
            bookId = null,
            onNavigate = navigate,
            onBack = { navController.popBackStack() },
            onSaved = { id, _ -> navController.navigate(Route.Read(id, 1)) { popUpTo<Route.NewBook> { inclusive = true } } },
            fromWeb = entry.toRoute<Route.NewBook>().fromWeb,
        )
    }
    composable<Route.EditBook> { entry ->
        val route = entry.toRoute<Route.EditBook>()
        BookFormScreen(
            bookId = route.bookId,
            onNavigate = navigate,
            onBack = { navController.popBackStack() },
            onSaved = { _, _ -> navController.popBackStack() },
        )
    }
    composable<Route.BookPages> { entry ->
        BookPagesScreen(bookId = entry.toRoute<Route.BookPages>().bookId, onNavigate = navigate, onBack = { navController.popBackStack() })
    }
    composable<Route.EditPage> { entry ->
        val route = entry.toRoute<Route.EditPage>()
        PageEditScreen(
            bookId = route.bookId,
            page = route.page,
            onNavigate = navigate,
            onBack = { navController.popBackStack() },
            // From the book's pages the edit goes back to them; from the reader, the page edited replaces it.
            onSaved = { page ->
                if (navController.previousBackStackEntry?.destination?.hasRoute<Route.BookPages>() == true) navController.popBackStack()
                else navController.navigate(Route.Read(route.bookId, page)) { popUpTo<Route.Read> { inclusive = true } }
            },
        )
    }
}
