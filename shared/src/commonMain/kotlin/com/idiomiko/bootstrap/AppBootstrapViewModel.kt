package com.idiomiko.bootstrap

import com.idiomiko.core.domain.service.StartupTimings
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import co.touchlab.kermit.Logger
import com.idiomiko.core.domain.flashcards.CardSentences
import com.idiomiko.core.domain.service.ChineseScriptService
import com.idiomiko.core.domain.service.CommandLineSetup
import com.idiomiko.core.domain.service.CutWordsMigration
import com.idiomiko.core.domain.service.BookStatsService
import com.idiomiko.core.domain.service.DemoDataService
import com.idiomiko.core.domain.service.DictionaryService
import com.idiomiko.core.domain.service.EmptyExceptionsMigration
import com.idiomiko.core.domain.service.TranslationLanguageKeeper
import com.idiomiko.core.domain.account.AccountRepository
import com.idiomiko.core.domain.service.LearningTranslations
import com.idiomiko.core.domain.service.LearningLanguageService
import com.idiomiko.core.domain.courses.CoursePackService
import com.idiomiko.core.domain.courses.PictureService
import com.idiomiko.core.domain.dictionary.PackState
import com.idiomiko.core.domain.books.BookPackService
import com.idiomiko.core.domain.courses.CourseService
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import com.idiomiko.core.domain.practice.PracticeExampleStore

sealed interface BootstrapState {
    data object Loading : BootstrapState
    data object Ready : BootstrapState
    data class Failed(val message: String) : BootstrapState
}

/**
 * Opens the database and makes sure the catalog languages exist, with demo data on first start,
 * then keeps saved translations in the native language, gives words being learned a translation
 * and flashcards a sentence, for as long as the app runs. Once the app is up, the installed desktop
 * app puts its `idiomiko` command on the PATH on its first run. It never syncs: only the reader starts a sync.
 */
class AppBootstrapViewModel(
    private val demoData: DemoDataService,
    private val bookStats: BookStatsService,
    private val dictionaries: DictionaryService,
    private val translationLanguages: TranslationLanguageKeeper,
    private val learningTranslations: LearningTranslations,
    private val practiceExamples: PracticeExampleStore,
    private val cardSentences: CardSentences,
    private val learningLanguage: LearningLanguageService,
    private val courses: CourseService,
    private val coursePacks: CoursePackService,
    private val bookPacks: BookPackService,
    /** Loads the script tables before texts are parsed, when a Chinese language is read in one script. */
    private val chineseScripts: ChineseScriptService? = null,
    /** Turns the terms saved as words a parser now cuts (Arabic's والكتاب) into the words it cuts them into. */
    private val cutWords: CutWordsMigration? = null,
    /** Mends the languages saved with an empty sentence-split exception, under which no word was found. */
    private val emptyExceptions: EmptyExceptionsMigration? = null,
    /** In the web app, takes up a sign-in made on another page of the service. */
    private val accounts: AccountRepository? = null,
    /** On the desktop, puts the `idiomiko` command on the PATH the first time the installed app runs. */
    private val commandLineSetup: CommandLineSetup? = null,
    /** The courses' photos, fetched for the course packs installed before pictures existed. */
    private val pictures: PictureService? = null,
) : ViewModel() {

    private val _state = MutableStateFlow<BootstrapState>(BootstrapState.Loading)
    val state: StateFlow<BootstrapState> = _state.asStateFlow()

    init {
        viewModelScope.launch {
            try {
                StartupTimings.mark("bootstrap starts")
                StartupTimings.step("languages") { demoData.ensureLanguages() }
                StartupTimings.step("sample courses") { courses.seedSamples() }
                StartupTimings.step("lesson pages joined") { courses.joinLessonPages() }
                StartupTimings.step("lesson questions split") { courses.splitLessonQuestions() }
                StartupTimings.step("course packs") { coursePacks.refresh() }
                StartupTimings.step("book packs") { bookPacks.refresh() }
                // The first language is the user's choice: the app asks for it.
                StartupTimings.step("learning language") { learningLanguage.ensure(pickUnchosen = false) }
                StartupTimings.step("Chinese scripts") { chineseScripts?.prepareIfUsed() }
                StartupTimings.step("cut words") { cutWords?.migrate() }
                StartupTimings.step("empty exceptions") { emptyExceptions?.migrate() }
                _state.value = BootstrapState.Ready
                StartupTimings.mark("bootstrap done, pages may show")
                commandLineSetup?.let { viewModelScope.launch { setUpCommandLine(it) } }
                pictures?.let { viewModelScope.launch { fetchPictures(it) } }
                bookStats.refreshAll()
                dictionaries.refresh()
                translationLanguages.start(viewModelScope)
                learningTranslations.start(viewModelScope)
                practiceExamples.start(viewModelScope)
                cardSentences.start(viewModelScope)
                accounts?.let { viewModelScope.launch { runCatching { it.joinSharedSignIn() } } }
            } catch (e: Exception) {
                Logger.e(e) { "Bootstrap failed" }
                _state.value = BootstrapState.Failed(e.message ?: e.toString())
            }
        }
    }

    private suspend fun fetchPictures(pictures: PictureService) {
        coursePacks.packs.value.filter { it.state is PackState.Installed }.forEach { pictures.ensureInstalled(it.pack.languageCode) }
    }

    /** Failures are only logged: the command is a convenience, and the app asks nothing about it. */
    private suspend fun setUpCommandLine(setup: CommandLineSetup) {
        try {
            val result = setup.run() ?: return
            val error = result.error
            if (error != null) Logger.w { "Could not put the idiomiko command on the PATH: $error" }
            else Logger.i { "Put the idiomiko command on the PATH at ${result.location}" + (result.pathChangedIn?.let { "; PATH changed in $it" } ?: "") }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            Logger.w(e) { "Could not set up the idiomiko command" }
        }
    }
}
