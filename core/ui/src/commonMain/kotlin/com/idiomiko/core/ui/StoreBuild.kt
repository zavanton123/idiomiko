package com.idiomiko.core.ui

import androidx.compose.runtime.staticCompositionLocalOf

/** Whether this app comes from Google Play or the App Store, whose rules forbid pointing to any other way to pay. */
expect val storeBuild: Boolean

/**
 * Whether this store build sells Idiomiko Sync through its store: the App Store does, with StoreKit; Google
 * Play does not, and its products are not set up. Off, the store is not even reached, as making Google
 * Play's billing client is not free.
 */
expect val sellsInStore: Boolean

/**
 * Whether the app shows plans and any way to subscribe: everywhere but a store build that does not sell in its
 * store, which has no purchase path at all. Signing in, and syncing an account subscribed elsewhere, still work.
 */
val plansOffered: Boolean get() = !storeBuild || sellsInStore

/** [plansOffered], for the screens to read and the tests to change. */
val LocalPlansOffered = staticCompositionLocalOf { plansOffered }

/**
 * The plan source the account service gives a subscription bought in this build's store ("apple", "google"),
 * which only that store can change or cancel; null outside the stores.
 */
expect val storePlanSource: String?

/** [storePlanSource], for the screens to read and the tests to change. */
val LocalStorePlanSource = staticCompositionLocalOf { storePlanSource }
