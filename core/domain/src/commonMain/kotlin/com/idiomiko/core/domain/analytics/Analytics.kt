package com.idiomiko.core.domain.analytics

/**
 * Anonymous usage counting: which screens are opened and a few events, never who opened them nor anything they
 * read or saved. [screen] takes a path without ids ("/read", "/news/my-articles"); [event] a name and a few
 * kinds and counts ("stage_checked", stage to "listen"). Nothing is sent while the person has turned it off.
 */
interface Analytics {
    fun screen(path: String)

    fun event(name: String, data: Map<String, Any?> = emptyMap())
}

/** Counts nothing: in tests, in builds made without a place to send counts to, and on the web where none is set. */
object NoAnalytics : Analytics {
    override fun screen(path: String) = Unit

    override fun event(name: String, data: Map<String, Any?>) = Unit
}

/**
 * The app's version as people see it ("0.17.0"), for the counts to tell releases apart: set by the app when it
 * starts, as some platforms only tell it to the screens; "dev" until then and where there is none.
 */
class AppBuild {
    var version: String = "dev"
}
