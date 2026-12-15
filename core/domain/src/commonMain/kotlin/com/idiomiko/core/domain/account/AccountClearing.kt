package com.idiomiko.core.domain.account

import com.idiomiko.core.domain.backup.BackupException
import com.idiomiko.core.domain.backup.BackupRepository
import com.idiomiko.core.domain.service.ClearDataService
import com.idiomiko.core.domain.service.ClearStep

/**
 * Replacing one library with the other: this device's with the account's, or the account's with this device's, as
 * the reader chooses when the two differ, or at any time; and clearing both. The account's other devices learn of
 * a replaced or cleared account at their next sync, and are asked what to do with theirs.
 */
class AccountClearing(
    private val sync: LibrarySync,
    private val runner: SyncRunner,
    private val clearData: ClearDataService,
    /** Where this device's library is backed up before it is replaced; null makes no backup, as in tests. */
    private val backups: BackupRepository? = null,
) {
    /**
     * Clears the account's data, then this device's as [ClearDataService.clearEverything] does, whose failed steps it
     * returns. When the account cannot be cleared, nothing here is: it throws [AccountException].
     */
    suspend fun clearEverywhere(): Map<ClearStep, String> {
        sync.clearAccount()
        return clearData.clearEverything()
    }

    /**
     * Replaces this device's library with the account's: it is backed up, its words, texts and progress go (the
     * downloads and settings stay), and the account's come. Nothing is removed when the backup or the account
     * cannot be had. Throws [AccountException].
     */
    suspend fun useAccountLibrary() {
        sync.rejoinClearedAccount()
        try {
            backups?.create()
        } catch (e: BackupException) {
            throw AccountException(AccountProblem.INVALID, "This device could not be backed up first, so nothing was replaced: ${e.message}")
        }
        clearData.clearLibrary()
        runner.syncNow()
    }

    /**
     * Replaces the account's library with this device's: the account is emptied and all this device holds is sent.
     * The account's other devices ask at their next sync. Throws [AccountException].
     */
    suspend fun useDeviceLibrary() {
        sync.clearAccount()
        runner.syncNow(combine = true)
    }

    /** This device keeps its library and adds it to the account, as combining does. Throws [AccountException]. */
    suspend fun addDeviceLibrary() {
        sync.rejoinClearedAccount()
        runner.syncNow(combine = true)
    }
}
