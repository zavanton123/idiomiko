package com.idiomiko.core.data

import com.russhwolf.settings.MapSettings
import com.idiomiko.core.data.settings.SettingsRepositoryImpl
import com.idiomiko.core.domain.settings.Hotkey
import com.idiomiko.core.domain.settings.HotkeyAction
import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

/** Saved settings hold every shortcut, so defaults changed later are applied to them once. */
class HotkeyDefaultsMigrationTest {

    @Test
    fun wordShortcutsStillOnTheOldArrowsMoveToCtrlOnce() = runTest {
        val store = MapSettings()
        HotkeyAction.entries.forEach { store.putString(it.settingKey, it.default?.serialized ?: "") }
        store.putString(HotkeyAction.PREV_WORD.settingKey, "Left")
        store.putString(HotkeyAction.NEXT_WORD.settingKey, "Right")
        store.putString(HotkeyAction.STATUS_UP.settingKey, "Up")
        // Changed by hand: kept.
        store.putString(HotkeyAction.STATUS_DOWN.settingKey, "J")

        val settings = SettingsRepositoryImpl(store)
        assertEquals(Hotkey("Left", ctrl = true), settings.current.hotkeys[HotkeyAction.PREV_WORD])
        assertEquals(Hotkey("Right", ctrl = true), settings.current.hotkeys[HotkeyAction.NEXT_WORD])
        assertEquals(Hotkey("Up", ctrl = true), settings.current.hotkeys[HotkeyAction.STATUS_UP])
        assertEquals(Hotkey("J"), settings.current.hotkeys[HotkeyAction.STATUS_DOWN])

        // Once saved, a plain arrow chosen again by hand stays.
        settings.update { it.copy(hotkeys = it.hotkeys + (HotkeyAction.PREV_WORD to Hotkey("Left"))) }
        assertEquals(Hotkey("Left"), SettingsRepositoryImpl(store).current.hotkeys[HotkeyAction.PREV_WORD])
    }

    /** A word shortcut that ended up on a key another shortcut uses (Escape, say) moves to its Ctrl arrow too. */
    @Test
    fun aWordShortcutClashingWithAnotherMovesToCtrl() {
        val store = MapSettings()
        HotkeyAction.entries.forEach { store.putString(it.settingKey, it.default?.serialized ?: "") }
        store.putString(HotkeyAction.STATUS_DOWN.settingKey, "Escape")

        val keys = SettingsRepositoryImpl(store).current.hotkeys
        assertEquals(Hotkey("Down", ctrl = true), keys[HotkeyAction.STATUS_DOWN])
        assertEquals(Hotkey("Escape"), keys[HotkeyAction.START_HOVER], "the other shortcut keeps its key")
    }

    /** Known moved from W to K: a saved W moves to K once, and W is left to pause and resume. */
    @Test
    fun theKnownShortcutMovesFromWToK() {
        val store = MapSettings()
        HotkeyAction.entries.forEach { store.putString(it.settingKey, it.default?.serialized ?: "") }
        store.putString(HotkeyAction.STATUS_WELL_KNOWN.settingKey, "W")

        val keys = SettingsRepositoryImpl(store).current.hotkeys
        assertEquals(Hotkey("K"), keys[HotkeyAction.STATUS_WELL_KNOWN])
        assertEquals(Hotkey("W"), keys[HotkeyAction.LISTEN_PAUSE])
    }

    /** Learning moved from 1 to L: a saved 1 moves to L once, and a key chosen by hand stays; after that, 1 can be chosen again. */
    @Test
    fun theLearningShortcutMovesFromOneToL() = runTest {
        val store = MapSettings()
        HotkeyAction.entries.forEach { store.putString(it.settingKey, it.default?.serialized ?: "") }
        store.putString(HotkeyAction.STATUS_1.settingKey, "1")

        val first = SettingsRepositoryImpl(store)
        assertEquals(Hotkey("L"), first.current.hotkeys[HotkeyAction.STATUS_1])
        first.update { it.copy(hotkeys = it.hotkeys + (HotkeyAction.STATUS_1 to Hotkey("1"))) }
        assertEquals(Hotkey("1"), SettingsRepositoryImpl(store).current.hotkeys[HotkeyAction.STATUS_1])

        val chosen = MapSettings()
        HotkeyAction.entries.forEach { chosen.putString(it.settingKey, it.default?.serialized ?: "") }
        chosen.putString(HotkeyAction.STATUS_1.settingKey, "J")
        assertEquals(Hotkey("J"), SettingsRepositoryImpl(chosen).current.hotkeys[HotkeyAction.STATUS_1])
    }

    /** Set to Unknown got U later: an unassigned saved one picks it up once, and clearing it afterwards sticks. */
    @Test
    fun setToUnknownGetsUOnce() = runTest {
        val store = MapSettings()
        HotkeyAction.entries.forEach { store.putString(it.settingKey, "") }

        val first = SettingsRepositoryImpl(store)
        assertEquals(Hotkey("U"), first.current.hotkeys[HotkeyAction.DELETE_TERM])
        first.update { it.copy(hotkeys = it.hotkeys + (HotkeyAction.DELETE_TERM to null)) }
        assertNull(SettingsRepositoryImpl(store).current.hotkeys[HotkeyAction.DELETE_TERM])
    }

    @Test
    fun aNewInstallGetsEveryDefault() {
        val keys = SettingsRepositoryImpl(MapSettings()).current.hotkeys
        assertEquals(Hotkey("Space"), keys[HotkeyAction.LISTEN_PLAY_PAUSE])
        assertEquals(Hotkey("Q"), keys[HotkeyAction.LISTEN_AUTO_PAUSE])
        assertEquals(Hotkey("L"), keys[HotkeyAction.STATUS_1])
    }
}
