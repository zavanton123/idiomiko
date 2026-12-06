package com.idiomiko.core.data

import com.idiomiko.core.data.account.AccountClient
import com.idiomiko.core.data.account.AccountServer
import com.idiomiko.core.data.settings.InMemorySecureStore
import com.idiomiko.core.data.settings.SecureStore
import com.idiomiko.core.data.settings.SettingsRepositoryImpl
import com.idiomiko.core.data.settings.StringMapSettings
import com.idiomiko.sync.DeviceInfo
import io.ktor.client.HttpClient
import io.ktor.client.engine.mock.MockEngine
import io.ktor.client.engine.mock.respondError
import io.ktor.http.HttpStatusCode
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import java.util.concurrent.CountDownLatch
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

/** A store that asks the user, as the macOS Keychain does, holds up nothing while the question is open. */
class SecureStoreAtStartTest {
    /** Reads wait until [answer] is given, the way the Keychain waits for the user to allow them. */
    private class AskingStore : SecureStore {
        val inner = InMemorySecureStore()
        val answer = CountDownLatch(1)
        var writes = 0
        override val description = "asks first"
        override val mayAsk = true
        override fun get(key: String): String? = inner.also { answer.await() }.get(key)
        override fun put(key: String, value: String) { writes++; inner.put(key, value) }
        override fun remove(key: String) { answer.await(); inner.remove(key) }
    }

    @Test
    fun theSettingsAreThereBeforeTheKeyIsAllowed() = runBlocking {
        val store = AskingStore().apply { inner.put("google_translate_api_key", "key-1") }
        val settings = SettingsRepositoryImpl(StringMapSettings(), store)
        assertEquals("", settings.settings.value.googleTranslateApiKey)

        store.answer.countDown()
        val loaded = withTimeout(5_000) { settings.settings.first { it.googleTranslateApiKey.isNotEmpty() } }
        assertEquals("key-1", loaded.googleTranslateApiKey)
    }

    @Test
    fun otherSettingsAreSavedWithoutTouchingTheKey() = runBlocking {
        val store = AskingStore().apply { inner.put("google_translate_api_key", "key-1"); answer.countDown() }
        val settings = SettingsRepositoryImpl(StringMapSettings(), store)
        withTimeout(5_000) { settings.settings.first { it.googleTranslateApiKey.isNotEmpty() } }

        settings.update { it.copy(commandLineSetUp = true) }
        assertEquals(0, store.writes)
        settings.update { it.copy(googleTranslateApiKey = "key-2") }
        assertEquals("key-2", store.inner.get("google_translate_api_key"))
    }

    @Test
    fun theAccountIsSignedInOnceItsSignInIsAllowed() = runBlocking {
        val store = AskingStore().apply {
            inner.put("account.http://service.test.email", "reader@example.com")
            inner.put("account.http://service.test.refresh_token", "refresh-1")
        }
        val client = AccountClient(
            HttpClient(MockEngine { respondError(HttpStatusCode.NotFound) }),
            AccountServer { "http://service.test" },
            store,
            device = { DeviceInfo("device-1", "Desk", "desktop") },
        )
        assertNull(client.signedIn.value)

        store.answer.countDown()
        assertEquals("reader@example.com", withTimeout(5_000) { client.signedIn.first { it != null } })
        assertEquals("reader@example.com", client.profile.value?.email)
    }
}
