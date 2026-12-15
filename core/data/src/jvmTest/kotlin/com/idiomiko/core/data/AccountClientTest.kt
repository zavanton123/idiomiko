package com.idiomiko.core.data

import com.idiomiko.core.data.account.AccountClient
import com.idiomiko.core.data.account.AccountServer
import com.idiomiko.core.data.settings.InMemorySecureStore
import com.idiomiko.core.domain.account.AccountException
import com.idiomiko.core.domain.account.AccountProblem
import com.idiomiko.core.domain.account.CouponInfo
import com.idiomiko.core.domain.account.PlanPeriod
import com.idiomiko.core.domain.account.SignInClients
import com.idiomiko.core.domain.account.ProviderCredential
import com.idiomiko.core.domain.account.SignInProvider
import com.idiomiko.core.domain.account.StoreReceipt
import com.idiomiko.core.domain.account.WebCheckoutSetup
import com.idiomiko.sync.DeviceInfo
import io.ktor.client.HttpClient
import io.ktor.client.engine.mock.MockEngine
import io.ktor.client.engine.mock.MockRequestHandleScope
import io.ktor.client.engine.mock.respond
import io.ktor.client.engine.mock.toByteArray
import io.ktor.client.plugins.HttpRequestTimeoutException
import io.ktor.client.plugins.HttpTimeout
import io.ktor.client.plugins.HttpTimeoutCapability
import io.ktor.client.request.HttpRequestData
import io.ktor.client.request.HttpResponseData
import io.ktor.http.HttpHeaders
import io.ktor.http.HttpStatusCode
import io.ktor.http.content.OutgoingContent
import io.ktor.http.headersOf
import kotlinx.coroutines.test.runTest
import java.io.IOException
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

/** The device's side of the account service, against answers made up here. */
class AccountClientTest {
    private val secure = InMemorySecureStore()
    private val seen = mutableListOf<String>()

    private fun tokens(access: String, refresh: String) =
        """{"accessToken":"$access","refreshToken":"$refresh","expiresIn":900,"user":{"id":"u1","email":"reader@example.com","emailVerified":false}}"""

    private val me = """{"id":"u1","email":"reader@example.com","emailVerified":true,"hasPassword":true,"providers":[],"subscription":{"active":true,"activeUntil":1800000000000,"source":"paddle"}}"""

    private fun client(
        server: String? = "http://service.test",
        platform: String = "desktop",
        sharedSignIn: Boolean = false,
        answer: suspend MockRequestHandleScope.(HttpRequestData) -> HttpResponseData,
    ) = AccountClient(
        HttpClient(MockEngine { request ->
            seen += "${request.method.value} ${request.url.encodedPath} ${request.headers[HttpHeaders.Authorization].orEmpty()}".trim()
            answer(request)
        }) { install(HttpTimeout) },
        AccountServer { server },
        secure,
        device = { DeviceInfo("device-1", "Desk", platform) },
        sharedSignIn = sharedSignIn,
    )

    private fun MockRequestHandleScope.json(body: String, status: HttpStatusCode = HttpStatusCode.OK) =
        respond(body, status, headersOf(HttpHeaders.ContentType, "application/json"))

    /** The web app takes up a sign-in the browser has from another page of the service, and only then. */
    @Test
    fun theWebAppJoinsTheBrowsersSignIn() = runTest {
        val app = client(platform = "web", sharedSignIn = true) { json(tokens("from-cookie", "")) }
        assertTrue(app.joinSharedSignIn())
        assertEquals("reader@example.com", app.signedIn.value)
        assertEquals(listOf("POST /api/v1/auth/refresh"), seen)
        assertFalse(app.joinSharedSignIn(), "already signed in")
        assertEquals(1, seen.size)

        assertFalse(client { json(tokens("a", "b")) }.joinSharedSignIn(), "the other apps share no sign-in")
        assertEquals(1, seen.size)
    }

    @Test
    fun aBrowserNotSignedInLeavesTheWebAppSignedOut() = runTest {
        val app = client(platform = "web", sharedSignIn = true) { json("""{"error":"signed_out","message":"This device is signed out; sign in again"}""", HttpStatusCode.Unauthorized) }
        assertFalse(app.joinSharedSignIn())
        assertNull(app.signedIn.value)
    }

    @Test
    fun withoutAServiceNothingIsTried() = runTest {
        val client = client(server = null) { error("no request should be made") }
        assertFalse(client.available)
        assertEquals(AccountProblem.NOT_SET_UP, assertFailsWith<AccountException> { client.register("a@b.c", "password") }.problem)
    }

    @Test
    fun signingUpKeepsTheSignInAndAsksWithIt() = runTest {
        val client = client { request ->
            when (request.url.encodedPath) {
                "/api/v1/auth/register" -> {
                    assertEquals(
                        """{"email":"reader@example.com","password":"correct horse","device":{"id":"device-1","name":"Desk","platform":"desktop"}}""",
                        String(request.body.toByteArray()),
                    )
                    json(tokens("access-1", "refresh-1"), HttpStatusCode.Created)
                }
                "/api/v1/me" -> json(me)
                else -> error(request.url.encodedPath)
            }
        }
        val account = client.register("reader@example.com", "correct horse")
        assertEquals("reader@example.com", client.signedIn.value)
        assertEquals("refresh-1", secure.get("account.http://service.test.refresh_token"))
        assertEquals(true, account.plan.active)
        assertEquals("paddle", account.plan.source)
        assertEquals(listOf("POST /api/v1/auth/register", "GET /api/v1/me Bearer access-1"), seen)
        assertEquals("http://service.test u1", client.syncAccount(), "sync knows the account by its id")
        client.signOut()
        assertNull(client.syncAccount())
    }

    /** The name and picture Google gave the account stay on the device, are fetched once, and go with the sign-in. */
    @Test
    fun theAccountsNameAndPictureAreKeptUntilSigningOut() = runTest {
        val named = me.replace("\"providers\":[]", "\"providers\":[\"google\"]").removeSuffix("}") + ""","name":"Ana Reader","picture":"p1"}"""
        val client = client { request ->
            when (request.url.encodedPath) {
                "/api/v1/auth/google" -> json(tokens("access-1", "refresh-1"))
                "/api/v1/me" -> json(named)
                "/api/v1/me/picture" -> respond(byteArrayOf(1, 2, 3), HttpStatusCode.OK, headersOf(HttpHeaders.ContentType, "image/png"))
                else -> error(request.url.encodedPath)
            }
        }
        assertNull(client.picture(), "signed out")
        val account = client.signInWith(SignInProvider.GOOGLE, "id-token")
        assertEquals("Ana Reader", account.name)
        assertEquals("p1", client.profile.value?.picture)
        assertEquals(listOf<Byte>(1, 2, 3), client.picture()?.toList())
        assertEquals(listOf<Byte>(1, 2, 3), client.picture()?.toList())
        assertEquals(1, seen.count { it.startsWith("GET /api/v1/me/picture") }, "fetched once")

        val again = client { error("no request should be made") }
        assertEquals("Ana Reader", again.profile.value?.name, "kept for the next start")
        assertEquals("p1", again.profile.value?.picture)

        client.signOut()
        assertNull(client.profile.value)
        assertNull(secure.get("account.http://service.test.name"))
        assertNull(secure.get("account.http://service.test.picture"))
    }

    /** An uploaded picture goes to the service as the request's body; then, as when it is removed, the account is read again. */
    @Test
    fun aPictureIsUploadedAndRemoved() = runTest {
        var own = false
        var sent: ByteArray? = null
        var type: String? = null
        val client = client { request ->
            when ("${request.method.value} ${request.url.encodedPath}") {
                "POST /api/v1/auth/login" -> json(tokens("access-1", "refresh-1"))
                "GET /api/v1/me" -> json(me.removeSuffix("}") + if (own) ""","picture":"u1","ownPicture":true}""" else "}")
                "PUT /api/v1/me/picture" -> {
                    sent = (request.body as OutgoingContent.ByteArrayContent).bytes()
                    type = request.body.contentType?.toString()
                    own = true
                    respond("", HttpStatusCode.NoContent)
                }
                "DELETE /api/v1/me/picture" -> { own = false; respond("", HttpStatusCode.NoContent) }
                else -> error(request.url.encodedPath)
            }
        }
        client.signIn("reader@example.com", "correct horse")
        client.uploadPicture(byteArrayOf(7, 7))
        assertEquals(listOf<Byte>(7, 7), sent?.toList())
        assertEquals("image/jpeg", type)
        assertEquals("u1", client.profile.value?.picture)
        assertEquals(true, client.account().ownPicture)

        client.removePicture()
        assertNull(client.profile.value?.picture)
        assertEquals(listOf("PUT /api/v1/me/picture Bearer access-1", "DELETE /api/v1/me/picture Bearer access-1"), seen.filter { "/me/picture" in it })
        assertEquals(2, seen.zipWithNext().count { (call, next) -> "/me/picture" in call && next == "GET /api/v1/me Bearer access-1" }, "the account is read again after each")
    }

    /** An access token the service refuses is renewed once with the refresh token, and the request made again. */
    @Test
    fun aRefusedAccessTokenIsRenewedOnce() = runTest {
        secure.put("account.http://service.test.refresh_token", "refresh-1")
        secure.put("account.http://service.test.email", "reader@example.com")
        var refused = false
        val client = client { request ->
            when (request.url.encodedPath) {
                "/api/v1/auth/refresh" -> json(tokens(if (refused) "access-3" else "access-2", "refresh-2"))
                "/api/v1/me" -> if (!refused) { refused = true; json("""{"error":"signed_out","message":"x"}""", HttpStatusCode.Unauthorized) } else json(me)
                else -> error(request.url.encodedPath)
            }
        }
        assertEquals("reader@example.com", client.signedIn.value, "signed in from what was kept")
        client.account()
        assertEquals(listOf("POST /api/v1/auth/refresh", "GET /api/v1/me Bearer access-2", "POST /api/v1/auth/refresh", "GET /api/v1/me Bearer access-3"), seen)
        assertEquals("refresh-2", secure.get("account.http://service.test.refresh_token"), "the spent refresh token is replaced")
    }

    /** A provider's ID token signs in like a password does; the service says which providers it takes. */
    @Test
    fun aProvidersIdTokenSignsIn() = runTest {
        val client = client { request ->
            when (request.url.encodedPath) {
                "/api/v1/info" -> json("""{"service":"idiomiko","apiVersion":1,"serverTime":1,"signIn":{"googleDesktopClientId":"desk","apple":true}}""")
                "/api/v1/auth/google" -> {
                    assertEquals("""{"idToken":"id-token-1","device":{"id":"device-1","name":"Desk","platform":"desktop"}}""", String(request.body.toByteArray()))
                    json(tokens("access-1", "refresh-1"))
                }
                "/api/v1/auth/apple" -> {
                    assertEquals("""{"idToken":"apple-token","device":{"id":"device-1","name":"Desk","platform":"desktop"},"authorizationCode":"apple-code"}""", String(request.body.toByteArray()))
                    json(tokens("access-2", "refresh-2"))
                }
                "/api/v1/me" -> json(me)
                else -> error(request.url.encodedPath)
            }
        }
        assertEquals(SignInClients(googleDesktop = "desk", apple = true), client.signInClients())
        client.signInWith(SignInProvider.GOOGLE, "id-token-1")
        assertEquals("reader@example.com", client.signedIn.value)
        // Apple's authorization code goes along, for the service to revoke the sign-in when the account is deleted.
        client.signInWith(SignInProvider.APPLE, ProviderCredential("apple-token", "apple-code"))
        assertEquals("refresh-2", secure.get("account.http://service.test.refresh_token"))
        assertEquals(SignInClients(), client(server = "http://down.test") { throw java.io.IOException("Connection refused") }.signInClients())
    }

    /** The service says how the web app opens Paddle's checkout in place; without it, or unreachable, there is none. */
    @Test
    fun theServiceSaysHowTheWebCheckoutOpens() = runTest {
        fun answer(info: String) = client { json(info) }
        assertEquals(
            WebCheckoutSetup(sandbox = true, clientToken = "test_abc", monthlyPrice = "pri_m", yearlyPrice = "pri_y"),
            answer("""{"service":"idiomiko","apiVersion":1,"serverTime":1,"webCheckout":{"environment":"sandbox","clientToken":"test_abc","monthlyPrice":"pri_m","yearlyPrice":"pri_y"}}""").webCheckout(),
        )
        assertEquals(
            WebCheckoutSetup(sandbox = false, clientToken = "live_abc", yearlyPrice = "pri_y"),
            answer("""{"service":"idiomiko","apiVersion":1,"serverTime":1,"webCheckout":{"environment":"production","clientToken":"live_abc","yearlyPrice":"pri_y"}}""").webCheckout(),
        )
        assertNull(answer("""{"service":"idiomiko","apiVersion":1,"serverTime":1}""").webCheckout())
        assertNull(client(server = "http://down.test") { throw java.io.IOException("Connection refused") }.webCheckout())
    }

    /** A store's purchase goes to the service as the store gave it, for the service to check with the store. */
    @Test
    fun storePurchasesAreHandedToTheService() = runTest {
        secure.put("account.http://service.test.refresh_token", "refresh-1")
        secure.put("account.http://service.test.email", "reader@example.com")
        val bodies = mutableListOf<String>()
        val client = client { request ->
            when (request.url.encodedPath) {
                "/api/v1/auth/refresh" -> json(tokens("access-1", "refresh-1"))
                else -> { bodies += "${request.url.encodedPath} ${String(request.body.toByteArray())}"; respond("", HttpStatusCode.NoContent) }
            }
        }
        client.reportPurchase(StoreReceipt.GooglePlay("idiomiko.sync.yearly", "token-1"))
        client.reportPurchase(StoreReceipt.AppStore("eyJhbGciOiJFUzI1NiJ9.e30.sig"))
        assertEquals(listOf(
            """/api/v1/billing/google/purchases {"productId":"idiomiko.sync.yearly","purchaseToken":"token-1"}""",
            """/api/v1/billing/apple/purchases {"signedTransaction":"eyJhbGciOiJFUzI1NiJ9.e30.sig"}""",
        ), bodies)
    }

    /** A coupon code is looked up by the service; a service that cannot, or does not know how, leaves it open. */
    @Test
    fun aCouponIsLookedUp() = runTest {
        secure.put("account.http://service.test.refresh_token", "refresh-1")
        secure.put("account.http://service.test.email", "reader@example.com")
        val client = client { request ->
            when {
                request.url.encodedPath == "/api/v1/auth/refresh" -> json(tokens("access-1", "refresh-1"))
                request.url.encodedPath != "/api/v1/billing/coupon" -> respond("", HttpStatusCode.NotFound)
                request.url.parameters["code"] == "FREE" -> json("""{"valid":true,"percentOff":100,"freeForever":true}""")
                request.url.parameters["code"] == "WRONG" -> json("""{"valid":false}""")
                else -> respond("", HttpStatusCode.NotFound)
            }
        }
        assertEquals(CouponInfo(valid = true, percentOff = 100, freeForever = true), client.coupon("FREE"))
        assertEquals(CouponInfo(valid = false), client.coupon("WRONG"))
        assertNull(client.coupon("OTHER"))
    }

    /** The web checkout is offered where the stores do not sell: on the desktop and the web, not in the phone apps. */
    @Test
    fun onlyTheDesktopAndWebAppsAreSentToTheCheckout() = runTest {
        secure.put("account.http://service.test.refresh_token", "refresh-1")
        secure.put("account.http://service.test.email", "reader@example.com")
        val me = """{"id":"u1","email":"reader@example.com","emailVerified":true,"hasPassword":true,"providers":[],
            "subscription":{"active":false,"checkoutUrl":"http://service.test/checkout?account=u1","manageUrl":null}}"""
        fun answer(platform: String) = client(platform = platform) { request ->
            if (request.url.encodedPath == "/api/v1/auth/refresh") json(tokens("access-1", "refresh-1")) else json(me)
        }
        assertEquals("http://service.test/checkout?account=u1", answer("desktop").account().plan.checkoutUrl)
        assertEquals("http://service.test/checkout?account=u1", answer("web").account().plan.checkoutUrl)
        assertNull(answer("android").account().plan.checkoutUrl)
        assertNull(answer("ios").account().plan.checkoutUrl)
    }

    /** A subscription says whether it is paid monthly or yearly; one the service does not name, or a free one, says neither. */
    @Test
    fun aSubscriptionSaysItsPeriod() = runTest {
        secure.put("account.http://service.test.refresh_token", "refresh-1")
        secure.put("account.http://service.test.email", "reader@example.com")
        fun answer(subscription: String) = client { request ->
            if (request.url.encodedPath == "/api/v1/auth/refresh") json(tokens("access-1", "refresh-1"))
            else json("""{"id":"u1","email":"reader@example.com","emailVerified":true,"hasPassword":true,"providers":[],"subscription":$subscription}""")
        }
        assertEquals(PlanPeriod.MONTHLY, answer("""{"active":true,"source":"paddle","plan":"monthly"}""").account().plan.period)
        assertEquals(PlanPeriod.YEARLY, answer("""{"active":true,"source":"google","plan":"yearly"}""").account().plan.period)
        assertNull(answer("""{"active":true,"source":"free"}""").account().plan.period)
        assertNull(answer("""{"active":true,"source":"paddle","plan":"weekly"}""").account().plan.period)
    }

    /** The web app's refresh token is a cookie: the service hands an empty one, and takes an empty one back. */
    @Test
    fun aSignInWhoseRefreshTokenIsACookieStaysSignedIn() = runTest {
        val bodies = mutableListOf<String>()
        val client = client { request ->
            when (request.url.encodedPath) {
                "/api/v1/auth/login" -> json(tokens("access-1", ""))
                "/api/v1/auth/refresh" -> { bodies += String(request.body.toByteArray()); json(tokens("access-2", "")) }
                "/api/v1/auth/logout" -> { bodies += String(request.body.toByteArray()); respond("", HttpStatusCode.NoContent) }
                "/api/v1/me" -> json(me)
                else -> error(request.url.encodedPath)
            }
        }
        client.signIn("reader@example.com", "correct horse")
        assertEquals("reader@example.com", client.signedIn.value)
        val again = client { request -> if (request.url.encodedPath == "/api/v1/auth/refresh") { bodies += String(request.body.toByteArray()); json(tokens("access-2", "")) } else json(me) }
        assertEquals("reader@example.com", again.signedIn.value, "after the page is opened again")
        again.account()
        again.signOut()
        assertEquals(listOf("""{"refreshToken":""}"""), bodies.take(1))
        assertNull(again.signedIn.value)
    }

    @Test
    fun aRefusedRenewalSignsTheDeviceOut() = runTest {
        secure.put("account.http://service.test.refresh_token", "spent")
        secure.put("account.http://service.test.email", "reader@example.com")
        val client = client { json("""{"error":"signed_out","message":"This device is signed out"}""", HttpStatusCode.Unauthorized) }
        assertEquals(AccountProblem.SIGNED_OUT, assertFailsWith<AccountException> { client.devices() }.problem)
        assertNull(client.signedIn.value)
        assertNull(secure.get("account.http://service.test.refresh_token"))
    }

    @Test
    fun refusalsAndFailuresSayWhy() = runTest {
        val taken = client { json("""{"error":"email_taken","message":"An account with this email exists already"}""", HttpStatusCode.Conflict) }
        val e = assertFailsWith<AccountException> { taken.register("reader@example.com", "password") }
        assertEquals(AccountProblem.EMAIL_TAKEN, e.problem)
        assertEquals("An account with this email exists already", e.message)
        val down = client { throw IOException("Connection refused") }
        assertEquals(AccountProblem.OFFLINE, assertFailsWith<AccountException> { down.signIn("reader@example.com", "password") }.problem)
        val broken = client { respond("oops", HttpStatusCode.BadGateway) }
        assertEquals(AccountProblem.SERVER, assertFailsWith<AccountException> { broken.forgotPassword("reader@example.com") }.problem)
        val busy = client { json("""{"error":"rate_limited","message":"Too many requests; try again in a minute"}""", HttpStatusCode.TooManyRequests) }
        assertEquals(AccountProblem.BUSY, assertFailsWith<AccountException> { busy.signIn("reader@example.com", "password") }.problem)
        val codes = client { json("""{"error":"too_many_codes","message":"Too many codes sent to this address; try again later"}""", HttpStatusCode.TooManyRequests) }
        assertEquals(AccountProblem.TOO_MANY_CODES, assertFailsWith<AccountException> { codes.forgotPassword("reader@example.com") }.problem)
    }

    @Test
    fun aStalledSyncRequestEndsAsOffline() = runTest {
        secure.put("account.http://service.test.refresh_token", "refresh-1")
        secure.put("account.http://service.test.email", "reader@example.com")
        val timeouts = mutableListOf<Pair<Long?, Long?>>()
        val client = client { request ->
            if (request.url.encodedPath == "/api/v1/auth/refresh") return@client json(tokens("access-2", "refresh-2"))
            val config = request.getCapabilityOrNull(HttpTimeoutCapability)
            timeouts += config?.requestTimeoutMillis to config?.socketTimeoutMillis
            throw HttpRequestTimeoutException(request)
        }
        assertEquals(AccountProblem.OFFLINE, assertFailsWith<AccountException> { client.pull(0, 1_000) }.problem)
        val (request, socket) = timeouts.single()
        assertTrue(request != null && request <= 5 * 60_000L, "a batch has a few minutes, not $request")
        assertEquals(60_000L, socket)
    }
}
