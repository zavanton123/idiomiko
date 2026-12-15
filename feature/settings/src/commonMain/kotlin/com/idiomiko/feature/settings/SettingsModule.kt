package com.idiomiko.feature.settings

import org.koin.compose.viewmodel.koinViewModel
import androidx.navigation.NavController
import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
import com.idiomiko.core.ui.components.SettingsMenuScreen
import com.idiomiko.core.ui.navigation.Route
import com.idiomiko.core.ui.sellsInStore
import com.idiomiko.core.ui.storeBuild
import com.idiomiko.core.domain.account.IdentitySignIn
import com.idiomiko.core.domain.account.InPlaceCheckout
import com.idiomiko.core.domain.account.StorePurchases
import com.idiomiko.core.domain.account.Subscriptions
import com.idiomiko.core.domain.service.LearningLanguageService
import kotlinx.coroutines.flow.map
import org.koin.core.module.dsl.viewModel
import org.koin.dsl.module

val settingsModule = module {
    viewModel { SettingsViewModel(get()) }
    single { ExportDataRunner(get()) }
    viewModel { ExportDataViewModel(get()) }
    viewModel { UpdatesViewModel(get(), getOrNull()) }
    viewModel { PersonalSchedulingViewModel(get(), get()) }
    viewModel { RetentionHelpViewModel(get(), get()) }
    viewModel { DictionaryImportViewModel(get()) }
    viewModel { SpeechViewModel(get(), get(), get(), getOrNull(), get(), get()) }
    viewModel { OfflineTranslationViewModel(get(), get(), get(), get()) }
    viewModel { BackupViewModel(get()) }
    viewModel { ClearDataViewModel(get(), get(), get(), get()) }
    viewModel {
        AccountViewModel(
            get(), get(), (if (sellsInStore) getOrNull<StorePurchases>() else null)?.let { Subscriptions(it, get()) }, getOrNull<IdentitySignIn>(),
            knownWords = get<LearningLanguageService>().observeKnownWordCounts().map { it.values.sum() },
            analytics = get(),
            storeBuild = storeBuild,
            requests = get(),
            inPlaceCheckout = getOrNull<InPlaceCheckout>(),
            clearing = get(),
        )
    }
    viewModel { SyncPromptViewModel(get(), get(), storeBuild, get()) }
    viewModel { AccountClearedViewModel(get(), get()) }
    single { AccountRequests() }
    viewModel { AccountBadgeViewModel(get()) }
}

fun NavGraphBuilder.settingsGraph(navController: NavController) {
    val navigate: (Route) -> Unit = { navController.navigate(it) }
    composable<Route.Settings> { SettingsScreen(onNavigate = navigate, onBack = { navController.popBackStack() }) }
    composable<Route.SettingsMenu> { SettingsMenuScreen(onNavigate = navigate, onBack = { navController.popBackStack() }) }
    composable<Route.Goals> { GoalsScreen(onNavigate = navigate, onBack = { navController.popBackStack() }) }
    composable<Route.PlaylistSettings> { PlaylistSettingsScreen(onNavigate = navigate, onBack = { navController.popBackStack() }) }
    composable<Route.Shortcuts> { ShortcutsScreen(onNavigate = navigate, onBack = { navController.popBackStack() }) }
    composable<Route.Speech> { SpeechScreen(onNavigate = navigate, onBack = { navController.popBackStack() }) }
    composable<Route.FlashcardSettings> { FlashcardSettingsScreen(onNavigate = navigate, onBack = { navController.popBackStack() }, personal = koinViewModel(), retention = koinViewModel()) }
    composable<Route.OfflineTranslation> { OfflineTranslationScreen(onNavigate = navigate, onBack = { navController.popBackStack() }) }
    composable<Route.Backups> {
        BackupScreen(
            onNavigate = navigate,
            onBack = { navController.popBackStack() },
            // Screens opened before the restore show data that is gone, so the app starts over from the books.
            onRestored = { navController.navigate(Route.Courses) { popUpTo<Route.Courses> { inclusive = true } } },
        )
    }
    composable<Route.ExportData> { ExportDataScreen(onNavigate = navigate, onBack = { navController.popBackStack() }, viewModel = koinViewModel()) }
    composable<Route.ClearData> {
        ClearDataScreen(
            onNavigate = navigate,
            onBack = { navController.popBackStack() },
            // As after a restore, once the result of the clearing was seen.
            onCleared = { navController.navigate(Route.Courses) { popUpTo<Route.Courses> { inclusive = true } } },
        )
    }
    composable<Route.Plans> { PlansScreen(onNavigate = navigate, onBack = { navController.popBackStack() }) }
    composable<Route.Account> {
        AccountScreen(
            onNavigate = navigate,
            onBack = { navController.popBackStack() },
        )
    }
    composable<Route.About> { AboutScreen(onNavigate = navigate, onBack = { navController.popBackStack() }) }
    composable<Route.Updates> { UpdatesScreen(onNavigate = navigate, onBack = { navController.popBackStack() }) }
    composable<Route.ExperimentalFeatures> { ExperimentalFeaturesScreen(onNavigate = navigate, onBack = { navController.popBackStack() }) }
}
