package com.idiomiko.feature.settings

import com.idiomiko.core.data.db.DatabaseProvider
import com.idiomiko.core.data.repository.BookRepositoryImpl
import com.idiomiko.core.data.repository.CourseRepositoryImpl
import com.idiomiko.core.data.repository.DatabaseMaintenanceImpl
import com.idiomiko.core.data.repository.LanguageRepositoryImpl
import com.idiomiko.core.data.settings.SettingsRepositoryImpl
import com.idiomiko.core.domain.courses.Course
import com.idiomiko.core.domain.courses.CoursePack
import com.idiomiko.core.domain.courses.CoursePackService
import com.idiomiko.core.domain.courses.CoursePackStore
import com.idiomiko.core.domain.courses.CourseService
import com.idiomiko.core.domain.courses.InstalledCoursePacks
import com.idiomiko.core.domain.dictionary.DictionaryEntry
import com.idiomiko.core.domain.dictionary.DictionaryId
import com.idiomiko.core.domain.dictionary.DictionaryPack
import com.idiomiko.core.domain.dictionary.DictionaryPackStore
import com.idiomiko.core.domain.repository.DictionaryRepository
import com.idiomiko.core.domain.service.BookService
import com.idiomiko.core.domain.service.ClearDataService
import com.idiomiko.core.domain.service.DemoDataService
import com.idiomiko.core.domain.service.DictionaryService
import com.idiomiko.core.domain.service.LanguageService
import com.idiomiko.core.domain.service.LocalSpeech
import com.idiomiko.core.domain.service.LocalTranslation
import com.idiomiko.core.domain.service.SpeechAudioCache

/** Clearing a device that has nothing downloaded: only the library in [provider] goes. */
internal fun clearDataService(provider: DatabaseProvider, settings: SettingsRepositoryImpl): ClearDataService {
    val languages = LanguageRepositoryImpl(provider)
    val books = BookRepositoryImpl(provider)
    val bookService = BookService(books, languages)
    return ClearDataService(
        DemoDataService(DatabaseMaintenanceImpl(provider), languages, books, LanguageService(languages, bookService, settings), settings),
        CoursePackService(NoCoursePacks, CourseService(books, languages, bookService, CourseRepositoryImpl(provider), InstalledCoursePacks(NoCoursePacks))),
        DictionaryService(NoDictionaries, NoDictionaries),
        LocalSpeech(emptyList()),
        LocalTranslation(null),
        NoAudio,
        settings,
    )
}

private object NoCoursePacks : CoursePackStore {
    override suspend fun installedSize(pack: CoursePack): Long? = null
    override suspend fun install(pack: CoursePack, onProgress: (Float?) -> Unit) {}
    override suspend fun remove(pack: CoursePack) {}
    override suspend fun courseIds(pack: CoursePack): Set<String> = emptySet()
    override suspend fun courses(pack: CoursePack): List<Course> = emptyList()
}

private object NoDictionaries : DictionaryPackStore, DictionaryRepository {
    override suspend fun installedSize(pack: DictionaryPack): Long? = null
    override suspend fun install(pack: DictionaryPack, onProgress: (Float?) -> Unit) {}
    override suspend fun remove(pack: DictionaryPack) {}
    override suspend fun isAvailable(dictionary: DictionaryId) = false
    override suspend fun entries(dictionary: DictionaryId, wordLc: String) = emptyList<DictionaryEntry>()
    override suspend fun lemmas(dictionary: DictionaryId, formLc: String) = emptyList<String>()
    override suspend fun close(dictionary: DictionaryId) {}
}

private object NoAudio : SpeechAudioCache {
    override suspend fun read(key: String): ByteArray? = null
    override suspend fun write(key: String, audio: ByteArray) {}
    override suspend fun clear() {}
}

/** An account to be signed in to, or not, for the pages that offer the account's data too. */
internal class FixtureAccounts(email: String?) : com.idiomiko.core.domain.account.AccountRepository {
    override val available = true
    override val signedIn = kotlinx.coroutines.flow.MutableStateFlow(email)
    override suspend fun register(email: String, password: String): com.idiomiko.core.domain.account.AccountInfo = error("not here")
    override suspend fun signIn(email: String, password: String): com.idiomiko.core.domain.account.AccountInfo = error("not here")
    override suspend fun signOut() { signedIn.value = null }
    override suspend fun account(): com.idiomiko.core.domain.account.AccountInfo = error("not here")
    override suspend fun sendConfirmationCode() {}
    override suspend fun confirmEmail(code: String) {}
    override suspend fun forgotPassword(email: String) {}
    override suspend fun resetPassword(email: String, code: String, password: String) {}
    override suspend fun devices() = emptyList<com.idiomiko.core.domain.account.SignedInDevice>()
    override suspend fun signOutDevice(id: String) {}
    override suspend fun deleteAccount() {}
    override suspend fun reportPurchase(receipt: com.idiomiko.core.domain.account.StoreReceipt) {}
    override suspend fun signInClients() = com.idiomiko.core.domain.account.SignInClients()
    override suspend fun signInWith(provider: com.idiomiko.core.domain.account.SignInProvider, idToken: String): com.idiomiko.core.domain.account.AccountInfo = error("not here")
}

/** The account's side of clearing: counts the clearings and rejoinings; [refusal] fails the next ones and the syncs. */
internal class FixtureSync(var refusal: com.idiomiko.core.domain.account.AccountProblem? = null) : com.idiomiko.core.domain.account.LibrarySync {
    var clears = 0
    var rejoins = 0
    var syncs = 0
    override suspend fun syncNow(progress: (com.idiomiko.core.domain.account.SyncProgress) -> Unit): com.idiomiko.core.domain.account.SyncSummary {
        refusal?.let { throw com.idiomiko.core.domain.account.AccountException(it, "Refused") }
        syncs++
        return com.idiomiko.core.domain.account.SyncSummary(0, 0, 0)
    }
    override suspend fun needsCombining() = false
    override suspend fun clearAccount() {
        refusal?.let { throw com.idiomiko.core.domain.account.AccountException(it, "Refused") }
        clears++
    }
    override suspend fun rejoinClearedAccount() {
        rejoins++
        refusal = null
    }
}
