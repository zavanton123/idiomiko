package com.idiomiko.core.data.settings


import com.idiomiko.core.domain.media.AutoPause
import com.idiomiko.core.domain.media.VideoBlur
import com.idiomiko.core.domain.playlists.PlaylistEnd
import co.touchlab.kermit.Logger
import com.russhwolf.settings.Settings
import com.idiomiko.core.domain.language.LanguageCatalog
import com.idiomiko.core.domain.settings.Hotkey
import com.idiomiko.core.domain.settings.HotkeyAction
import com.idiomiko.core.domain.flashcards.AnswerMode
import com.idiomiko.core.domain.flashcards.AutoAnswer
import com.idiomiko.core.domain.flashcards.BacklogOrder
import com.idiomiko.core.domain.flashcards.NewCardMix
import com.idiomiko.core.domain.flashcards.NewCardOrder
import com.idiomiko.core.domain.service.SpeechEngine
import com.idiomiko.core.domain.service.TranslationEngine
import com.idiomiko.core.domain.settings.SettingsRepository
import com.idiomiko.core.domain.settings.UserSettings
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlin.time.Clock

/**
 * Stores [UserSettings] as key-value pairs; an in-memory snapshot backs the flow so
 * that the same code works on platforms whose storage cannot be observed.
 */
class SettingsRepositoryImpl(
    private val store: Settings,
    /** Holds the API keys; the plain [store] never sees them. */
    private val secure: SecureStore = InMemorySecureStore(),
    private val clock: Clock = Clock.System,
) : SettingsRepository {

    /** The API key as secure storage last held it, or null while it is still being read. */
    private val storedKey = MutableStateFlow<String?>(null)

    private val state = MutableStateFlow(load())

    private val stamps = MutableStateFlow(0L)

    /** Moves on each time a setting that follows the account is noted as changed, after its time is kept. */
    val stamped: StateFlow<Long> = stamps.asStateFlow()

    init {
        // Settings chosen before their changes were timed count as chosen now, so they reach the account.
        for (field in SyncedSettings.fields) {
            if (!store.hasKey(SyncedSettings.stampKey(field.name)) && field.read(state.value) != field.read(UserSettings())) stamp(field.name)
        }
        if (secure.mayAsk) CoroutineScope(Dispatchers.Default).launch { loadSecrets() }
    }

    override val settings: StateFlow<UserSettings> = state.asStateFlow()

    override val secretStorage: String get() = secure.description

    override suspend fun update(transform: (UserSettings) -> UserSettings) {
        val (before, updated) = state.updateAndGet(transform)
        persist(updated)
        for (field in SyncedSettings.fields) if (field.read(before) != field.read(updated)) stamp(field.name)
    }

    private fun MutableStateFlow<UserSettings>.updateAndGet(transform: (UserSettings) -> UserSettings): Pair<UserSettings, UserSettings> {
        var current: UserSettings
        var result: UserSettings
        do {
            current = value
            result = transform(current)
        } while (!compareAndSet(current, result))
        return current to result
    }

    private fun stamp(name: String, at: Long = clock.now().toEpochMilliseconds()) {
        store.putLong(SyncedSettings.stampKey(name), at)
        stamps.update { it + 1 }
    }

    /** The settings that follow the account, with when each last changed here. */
    fun synced(): List<SyncedValue> = current.let { s ->
        SyncedSettings.fields.map { SyncedValue(it.name, it.read(s), store.getLong(SyncedSettings.stampKey(it.name), 0)) }
    }

    /** Takes settings from the account, keeping the times they were changed at. */
    suspend fun applySynced(values: List<SyncedValue>) {
        val fields = SyncedSettings.fields.associateBy { it.name }
        val (_, updated) = state.updateAndGet { s -> values.fold(s) { acc, v -> fields[v.name]?.write?.invoke(acc, v.value) ?: acc } }
        persist(updated)
        for (v in values) if (v.name in fields) stamp(v.name, v.at)
    }

    /**
     * The settings a backup carries, as stored values. API keys stay out: secrets do not belong in a
     * file. So does what only describes this device, such as whether its `idiomiko` command was set up.
     */
    fun backupValues(): Map<String, String> {
        val values = StringMapSettings()
        write(current, values)
        return values.values - Keys.DEVICE_ONLY
    }

    /** Takes the settings in a backup's [values], keeping the API keys and the device's own settings. */
    suspend fun restoreBackupValues(values: Map<String, String>) {
        val local = current
        val restored = read(StringMapSettings(values.toMutableMap()), googleTranslateApiKey = local.googleTranslateApiKey)
        update { restored.copy(commandLineSetUp = local.commandLineSetUp) }
    }

    private fun load(): UserSettings {
        if (secure.mayAsk) return read(store, googleTranslateApiKey = "")
        forgetRetiredSettings()
        val key = loadSecret(Keys.GOOGLE_TRANSLATE_API_KEY)
        storedKey.value = key
        return read(store, googleTranslateApiKey = key)
    }

    /** The key arrives once it is read, unless one was entered meanwhile. */
    private fun loadSecrets() {
        forgetRetiredSettings()
        val key = loadSecret(Keys.GOOGLE_TRANSLATE_API_KEY)
        if (storedKey.compareAndSet(null, key)) state.update { it.copy(googleTranslateApiKey = key) }
    }

    private fun read(store: Settings, googleTranslateApiKey: String): UserSettings {
        val defaults = UserSettings()
        val speechSpeed = store.getFloat(Keys.SPEECH_SPEED, defaults.speechSpeed)
        return UserSettings(
            currentLanguageId = store.getLong(Keys.CURRENT_LANGUAGE, defaults.currentLanguageId),
            themeId = store.getString(Keys.THEME, defaults.themeId),
            experimentalVideos = store.getBoolean(Keys.EXPERIMENTAL_VIDEOS, defaults.experimentalVideos),
            showLearningLevels = store.getBoolean(Keys.SHOW_LEARNING_LEVELS, defaults.showLearningLevels),
            dailyGoalMinutes = store.getInt(Keys.DAILY_GOAL, defaults.dailyGoalMinutes).coerceIn(UserSettings.MIN_DAILY_GOAL, UserSettings.MAX_DAILY_GOAL),
            statsSampleSize = store.getInt(Keys.STATS_SAMPLE_SIZE, defaults.statsSampleSize),
            readingFontScale = store.getFloat(Keys.FONT_SCALE, defaults.readingFontScale),
            readingLineHeight = store.getFloat(Keys.LINE_HEIGHT, defaults.readingLineHeight),
            readingFont = store.getString(Keys.READING_FONT, defaults.readingFont),
            practiceSetupReading = store.getString(Keys.PRACTICE_SETUP_READING, defaults.practiceSetupReading),
            practiceSetupVocabulary = store.getString(Keys.PRACTICE_SETUP_VOCABULARY, defaults.practiceSetupVocabulary),
            practiceReadAloud = store.getBoolean(Keys.PRACTICE_READ_ALOUD, defaults.practiceReadAloud),
            speechRecognitionQuality = store.getString(Keys.SPEECH_RECOGNITION_QUALITY, defaults.speechRecognitionQuality),
            speechCacheClearedAt = store.getLong(Keys.SPEECH_CACHE_CLEARED_AT, defaults.speechCacheClearedAt),
            myLanguages = store.getString(Keys.MY_LANGUAGES, defaults.myLanguages),
            knownWordCounts = store.getString(Keys.KNOWN_WORD_COUNTS, defaults.knownWordCounts),
            accountServer = store.getString(Keys.ACCOUNT_SERVER, defaults.accountServer),
            splitSentences = store.getBoolean(Keys.SPLIT_SENTENCES, defaults.splitSentences),
            justifyText = store.getBoolean(Keys.JUSTIFY_TEXT, defaults.justifyText),
            showTranslations = store.getBoolean(Keys.SHOW_TRANSLATIONS, defaults.showTranslations),
            sideBySideTranslations = store.getBoolean(Keys.SIDE_BY_SIDE_TRANSLATIONS, defaults.sideBySideTranslations),
            blurTranslations = store.getBoolean(Keys.BLUR_TRANSLATIONS, defaults.blurTranslations),
            showSentencePlay = store.getBoolean(Keys.SHOW_SENTENCE_PLAY, defaults.showSentencePlay),
            showReadings = store.getBoolean(Keys.SHOW_READINGS, defaults.showReadings),
            toneColors = store.getBoolean(Keys.TONE_COLORS, defaults.toneColors),
            zhuyin = store.getBoolean(Keys.ZHUYIN, defaults.zhuyin),
            speakWordOnClick = store.getBoolean(Keys.SPEAK_WORD_ON_CLICK, defaults.speakWordOnClick),
            autoPause = store.getBoolean(Keys.AUTO_PAUSE, defaults.autoPause),
            videoAutoPause = AutoPause.entries.firstOrNull { it.name == store.getString(Keys.VIDEO_AUTO_PAUSE, "") } ?: defaults.videoAutoPause,
            videoPauseOnLookup = store.getBoolean(Keys.VIDEO_PAUSE_ON_LOOKUP, defaults.videoPauseOnLookup),
            videoTranslations = store.getBoolean(Keys.VIDEO_TRANSLATIONS, defaults.videoTranslations),
            videoBlur = VideoBlur.entries.firstOrNull { it.name == store.getString(Keys.VIDEO_BLUR, "") } ?: defaults.videoBlur,
            speechEngine = SpeechEngine.entries.firstOrNull { it.name == store.getString(Keys.SPEECH_ENGINE, "") } ?: defaults.speechEngine,
            speechVoices = store.getString(Keys.SPEECH_VOICES, "").split('\n').mapNotNull { line -> line.split('\t').takeIf { it.size == 2 }?.let { it[0] to it[1] } }.toMap(),
            speechSpeed = speechSpeed,
            sentencePauseMillis = store.getInt(Keys.SENTENCE_PAUSE, defaults.sentencePauseMillis).coerceIn(0, UserSettings.MAX_SENTENCE_PAUSE),
            // Until it is first chosen, the playlist player plays at the reader's speed.
            playlistSpeed = store.getFloat(Keys.PLAYLIST_SPEED, speechSpeed),
            playlistPauseBetweenTracks = store.getBoolean(Keys.PLAYLIST_PAUSE, defaults.playlistPauseBetweenTracks),
            playlistPauseSeconds = store.getInt(Keys.PLAYLIST_PAUSE_SECONDS, defaults.playlistPauseSeconds)
                .coerceIn(UserSettings.MIN_PLAYLIST_PAUSE, UserSettings.MAX_PLAYLIST_PAUSE),
            playlistCountsTowardGoal = store.getBoolean(Keys.PLAYLIST_COUNTS_TOWARD_GOAL, defaults.playlistCountsTowardGoal),
            playlistEnd = PlaylistEnd.entries.firstOrNull { it.name == store.getString(Keys.PLAYLIST_END, "") } ?: defaults.playlistEnd,
            tutorialBooksAdded = store.getBoolean(Keys.TUTORIAL_BOOKS, defaults.tutorialBooksAdded),
            nativeLanguage = LanguageCatalog.nativeOption(
                store.getStringOrNull(Keys.NATIVE_LANGUAGE) ?: store.getString(Keys.LEGACY_TRANSLATION_TARGET, defaults.nativeLanguage),
            ).code,
            uiLanguage = LanguageCatalog.interfaceOption(store.getString(Keys.UI_LANGUAGE, defaults.uiLanguage)).code,
            flashcardBrowsePageSize = store.getInt(Keys.FLASHCARD_BROWSE_PAGE_SIZE, defaults.flashcardBrowsePageSize),
            checkForUpdates = store.getBoolean(Keys.CHECK_FOR_UPDATES, defaults.checkForUpdates),
            shareUsageStatistics = store.getBoolean(Keys.SHARE_USAGE_STATISTICS, defaults.shareUsageStatistics),
            skippedUpdate = store.getString(Keys.SKIPPED_UPDATE, defaults.skippedUpdate),
            lastUpdateCheck = store.getLong(Keys.LAST_UPDATE_CHECK, defaults.lastUpdateCheck),
            commandLineSetUp = store.getBoolean(Keys.COMMAND_LINE_SET_UP, defaults.commandLineSetUp),
            translationContactEmail = store.getString(Keys.TRANSLATION_EMAIL, defaults.translationContactEmail),
            translationEngine = TranslationEngine.entries.firstOrNull { it.name == store.getString(Keys.TRANSLATION_ENGINE, "") }
                // MyMemory was once the way to read a language Argos lacks, which now happens by itself.
                ?.takeUnless { it == TranslationEngine.MYMEMORY && !store.getBoolean(Keys.ARGOS_PER_LANGUAGE, false) }
                ?: defaults.translationEngine,
            googleTranslateApiKey = googleTranslateApiKey,
            flashcardNewPerDay = store.getInt(Keys.FLASHCARD_NEW_PER_DAY, defaults.flashcardNewPerDay).coerceIn(0, UserSettings.MAX_FLASHCARDS_PER_DAY),
            flashcardReviewsPerDay = store.getInt(Keys.FLASHCARD_REVIEWS_PER_DAY, defaults.flashcardReviewsPerDay).coerceIn(0, UserSettings.MAX_FLASHCARDS_PER_DAY),
            flashcardRetention = store.getInt(Keys.FLASHCARD_RETENTION, defaults.flashcardRetention)
                .coerceIn(UserSettings.MIN_FLASHCARD_RETENTION, UserSettings.MAX_FLASHCARD_RETENTION),
            flashcardLearnSteps = store.getString(Keys.FLASHCARD_LEARN_STEPS, defaults.flashcardLearnSteps),
            flashcardRelearnSteps = store.getString(Keys.FLASHCARD_RELEARN_STEPS, defaults.flashcardRelearnSteps),
            flashcardAutoplay = store.getBoolean(Keys.FLASHCARD_AUTOPLAY, defaults.flashcardAutoplay),
            flashcardTwoButtons = store.getBoolean(Keys.FLASHCARD_TWO_BUTTONS, defaults.flashcardTwoButtons),
            flashcardExtraNew = store.getString(Keys.FLASHCARD_EXTRA_NEW, defaults.flashcardExtraNew),
            flashcardLoadBalancing = store.getBoolean(Keys.FLASHCARD_LOAD_BALANCING, defaults.flashcardLoadBalancing),
            flashcardEasyDays = store.getString(Keys.FLASHCARD_EASY_DAYS, defaults.flashcardEasyDays),
            flashcardBacklogOrder = BacklogOrder.entries.firstOrNull { it.name == store.getString(Keys.FLASHCARD_BACKLOG_ORDER, "") } ?: defaults.flashcardBacklogOrder,
            flashcardShowTimer = store.getBoolean(Keys.FLASHCARD_SHOW_TIMER, defaults.flashcardShowTimer),
            flashcardAutoReveal = store.getInt(Keys.FLASHCARD_AUTO_REVEAL, defaults.flashcardAutoReveal).coerceIn(0, UserSettings.MAX_AUTO_SECONDS),
            flashcardAutoAnswer = store.getInt(Keys.FLASHCARD_AUTO_ANSWER, defaults.flashcardAutoAnswer).coerceIn(0, UserSettings.MAX_AUTO_SECONDS),
            flashcardAutoAnswerAction = AutoAnswer.entries.firstOrNull { it.name == store.getString(Keys.FLASHCARD_AUTO_ANSWER_ACTION, "") } ?: defaults.flashcardAutoAnswerAction,
            flashcardDayStartHour = store.getInt(Keys.FLASHCARD_DAY_START_HOUR, defaults.flashcardDayStartHour).coerceIn(0, 23),
            flashcardMaxInterval = store.getInt(Keys.FLASHCARD_MAX_INTERVAL, defaults.flashcardMaxInterval).coerceIn(1, UserSettings.MAX_FLASHCARD_INTERVAL),
            flashcardNewOrder = NewCardOrder.entries.firstOrNull { it.name == store.getString(Keys.FLASHCARD_NEW_ORDER, "") } ?: defaults.flashcardNewOrder,
            flashcardNewMix = NewCardMix.entries.firstOrNull { it.name == store.getString(Keys.FLASHCARD_NEW_MIX, "") } ?: defaults.flashcardNewMix,
            flashcardSkipped = store.getString(Keys.FLASHCARD_SKIPPED, defaults.flashcardSkipped),
            flashcardLeechThreshold = store.getInt(Keys.FLASHCARD_LEECH_THRESHOLD, defaults.flashcardLeechThreshold).coerceIn(0, UserSettings.MAX_LEECH_THRESHOLD),
            flashcardLeechSuspend = store.getBoolean(Keys.FLASHCARD_LEECH_SUSPEND, defaults.flashcardLeechSuspend),
            flashcardAnswerMode = AnswerMode.entries.firstOrNull { it.name == store.getString(Keys.FLASHCARD_ANSWER_MODE, "") } ?: defaults.flashcardAnswerMode,
            hotkeys = loadHotkeys(store),
        )
    }

    /**
     * The saved shortcuts. Saving settings stores every shortcut, so defaults added or changed later
     * are applied once here: a word shortcut still on its old plain arrow, or clashing with another
     * shortcut, moves to its Ctrl arrow.
     */
    private fun loadHotkeys(store: Settings): Map<HotkeyAction, Hotkey?> {
        val stored = HotkeyAction.entries.associateWith { store.getStringOrNull(it.settingKey) }
        val saved = stored.mapValues { (action, value) -> if (value == null) action.default else Hotkey.parse(value) }
        val ctrlWords = !store.getBoolean(Keys.CTRL_WORD_HOTKEYS, false)
        val knownKey = !store.getBoolean(Keys.KNOWN_HOTKEY, false)
        val unknownKey = !store.getBoolean(Keys.UNKNOWN_HOTKEY, false)
        val learningKey = !store.getBoolean(Keys.LEARNING_HOTKEY, false)
        return saved.mapValues { (action, key) ->
            val oldDefault = HotkeyAction.changedDefaults[action]
            val clashes = key != null && saved.any { (other, otherKey) -> other != action && otherKey == key }
            when {
                unknownKey && action in HotkeyAction.unknownKeyDefaults && stored[action] == "" -> action.default
                ctrlWords && oldDefault != null && stored[action] != null && (key == oldDefault || clashes) -> action.default
                knownKey && key != null && key == HotkeyAction.knownKeyChange[action] -> action.default
                learningKey && key != null && key == HotkeyAction.learningKeyChange[action] -> action.default
                else -> key
            }
        }
    }

    /** Reads a secret, moving a value an older build left in the plain store into the secure one. */
    private fun loadSecret(key: String): String {
        val legacy = store.getStringOrNull(key)
        if (legacy != null) {
            if (legacy.isNotBlank()) runCatching { secure.put(key, legacy) }.onFailure { Logger.w(it) { "Could not move $key to secure storage" } }
            store.remove(key)
            return legacy
        }
        return runCatching { secure.get(key) }.onFailure { Logger.w(it) { "Could not read $key from secure storage" } }.getOrNull().orEmpty()
    }

    /** Drops what was saved for translation services the app no longer offers, keys and secrets included. */
    private fun forgetRetiredSettings() {
        for (key in Keys.RETIRED) {
            if (store.hasKey(key)) store.remove(key)
            runCatching { secure.remove(key) }
        }
    }

    private fun storeSecret(key: String, value: String) {
        runCatching { if (value.isBlank()) secure.remove(key) else secure.put(key, value) }
            .onFailure { Logger.w(it) { "Could not write $key to secure storage" } }
    }

    private fun persist(s: UserSettings) {
        store.inBatch { write(s, store) }
        // Written only when it changes: each write is a round trip to the Keychain, which may ask first.
        val key = s.googleTranslateApiKey
        val stored = storedKey.value
        if (key != stored && (stored != null || key.isNotEmpty())) {
            storeSecret(Keys.GOOGLE_TRANSLATE_API_KEY, key)
            storedKey.value = key
        }
    }

    private fun write(s: UserSettings, store: Settings) {
        store.putLong(Keys.CURRENT_LANGUAGE, s.currentLanguageId)
        store.putString(Keys.THEME, s.themeId)
        store.putBoolean(Keys.EXPERIMENTAL_VIDEOS, s.experimentalVideos)
        store.putBoolean(Keys.SHOW_LEARNING_LEVELS, s.showLearningLevels)
        store.putInt(Keys.DAILY_GOAL, s.dailyGoalMinutes)
        store.putInt(Keys.STATS_SAMPLE_SIZE, s.statsSampleSize)
        store.putFloat(Keys.FONT_SCALE, s.readingFontScale)
        store.putFloat(Keys.LINE_HEIGHT, s.readingLineHeight)
        store.putString(Keys.READING_FONT, s.readingFont)
        store.putString(Keys.PRACTICE_SETUP_READING, s.practiceSetupReading)
        store.putString(Keys.PRACTICE_SETUP_VOCABULARY, s.practiceSetupVocabulary)
        store.putBoolean(Keys.PRACTICE_READ_ALOUD, s.practiceReadAloud)
        store.putString(Keys.SPEECH_RECOGNITION_QUALITY, s.speechRecognitionQuality)
        store.putLong(Keys.SPEECH_CACHE_CLEARED_AT, s.speechCacheClearedAt)
        store.putString(Keys.MY_LANGUAGES, s.myLanguages)
        store.putString(Keys.KNOWN_WORD_COUNTS, s.knownWordCounts)
        store.putString(Keys.ACCOUNT_SERVER, s.accountServer)
        store.putBoolean(Keys.SPLIT_SENTENCES, s.splitSentences)
        store.putBoolean(Keys.JUSTIFY_TEXT, s.justifyText)
        store.putBoolean(Keys.SHOW_TRANSLATIONS, s.showTranslations)
        store.putBoolean(Keys.SIDE_BY_SIDE_TRANSLATIONS, s.sideBySideTranslations)
        store.putBoolean(Keys.BLUR_TRANSLATIONS, s.blurTranslations)
        store.putBoolean(Keys.SHOW_SENTENCE_PLAY, s.showSentencePlay)
        store.putBoolean(Keys.SHOW_READINGS, s.showReadings)
        store.putBoolean(Keys.TONE_COLORS, s.toneColors)
        store.putBoolean(Keys.ZHUYIN, s.zhuyin)
        store.putBoolean(Keys.SPEAK_WORD_ON_CLICK, s.speakWordOnClick)
        store.putBoolean(Keys.AUTO_PAUSE, s.autoPause)
        store.putString(Keys.VIDEO_AUTO_PAUSE, s.videoAutoPause.name)
        store.putBoolean(Keys.VIDEO_PAUSE_ON_LOOKUP, s.videoPauseOnLookup)
        store.putBoolean(Keys.VIDEO_TRANSLATIONS, s.videoTranslations)
        store.putString(Keys.VIDEO_BLUR, s.videoBlur.name)
        store.putString(Keys.SPEECH_ENGINE, s.speechEngine.name)
        store.putString(Keys.SPEECH_VOICES, s.speechVoices.entries.joinToString("\n") { "${it.key}\t${it.value}" })
        store.putFloat(Keys.SPEECH_SPEED, s.speechSpeed)
        store.putInt(Keys.SENTENCE_PAUSE, s.sentencePauseMillis)
        store.putFloat(Keys.PLAYLIST_SPEED, s.playlistSpeed)
        store.putBoolean(Keys.PLAYLIST_PAUSE, s.playlistPauseBetweenTracks)
        store.putInt(Keys.PLAYLIST_PAUSE_SECONDS, s.playlistPauseSeconds)
        store.putBoolean(Keys.PLAYLIST_COUNTS_TOWARD_GOAL, s.playlistCountsTowardGoal)
        store.putString(Keys.PLAYLIST_END, s.playlistEnd.name)
        store.putBoolean(Keys.TUTORIAL_BOOKS, s.tutorialBooksAdded)
        store.putString(Keys.NATIVE_LANGUAGE, s.nativeLanguage)
        store.putString(Keys.UI_LANGUAGE, s.uiLanguage)
        store.putInt(Keys.FLASHCARD_BROWSE_PAGE_SIZE, s.flashcardBrowsePageSize)
        store.putBoolean(Keys.CHECK_FOR_UPDATES, s.checkForUpdates)
        store.putBoolean(Keys.SHARE_USAGE_STATISTICS, s.shareUsageStatistics)
        store.putString(Keys.SKIPPED_UPDATE, s.skippedUpdate)
        store.putLong(Keys.LAST_UPDATE_CHECK, s.lastUpdateCheck)
        store.putBoolean(Keys.COMMAND_LINE_SET_UP, s.commandLineSetUp)
        store.putString(Keys.TRANSLATION_EMAIL, s.translationContactEmail)
        store.putString(Keys.TRANSLATION_ENGINE, s.translationEngine.name)
        store.putBoolean(Keys.ARGOS_PER_LANGUAGE, true)
        store.putInt(Keys.FLASHCARD_NEW_PER_DAY, s.flashcardNewPerDay)
        store.putInt(Keys.FLASHCARD_REVIEWS_PER_DAY, s.flashcardReviewsPerDay)
        store.putInt(Keys.FLASHCARD_RETENTION, s.flashcardRetention)
        store.putString(Keys.FLASHCARD_LEARN_STEPS, s.flashcardLearnSteps)
        store.putString(Keys.FLASHCARD_RELEARN_STEPS, s.flashcardRelearnSteps)
        store.putBoolean(Keys.FLASHCARD_AUTOPLAY, s.flashcardAutoplay)
        store.putBoolean(Keys.FLASHCARD_TWO_BUTTONS, s.flashcardTwoButtons)
        store.putString(Keys.FLASHCARD_ANSWER_MODE, s.flashcardAnswerMode.name)
        store.putString(Keys.FLASHCARD_BACKLOG_ORDER, s.flashcardBacklogOrder.name)
        store.putBoolean(Keys.FLASHCARD_LOAD_BALANCING, s.flashcardLoadBalancing)
        store.putString(Keys.FLASHCARD_EASY_DAYS, s.flashcardEasyDays)
        store.putString(Keys.FLASHCARD_EXTRA_NEW, s.flashcardExtraNew)
        store.putBoolean(Keys.FLASHCARD_SHOW_TIMER, s.flashcardShowTimer)
        store.putInt(Keys.FLASHCARD_AUTO_REVEAL, s.flashcardAutoReveal)
        store.putInt(Keys.FLASHCARD_AUTO_ANSWER, s.flashcardAutoAnswer)
        store.putString(Keys.FLASHCARD_AUTO_ANSWER_ACTION, s.flashcardAutoAnswerAction.name)
        store.putInt(Keys.FLASHCARD_DAY_START_HOUR, s.flashcardDayStartHour)
        store.putInt(Keys.FLASHCARD_MAX_INTERVAL, s.flashcardMaxInterval)
        store.putString(Keys.FLASHCARD_NEW_ORDER, s.flashcardNewOrder.name)
        store.putString(Keys.FLASHCARD_NEW_MIX, s.flashcardNewMix.name)
        store.putString(Keys.FLASHCARD_SKIPPED, s.flashcardSkipped)
        store.putInt(Keys.FLASHCARD_LEECH_THRESHOLD, s.flashcardLeechThreshold)
        store.putBoolean(Keys.FLASHCARD_LEECH_SUSPEND, s.flashcardLeechSuspend)
        for (action in HotkeyAction.entries) {
            store.putString(action.settingKey, s.hotkeys[action]?.serialized ?: "")
        }
        store.putBoolean(Keys.CTRL_WORD_HOTKEYS, true)
        store.putBoolean(Keys.KNOWN_HOTKEY, true)
        store.putBoolean(Keys.UNKNOWN_HOTKEY, true)
        store.putBoolean(Keys.LEARNING_HOTKEY, true)
    }

    private object Keys {
        /**
         * Settings of the Microsoft, Alibaba, Baidu, DeepL and Qwen translation services, removed on
         * 2026-10-03, the flag behind the home page's demo-data notice, removed on 2026-10-10, and the
         * switch for syncing on its own, removed on 2026-11-20 with that syncing.
         */
        val RETIRED = listOf(
            "azure_translator_api_key", "azure_translator_region", "alibaba_access_key_id", "alibaba_access_key_secret", "alibaba_endpoint",
            "baidu_app_id", "baidu_secret_key", "deepl_api_key", "qwen_api_key", "qwen_model", "qwen_international", "is_demo_data",
            "auto_sync",
        )

        const val CURRENT_LANGUAGE = "current_language_id"
        const val THEME = "current_theme"
        // A new key: every save wrote the old one, so devices that never chose videos have them stored as on.
        const val EXPERIMENTAL_VIDEOS = "experimental_videos_opt_in"
        const val SHOW_LEARNING_LEVELS = "show_learning_levels"
        const val STATS_SAMPLE_SIZE = "stats_calc_sample_size"
        const val DAILY_GOAL = "daily_goal_minutes"
        const val FONT_SCALE = "reading_font_scale"
        const val LINE_HEIGHT = "reading_line_height"
        const val READING_FONT = "reading_font"
        const val PRACTICE_SETUP_READING = "practice_setup_reading"
        const val PRACTICE_SETUP_VOCABULARY = "practice_setup_vocabulary"
        const val PRACTICE_READ_ALOUD = "practice_read_aloud"
        const val SPEECH_RECOGNITION_QUALITY = "speech_recognition_quality"
        const val SPEECH_CACHE_CLEARED_AT = "speech_cache_cleared_at"
        // Filled afresh under a new name: "my_languages" was first filled counting unopened tutorials, so every language.
        const val MY_LANGUAGES = "learning_languages"
        const val KNOWN_WORD_COUNTS = "known_word_counts"
        const val ACCOUNT_SERVER = "account_server"
        const val SPLIT_SENTENCES = "reading_split_sentences"
        const val JUSTIFY_TEXT = "reading_justify_text"
        const val SIDE_BY_SIDE_TRANSLATIONS = "reading_side_by_side_translations"
        const val SHOW_SENTENCE_PLAY = "reading_show_sentence_play"
        const val SHOW_READINGS = "reading_show_readings"
        const val TONE_COLORS = "reading_tone_colors"
        const val ZHUYIN = "reading_zhuyin"
        const val SPEAK_WORD_ON_CLICK = "reading_speak_word_on_click"
        const val AUTO_PAUSE = "reading_auto_pause"
        const val VIDEO_AUTO_PAUSE = "video_auto_pause"
        const val VIDEO_PAUSE_ON_LOOKUP = "video_pause_on_lookup"
        const val VIDEO_TRANSLATIONS = "video_translations"
        const val VIDEO_BLUR = "video_blur"
        const val CTRL_WORD_HOTKEYS = "hotkeys_ctrl_word_applied_v2"
        const val KNOWN_HOTKEY = "hotkeys_known_on_k_applied"
        const val UNKNOWN_HOTKEY = "hotkeys_unknown_on_u_applied"
        const val LEARNING_HOTKEY = "hotkeys_learning_on_l_applied"
        const val SPEECH_ENGINE = "speech_engine"
        const val SPEECH_VOICES = "speech_voices"
        const val SPEECH_SPEED = "speech_speed"
        const val SENTENCE_PAUSE = "sentence_pause_millis"
        const val PLAYLIST_SPEED = "playlist_speed"
        const val PLAYLIST_PAUSE = "playlist_pause_between_tracks"
        const val PLAYLIST_PAUSE_SECONDS = "playlist_pause_seconds"
        const val PLAYLIST_COUNTS_TOWARD_GOAL = "playlist_counts_toward_goal"
        const val PLAYLIST_END = "playlist_end"
        const val SHOW_TRANSLATIONS = "reading_show_translations"
        const val BLUR_TRANSLATIONS = "reading_blur_translations"
        const val TRANSLATION_ENGINE = "translation_engine"
        const val ARGOS_PER_LANGUAGE = "translation_engine_argos_per_language_applied"
        const val GOOGLE_TRANSLATE_API_KEY = "google_translate_api_key"
        const val TUTORIAL_BOOKS = "tutorial_books_added"
        const val NATIVE_LANGUAGE = "native_language"
        const val LEGACY_TRANSLATION_TARGET = "translation_target_language"
        const val UI_LANGUAGE = "ui_language"
        const val FLASHCARD_BROWSE_PAGE_SIZE = "flashcard_browse_page_size"
        const val CHECK_FOR_UPDATES = "check_for_updates"
        const val SKIPPED_UPDATE = "skipped_update"
        const val LAST_UPDATE_CHECK = "last_update_check"
        const val COMMAND_LINE_SET_UP = "command_line_set_up"

        /** Settings that stay out of backups, besides the secrets, which the plain store never holds. */
        val DEVICE_ONLY = listOf(COMMAND_LINE_SET_UP)
        const val TRANSLATION_EMAIL = "translation_contact_email"
        const val FLASHCARD_NEW_PER_DAY = "flashcard_new_per_day"
        const val FLASHCARD_REVIEWS_PER_DAY = "flashcard_reviews_per_day"
        const val FLASHCARD_RETENTION = "flashcard_retention"
        const val FLASHCARD_LEARN_STEPS = "flashcard_learn_steps"
        const val FLASHCARD_RELEARN_STEPS = "flashcard_relearn_steps"
        const val FLASHCARD_AUTOPLAY = "flashcard_autoplay"
        const val SHARE_USAGE_STATISTICS = "share_usage_statistics"
        const val FLASHCARD_TWO_BUTTONS = "flashcard_two_buttons"
        const val FLASHCARD_ANSWER_MODE = "flashcard_answer_mode"
        const val FLASHCARD_BACKLOG_ORDER = "flashcard_backlog_order"
        const val FLASHCARD_LOAD_BALANCING = "flashcard_load_balancing"
        const val FLASHCARD_EASY_DAYS = "flashcard_easy_days"
        const val FLASHCARD_EXTRA_NEW = "flashcard_extra_new"
        const val FLASHCARD_SHOW_TIMER = "flashcard_show_timer"
        const val FLASHCARD_AUTO_REVEAL = "flashcard_auto_reveal"
        const val FLASHCARD_AUTO_ANSWER = "flashcard_auto_answer"
        const val FLASHCARD_AUTO_ANSWER_ACTION = "flashcard_auto_answer_action"
        const val FLASHCARD_DAY_START_HOUR = "flashcard_day_start_hour"
        const val FLASHCARD_MAX_INTERVAL = "flashcard_max_interval"
        const val FLASHCARD_NEW_ORDER = "flashcard_new_order"
        const val FLASHCARD_NEW_MIX = "flashcard_new_mix"
        const val FLASHCARD_SKIPPED = "flashcard_skipped"
        const val FLASHCARD_LEECH_THRESHOLD = "flashcard_leech_threshold"
        const val FLASHCARD_LEECH_SUSPEND = "flashcard_leech_suspend"
    }
}
