package com.idiomiko.sync

import kotlinx.serialization.Serializable

// The account service's requests and answers, as the apps and the backend both read and write them.

/** What the service is and its clock, which the apps compare their own with before stamping changes. */
@Serializable
data class Info(
    val service: String,
    val apiVersion: Int,
    val serverTime: Long,
    val signIn: SignInOptions = SignInOptions(),
    val webCheckout: WebCheckout? = null,
)

/**
 * Paddle's checkout, for the web app to open in place (Paddle.js overlay); null where the service does not sell on the web.
 * [environment] is "sandbox" or "production"; the prices are Paddle price ids, null when that period is not sold.
 */
@Serializable
data class WebCheckout(val environment: String, val clientToken: String, val monthlyPrice: String? = null, val yearlyPrice: String? = null)

/**
 * How the apps may sign in besides a password: the Google client each app asks Google with (the web
 * client also serves as Android's server client id), and whether Sign in with Apple is taken. The
 * desktop client's secret is no secret: Google gives installed apps one to ship.
 */
@Serializable
data class SignInOptions(
    val googleWebClientId: String? = null,
    val googleIosClientId: String? = null,
    val googleDesktopClientId: String? = null,
    val googleDesktopClientSecret: String? = null,
    val apple: Boolean = false,
)

/** The device signing in, so each one keeps its own sign-in and can be listed and signed out. */
@Serializable
data class DeviceInfo(val id: String, val name: String = "", val platform: String = "")

@Serializable
data class RegisterRequest(val email: String, val password: String, val device: DeviceInfo)

@Serializable
data class LoginRequest(val email: String, val password: String, val device: DeviceInfo)

/** An ID token from Google or Apple, obtained by the app itself. */
@Serializable
data class ProviderSignInRequest(val idToken: String, val device: DeviceInfo, val authorizationCode: String? = null)

@Serializable
data class RefreshRequest(val refreshToken: String)

/**
 * A one-time code that signs a browser in as the account that asked for it (POST /api/v1/me/handoff):
 * the apps open the service's web pages with it, so nobody signs in twice. Valid for [expiresIn] seconds.
 */
@Serializable
data class HandoffCode(val code: String, val expiresIn: Long)

/** A web page spending the code it was opened with for a sign-in of its own (POST /api/v1/auth/handoff). */
@Serializable
data class HandoffRedeemRequest(val code: String, val device: DeviceInfo)

/** What a device keeps after signing in: a short-lived access token and the refresh token that renews it. */
@Serializable
data class Tokens(val accessToken: String, val refreshToken: String, val expiresIn: Long, val user: Account)

@Serializable
data class Account(val id: String, val email: String, val emailVerified: Boolean)

@Serializable
data class CodeRequest(val code: String)

@Serializable
data class ForgotRequest(val email: String)

@Serializable
data class ResetRequest(val email: String, val code: String, val password: String)

/** Whether the account may sync and back up, until when, and what it was bought through. */
@Serializable
data class Subscription(
    val active: Boolean,
    val activeUntil: Long? = null,
    val source: String? = null,
    /** Where to subscribe on the web, when the account has no subscription and the service sells there. */
    val checkoutUrl: String? = null,
    /** Where the store the subscription was bought in lets it be changed or cancelled. */
    val manageUrl: String? = null,
    /** "monthly" or "yearly" for a subscription bought with one of those prices; null when free, unknown or not subscribed. */
    val plan: String? = null,
    /** When it renews by itself; null when it is to end, or the service cannot tell. [activeUntil] may be some days later, for a late payment. */
    val renewsAt: Long? = null,
    /** Whether every renewal is free too, so there is no date to tell. */
    val freeForever: Boolean = false,
)

/** What a discount code does at the web checkout (`GET /billing/coupon?code=`), which itself says nothing of a wrong one. */
@Serializable
data class Coupon(
    val valid: Boolean,
    /** How much it takes off, in percent; null when it is not a plain percentage, and only the checkout tells. */
    val percentOff: Int? = null,
    /** Whether it takes the whole price off every renewal too. */
    val freeForever: Boolean = false,
)

@Serializable
data class Me(
    val id: String,
    val email: String,
    val emailVerified: Boolean,
    val hasPassword: Boolean,
    val providers: List<String>,
    val subscription: Subscription,
    /** The name the account's Google sign-in last gave; null without one. */
    val name: String? = null,
    /** Which picture the account has, at /me/picture: it changes when the picture does; null without one. */
    val picture: String? = null,
    /** The picture is one the account's owner uploaded, which they can remove to show Google's again, if any. */
    val ownPicture: Boolean = false,
)

@Serializable
data class Device(val id: String, val name: String, val platform: String, val lastUsedAt: Long, val current: Boolean)

/** A failure the apps can act on: [error] is one of [ApiErrors], [message] says it in English. */
@Serializable
data class ApiError(val error: String, val message: String)

/** The codes of [ApiError]. */
/** A purchase the iOS app made with StoreKit, as the signed transaction StoreKit gave it. */
@Serializable
data class AppStorePurchase(val signedTransaction: String)

/** A purchase the Android app made with Google Play Billing: the subscription bought and its purchase token. */
@Serializable
data class GooglePlayPurchase(val productId: String, val purchaseToken: String)

object ApiErrors {
    const val INVALID_REQUEST = "invalid_request"
    const val EMAIL_TAKEN = "email_taken"
    const val BAD_CREDENTIALS = "bad_credentials"
    const val SIGNED_OUT = "signed_out"
    const val WRONG_CODE = "wrong_code"
    const val BAD_ID_TOKEN = "bad_id_token"
    const val PROVIDER_NOT_SET_UP = "provider_not_set_up"
    const val SUBSCRIPTION_REQUIRED = "subscription_required"
    /** The account's email address is not confirmed yet (403): until it is, the account holds nothing. */
    const val EMAIL_UNCONFIRMED = "email_unconfirmed"
    const val NOT_FOUND = "not_found"
    const val RATE_LIMITED = "rate_limited"
    /** An email address was sent as many codes as it may be for now (429); an hour later it gets more. */
    const val TOO_MANY_CODES = "too_many_codes"
    /** The account's data was cleared since the device last synced (409): it asks its reader how to go on. */
    const val ACCOUNT_CLEARED = "account_cleared"
}
