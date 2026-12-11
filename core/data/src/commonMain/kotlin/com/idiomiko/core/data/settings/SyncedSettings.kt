package com.idiomiko.core.data.settings

import com.idiomiko.core.domain.flashcards.AnswerMode
import com.idiomiko.core.domain.flashcards.AutoAnswer
import com.idiomiko.core.domain.flashcards.BacklogOrder
import com.idiomiko.core.domain.flashcards.NewCardMix
import com.idiomiko.core.domain.flashcards.NewCardOrder
import com.idiomiko.core.domain.playlists.PlaylistEnd
import com.idiomiko.core.domain.settings.Hotkey
import com.idiomiko.core.domain.settings.HotkeyAction
import com.idiomiko.core.domain.settings.UserSettings

/** A setting that follows the account: its value as text, and when it last changed (0: never, here). */
data class SyncedValue(val name: String, val value: String, val at: Long)

/**
 * The settings that follow the account: the languages chosen, the interface's among them, how
 * learning is set up, how playlists play, and the keyboard shortcuts. The rest, how the app looks, sounds and reaches its services, belongs to each device.
 */
internal object SyncedSettings {
    class Field(val name: String, val read: (UserSettings) -> String, val write: (UserSettings, String) -> UserSettings)

    private fun text(name: String, read: (UserSettings) -> String, write: (UserSettings, String) -> UserSettings) = Field(name, read, write)
    private fun number(name: String, read: (UserSettings) -> Int, write: (UserSettings, Int) -> UserSettings) =
        Field(name, { read(it).toString() }, { s, v -> v.toIntOrNull()?.let { write(s, it) } ?: s })
    private fun decimal(name: String, read: (UserSettings) -> Float, write: (UserSettings, Float) -> UserSettings) =
        Field(name, { read(it).toString() }, { s, v -> v.toFloatOrNull()?.let { write(s, it) } ?: s })
    private fun flag(name: String, read: (UserSettings) -> Boolean, write: (UserSettings, Boolean) -> UserSettings) =
        Field(name, { read(it).toString() }, { s, v -> v.toBooleanStrictOrNull()?.let { write(s, it) } ?: s })

    /** The languages being learned, by this device's ids: sync names them by code. */
    const val MY_LANGUAGES = "myLanguages"

    val fields: List<Field> = listOf(
        text("nativeLanguage", { it.nativeLanguage }) { s, v -> s.copy(nativeLanguage = v) },
        text(MY_LANGUAGES, { it.myLanguages }) { s, v -> s.copy(myLanguages = v) },
        text("uiLanguage", { it.uiLanguage }) { s, v -> s.copy(uiLanguage = v) },
        flag("showLearningLevels", { it.showLearningLevels }) { s, v -> s.copy(showLearningLevels = v) },
        number("dailyGoalMinutes", { it.dailyGoalMinutes }) { s, v -> s.copy(dailyGoalMinutes = v.coerceIn(UserSettings.MIN_DAILY_GOAL, UserSettings.MAX_DAILY_GOAL)) },
        number("statsSampleSize", { it.statsSampleSize }) { s, v -> s.copy(statsSampleSize = v.coerceIn(UserSettings.MIN_STATS_SAMPLE_SIZE, UserSettings.MAX_STATS_SAMPLE_SIZE)) },
        number("flashcardNewPerDay", { it.flashcardNewPerDay }) { s, v -> s.copy(flashcardNewPerDay = v.coerceIn(0, UserSettings.MAX_FLASHCARDS_PER_DAY)) },
        number("flashcardReviewsPerDay", { it.flashcardReviewsPerDay }) { s, v -> s.copy(flashcardReviewsPerDay = v.coerceIn(0, UserSettings.MAX_FLASHCARDS_PER_DAY)) },
        number("flashcardRetention", { it.flashcardRetention }) { s, v -> s.copy(flashcardRetention = v.coerceIn(UserSettings.MIN_FLASHCARD_RETENTION, UserSettings.MAX_FLASHCARD_RETENTION)) },
        text("flashcardLearnSteps", { it.flashcardLearnSteps }) { s, v -> s.copy(flashcardLearnSteps = v) },
        text("flashcardRelearnSteps", { it.flashcardRelearnSteps }) { s, v -> s.copy(flashcardRelearnSteps = v) },
        flag("flashcardTwoButtons", { it.flashcardTwoButtons }) { s, v -> s.copy(flashcardTwoButtons = v) },
        flag("flashcardAutoplay", { it.flashcardAutoplay }) { s, v -> s.copy(flashcardAutoplay = v) },
        text("flashcardAnswerMode", { it.flashcardAnswerMode.name }) { s, v -> s.copy(flashcardAnswerMode = AnswerMode.entries.firstOrNull { it.name == v } ?: s.flashcardAnswerMode) },
        flag("flashcardLoadBalancing", { it.flashcardLoadBalancing }) { s, v -> s.copy(flashcardLoadBalancing = v) },
        text("flashcardEasyDays", { it.flashcardEasyDays }) { s, v -> s.copy(flashcardEasyDays = v) },
        text("flashcardBacklogOrder", { it.flashcardBacklogOrder.name }) { s, v -> s.copy(flashcardBacklogOrder = BacklogOrder.entries.firstOrNull { it.name == v } ?: s.flashcardBacklogOrder) },
        flag("flashcardShowTimer", { it.flashcardShowTimer }) { s, v -> s.copy(flashcardShowTimer = v) },
        number("flashcardAutoReveal", { it.flashcardAutoReveal }) { s, v -> s.copy(flashcardAutoReveal = v.coerceIn(0, UserSettings.MAX_AUTO_SECONDS)) },
        number("flashcardAutoAnswer", { it.flashcardAutoAnswer }) { s, v -> s.copy(flashcardAutoAnswer = v.coerceIn(0, UserSettings.MAX_AUTO_SECONDS)) },
        text("flashcardAutoAnswerAction", { it.flashcardAutoAnswerAction.name }) { s, v -> s.copy(flashcardAutoAnswerAction = AutoAnswer.entries.firstOrNull { it.name == v } ?: s.flashcardAutoAnswerAction) },
        number("flashcardDayStartHour", { it.flashcardDayStartHour }) { s, v -> s.copy(flashcardDayStartHour = v.coerceIn(0, 23)) },
        number("flashcardMaxInterval", { it.flashcardMaxInterval }) { s, v -> s.copy(flashcardMaxInterval = v.coerceIn(1, UserSettings.MAX_FLASHCARD_INTERVAL)) },
        text("flashcardNewOrder", { it.flashcardNewOrder.name }) { s, v -> s.copy(flashcardNewOrder = NewCardOrder.entries.firstOrNull { it.name == v } ?: s.flashcardNewOrder) },
        text("flashcardNewMix", { it.flashcardNewMix.name }) { s, v -> s.copy(flashcardNewMix = NewCardMix.entries.firstOrNull { it.name == v } ?: s.flashcardNewMix) },
        text("flashcardSkipped", { it.flashcardSkipped }) { s, v -> s.copy(flashcardSkipped = v) },
        number("flashcardLeechThreshold", { it.flashcardLeechThreshold }) { s, v -> s.copy(flashcardLeechThreshold = v.coerceIn(0, UserSettings.MAX_LEECH_THRESHOLD)) },
        flag("flashcardLeechSuspend", { it.flashcardLeechSuspend }) { s, v -> s.copy(flashcardLeechSuspend = v) },
        text("practiceSetupReading", { it.practiceSetupReading }) { s, v -> s.copy(practiceSetupReading = v) },
        text("practiceSetupVocabulary", { it.practiceSetupVocabulary }) { s, v -> s.copy(practiceSetupVocabulary = v) },
        number("sentencePauseMillis", { it.sentencePauseMillis }) { s, v -> s.copy(sentencePauseMillis = v.coerceIn(0, UserSettings.MAX_SENTENCE_PAUSE)) },
        decimal("playlistSpeed", { it.playlistSpeed }) { s, v -> s.copy(playlistSpeed = v.coerceIn(MIN_PLAYLIST_SPEED, MAX_PLAYLIST_SPEED)) },
        flag("playlistPauseBetweenTracks", { it.playlistPauseBetweenTracks }) { s, v -> s.copy(playlistPauseBetweenTracks = v) },
        number("playlistPauseSeconds", { it.playlistPauseSeconds }) { s, v -> s.copy(playlistPauseSeconds = v.coerceIn(UserSettings.MIN_PLAYLIST_PAUSE, UserSettings.MAX_PLAYLIST_PAUSE)) },
        flag("playlistCountsTowardGoal", { it.playlistCountsTowardGoal }) { s, v -> s.copy(playlistCountsTowardGoal = v) },
        text("playlistEnd", { it.playlistEnd.name }) { s, v -> s.copy(playlistEnd = PlaylistEnd.entries.firstOrNull { it.name == v } ?: s.playlistEnd) },
    ) + hotkeys()

    /**
     * A field for each shortcut, empty when it has no key, so a key changed on one computer and
     * another changed elsewhere both keep. Ctrl stands for ⌘ on a Mac, so a key means the same on each.
     */
    private fun hotkeys(): List<Field> = HotkeyAction.entries.map { action ->
        text("hotkey.${action.name}", { it.hotkeys[action]?.serialized ?: "" }) { s, v -> s.copy(hotkeys = s.hotkeys + (action to Hotkey.parse(v))) }
    }

    fun stampKey(name: String) = "sync.setting.$name"

    /** The speeds a playlist can be played at, around the player's own choices. */
    private const val MIN_PLAYLIST_SPEED = 0.5f
    private const val MAX_PLAYLIST_SPEED = 3f
}
