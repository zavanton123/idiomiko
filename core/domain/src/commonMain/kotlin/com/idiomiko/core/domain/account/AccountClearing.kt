package com.idiomiko.core.domain.account

import com.idiomiko.core.domain.service.ClearDataService
import com.idiomiko.core.domain.service.ClearStep

/**
 * Clearing the account's synced data along with this device's, and a device's answer once it learns the account
 * was cleared elsewhere: clear its own library too, or fill the account again with it.
 */
class AccountClearing(private val sync: LibrarySync, private val runner: SyncRunner, private val clearData: ClearDataService) {
    /**
     * Clears the account's data, then this device's as [ClearDataService.clearEverything] does, whose failed steps it
     * returns. When the account cannot be cleared, nothing here is: it throws [AccountException].
     */
    suspend fun clearEverywhere(): Map<ClearStep, String> {
        sync.clearAccount()
        return clearData.clearEverything()
    }

    /** This device's library goes as well, and it syncs on with the emptied account; returns the clearing's failed steps. Throws [AccountException]. */
    suspend fun clearThisDevice(): Map<ClearStep, String> {
        sync.rejoinClearedAccount()
        val problems = clearData.clearEverything()
        runner.syncNow()
        return problems
    }

    /** This device keeps its library and sends all of it to the emptied account. Throws [AccountException]. */
    suspend fun keepThisDevice() {
        sync.rejoinClearedAccount()
        runner.syncNow(combine = true)
    }
}
