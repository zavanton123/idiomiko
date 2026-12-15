package com.idiomiko.core.domain.courses

import com.idiomiko.core.domain.account.PackChoices
import com.idiomiko.core.domain.dictionary.PackState
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

/**
 * Installs and removes course packs. Installing writes the pack's courses into the database for
 * every language it teaches; removing deletes them again, with the texts read from their lessons.
 * Both are noted in [choices], for the account's other devices to follow.
 */
class CoursePackService(
    private val store: CoursePackStore,
    private val courses: CourseService,
    private val choices: PackChoices? = null,
    /** The courses' photos, which come and go with their pack. */
    private val pictures: PictureService? = null,
    private val scope: CoroutineScope = CoroutineScope(SupervisorJob() + Dispatchers.Default),
) {
    private val _packs = MutableStateFlow(CoursePacks.all.map { CoursePackStatus(it, PackState.NotInstalled) })

    /** Every known pack with its current state, in catalog order. */
    val packs: StateFlow<List<CoursePackStatus>> = _packs.asStateFlow()

    /**
     * Reads which packs are on the device; call once at start. A pack whose courses are in the
     * database without its file (restored from a backup, say) counts as installed too, so it is
     * offered for removal rather than downloaded over its courses.
     */
    suspend fun refresh() {
        // The courses are read once for all the packs, not once for each.
        var samples: Set<String>? = null
        for (pack in CoursePacks.all) {
            if (stateOf(pack) is PackState.Downloading) continue
            val size = store.installedSize(pack)
            val state = when {
                size != null -> PackState.Installed(size)
                pack.languageCode in (samples ?: courses.languagesWithSamples().also { samples = it }) -> PackState.Installed(0)
                else -> PackState.NotInstalled
            }
            setState(pack, state)
            if (state is PackState.Installed) choices?.found(PackChoices.coursePack(pack.id))
        }
    }

    /** Downloads a pack and writes its courses; failures end in [PackState.Failed] rather than an exception. */
    suspend fun download(pack: CoursePack) {
        if (stateOf(pack) is PackState.Downloading) return
        setState(pack, PackState.Downloading(null))
        try {
            store.install(pack) { progress -> setState(pack, PackState.Downloading(progress)) }
            if (store.courseIds(pack).isEmpty()) {
                store.remove(pack)
                error("The downloaded file has no courses this version of the app can read")
            }
            courses.seedSamples()
            setState(pack, PackState.Installed(store.installedSize(pack) ?: 0))
            choices?.chose(PackChoices.coursePack(pack.id), installed = true)
            // The photos are larger than the courses, which are ready without them.
            if (pictures != null) scope.launch { if (stateOf(pack) is PackState.Installed) pictures.ensureInstalled(pack.languageCode) }
        } catch (e: Exception) {
            setState(pack, PackState.Failed(e.message ?: "Download failed"))
        }
    }

    /**
     * Deletes the pack's courses, with their lessons and the texts read from them, and then the file;
     * [everywhere] when the account's other devices are to remove it too.
     */
    suspend fun remove(pack: CoursePack, everywhere: Boolean = true) {
        // The database's own sample courses too, which outlive the file in a restored backup.
        courses.removeSamples(store.courseIds(pack) + courses.sampleCourseIds(pack.languageCode))
        store.remove(pack)
        pictures?.remove(pack.languageCode)
        setState(pack, PackState.NotInstalled)
        if (everywhere) choices?.chose(PackChoices.coursePack(pack.id), installed = false)
    }

    private fun stateOf(pack: CoursePack): PackState? = _packs.value.firstOrNull { it.pack.id == pack.id }?.state

    private fun setState(pack: CoursePack, state: PackState) {
        _packs.update { list -> list.map { if (it.pack.id == pack.id) it.copy(state = state) else it } }
    }
}
