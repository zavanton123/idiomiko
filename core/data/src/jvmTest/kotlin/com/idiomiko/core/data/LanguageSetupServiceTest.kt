package com.idiomiko.core.data

import com.idiomiko.core.domain.ocr.OcrPack
import com.idiomiko.core.domain.ocr.OcrReadiness
import com.idiomiko.core.domain.ocr.TextRecognizer
import com.idiomiko.core.domain.practice.SpeechRecognitionSetup
import com.idiomiko.core.domain.practice.RecognitionQuality
import com.idiomiko.core.domain.practice.RecognitionModel
import com.russhwolf.settings.MapSettings
import com.idiomiko.core.data.db.DatabaseDriverFactory
import com.idiomiko.core.data.db.DatabaseProvider
import com.idiomiko.core.data.repository.BookRepositoryImpl
import com.idiomiko.core.data.repository.CourseRepositoryImpl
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
import com.idiomiko.core.domain.model.Language
import com.idiomiko.core.domain.repository.DictionaryRepository
import com.idiomiko.core.domain.service.BookService
import com.idiomiko.core.domain.service.DictionaryService
import com.idiomiko.core.domain.service.LanguageSetupService
import com.idiomiko.core.domain.books.BookPack
import com.idiomiko.core.domain.books.BookPackService
import com.idiomiko.core.domain.books.BookPackStore
import com.idiomiko.core.domain.books.PackedBook
import com.idiomiko.core.domain.service.LanguageAssets
import com.idiomiko.core.domain.service.NetworkStatus
import kotlinx.coroutines.flow.MutableSharedFlow
import com.idiomiko.core.domain.service.LocalPackage
import com.idiomiko.core.domain.service.LocalSentenceTranslator
import com.idiomiko.core.domain.service.LocalSpeech
import com.idiomiko.core.domain.service.LocalSpeechEngine
import com.idiomiko.core.domain.service.LocalTranslation
import com.idiomiko.core.domain.service.LocalTranslationProblem
import com.idiomiko.core.domain.service.SetupFileKind
import com.idiomiko.core.domain.service.SetupKind
import com.idiomiko.core.domain.service.SetupState
import com.idiomiko.core.domain.service.SetupStatus
import com.idiomiko.core.domain.service.SpeechEngine
import com.idiomiko.core.domain.service.SpeechPackage
import com.idiomiko.core.domain.service.SpeechVoice
import com.idiomiko.core.domain.service.TranslationEngine
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import java.io.File
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

/** A newly chosen language is offered what it lacks: its courses, dictionary, a voice and translation models. */
class LanguageSetupServiceTest {
    private class FakeCoursePacks : CoursePackStore {
        val installed = mutableSetOf<String>()
        override suspend fun installedSize(pack: CoursePack): Long? = if (pack.id in installed) 1_000 else null
        override suspend fun install(pack: CoursePack, onProgress: (Float?) -> Unit) { installed += pack.id }
        override suspend fun remove(pack: CoursePack) { installed -= pack.id }
        override suspend fun courseIds(pack: CoursePack): Set<String> = if (pack.id in installed) setOf("${pack.languageCode}-mini-0100") else emptySet()
        override suspend fun courses(pack: CoursePack): List<Course> = emptyList()
    }

    private class FakeDictionaries : DictionaryPackStore, DictionaryRepository {
        val installed = mutableSetOf<DictionaryId>()
        override suspend fun installedSize(pack: DictionaryPack): Long? = if (pack.id in installed) 1_000 else null
        override suspend fun install(pack: DictionaryPack, onProgress: (Float?) -> Unit) { installed += pack.id }
        override suspend fun remove(pack: DictionaryPack) { installed -= pack.id }
        override suspend fun isAvailable(dictionary: DictionaryId) = dictionary in installed
        override suspend fun entries(dictionary: DictionaryId, wordLc: String) = emptyList<DictionaryEntry>()
        override suspend fun lemmas(dictionary: DictionaryId, formLc: String) = emptyList<String>()
        override suspend fun close(dictionary: DictionaryId) {}
    }

    /** Piper with one Portuguese voice and a runtime that may still need installing. */
    private class FakePiper(var ready: Boolean) : LocalSpeechEngine {
        val voices = mutableSetOf<String>()
        override val engine = SpeechEngine.PIPER
        override val displayName = "Piper"
        override val description = ""
        override val packagesDescription = ""
        override val hasRuntimeSetup = true
        override val progress = MutableStateFlow<String?>(null)
        override suspend fun status() = ""
        override suspend fun isReady() = ready
        override suspend fun setUp(): String { ready = true; return "ok" }
        override suspend fun packages() = listOf(
            SpeechPackage("pt_BR-cadu-low", "Cadu (low)", "pt", "Portuguese", 20_000_000, "pt_BR-cadu-low" in voices),
            SpeechPackage("pt_BR-faber-medium", "Faber (medium)", "pt", "Portuguese", 60_000_000, "pt_BR-faber-medium" in voices),
        )
        override suspend fun installPackage(id: String) { voices += id }
        override suspend fun removePackage(id: String) { voices -= id }
        override suspend fun voices(languageCode: String) = if (ready && languageCode == "pt") voices.map { SpeechVoice(it, it, "pt") } else emptyList()
        override suspend fun synthesize(text: String, languageCode: String, voiceId: String?, speed: Float): ByteArray? = null
    }

    /** Kokoro: one model with voices for English and Portuguese. */
    private class FakeKokoro : LocalSpeechEngine {
        var installed = false
        var downloads = 0
        override val engine = SpeechEngine.KOKORO
        override val displayName = "Kokoro"
        override val description = ""
        override val packagesDescription = ""
        override val hasRuntimeSetup = false
        override val progress = MutableStateFlow<String?>(null)
        override suspend fun status() = ""
        override suspend fun isReady() = true
        override suspend fun setUp() = "ok"
        override suspend fun packages() = listOf(SpeechPackage("kokoro-v1.0", "Kokoro model with 3 voices", null, "English, Portuguese", 120_000_000, installed))
        override suspend fun installPackage(id: String) { installed = true; downloads++ }
        override suspend fun removePackage(id: String) { installed = false }
        override fun packageVoices(id: String, languageCode: String) =
            if (languageCode == "pt") listOf(SpeechVoice("pf_dora", "Dora (Brazilian, female)", "pt"), SpeechVoice("pm_alex", "Alex (Brazilian, male)", "pt")) else emptyList()
        override suspend fun voices(languageCode: String) = if (installed && languageCode == "pt") listOf(SpeechVoice("pf_dora", "Dora", "pt")) else emptyList()
        override suspend fun synthesize(text: String, languageCode: String, voiceId: String?, speed: Float): ByteArray? = null
    }

    private class FakeTranslator(var runtime: Boolean = true) : LocalSentenceTranslator {
        val models = mutableSetOf<String>()
        override val displayName = "Argos Translate"
        override val description = ""
        override val packagesDescription = ""
        override val hasRuntimeSetup = true
        override val lastError = MutableStateFlow<LocalTranslationProblem?>(null)
        override val progress = MutableStateFlow<String?>(null)
        override suspend fun status() = ""
        override suspend fun prepare(fromCode: String, toCode: String, fromName: String, toName: String) {}
        override suspend fun canTranslate(fromCode: String, toCode: String) = "$fromCode-$toCode" in models
        override suspend fun installModels(fromCode: String, toCode: String) {}
        override suspend fun setUp(): String { runtime = true; return "ok" }
        override suspend fun runtimeDownloadSize(): Long? = if (runtime) null else 200_000_000
        override fun knownPackages() = listOf(LocalPackage("pt", "en", "Portuguese", "English", false, 50_000_000))
        override suspend fun packages(): List<LocalPackage> {
            check(runtime) { "not set up" }
            return listOf(LocalPackage("pt", "en", "Portuguese", "English", "pt-en" in models, 50_000_000))
        }
        override suspend fun installPackage(fromCode: String, toCode: String) { models += "$fromCode-$toCode" }
        override suspend fun removePackage(fromCode: String, toCode: String) { models -= "$fromCode-$toCode" }
        override suspend fun translate(text: String, language: Language): String? = null
    }

    private class FakeRecognition : SpeechRecognitionSetup {
        val installed = mutableSetOf<RecognitionQuality>()
        override val progress = MutableStateFlow<String?>(null)
        override suspend fun models(): List<RecognitionModel> {
            val runtime = if (installed.isEmpty()) 100_000_000L else 0L
            return listOf(
                RecognitionModel(RecognitionQuality.MEDIUM, runtime + 486_000_000, RecognitionQuality.MEDIUM in installed, runtime, "small"),
                RecognitionModel(RecognitionQuality.HIGH, runtime + 1_622_000_000, RecognitionQuality.HIGH in installed, runtime, "large-v3-turbo"),
            )
        }
        override fun supports(languageCode: String) = languageCode != "tpi"
        override suspend fun install(quality: RecognitionQuality) { installed += quality }
        override suspend fun remove(quality: RecognitionQuality) { installed -= quality }
    }

    private val provider = DatabaseProvider(DatabaseDriverFactory(File.createTempFile("idiomiko-setup", ".db").also { it.delete() }))
    private val languages = LanguageRepositoryImpl(provider)
    private val books = BookRepositoryImpl(provider)
    private val settings = SettingsRepositoryImpl(MapSettings())
    private val coursePackStore = FakeCoursePacks()
    private val coursePacks = CoursePackService(
        coursePackStore,
        CourseService(books, languages, BookService(books, languages), CourseRepositoryImpl(provider), InstalledCoursePacks(coursePackStore)),
    )
    private val dictionaryStore = FakeDictionaries()
    private val piper = FakePiper(ready = true)
    private val translator = FakeTranslator()
    private val setup = LanguageSetupService(
        languages, settings, coursePacks, DictionaryService(dictionaryStore, dictionaryStore), LocalSpeech(listOf(piper)), LocalTranslation(translator),
    )

    @Test
    fun everythingMissingIsOfferedAndInstalledInOrder() = runBlocking {
        settings.update { it.copy(speechEngine = SpeechEngine.SYSTEM) }
        val id = languages.save(Language(name = "Portuguese"))
        val all = setup.missing(id)
        assertEquals(listOf(SetupKind.COURSES, SetupKind.DICTIONARY, SetupKind.VOICE, SetupKind.VOICE, SetupKind.TRANSLATION), all.map { it.kind })
        val voices = all.filter { it.kind == SetupKind.VOICE }
        assertEquals(listOf("Piper · Faber (medium)", "Piper · Cadu (low)"), voices.map { it.name }, "every voice is offered, the medium one first")
        assertTrue(all.all { it.recommended }, "every voice starts ticked, like everything not large")
        val items = all.filterNot { "Cadu" in it.name }
        val voice = voices.first()
        assertTrue(voice.switchesEngine, "the system voices were in use, so the voice brings Piper in")
        assertEquals("Piper", voice.engine)
        assertEquals(listOf(SetupFileKind.VOICE), voice.files.map { it.kind })
        assertEquals(60_000_000, voice.sizeBytes)
        assertEquals(listOf("Portuguese \u2192 English" to 50_000_000L), items.single { it.kind == SetupKind.TRANSLATION }.files.map { it.name to it.sizeBytes })

        setup.install(items)
        withTimeout(5_000) { setup.states.first { s -> items.all { s[it.id] == SetupState.Done } } }
        assertTrue(coursePackStore.installed.contains("courses-pt"))
        assertTrue(dictionaryStore.installed.contains(DictionaryId("pt", "en")))
        assertEquals(setOf("pt_BR-faber-medium"), piper.voices)
        assertEquals(setOf("pt-en"), translator.models)
        assertEquals(SpeechEngine.PIPER, settings.current.speechEngine)
        assertEquals(mapOf("PIPER:pt" to "pt_BR-faber-medium"), settings.current.speechVoices, "the picked voice is the one that speaks")
        assertEquals(TranslationEngine.ARGOS, settings.current.translationEngine)

        assertEquals(emptyList(), setup.missing(id), "one voice reads Portuguese aloud, so the voice left out is not offered again")
        val cadu = setup.overview(id).single { it.status == SetupStatus.MISSING }
        assertEquals("Piper · Cadu (low)", cadu.name, "the other voice can still be had")
        setup.install(listOf(cadu))
        withTimeout(5_000) { setup.states.first { it[cadu.id] == SetupState.Done } }
        assertEquals("pt_BR-faber-medium", settings.current.speechVoices["PIPER:pt"], "a voice chosen before stays chosen")
        assertEquals(emptyList(), setup.missing(id), "nothing is offered once everything is there")
    }

    @Test
    fun theVoicesOfEveryEngineAreOfferedAndTheEngineInUseIsTicked() = runBlocking {
        val kokoro = FakeKokoro()
        val both = LanguageSetupService(
            languages, settings, coursePacks, DictionaryService(dictionaryStore, dictionaryStore), LocalSpeech(listOf(piper, kokoro)), LocalTranslation(translator),
        )
        settings.update { it.copy(speechEngine = SpeechEngine.KOKORO) }
        val id = languages.save(Language(name = "Portuguese"))
        val voices = both.missing(id).filter { it.kind == SetupKind.VOICE }
        assertEquals(listOf("Kokoro", "Kokoro", "Piper", "Piper"), voices.map { it.engine }, "the engine in use comes first")
        assertEquals(listOf("Kokoro · Dora (Brazilian, female)", "Kokoro · Alex (Brazilian, male)"), voices.take(2).map { it.name }, "each Kokoro voice can be chosen")
        assertEquals(listOf(true, true, false, false), voices.map { it.recommended }, "only the engine in use starts ticked, so one engine is recommended")
        assertEquals(voices[0].files, voices[1].files, "Kokoro's voices share the one model")
        assertEquals(listOf(SetupFileKind.VOICE_MODEL), voices[0].files.map { it.kind })
        assertTrue(!voices[0].switchesEngine && voices.drop(2).all { it.switchesEngine }, "picked alone, a Piper voice takes over from Kokoro, which has no Portuguese yet")

        val chosen = listOf(voices[1], voices[0], voices.last())
        both.install(chosen)
        withTimeout(5_000) { both.states.first { s -> chosen.all { s[it.id] == SetupState.Done } } }
        assertEquals(1, kokoro.downloads, "the model is fetched once for both voices")
        assertTrue(piper.voices.isNotEmpty())
        assertEquals("pm_alex", settings.current.speechVoices["KOKORO:pt"], "the first voice chosen speaks")
        assertEquals(SpeechEngine.KOKORO, settings.current.speechEngine, "Kokoro speaks Portuguese now, so the Piper voice does not take over")
        assertEquals(2, both.overview(id).count { it.engine == "Kokoro" && it.status == SetupStatus.INSTALLED })
    }

    @Test
    fun aVoiceStillNeedingItsRuntimeBringsIt() = runBlocking {
        piper.ready = false
        val id = languages.save(Language(name = "Portuguese"))
        val voices = setup.missing(id).filter { it.kind == SetupKind.VOICE }
        assertEquals(2, voices.size)
        assertTrue(voices.all { it.includesRuntime && it.recommended }, "every voice starts ticked, its runtime with it")
        val voice = voices.first()
        assertEquals(listOf(SetupFileKind.ENGINE, SetupFileKind.VOICE), voice.files.map { it.kind })
        setup.install(listOf(voice))
        withTimeout(5_000) { setup.states.first { it[voice.id] == SetupState.Done } }
        assertTrue(piper.ready && piper.voices.isNotEmpty())
    }

    @Test
    fun theNativeLanguageNeedsNoDictionaryOrTranslation() = runBlocking {
        val id = languages.save(Language(name = "English"))
        val kinds = setup.missing(id).map { it.kind }
        assertTrue(SetupKind.DICTIONARY !in kinds && SetupKind.TRANSLATION !in kinds, "got $kinds")
        assertTrue(SetupKind.COURSES in kinds)
    }

    @Test
    fun beforeTheTranslatorIsSetUpItsKnownModelsDecideAndAreSized() = runBlocking {
        translator.runtime = false
        val icelandic = languages.save(Language(name = "Icelandic"))
        assertTrue(setup.missing(icelandic).none { it.kind == SetupKind.TRANSLATION }, "no model translates Icelandic, so nothing is offered")

        val portuguese = languages.save(Language(name = "Portuguese"))
        val item = setup.missing(portuguese).single { it.kind == SetupKind.TRANSLATION }
        assertEquals(listOf(SetupFileKind.ENGINE to 200_000_000L, SetupFileKind.MODEL to 50_000_000L), item.files.map { it.kind to it.sizeBytes })
        assertTrue(item.sizeEstimated, "the engine's size is an estimate")
        setup.install(listOf(item))
        withTimeout(5_000) { setup.states.first { it[item.id] == SetupState.Done } }
        assertEquals(setOf("pt-en"), translator.models)
    }

    @Test
    fun aLanguageWithNothingLeftShowsWhatItHasAndWhatDoesNotExist() = runBlocking {
        dictionaryStore.installed += DictionaryId("aii", "en")
        val assyrian = languages.save(Language(name = "Assyrian"))
        val overview = setup.overview(assyrian)
        assertEquals(
            listOf(
                SetupKind.COURSES to SetupStatus.UNAVAILABLE,
                SetupKind.DICTIONARY to SetupStatus.INSTALLED,
                SetupKind.VOICE to SetupStatus.UNAVAILABLE,
                SetupKind.TRANSLATION to SetupStatus.UNAVAILABLE,
            ),
            overview.map { it.kind to it.status },
        )
        assertEquals(emptyList(), setup.missing(assyrian))
    }

    /** Switching between languages that have what they need offers nothing, however often; one that lacks something offers only that. */
    @Test
    fun aLanguageThatIsReadyOffersNothingAndAnotherOnlyWhatItLacks() = runBlocking {
        val kokoro = FakeKokoro()
        val both = LanguageSetupService(
            languages, settings, coursePacks, DictionaryService(dictionaryStore, dictionaryStore), LocalSpeech(listOf(piper, kokoro)), LocalTranslation(translator),
        )
        settings.update { it.copy(speechEngine = SpeechEngine.KOKORO) }
        val portuguese = languages.save(Language(name = "Portuguese"))
        val english = languages.save(Language(name = "English"))
        val first = both.missing(portuguese)
        val wanted = first.filter { it.kind != SetupKind.VOICE } + first.first { it.engine == "Kokoro" }
        both.install(wanted)
        withTimeout(5_000) { both.states.first { s -> wanted.all { s[it.id] == SetupState.Done } } }
        assertTrue(both.overview(portuguese).any { it.kind == SetupKind.VOICE && it.status == SetupStatus.MISSING }, "Piper's voices are still not on the device")

        repeat(2) {
            assertEquals(emptyList(), both.missing(portuguese), "Portuguese has its courses, dictionary, a voice and translation")
            assertEquals(listOf(SetupKind.COURSES), both.missing(english).map { it.kind }, "English lacks only its course pack: Kokoro reads it already")
        }
    }

    /** Where speech is heard by a downloaded model, a model of each quality is offered, the medium one ticked, sharing the runtime. */
    @Test
    fun speechRecognitionModelsAreOffered() = runBlocking<Unit> {
        val recognition = FakeRecognition()
        val hearing = LanguageSetupService(
            languages, settings, coursePacks, DictionaryService(dictionaryStore, dictionaryStore), LocalSpeech(listOf(piper)), LocalTranslation(translator), recognition,
        )
        val id = languages.save(Language(name = "Portuguese"))
        val models = hearing.missing(id).filter { it.kind == SetupKind.RECOGNITION }
        assertEquals(listOf("MEDIUM", "HIGH"), models.map { it.name })
        assertEquals(listOf(true, false), models.map { it.recommended }, "the high quality model is large and slower, so it is not ticked")
        assertEquals(listOf("Whisper" to 100_000_000L, "Whisper small" to 486_000_000L), models[0].files.map { it.name to it.sizeBytes })
        assertEquals(models[0].files.first(), models[1].files.first(), "the runtime is one file of both, counted once")

        settings.update { it.copy(speechRecognitionQuality = "HIGH") }
        hearing.install(listOf(models[0]))
        withTimeout(5_000) { hearing.states.first { it[models[0].id] == SetupState.Done } }
        assertEquals(setOf(RecognitionQuality.MEDIUM), recognition.installed)
        assertEquals("MEDIUM", settings.current.speechRecognitionQuality, "the model downloaded hears, as the one chosen is not there")
        assertEquals(emptyList(), hearing.missing(id).filter { it.kind == SetupKind.RECOGNITION }, "one model is enough")
        assertEquals(SetupStatus.MISSING, hearing.overview(id).single { it.kind == SetupKind.RECOGNITION && it.name == "HIGH" }.status, "the other can still be had")

        assertEquals(emptyList(), setup.overview(id).filter { it.kind == SetupKind.RECOGNITION }, "nothing is offered where the system hears speech")
    }

    private class FakeBookPacks : BookPackStore {
        val installed = mutableSetOf<String>()
        override suspend fun installedSize(pack: BookPack): Long? = if (pack.id in installed) 2_000 else null
        override suspend fun install(pack: BookPack, onProgress: (Float?) -> Unit) { installed += pack.id }
        override suspend fun remove(pack: BookPack) { installed -= pack.id }
        override suspend fun books(pack: BookPack): List<PackedBook> = listOf(PackedBook(id = "b1", level = "A2", title = "Um livro", author = "", summary = "", sourceUrl = "", license = "CC0", tags = emptyList(), text = "Um texto."))
    }

    private class Network(var free: Boolean) : NetworkStatus {
        override fun unmetered() = free
        override val changes = MutableSharedFlow<Unit>(extraBufferCapacity = 1)
    }

    /** On mobile data the small packs come at once; the voice and the translation models wait for Wi-Fi, and never switch the translator. */
    @Test
    fun theLanguagesAssetsComeOnTheirOwnTheLargeOnesOnWiFi() = runBlocking<Unit> {
        val bookStore = FakeBookPacks()
        val network = Network(free = false)
        settings.update { it.copy(translationEngine = TranslationEngine.MYMEMORY) }
        val assets = LanguageAssets(setup, BookPackService(bookStore, books, BookService(books, languages), languages), languages, settings, network)
        val id = languages.save(Language(name = "Portuguese"))

        assets.ensure(id)
        withTimeout(5_000) { while (bookStore.installed.isEmpty() || "courses-pt" !in coursePackStore.installed || dictionaryStore.installed.isEmpty()) delay(20) }
        assertEquals(setOf("books-pt"), bookStore.installed)
        assertTrue(DictionaryId("pt", "en") in dictionaryStore.installed)
        delay(200)
        assertTrue(piper.voices.isEmpty() && translator.models.isEmpty(), "the large downloads wait for Wi-Fi")
        assertEquals(emptySet(), assets.preparing.value, "nothing waiting for Wi-Fi counts as getting ready")

        network.free = true
        network.changes.emit(Unit)
        withTimeout(5_000) { while (piper.voices.isEmpty() || translator.models.isEmpty()) delay(20) }
        assertEquals(setOf("pt_BR-faber-medium"), piper.voices, "one voice, the recommended one")
        assertEquals(setOf("pt-en"), translator.models)
        assertEquals(SpeechEngine.PIPER, settings.current.speechEngine, "a voice is of no use unless its engine speaks")
        assertEquals(TranslationEngine.MYMEMORY, settings.current.translationEngine, "the translator chosen in Settings stays")
        withTimeout(5_000) { assets.preparing.first { it.isEmpty() } }
    }

    private class FakeRecognizer : TextRecognizer {
        val installed = mutableSetOf<String>()
        override suspend fun readiness(language: Language): OcrReadiness = if ("por" in installed) OcrReadiness.Ready else OcrReadiness.NeedsDownload(1_900_000)
        override suspend fun download(language: Language, onProgress: (Float?) -> Unit) { installed += "por" }
        override suspend fun recognize(image: ByteArray, language: Language): String = ""
        override suspend fun installedPacks(): List<OcrPack> = installed.map { OcrPack(it, "Portuguese", 1_900_000) }
        override suspend fun remove(pack: OcrPack) { installed -= pack.id }
    }

    /** The model that reads the language off photos comes with the small packs, on any connection. */
    @Test
    fun theTextRecognitionModelComesOnItsOwn() = runBlocking<Unit> {
        val recognizer = FakeRecognizer()
        val assets = LanguageAssets(setup, BookPackService(FakeBookPacks(), books, BookService(books, languages), languages), languages, settings, Network(free = false), recognizer)
        val id = languages.save(Language(name = "Portuguese"))

        assets.ensure(id)
        withTimeout(5_000) { while ("por" !in recognizer.installed) delay(20) }
    }

    /** What the app keeps for the language offers no Remove: everything but speech recognition, and a voice only while it is the last one. */
    @Test
    fun theDownloadsTheAppKeepsCannotBeRemoved() = runBlocking<Unit> {
        val bookStore = FakeBookPacks()
        val assets = LanguageAssets(setup, BookPackService(bookStore, books, BookService(books, languages), languages), languages, settings)
        val id = languages.save(Language(name = "Portuguese"))
        setup.install(setup.overview(id).filter { it.status == SetupStatus.MISSING })
        withTimeout(5_000) { while (setup.states.value.values.any { it != SetupState.Done } || setup.states.value.isEmpty()) delay(20) }
        val all = setup.overview(id)
        val voices = all.filter { it.kind == SetupKind.VOICE }
        assertEquals(2, voices.count { it.status == SetupStatus.INSTALLED })
        assertTrue(voices.none { assets.required(it, all) }, "either voice can go while the other reads the language")
        setup.remove(voices.first())
        withTimeout(5_000) { while (setup.overview(id).count { it.kind == SetupKind.VOICE && it.status == SetupStatus.INSTALLED } > 1) delay(20) }
        val after = setup.overview(id)
        assertTrue(assets.required(after.single { it.kind == SetupKind.VOICE && it.status == SetupStatus.INSTALLED }, after), "the last voice stays")
        assertTrue(assets.required(after.first { it.kind == SetupKind.TRANSLATION }, after))
        assertTrue(assets.requiredCourses("courses-pt", "pt") && !assets.requiredCourses("courses-pt", "es"))
        assertTrue(assets.requiredBooks("books-pt", "pt"))
        assertTrue(assets.requiredDictionary(DictionaryId("pt", "en"), "pt"))
    }
}
