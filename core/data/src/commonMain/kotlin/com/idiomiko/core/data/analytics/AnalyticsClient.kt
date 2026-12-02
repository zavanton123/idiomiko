package com.idiomiko.core.data.analytics

/** This device for the analytics, the app being at [version]. */
internal expect fun analyticsClient(version: String): AnalyticsClient
