package com.nexvibe.app.features.home

import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier

/**
 * Displays the official MovieBoxPro website inside the Nexvibe 4.0.6 home feed.
 *
 * This is intentionally a website-backed surface: the service's public third-party
 * guide describes opening its website in another app, not a native catalog API.
 */
@Composable
internal expect fun MovieBoxProHomeShelf(
    modifier: Modifier = Modifier,
)

// Build trigger: keep this source overlay covered by the Android CI pipeline.

// CI concurrency: newer source builds supersede older Android build runs.
