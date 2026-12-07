package com.idiomiko.core.ui

import androidx.compose.runtime.staticCompositionLocalOf

/** Whether this app comes from Google Play or the App Store, whose rules forbid pointing to any other way to pay. */
expect val storeBuild: Boolean

/**
 * Whether the phone apps sell Idiomiko Sync through Google Play and the App Store. Off: it is sold on the
 * website only, and the stores' products are not set up; the purchase code stays for when they are. Off, the
 * store is not even reached, as making Google Play's billing client is not free.
 */
const val SELL_IN_STORES = false

/**
 * Whether the app shows plans and any way to subscribe: everywhere but a store build that does not sell in its
 * store, which has no purchase path at all. Signing in, and syncing an account subscribed elsewhere, still work.
 */
val plansOffered: Boolean get() = !storeBuild || SELL_IN_STORES

/** [plansOffered], for the screens to read and the tests to change. */
val LocalPlansOffered = staticCompositionLocalOf { plansOffered }
