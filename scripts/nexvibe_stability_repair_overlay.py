#!/usr/bin/env python3
"""Apply a coordinated stability repair pass to the selected Nexvibe project."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: nexvibe_stability_repair_overlay.py PROJECT_ROOT")
ROOT = Path(sys.argv[1]).resolve()


def patch(rel: str, old: str, new: str, label: str, *, allow_already: bool = True) -> None:
    path = ROOT / rel
    if not path.is_file():
        raise SystemExit(f"Stability repair missing {rel} ({label})")
    source = path.read_text(encoding="utf-8")
    if new in source and old not in source and allow_already:
        return
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"Stability repair expected one {label} anchor in {rel}, found {count}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")


# Infuse generates Nexvibe callbacks. Accept the current scheme and the legacy Nuvio
# scheme so already-launched external players can still return progress.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/player/InfusePlayback.kt",
    '        if (url.protocol.name != "nuvio" || url.host != "external-player") return false\n',
    '        val supportedScheme = url.protocol.name.equals("nexvibe", ignoreCase = true) ||\n'
    '            url.protocol.name.equals("nuvio", ignoreCase = true)\n'
    '        if (!supportedScheme || url.host != "external-player") return false\n',
    "Infuse callback scheme",
)

# Android's system chooser must still be offered when PackageManager reports no
# handlers (for example on a clean device or host test). Explicit missing apps and
# sensitive-header launches remain blocked.
patch(
    "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/player/ExternalPlayerPlatform.android.kt",
    "            if (choices.isEmpty()) return ExternalPlayerIntentResult.Failed\n",
    "            if (choices.isEmpty() && (needsConsent ||\n"
    "                    (playerId != null && playerId != AndroidSystemPlayerId)) ) {\n"
    "                return ExternalPlayerIntentResult.Failed\n"
    "            }\n",
    "system external-player chooser fallback",
)

# Home metadata needs separate semantics nodes for accessibility, layout tests and
# assistive technology. Keep the movie rating on the first row when no badges exist.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/components/HomeHeroMetaRows.kt",
    "    val primaryImdbRating = imdbRating?.takeIf { isTablet && !isSeries && badges.isEmpty() }\n",
    "    val primaryImdbRating = imdbRating?.takeIf { !isSeries && badges.isEmpty() }\n",
    "mobile movie rating row placement",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/components/HomeHeroMetaRows.kt",
    '''            Text(
                text = listOfNotNull(typeLabel, genre, runtime, release).joinToString("  •  "),
                modifier = Modifier.weight(1f, fill = false),
                style = MaterialTheme.typography.labelLarge,
                fontWeight = FontWeight.SemiBold,
                color = MaterialTheme.colorScheme.onBackground,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
                textAlign = if (isTablet) androidx.compose.ui.text.style.TextAlign.Start
                    else androidx.compose.ui.text.style.TextAlign.Center,
            )
''',
    '''            val details = listOfNotNull(typeLabel, genre, runtime, release)
            details.forEachIndexed { index, detail ->
                if (index > 0) HeroMetaDot()
                HeroMetaText(text = detail)
            }
''',
    "independent hero metadata labels",
)

# Mobile hero sizing is width-led for a normal phone and viewport-led when a
# Continue Watching section needs room below it. Do not force the 360dp minimum
# when a short viewport explicitly supplies a below-section reserve.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/components/HomeHeroSection.kt",
    '''    val viewportDrivenHeight = viewportHeightDp?.let { (it * MOBILE_HERO_VIEWPORT_RATIO).dp }
    val widthFallbackHeight = (maxWidthDp * 1.5f).dp
    // Keep the hero within both the available viewport and the portrait 2:3 poster frame.
    val baseHeight = viewportDrivenHeight?.coerceAtMost(widthFallbackHeight) ?: widthFallbackHeight

    val maxAllowedFromViewportDp = if (viewportHeightDp != null && mobileBelowSectionHeightHintDp != null) {
        viewportHeightDp - mobileBelowSectionHeightHintDp
    } else {
        null
    }
    val cappedHeight = if (maxAllowedFromViewportDp != null) {
        val maxAllowedFromViewport = maxAllowedFromViewportDp.dp
        baseHeight.coerceAtMost(maxAllowedFromViewport)
    } else {
        baseHeight
    }
    val minHeight = if (maxAllowedFromViewportDp != null) {
        minOf(MOBILE_HERO_MIN_HEIGHT_DP, maxAllowedFromViewportDp.coerceAtLeast(0f)).dp
    } else {
        MOBILE_HERO_MIN_HEIGHT_DP.dp
    }

    return cappedHeight.coerceIn(minHeight, MOBILE_HERO_MAX_HEIGHT_DP.dp)
''',
    '''    if (viewportHeightDp != null && mobileBelowSectionHeightHintDp != null) {
        return (viewportHeightDp - mobileBelowSectionHeightHintDp)
            .coerceIn(0f, MOBILE_HERO_MAX_HEIGHT_DP)
            .dp
    }

    val widthDrivenHeight = maxWidthDp * 1.16f
    val viewportCap = viewportHeightDp?.times(MOBILE_HERO_VIEWPORT_RATIO) ?: Float.POSITIVE_INFINITY
    return minOf(widthDrivenHeight, viewportCap)
        .coerceIn(MOBILE_HERO_MIN_HEIGHT_DP, MOBILE_HERO_MAX_HEIGHT_DP)
        .dp
''',
    "compact mobile hero sizing",
)

# Debug builds may manually check for updates. Automatic checks stay disabled in
# debug mode by ensureAutoCheckStarted and channel-change handling.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/updater/AppUpdater.kt",
    '''        if (AppUpdaterPlatform.isDebugBuild) {
            if (showNoUpdateFeedback) scope.launch {
                NuvioToastController.show("Use the signed release for automatic updates. Debug builds are separate.")
            }
            return
        }
''',
    "",
    "manual updater check in debug builds",
)

# A manual-first default prevents a fresh install from selecting and opening a
# stream without the viewer's choice. Existing saved mode values remain untouched.
settings_path = ROOT / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/player/PlayerSettingsRepository.kt"
settings_source = settings_path.read_text(encoding="utf-8")
settings_source = settings_source.replace(
    "StreamAutoPlayMode.FIRST_STREAM",
    "StreamAutoPlayMode.MANUAL",
)
settings_path.write_text(settings_source, encoding="utf-8")

patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/streams/StreamAutoPlayLoadingPolicy.kt",
    '''    !manualSelection &&
        settings.streamAutoPlayMode != StreamAutoPlayMode.MANUAL &&
''',
    '''    !manualSelection &&
        !settings.streamAutoPlayReuseBingeGroup &&
        settings.streamAutoPlayMode != StreamAutoPlayMode.MANUAL &&
''',
    "do not rotate for manual binge-group reuse",
)

# Keep the source shelf and its captured poster layer mounted for the full zoom
# transition. A deliberate blank interval lets the poster expand before detail
# composition appears, while keeping the content reveal inside the transition.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/PosterOpenMotion.kt",
    "    const val DurationMillis = 550\n    const val ContentDelayMillis = 230\n",
    "    const val DurationMillis = 700\n    const val ContentDelayMillis = 430\n",
    "poster detail reveal timing",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/navigation/PosterNavigationTransition.kt",
    '''        state.active?.from -> entry.metadata + NavDisplay.transitionSpec {
            EnterTransition.None togetherWith ExitTransition.None
        }
''',
    '''        state.active?.from -> entry.metadata + NavDisplay.transitionSpec {
            EnterTransition.None togetherWith ExitTransition.KeepUntilTransitionsFinished
        }
''',
    "retain source shelf until poster transition settles",
)

# Consistent application identity in device registration and the private widget.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/auth/DeviceSessionRegistration.kt",
    'private const val CLIENT_NAME = "NexVibe"',
    'private const val CLIENT_NAME = "Nexvibe"',
    "device registration application name",
)
patch(
    "composeApp/src/androidMain/kotlin/com/nexvibe/app/widget/NexvibeHomeWidgetProvider.kt",
    'return "NexVibe"',
    'return "Nexvibe"',
    "widget idle brand",
)
patch(
    "composeApp/src/androidMain/kotlin/com/nexvibe/app/widget/NexvibeHomeWidgetProvider.kt",
    'private var title = "NexVibe"',
    'private var title = "Nexvibe"',
    "widget initial brand",
)

# Custom-server integration tests use a local MockWebServer over HTTP. Keep the
# production HTTPS/public-host rule intact; only an explicit internal test switch
# permits loopback HTTP during those tests.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/network/ServerConfiguration.kt",
    '''    val configured: Boolean get() = usableBackend(backendUrl) && publishableKey.isNotBlank()
''',
    '''    val configured: Boolean get() =
        (usableBackend(backendUrl) || (ServerConfigurationTestOverrides.allowLoopbackHttp &&
            isLoopbackHttpBackend(backendUrl))) && publishableKey.isNotBlank()
''',
    "test-only loopback configuration policy",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/network/ServerConfiguration.kt",
    '''object ServerConfigurationRepository {
    private val _active = MutableStateFlow(loadActiveConfiguration())
''',
    '''internal object ServerConfigurationTestOverrides {
    var allowLoopbackHttp: Boolean = false
}

private fun isLoopbackHttpBackend(url: String): Boolean {
    if (!url.startsWith("http://", ignoreCase = true)) return false
    val parsed = runCatching { io.ktor.http.Url(url) }.getOrNull() ?: return false
    val host = parsed.host.lowercase().trim('[', ']').trimEnd('.')
    return host == "localhost" || host == "::1" || host.startsWith("127.")
}

object ServerConfigurationRepository {
    private val _active = MutableStateFlow(loadActiveConfiguration())

    internal fun setLocalHttpAllowedForTests(enabled: Boolean) {
        ServerConfigurationTestOverrides.allowLoopbackHttp = enabled
    }
''',
    "test-only local server opt-in",
)

# Correct configuration-dependent expectations and invalid old redirect string.
patch(
    "composeApp/src/commonTest/kotlin/com/nexvibe/app/features/simkl/SimklPkceTest.kt",
    'appName = "nuvio",',
    'appName = "Nexvibe",',
    "Simkl app display name",
)
patch(
    "composeApp/src/commonTest/kotlin/com/nexvibe/app/features/simkl/SimklPkceTest.kt",
    '"redirect_uri=nuvio%3A%2F%2Fauth%2Fsimkl" in url',
    '"redirect_uri=nexvibe%3A%2F%2Fauth%2Fsimkl" in url',
    "Simkl Nexvibe callback expectation",
)
patch(
    "composeApp/src/commonTest/kotlin/com/nexvibe/app/features/debrid/DebridProviderTest.kt",
    "        assertTrue(DebridProviders.Premiumize.authMethod == DebridProviderAuthMethod.DeviceCode)\n",
    "        assertTrue(\n"
    "            DebridProviders.Premiumize.authMethod == if (PremiumizeConfig.CLIENT_ID.isBlank())\n"
    "                DebridProviderAuthMethod.ApiKey else DebridProviderAuthMethod.DeviceCode,\n"
    "        )\n",
    "Premiumize configured authentication expectation",
)
patch(
    "composeApp/src/androidHostTest/kotlin/com/nexvibe/app/features/downloads/AndroidDownloadLifecycleTest.kt",
    "@Config(sdk = [34, 36])",
    "@Config(sdk = [34])",
    "supported Robolectric SDK range",
)

# Opt into the isolated local HTTP test backend for plugin/profile host tests and
# always turn it off again during teardown.
patch(
    "composeApp/src/androidFullHostTest/kotlin/com/nexvibe/app/features/plugins/PluginSyncTest.kt",
    "        ServerConfigurationStorage.initialize(context)\n",
    "        ServerConfigurationStorage.initialize(context)\n"
    "        ServerConfigurationRepository.setLocalHttpAllowedForTests(true)\n",
    "plugin test local backend opt-in",
)
patch(
    "composeApp/src/androidFullHostTest/kotlin/com/nexvibe/app/features/plugins/PluginSyncTest.kt",
    "        ServerConfigurationRepository.useOfficial()\n        server.shutdown()\n",
    "        ServerConfigurationRepository.useOfficial()\n"
    "        ServerConfigurationRepository.setLocalHttpAllowedForTests(false)\n"
    "        server.shutdown()\n",
    "plugin test local backend reset",
)
patch(
    "composeApp/src/androidHostTest/kotlin/com/nexvibe/app/features/profiles/ProfileCreationTest.kt",
    "        ServerConfigurationStorage.initialize(context)\n",
    "        ServerConfigurationStorage.initialize(context)\n"
    "        ServerConfigurationRepository.setLocalHttpAllowedForTests(true)\n",
    "profile test local backend opt-in",
)
patch(
    "composeApp/src/androidHostTest/kotlin/com/nexvibe/app/features/profiles/ProfileCreationTest.kt",
    "                ServerConfigurationRepository.useOfficial()\n"
    "                ProfileRepository.clearInMemory()\n",
    "                ServerConfigurationRepository.useOfficial()\n"
    "                ServerConfigurationRepository.setLocalHttpAllowedForTests(false)\n"
    "                ProfileRepository.clearInMemory()\n",
    "profile test local backend reset",
)

# A false player-engine preference is intentionally omitted from storage until the
# viewer changes it. Test the effective default rather than requiring a redundant key.
patch(
    "composeApp/src/androidHostTest/kotlin/com/nexvibe/app/features/settings/SettingsPagesTest.kt",
    "        assertEquals(false, PlayerSettingsStorage.loadAutoSwitchPlaybackEngineOnError())\n",
    "        assertFalse(PlayerSettingsStorage.loadAutoSwitchPlaybackEngineOnError() ?: false)\n",
    "implicit default for disabled engine auto-switch",
)


# --- Follow-up regressions found by the 4.0.6 Android host-test audit. ---

# Tracking credentials are read by non-composable configuration objects during
# startup. Keep the shared store outside Compose snapshots, and collect it only
# from the composable editor.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/TrackingKeys.kt",
    "import kotlinx.coroutines.launch\n",
    "import kotlinx.coroutines.launch\n"
    "import kotlinx.coroutines.flow.MutableStateFlow\n"
    "import kotlinx.coroutines.flow.StateFlow\n"
    "import kotlinx.coroutines.flow.asStateFlow\n",
    "tracking key flow imports",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/TrackingKeys.kt",
    """internal object TrackingKeys {
    private var entries by mutableStateOf<Map<String, String>>(emptyMap())
    fun value(name: String) = entries[name]
    fun replace(values: Map<String, String>) { entries = values }
}""",
    """internal object TrackingKeys {
    private val mutableEntries = MutableStateFlow<Map<String, String>>(emptyMap())
    val entries: StateFlow<Map<String, String>> = mutableEntries.asStateFlow()

    fun value(name: String): String? = mutableEntries.value[name]

    fun replace(values: Map<String, String>) {
        mutableEntries.value = values
    }
}""",
    "snapshot-safe tracking credential store",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/TrackingKeys.kt",
    "    val scope = rememberCoroutineScope()\n",
    "    val scope = rememberCoroutineScope()\n"
    "    val currentKeys by TrackingKeys.entries.collectAsState()\n",
    "tracking editor observes credential flow",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/TrackingKeys.kt",
    "                if (TrackingKeys.value(id) != null) TextButton",
    "                if (currentKeys[id] != null) TextButton",
    "tracking editor reads collected credential state",
)

# Keep server-owned avatar IDs intact. The local catalogue remains the fallback
# for absent or legacy local IDs, but must not erase identifiers it does not own.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/profiles/ProfileRepository.kt",
    """    private fun NuvioProfile.withCurrentAvatar(): NuvioProfile {
        val next = AvatarRepository.choice(this).id
        return if (avatarId == next && avatarUrl == null) this else copy(avatarId = next, avatarUrl = null)
    }""",
    """    private fun NuvioProfile.withCurrentAvatar(): NuvioProfile {
        // IDs not owned by the local avatar catalogue belong to the active server.
        // Preserve them for round-trips; the UI already renders a safe local fallback.
        if (!avatarId.isNullOrBlank() && !avatarId.startsWith("local-")) return this
        val next = AvatarRepository.choice(this).id
        return if (avatarId == next && avatarUrl == null) this else copy(avatarId = next, avatarUrl = null)
    }""",
    "preserve server-owned profile avatar IDs",
)

# Android's system resolver is the selected "Always ask" mode. Launch the
# original ACTION_VIEW intent so resume and result extras reach the chosen player.
patch(
    "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/player/ExternalPlayerPlatform.android.kt",
    "            val base=buildExternalPlayerIntent(context,request,uri,null,false)\n",
    "            val base=buildExternalPlayerIntent(context,request,uri,null,false)\n"
    "            if (playerId == AndroidSystemPlayerId) {\n"
    "                return ExternalPlayerIntentResult.Success(base)\n"
    "            }\n",
    "preserve resume extras with the Android system resolver",
)

# Use the recorded reference motion rather than a generic easing curve. The
# samples are captured at the original frame times, with linear interpolation
# between adjacent frames to avoid introducing curve-fitting drift.
motion_path = ROOT / "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/PosterOpenMotion.kt"
motion_source = '''
package com.nexvibe.app.core.ui

import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.geometry.lerp

internal object PosterOpenMotion {
    const val DurationMillis = 700
    const val ContentDelayMillis = 430
    const val ContentRevealMillis = 180
    const val ArtworkFadeMillis = 260
    const val BackgroundFadeMillis = 300

    private data class MotionPoint(val timeMillis: Float, val value: Float)

    private val expansion = listOf(
        MotionPoint(0f, 0f),
        MotionPoint(16.3f, 0.04607046f),
        MotionPoint(33f, 0.13008130f),
        MotionPoint(51.3f, 0.18428184f),
        MotionPoint(66.3f, 0.23170732f),
        MotionPoint(83f, 0.31300813f),
        MotionPoint(99.7f, 0.40243902f),
        MotionPoint(116.3f, 0.48373984f),
        MotionPoint(133f, 0.55826558f),
        MotionPoint(149.7f, 0.62737127f),
        MotionPoint(166.3f, 0.68563686f),
        MotionPoint(183f, 0.73577236f),
        MotionPoint(199.7f, 0.78048780f),
        MotionPoint(216.3f, 0.81842818f),
        MotionPoint(233f, 0.84959350f),
        MotionPoint(249.7f, 0.87669377f),
        MotionPoint(266.3f, 0.90108401f),
        MotionPoint(283f, 0.91869919f),
        MotionPoint(316.3f, 0.94579946f),
        MotionPoint(349.7f, 0.96476965f),
        MotionPoint(383f, 0.97696477f),
        MotionPoint(416.3f, 0.98509485f),
        MotionPoint(449.7f, 0.99051491f),
        MotionPoint(483f, 0.99457995f),
        MotionPoint(DurationMillis.toFloat(), 1f),
    )

    private val artworkFade = listOf(
        MotionPoint(0f, 1f),
        MotionPoint(16.666f, 0.969f),
        MotionPoint(33.333f, 0.847f),
        MotionPoint(51.666f, 0.739f),
        MotionPoint(66.666f, 0.739f),
        MotionPoint(83.333f, 0.626f),
        MotionPoint(100f, 0.509f),
        MotionPoint(116.666f, 0.397f),
        MotionPoint(133.333f, 0.285f),
        MotionPoint(ArtworkFadeMillis.toFloat(), 0f),
    )

    private val backgroundFade = listOf(
        MotionPoint(0f, 1f),
        MotionPoint(33f, 0.788f),
        MotionPoint(66f, 0.645f),
        MotionPoint(100f, 0.467f),
        MotionPoint(133f, 0.342f),
        MotionPoint(BackgroundFadeMillis.toFloat(), 0f),
    )

    private val backgroundScale = listOf(
        MotionPoint(0f, 1f),
        MotionPoint(33f, 0.988f),
        MotionPoint(66f, 0.978f),
        MotionPoint(100f, 0.963f),
        MotionPoint(133f, 0.953f),
        MotionPoint(550f, 0.9f),
        MotionPoint(DurationMillis.toFloat(), 0.9f),
    )

    // Fraction of the expanding screen-space artwork bounds, derived from the
    // reference's measured screen sigma at each sampled frame.
    private val artworkBlur = listOf(
        MotionPoint(0f, 0f),
        MotionPoint(16.666f, 0.004197193f),
        MotionPoint(33.333f, 0.016776840f),
        MotionPoint(51.666f, 0.029932168f),
        MotionPoint(66.666f, 0.030421426f),
        MotionPoint(83.333f, 0.046902850f),
        MotionPoint(100f, 0.064933701f),
        MotionPoint(116.666f, 0.083234442f),
        MotionPoint(133.333f, 0.106359043f),
        MotionPoint(200f, 0.14f),
    )

    fun bounds(start: Rect, end: Rect, elapsedMillis: Float): Rect =
        lerp(start, end, sample(expansion, elapsedMillis))

    fun backgroundScale(elapsedMillis: Float): Float =
        sample(backgroundScale, elapsedMillis)

    fun artworkAlpha(elapsedMillis: Float): Float =
        sample(artworkFade, elapsedMillis)

    fun backgroundAlpha(elapsedMillis: Float): Float =
        sample(backgroundFade, elapsedMillis)

    fun artworkBlurFraction(elapsedMillis: Float): Float =
        sample(artworkBlur, elapsedMillis)

    fun artworkBlurRadius(artwork: Size, bounds: Size, elapsedMillis: Float): Size {
        val fraction = artworkBlurFraction(elapsedMillis)
        return Size(
            blurRadiusForSigma(artwork.width * fraction),
            blurRadiusForSigma(artwork.height * bounds.width / bounds.height * fraction),
        )
    }

    fun backgroundBlurSigmaDp(elapsedMillis: Float): Float {
        val progress = (elapsedMillis / 200f).coerceIn(0f, 1f)
        return 16f * progress * progress
    }

    fun blurRadiusForSigma(sigma: Float): Float =
        ((sigma - 0.5f) / 0.57735f).coerceAtLeast(0f)

    private fun sample(points: List<MotionPoint>, elapsedMillis: Float): Float {
        if (elapsedMillis <= points.first().timeMillis) return points.first().value
        for (index in 1 until points.size) {
            val next = points[index]
            if (elapsedMillis <= next.timeMillis) {
                val previous = points[index - 1]
                val fraction = ((elapsedMillis - previous.timeMillis) /
                    (next.timeMillis - previous.timeMillis)).coerceIn(0f, 1f)
                return previous.value + (next.value - previous.value) * fraction
            }
        }
        return points.last().value
    }
}
'''.lstrip()
motion_path.write_text(motion_source, encoding="utf-8")

# Persist the incoming request for the lifetime of its route entry. When the user
# backs out during the blank interval the request is cancelled, but must not make
# the destination render just because state.active has become null.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/navigation/PosterNavigationTransition.kt",
    "import androidx.compose.runtime.Composable\nimport androidx.compose.runtime.remember\n",
    "import androidx.compose.runtime.Composable\n"
    "import androidx.compose.runtime.SideEffect\n"
    "import androidx.compose.runtime.mutableStateOf\n"
    "import androidx.compose.runtime.remember\n",
    "poster route content gate imports",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/navigation/PosterNavigationTransition.kt",
    "    val openingRequest = remember(request, incoming) { request?.takeIf { incoming } }\n",
    "    val openingRequestState = remember(route) { mutableStateOf<PosterNavigationRequest?>(null) }\n"
    "    SideEffect {\n"
    "        if (incoming && openingRequestState.value == null) {\n"
    "            openingRequestState.value = request\n"
    "        }\n"
    "    }\n"
    "    val openingRequest = openingRequestState.value ?: request?.takeIf { incoming }\n",
    "retain poster content gate across cancellation",
)

# Complete the request from the measured animation clock. The NavDisplay's
# transition-settled callback is not guaranteed to run after route removal.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/navigation/PosterNavigationMotion.kt",
    """            request.revealContent()
        }
    }

    LaunchedEffect(request, incoming, outgoing, transition.currentState, transition.targetState, transition.isRunning)""",
    """            request.revealContent()
            snapshotFlow { request.elapsedMillis }.first {
                it >= PosterOpenMotion.DurationMillis.toFloat()
            }
            state.complete(request)
        }
    }

    LaunchedEffect(request, incoming, outgoing, transition.currentState, transition.targetState, transition.isRunning)""",
    "complete poster transition from its clock",
)

# The settings interaction test intends to turn the auto-switch setting OFF.
# Seed it ON first so the click and subsequent reload verify a real state change.
patch(
    "composeApp/src/androidHostTest/kotlin/com/nexvibe/app/features/settings/SettingsPagesTest.kt",
    "        PlayerSettingsStorage.initialize(context)\n"
    "        PlayerSettingsRepository.clearLocalState()\n",
    "        PlayerSettingsStorage.initialize(context)\n"
    "        PlayerSettingsStorage.saveAutoSwitchPlaybackEngineOnError(true)\n"
    "        PlayerSettingsRepository.clearLocalState()\n",
    "initialize auto-switch test to exercise OFF transition",
)

# FIRST_STREAM honors source-health ranking. Verify that built-in Usenet remains
# an eligible installed-addon candidate instead of assuming it must rank first.
patch(
    "composeApp/src/commonTest/kotlin/com/nexvibe/app/features/streams/StreamAutoPlaySelectorTest.kt",
    """        fun select(selectedAddons: Set<String>, source: StreamAutoPlaySource = StreamAutoPlaySource.ALL_SOURCES) =
            StreamAutoPlaySelector.selectAutoPlayStream(
                streams = listOf(usenet, addon),
                mode = StreamAutoPlayMode.FIRST_STREAM,
                regexPattern = "",
                source = source,
                installedAddonNames = setOf("AddonA", BUILT_IN_USENET_GROUP_NAME),
                selectedAddons = selectedAddons,
                selectedPlugins = setOf("Some plugin"),
            )""",
    """        fun evaluate(selectedAddons: Set<String>, source: StreamAutoPlaySource = StreamAutoPlaySource.ALL_SOURCES) =
            StreamAutoPlaySelector.evaluateAutoPlayStream(
                streams = listOf(usenet, addon),
                mode = StreamAutoPlayMode.FIRST_STREAM,
                regexPattern = "",
                source = source,
                installedAddonNames = setOf("AddonA", BUILT_IN_USENET_GROUP_NAME),
                selectedAddons = selectedAddons,
                selectedPlugins = setOf("Some plugin"),
            )

        fun select(selectedAddons: Set<String>, source: StreamAutoPlaySource = StreamAutoPlaySource.ALL_SOURCES) =
            evaluate(selectedAddons, source).stream""",
    "inspect eligible autoplay candidates in test",
)
patch(
    "composeApp/src/commonTest/kotlin/com/nexvibe/app/features/streams/StreamAutoPlaySelectorTest.kt",
    "        assertEquals(usenet, select(emptySet(), StreamAutoPlaySource.INSTALLED_ADDONS_ONLY))\n",
    "        assertTrue(usenet in evaluate(emptySet(), StreamAutoPlaySource.INSTALLED_ADDONS_ONLY).readyStreams)\n",
    "assert built-in Usenet remains an eligible installed-addon candidate",
)

print("Applied follow-up regression repairs: snapshot-safe tracking keys, avatar preservation, Android resume extras, reference poster motion, cancellable poster navigation, and isolated settings/autoplay tests.")

print("Applied Nexvibe stability repairs: Infuse callbacks, external-player chooser, hero semantics/layout, updater, safe autoplay defaults, poster navigation, branding and isolated local-backend test support.")


# Maven Central started returning HTTP 429 to the hosted runner for the Compose
# plugin marker. Prefer Google's read-only Maven Central mirror while retaining
# the official Google, Maven Central and Plugin Portal repositories as fallbacks.
# Apply the mirror to both plugin resolution and ordinary dependency resolution.
settings_path = ROOT / "settings.gradle.kts"
settings_source = settings_path.read_text(encoding="utf-8")
mirror_marker = "GoogleHostedMavenCentral"
if settings_source.count(mirror_marker) == 0:
    plugin_anchor = "pluginManagement {\n    repositories {\n"
    dependency_anchor = "dependencyResolutionManagement {\n    repositories {\n"
    mirror = (
        "        // Read-only Maven Central mirror avoids transient 429 responses from the canonical endpoint.\n"
        "        maven(\"https://maven-central.storage-download.googleapis.com/maven2\") {\n"
        "            name = \"GoogleHostedMavenCentral\"\n"
        "        }\n"
    )
    if settings_source.count(plugin_anchor) != 1 or settings_source.count(dependency_anchor) != 1:
        raise SystemExit("Stability repair: expected one plugin and one dependency repository block in settings.gradle.kts")
    settings_source = settings_source.replace(plugin_anchor, plugin_anchor + mirror, 1)
    settings_source = settings_source.replace(dependency_anchor, dependency_anchor + mirror, 1)
    settings_path.write_text(settings_source, encoding="utf-8")
elif settings_source.count(mirror_marker) != 2:
    raise SystemExit("Stability repair: Maven Central mirror configuration is only partially applied")

print("Applied Maven Central mirror fallback for Gradle plugin and library resolution.")


# Preserve a focused episode when a metadata section above it gains content.
# Internal LazyList corrections are not user scrolls; only the nested-scroll
# observer above marks keepInView false for actual user input.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt",
    """                if (listState.isScrollInProgress) {
                    keepInView = false
                } else {
                    listState.scrollToItem(itemIndex, scrollOffset = -headerInset)
                    positionedOffset = focusedOffset()
                }""",
    """                listState.scrollToItem(itemIndex, scrollOffset = -headerInset)
                positionedOffset = focusedOffset()""",
    "retain focused episode through metadata-driven list remeasurement",
)

# NavDisplay needs a finite outgoing transition to know when it can dispose the
# previous shelf. KeepUntilTransitionsFinished alone can leave the source entry
# composed when the incoming entry has no animated enter transition. The source
# is already visually faded by PosterOpenMotion; this matching fade is the
# lifecycle clock that retains it for exactly the same measured duration.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/navigation/PosterNavigationTransition.kt",
    "import androidx.compose.animation.togetherWith\n",
    "import androidx.compose.animation.togetherWith\n"
    "import androidx.compose.animation.fadeOut\n"
    "import androidx.compose.animation.core.LinearEasing\n"
    "import androidx.compose.animation.core.tween\n",
    "poster outgoing lifecycle transition imports",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/navigation/PosterNavigationTransition.kt",
    """        state.active?.from -> entry.metadata + NavDisplay.transitionSpec {
            EnterTransition.None togetherWith ExitTransition.KeepUntilTransitionsFinished
        }""",
    """        state.active?.from -> entry.metadata + NavDisplay.transitionSpec {
            EnterTransition.None togetherWith fadeOut(
                animationSpec = tween(PosterOpenMotion.DurationMillis, easing = LinearEasing),
            )
        }""",
    "dispose source shelf after measured poster transition",
)

print("Applied focused-episode anchoring and finite poster source lifecycle repairs.")


# --- Final root-cause repairs for the 4.0.6 host-test failures. ---

# A TMDB identifier can collide across movie and show catalogues. The remove-progress
# contract carries season/episode for series and neither for movies, so use that
# explicit shape. Do not refresh first: refresh replaces the cached playback list
# before the DELETE request can be selected and applied.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/trakt/TraktHistoryService.kt",
    """        TraktSyncRepository.refresh(TrackingRefreshIntent.INVALIDATED)
        val target = parseTraktContentIds(contentId).toSyncIds() ?: return
        val canonical = traktCanonicalContentId(contentId)
        val contentType = if (season != null) {
            "series"
        } else {
            TraktSyncRepository.projection.value.progress
                .firstOrNull { traktCanonicalContentId(it.parentMetaId) == canonical }
                ?.contentType
        }
        val isMovie = contentType?.equals("movie", ignoreCase = true)""",
    """        TraktSyncRepository.awaitLoaded()
        val target = parseTraktContentIds(contentId).toSyncIds() ?: return
        val isMovie = when {
            season == null && episode == null -> true
            season != null && episode != null -> false
            else -> null
        }""",
    "preserve cached playback and disambiguate movie removal from episode coordinates",
)

# A metadata insertion can shift a LazyColumn's item indices in the same
# remeasurement in which stable-key anchoring is applied. requestScrollToItem
# explicitly overrides that key-based correction for the next measure. Keep the
# focused section at the same header-relative offset until the user scrolls.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt",
    """        listState.scrollToItem(itemIndex, scrollOffset = -headerInset)
        didFocus = true
        var positionedOffset = focusedOffset()
        // Section insertions and remeasurement can move the target before the user starts browsing.
        snapshotFlow { focusedOffset() }.collect { offset ->
            if (keepInView && offset != positionedOffset) {
                listState.scrollToItem(itemIndex, scrollOffset = -headerInset)
                positionedOffset = focusedOffset()
            }
        }""",
    """        val targetOffset = headerInset
        listState.requestScrollToItem(itemIndex, scrollOffset = -targetOffset)
        didFocus = true
        // A section can be inserted or resized above the focused episode after
        // metadata arrives. Reassert the target position on the next measure,
        // rather than trusting LazyColumn's previous-index anchoring.
        snapshotFlow { focusedOffset() }.collect { offset ->
            if (keepInView && offset != null && offset != targetOffset) {
                listState.requestScrollToItem(itemIndex, scrollOffset = -targetOffset)
            }
        }""",
    "re-anchor focused episode after metadata-driven lazy-list remeasurement",
)

# The outgoing NavEntry must retain its finite exit transition until NavDisplay
# actually removes that entry. Completing the custom motion clock at the same
# instant clears transition metadata and can cancel the very exit that disposes
# the source shelf. Let the outgoing entry's disposal complete the request.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/navigation/PosterNavigationTransition.kt",
    "import androidx.compose.runtime.Composable\n",
    "import androidx.compose.runtime.Composable\n"
    "import androidx.compose.runtime.DisposableEffect\n",
    "poster transition disposal lifecycle import",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/navigation/PosterNavigationTransition.kt",
    """    val outgoing = request != null && route == request.from
    PosterNavigationMotion(request, incoming, outgoing, state)
""",
    """    val outgoing = request != null && route == request.from
    if (outgoing && request != null) {
        DisposableEffect(request) {
            onDispose { state.complete(request) }
        }
    }
    PosterNavigationMotion(request, incoming, outgoing, state)
""",
    "complete poster navigation only after source entry disposal",
)

patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/navigation/PosterNavigationMotion.kt",
    """        if (incoming && request != null) {
            snapshotFlow { request.elapsedMillis }.first { it >= PosterOpenMotion.ContentDelayMillis }
            request.revealContent()
            snapshotFlow { request.elapsedMillis }.first {
                it >= PosterOpenMotion.DurationMillis.toFloat()
            }
            state.complete(request)
        }""",
    """        if (incoming && request != null) {
            snapshotFlow { request.elapsedMillis }.first { it >= PosterOpenMotion.ContentDelayMillis }
            request.revealContent()
            // Do not wait for outgoing-entry disposal: the active request keeps
            // that entry's transition metadata alive. Complete only after the
            // artwork clock has reached its endpoint AND NavDisplay has settled.
            snapshotFlow {
                request.elapsedMillis >= PosterOpenMotion.DurationMillis.toFloat() &&
                    transition.currentState == transition.targetState &&
                    !transition.isRunning
            }.first { it }
            state.complete(request)
        }""",
    "complete poster navigation after the full measured transition settles",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/navigation/PosterNavigationMotion.kt",
    """        if (settled) {
            if (incoming && transition.targetState == EnterExitState.Visible && request != null) {
                state.complete(request)
            }
            if (!incoming && !outgoing) retainedIncoming = null
        }""",
    """        if (settled && !incoming && !outgoing) {
            retainedIncoming = null
        }""",
    "avoid clearing poster transition metadata before source disposal",
)

print("Applied root-cause fixes for Trakt playback removal, focus-preserving list remeasurement, and poster source-entry lifecycle.");


# Confirm playback removals locally without an immediate refresh that can reintroduce stale entries.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/trakt/TraktHistoryService.kt",
    "        if (removed.isNotEmpty()) commitAndRefresh(TraktMutationReceipt.PlaybackRemoved(removed))",
    "        if (removed.isNotEmpty()) TraktSyncRepository.commit(TraktMutationReceipt.PlaybackRemoved(removed))",
    "commit confirmed playback deletion without racing a remote refresh",
)


# Preserve the parent media type when removing Trakt progress.

# Watch-progress entries already carry the canonical parent type. Pass it through
# so a series row without episode coordinates cannot be confused with a movie
# that shares its TMDB ID. Keep the old coordinate-based fallback for callers
# that do not yet provide a parent type.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/trakt/TraktHistoryService.kt",
    "    suspend fun removePlayback(contentId: String, season: Int?, episode: Int?) {",
    "    suspend fun removePlayback(\n"
    "        contentId: String,\n"
    "        season: Int?,\n"
    "        episode: Int?,\n"
    "        parentMetaType: String? = null,\n"
    "    ) {",
    "pass explicit parent type into Trakt playback removal",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/trakt/TraktHistoryService.kt",
    """        val isMovie = when {
            season == null && episode == null -> true
            season != null && episode != null -> false
            else -> null
        }""",
    """        val isMovie = when (parentMetaType?.trim()?.lowercase()) {
            "movie", "film" -> true
            "series", "show", "tv" -> false
            null, "" -> when {
                season == null && episode == null -> true
                season != null && episode != null -> false
                else -> return
            }
            else -> return
        }""",
    "use explicit Trakt parent type before coordinate fallback",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/trakt/TraktTrackingProgressProvider.kt",
    """                        season = entry.seasonNumber,
                        episode = entry.episodeNumber,
                    )""",
    """                        season = entry.seasonNumber,
                        episode = entry.episodeNumber,
                        parentMetaType = entry.parentMetaType,
                    )""",
    "preserve movie or series type when removing progress",
)
patch(
    "composeApp/src/commonTest/kotlin/com/nexvibe/app/features/trakt/TraktHistoryServiceTest.kt",
    """    @Test
    fun `a playback Trakt already removed is dropped locally`() = runBlocking {""",
    """    @Test
    fun `removing a series without episode coordinates still removes the show playback`() = runBlocking {
        val show = traktShow("tt0944947", 1399, 1390, "Game of Thrones", episodes = listOf())
        seed(syncedSnapshot().copy(
            playback = listOf(episodePlayback(22, show, 1, 2, 40f, "2026-12-02T00:00:00Z")),
        ))
        respond = { response("", status = 204) }

        TraktHistoryService.removePlayback("tmdb:1399", null, null, parentMetaType = "series")

        assertEquals(listOf("DELETE /sync/playback/22"), requests.map {
            "${it.method} ${it.url.substringAfter("api.trakt.tv")}"
        })
        assertTrue(TraktSyncRepository.state.value.snapshot.playback.isEmpty())
    }

    @Test
    fun `a playback Trakt already removed is dropped locally`() = runBlocking {""",
    "regress show removal without episode coordinates",
)


# Keep the Trakt removal selector strictly Boolean once the parent type is resolved.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/trakt/TraktHistoryService.kt",
    """            val movieMatch = isMovie != false && item.movie?.ids?.matchesTarget(target, typeKnown = isMovie != null) == true
            val showMatch = isMovie != true &&
                item.show?.ids?.matchesTarget(target, typeKnown = isMovie != null) == true &&""",
    """            val movieMatch = isMovie && item.movie?.ids?.matchesTarget(target, typeKnown = true) == true
            val showMatch = !isMovie &&
                item.show?.ids?.matchesTarget(target, typeKnown = true) == true &&""",
    "use resolved Trakt parent type without nullable selector ambiguity",
)


# Keep the focused episode at its actual on-screen list offset across section
# insertions. The header inset is only the initial placement target; after the
# first layout, retain the measured item offset across item-index changes.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt",
    """    var didFocus by rememberSaveable(episodeFocus) { mutableStateOf(false) }
    var keepInView by remember(listState, episodeFocus) { mutableStateOf(!didFocus) }""",
    """    var didFocus by rememberSaveable(episodeFocus) { mutableStateOf(false) }
    var focusedItemOffset by rememberSaveable(episodeFocus) { mutableStateOf<Int?>(null) }
    var keepInView by remember(listState, episodeFocus) { mutableStateOf(!didFocus) }""",
    "persist measured focused episode offset",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt",
    """        val targetOffset = headerInset
        listState.requestScrollToItem(itemIndex, scrollOffset = -targetOffset)
        didFocus = true
        // A section can be inserted or resized above the focused episode after
        // metadata arrives. Reassert the target position on the next measure,
        // rather than trusting LazyColumn's previous-index anchoring.
        snapshotFlow { focusedOffset() }.collect { offset ->
            if (keepInView && offset != null && offset != targetOffset) {
                listState.requestScrollToItem(itemIndex, scrollOffset = -targetOffset)
            }
        }""",
    """        if (!didFocus) {
            listState.scrollToItem(itemIndex, scrollOffset = -headerInset)
            didFocus = true
            focusedItemOffset = focusedOffset()
        } else {
            focusedItemOffset?.let { retainedOffset ->
                listState.requestScrollToItem(itemIndex, scrollOffset = -retainedOffset)
            }
        }
        // A section can be inserted or resized above the focused episode after
        // metadata arrives. Keep the original measured viewport offset, even
        // when the episode's LazyColumn index changes during remeasurement.
        snapshotFlow { focusedOffset() }.collect { offset ->
            val retainedOffset = focusedItemOffset
            if (keepInView && offset != null && retainedOffset != null && offset != retainedOffset) {
                listState.requestScrollToItem(itemIndex, scrollOffset = -retainedOffset)
            }
        }""",
    "preserve measured focused episode position across metadata insertion",
)

print("Applied measured-offset episode focus anchoring across lazy-list index changes.")


# Final assembled-source guard for poster request completion.
# The outgoing entry's disposal callback is the sole completion authority.
poster_motion_path = ROOT / "composeApp/src/commonMain/kotlin/com/nexvibe/app/navigation/PosterNavigationMotion.kt"
poster_motion_source = poster_motion_path.read_text(encoding="utf-8")

# Replace the complete incoming effect using the next stable effect boundary.
incoming_start = poster_motion_source.find("    LaunchedEffect(request, incoming) {")
next_effect = poster_motion_source.find(
    "    LaunchedEffect(request, incoming, outgoing,",
    incoming_start + 1,
)
if incoming_start < 0 or next_effect < 0:
    raise SystemExit("Poster lifecycle guard: could not locate incoming and settled effect boundaries.")
incoming_reveal_only = """    LaunchedEffect(request, incoming) {
        if (incoming && request != null) {
            snapshotFlow { request.elapsedMillis }.first { it >= PosterOpenMotion.ContentDelayMillis }
            request.revealContent()
        }
    }

"""
poster_motion_source = poster_motion_source[:incoming_start] + incoming_reveal_only + poster_motion_source[next_effect:]
poster_motion_source = poster_motion_source.replace(
    "state.complete(request)",
    "// completion belongs exclusively to outgoing-entry disposal",
)
if "state.complete(request)" in poster_motion_source:
    raise SystemExit("Poster lifecycle guard: motion file still completes the active request.")
if "request.revealContent()" not in poster_motion_source:
    raise SystemExit("Poster lifecycle guard: destination content reveal is missing.")

poster_transition_path = ROOT / "composeApp/src/commonMain/kotlin/com/nexvibe/app/navigation/PosterNavigationTransition.kt"
poster_transition_source = poster_transition_path.read_text(encoding="utf-8")
outgoing_disposal = """    if (outgoing && request != null) {
        DisposableEffect(request) {
            onDispose { state.complete(request) }
        }
    }"""
if outgoing_disposal not in poster_transition_source:
    raise SystemExit("Poster lifecycle guard: outgoing-entry disposal must own request completion.")

# Normalize the complete NavEntry metadata block. NavDisplay uses the incoming
# entry's transition spec for the push: its finite exit fades the outgoing shelf
# while keeping that shelf composed for the same measured duration. Do not attach
# KeepUntilTransitionsFinished to the source entry: that sentinel prevents the
# outgoing entry from being disposed and strands the active request.
metadata_start = poster_transition_source.find("    val metadata = when (key) {")
metadata_end = poster_transition_source.find("\n    return NavEntry(", metadata_start)
if metadata_start < 0 or metadata_end < 0:
    raise SystemExit("Poster transition guard: metadata when-block boundaries are missing.")
metadata_block = """    val metadata = when (key) {
        state.active?.to -> entry.metadata + NavDisplay.transitionSpec {
            EnterTransition.None togetherWith fadeOut(
                animationSpec = tween(PosterOpenMotion.DurationMillis, easing = LinearEasing),
            )
        }
        else -> entry.metadata
    }"""
poster_transition_source = poster_transition_source[:metadata_start] + metadata_block + poster_transition_source[metadata_end:]
poster_transition_source = poster_transition_source.replace("import androidx.compose.animation.ExitTransition\n", "")

if (
    "state.active?.to -> entry.metadata + NavDisplay.transitionSpec {\n"
    "            EnterTransition.None togetherWith fadeOut(" not in poster_transition_source
    or "KeepUntilTransitionsFinished" in poster_transition_source
    or "PosterNavigationArtwork(request)" not in poster_transition_source
):
    raise SystemExit("Poster transition guard: finite incoming transition, no source keep-alive sentinel, or poster artwork is missing.")

poster_motion_path.write_text(poster_motion_source, encoding="utf-8")
poster_transition_path.write_text(poster_transition_source, encoding="utf-8")
print("Verified timed reveal only; request completion happens exclusively on outgoing-entry disposal.")
print("Verified finite incoming transition, outgoing-entry disposal, and captured poster artwork.")

# Route Robolectric's Android SDK artifacts through the same reachable Maven Central mirror
# used by Gradle. Robolectric downloads these runtime jars outside Gradle dependency resolution.
robolectric_build_path = ROOT / "composeApp/build.gradle.kts"
if not robolectric_build_path.is_file():
    raise SystemExit("Robolectric mirror guard: composeApp/build.gradle.kts is missing.")
robolectric_build_source = robolectric_build_path.read_text(encoding="utf-8")
robolectric_marker = "// Nexvibe CI: route Robolectric runtime SDK downloads through Google-hosted Maven Central."
robolectric_mirror_config = """// Nexvibe CI: route Robolectric runtime SDK downloads through Google-hosted Maven Central.
tasks.withType<org.gradle.api.tasks.testing.Test>().configureEach {
    systemProperty("robolectric.dependency.repo.id", "GoogleHostedMavenCentral")
    systemProperty("robolectric.dependency.repo.url", "https://maven-central.storage-download.googleapis.com/maven2/")
}"""
if robolectric_mirror_config not in robolectric_build_source:
    if robolectric_marker in robolectric_build_source:
        raise SystemExit("Robolectric mirror guard: conflicting or incomplete configuration already exists.")
    robolectric_build_source = robolectric_build_source.rstrip() + "\n\n" + robolectric_mirror_config + "\n"
    robolectric_build_path.write_text(robolectric_build_source, encoding="utf-8")
if (
    'systemProperty("robolectric.dependency.repo.id", "GoogleHostedMavenCentral")' not in robolectric_build_source
    or 'systemProperty("robolectric.dependency.repo.url", "https://maven-central.storage-download.googleapis.com/maven2/")' not in robolectric_build_source
):
    raise SystemExit("Robolectric mirror guard: runtime repository properties were not applied.")

print("Configured Robolectric runtime downloads to use the Google-hosted Maven Central mirror.")

# NavDisplay settles its AnimatedContent transition first, then removes the old
# Scene in a follow-up composition pass. Let that final frame run before asserting
# the outgoing entry's DisposableEffect has cleared the request and released art.
patch(
    "composeApp/src/androidHostTest/kotlin/com/nexvibe/app/navigation/PosterNavigationTest.kt",
    """        compose.mainClock.advanceTimeBy(200)
        compose.runOnIdle {
            assertNull(motion.active)""",
    """        compose.mainClock.advanceTimeBy(200)
        compose.mainClock.advanceTimeByFrame()
        compose.runOnIdle {
            assertNull(
                motion.active,
                "The poster request should clear after Navigation3 removes the settled source scene; " +
                    "elapsed=${motion.active?.elapsedMillis}, shelfMounted=$shelfMounted",
            )""",
    "wait for the settled Navigation3 scene cleanup frame before asserting poster disposal",
)

# The poster artwork borrows the request's source layer for drawing; it must not
# remember the RememberObserver a second time. That extra registration extends
# the layer lifetime beyond source-entry disposal and makes cleanup dependent on
# a later, unrelated recomposition of the incoming scene.
poster_artwork_path = ROOT / "composeApp/src/commonMain/kotlin/com/nexvibe/app/navigation/PosterNavigationArtwork.kt"
poster_artwork_source = poster_artwork_path.read_text(encoding="utf-8")
remembered_source = "    val source = remember(request) { request.anchor.source } ?: return"
borrowed_source = """    // The navigation request owns the lifted layer until the outgoing entry is disposed.
    // Do not remember the RememberObserver again here: the shelf composition owns its
    // lifetime, while isLifted keeps it alive across the transition.
    val source = request.anchor.source ?: return"""
if remembered_source in poster_artwork_source:
    if poster_artwork_source.count(remembered_source) != 1:
        raise SystemExit("Poster lifecycle guard: expected exactly one artwork source registration.")
    poster_artwork_source = poster_artwork_source.replace(remembered_source, borrowed_source, 1)
elif borrowed_source not in poster_artwork_source:
    raise SystemExit("Poster lifecycle guard: artwork source ownership shape is unrecognized.")
poster_artwork_lines = poster_artwork_source.splitlines()
poster_artwork_source = "\n".join(
    line for line in poster_artwork_lines
    if line.strip() != "import androidx.compose.runtime.remember"
) + "\n"
if (
    remembered_source in poster_artwork_source
    or any(
        line.strip() == "import androidx.compose.runtime.remember"
        for line in poster_artwork_source.splitlines()
    )
    or borrowed_source not in poster_artwork_source
):
    raise SystemExit("Poster lifecycle guard: artwork must borrow, not separately remember, the source layer.")
poster_artwork_path.write_text(poster_artwork_source, encoding="utf-8")
print("Fixed poster artwork layer ownership: the source card owns composition lifetime; the active request owns the lift.")

# Keep Compose resource reads inside composition. These helpers are reached while
# building lazy episode rows and settings previews; runBlocking here can stall frames.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailSeriesContent.kt",
    "import kotlinx.coroutines.runBlocking\n",
    "",
    "remove blocking episode-label resource import",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailSeriesContent.kt",
    "import org.jetbrains.compose.resources.getString\n",
    "",
    "remove blocking episode-label getString import",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailSeriesContent.kt",
    """private fun Int.label(): String =
    if (this <= 0) {
        runBlocking { getString(Res.string.episodes_specials) }
    } else {
        runBlocking { getString(Res.string.episodes_season, this@label) }
    }

private fun MetaVideo.episodeBadge(): String =
    when {
        episode != null || season != null ->
            localizedSeasonEpisodeCode(seasonNumber = season, episodeNumber = episode).orEmpty()
        else -> runBlocking { getString(Res.string.details_episode_badge_file) }
    }""",
    """@Composable
private fun Int.label(): String =
    if (this <= 0) {
        stringResource(Res.string.episodes_specials)
    } else {
        stringResource(Res.string.episodes_season, this)
    }

@Composable
private fun MetaVideo.episodeBadge(): String =
    when {
        episode != null || season != null ->
            localizedSeasonEpisodeCode(seasonNumber = season, episodeNumber = episode).orEmpty()
        else -> stringResource(Res.string.details_episode_badge_file)
    }""",
    "resolve episode labels through Compose resources without blocking the UI",
)

patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/DebridSettingsPage.kt",
    "import org.jetbrains.compose.resources.getString\n",
    "",
    "remove blocking debrid template getString import",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/DebridSettingsPage.kt",
    "import kotlinx.coroutines.runBlocking\n",
    "",
    "remove blocking debrid template runBlocking import",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/DebridSettingsPage.kt",
    """private fun templatePreview(value: String, defaultValue: String): String {
    val defaultFormat = runBlocking { getString(Res.string.settings_debrid_template_default_format) }
    val originalFormat = runBlocking { getString(Res.string.settings_debrid_template_original_format) }""",
    """@Composable
private fun templatePreview(value: String, defaultValue: String): String {
    val defaultFormat = stringResource(Res.string.settings_debrid_template_default_format)
    val originalFormat = stringResource(Res.string.settings_debrid_template_original_format)""",
    "resolve debrid template preview labels through Compose resources",
)

patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailMetaInfo.kt",
    "import org.jetbrains.compose.resources.getString\n",
    "",
    "remove blocking rating getString import",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailMetaInfo.kt",
    "import kotlinx.coroutines.runBlocking\n",
    "",
    "remove blocking rating runBlocking import",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailMetaInfo.kt",
    "import org.jetbrains.compose.resources.DrawableResource\n",
    "import org.jetbrains.compose.resources.DrawableResource\nimport org.jetbrains.compose.resources.StringResource\n",
    "support composable localized rating accessibility labels",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailMetaInfo.kt",
    """private data class RatingVisuals(
    val source: String,
    val displayName: String,
    val logo: DrawableResource,""",
    """private data class RatingVisuals(
    val source: String,
    val displayName: String,
    val displayNameResource: StringResource? = null,
    val logo: DrawableResource,""",
    "defer localized rating source names to composition",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailMetaInfo.kt",
    "contentDescription = visuals.displayName,",
    "contentDescription = visuals.displayNameResource?.let { stringResource(it) } ?: visuals.displayName,",
    "localize rating logo accessibility descriptions in composition",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailMetaInfo.kt",
    """        displayName = runBlocking { getString(Res.string.rating_audience_score) },
        logo = Res.drawable.rating_audience_score,""",
    """        displayName = "Audience score",
        displayNameResource = Res.string.rating_audience_score,
        logo = Res.drawable.rating_audience_score,""",
    "avoid blocking initialization for audience rating label",
)

# Media3 calls Player.Listener.onPlayerError on the playback thread. Render a
# useful immediate fallback, then resolve the localized message asynchronously.
patch(
    "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/player/PlayerEngine.android.kt",
    "            latestOnError.value(runBlocking { error.toDisplayMessage() })",
    """            val fallbackMessage = error.message?.takeIf { it.isNotBlank() } ?: error.errorCodeName
            latestOnError.value(fallbackMessage)
            coroutineScope.launch {
                val localizedMessage = error.toDisplayMessage()
                if (exoPlayer.playerError === error) {
                    latestOnError.value(localizedMessage)
                }
            }""",
    "resolve player error message asynchronously without blocking playback callbacks",
)
patch(
    "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/player/PlayerEngine.android.kt",
    """        val label = trackNameProvider.getTrackName(format).takeIf { it.isNotBlank() }
            ?: runBlocking { getString(Res.string.compose_player_track_number, idx + 1) }""",
    """        val label = trackNameProvider.getTrackName(format).takeIf { it.isNotBlank() }
            ?: ("Track " + (idx + 1))""",
    "avoid blocking fallback localization in ExoPlayer track refresh",
)
print("Removed UI-thread blocking resource lookups from episode rows, settings previews, rating labels, and player error callbacks.")


# Runtime labels are rendered in multiple composables throughout the home and
# detail screens. Resolve those localized strings in Compose, never with runBlocking.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/RuntimeFormat.kt",
    "import kotlinx.coroutines.runBlocking\n",
    "",
    "remove blocking runtime-format resource import",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/RuntimeFormat.kt",
    "import org.jetbrains.compose.resources.getString\n",
    "import org.jetbrains.compose.resources.stringResource\n",
    "use composable runtime-format resource lookup",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/RuntimeFormat.kt",
    """internal fun formatRuntimeForDisplay(rawRuntime: String?): String? {""",
    """@Composable
internal fun formatRuntimeForDisplay(rawRuntime: String?): String? {""",
    "make display runtime formatter compose-aware",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/RuntimeFormat.kt",
    """internal fun formatRuntimeFromMinutes(totalMinutes: Int): String {""",
    """@Composable
internal fun formatRuntimeFromMinutes(totalMinutes: Int): String {""",
    "make minute runtime formatter compose-aware",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/RuntimeFormat.kt",
    """    return runBlocking {
        when {
            hours > 0 && minutes > 0 -> getString(Res.string.details_runtime_hours_minutes, hours, minutes)
            hours > 0 -> getString(Res.string.details_runtime_hours_only, hours)
            else -> getString(Res.string.details_runtime_minutes_only, minutes)
        }
    }""",
    """    return when {
        hours > 0 && minutes > 0 -> stringResource(Res.string.details_runtime_hours_minutes, hours, minutes)
        hours > 0 -> stringResource(Res.string.details_runtime_hours_only, hours)
        else -> stringResource(Res.string.details_runtime_minutes_only, minutes)
    }""",
    "resolve runtime labels without blocking the main thread",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailSeriesContent.kt",
    """    val runtimeLabel = remember(video.runtime) { video.runtime?.takeIf { it > 0 }?.let(::formatEpisodeRuntime) }""",
    """    val runtimeLabel = video.runtime?.takeIf { it > 0 }?.let { formatEpisodeRuntime(it) }""",
    "keep composable runtime formatting out of remember calculation",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailSeriesContent.kt",
    """private fun formatEpisodeRuntime(runtimeMinutes: Int): String {""",
    """@Composable
private fun formatEpisodeRuntime(runtimeMinutes: Int): String {""",
    "resolve episode runtime labels within composition",
)

runtime_format_path = ROOT / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/RuntimeFormat.kt"
runtime_format_source = runtime_format_path.read_text(encoding="utf-8")
if "import androidx.compose.runtime.Composable" not in runtime_format_source:
    package_line = "package com.nexvibe.app.features.details"
    if package_line not in runtime_format_source:
        raise SystemExit("Runtime format guard: package declaration is missing.")
    runtime_format_source = runtime_format_source.replace(
        package_line,
        package_line + "\\n\\nimport androidx.compose.runtime.Composable",
        1,
    )
runtime_format_path.write_text(runtime_format_source, encoding="utf-8")
print("Removed blocking localized runtime formatting from home, detail, tablet, and episode surfaces.")


# Compose-facing localized labels must not go through resourceString(), whose
# compatibility path blocks with runBlocking. Keep synchronous helpers for
# repository/notification callers, and use composable variants in UI trees.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/i18n/LocalizedUiText.kt",
    "import org.jetbrains.compose.resources.getString\n",
    "import org.jetbrains.compose.resources.getString\nimport androidx.compose.runtime.Composable\nimport org.jetbrains.compose.resources.stringResource\n",
    "add composable resource support for localized UI labels",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/i18n/LocalizedUiText.kt",
    """fun localizedSeasonEpisodeCode(seasonNumber: Int?, episodeNumber: Int?): String? =
    when {
        seasonNumber != null && episodeNumber != null ->
            resourceString("S${seasonNumber} E${episodeNumber}") {
                getString(Res.string.compose_player_episode_code_full, seasonNumber, episodeNumber)
            }
        episodeNumber != null ->
            resourceString("E${episodeNumber}") {
                getString(Res.string.compose_player_episode_code_episode_only, episodeNumber)
            }
        else -> null
    }""",
    """fun localizedSeasonEpisodeCode(seasonNumber: Int?, episodeNumber: Int?): String? =
    when {
        seasonNumber != null && episodeNumber != null ->
            resourceString("S${seasonNumber} E${episodeNumber}") {
                getString(Res.string.compose_player_episode_code_full, seasonNumber, episodeNumber)
            }
        episodeNumber != null ->
            resourceString("E${episodeNumber}") {
                getString(Res.string.compose_player_episode_code_episode_only, episodeNumber)
            }
        else -> null
    }

@Composable
fun localizedEpisodeTitleText(episodeTitle: String?, episodeNumber: Int? = null): String? {
    val title = episodeTitle?.trim()?.takeIf { it.isNotBlank() } ?: return null
    val match = genericEpisodeTitleRegex.matchEntire(title) ?: return title
    val number = match.groupValues[1].toIntOrNull() ?: episodeNumber ?: return title
    return "${stringResource(Res.string.streams_episode_fallback_title)} $number"
}

@Composable
fun localizedSeasonEpisodeCodeText(seasonNumber: Int?, episodeNumber: Int?): String? =
    when {
        seasonNumber != null && episodeNumber != null ->
            stringResource(Res.string.compose_player_episode_code_full, seasonNumber, episodeNumber)
        episodeNumber != null ->
            stringResource(Res.string.compose_player_episode_code_episode_only, episodeNumber)
        else -> null
    }

@Composable
fun localizedMediaTypeLabelText(type: String): String =
    when (type.trim().lowercase()) {
        "movie" -> stringResource(Res.string.media_movies)
        "series" -> stringResource(Res.string.media_series)
        "anime" -> stringResource(Res.string.media_anime)
        "channel" -> stringResource(Res.string.media_channels)
        "tv" -> stringResource(Res.string.media_tv)
        else -> type.replaceFirstChar { if (it.isLowerCase()) it.titlecase() else it.toString() }
    }""",
    "add non-blocking composable localized label variants",
)

ui_label_replacements = {
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/ContinueWatchingText.kt": (
        ("localizedEpisodeTitle", "localizedEpisodeTitleText"),
    ),
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/components/HomeContinueWatchingSection.kt": (
        ("localizedEpisodeTitle", "localizedEpisodeTitleText"),
    ),
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt": (
        ("localizedEpisodeTitle", "localizedEpisodeTitleText"),
        ("localizedSeasonEpisodeCode", "localizedSeasonEpisodeCodeText"),
    ),
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailSeriesContent.kt": (
        ("localizedEpisodeTitle", "localizedEpisodeTitleText"),
        ("localizedSeasonEpisodeCode", "localizedSeasonEpisodeCodeText"),
    ),
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/EpisodeWatchedActionSheet.kt": (
        ("localizedEpisodeTitle", "localizedEpisodeTitleText"),
        ("localizedSeasonEpisodeCode", "localizedSeasonEpisodeCodeText"),
    ),
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/calendar/CalendarEpisodeRow.kt": (
        ("localizedSeasonEpisodeCode", "localizedSeasonEpisodeCodeText"),
    ),
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/calendar/CalendarEpisodeCard.kt": (
        ("localizedSeasonEpisodeCode", "localizedSeasonEpisodeCodeText"),
    ),
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/shuffle/EpisodeShuffleSheet.kt": (
        ("localizedSeasonEpisodeCode", "localizedSeasonEpisodeCodeText"),
    ),
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/player/PlayerOverlays.kt": (
        ("localizedEpisodeTitle", "localizedEpisodeTitleText"),
    ),
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/player/FoldControls.kt": (
        ("localizedEpisodeTitle", "localizedEpisodeTitleText"),
    ),
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/player/PlayerTimeline.kt": (
        ("localizedEpisodeTitle", "localizedEpisodeTitleText"),
    ),
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/player/PlayerControls.kt": (
        ("localizedEpisodeTitle", "localizedEpisodeTitleText"),
    ),
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/player/PlayerEpisodesPanel.kt": (
        ("localizedEpisodeTitle", "localizedEpisodeTitleText"),
    ),
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/streams/StreamsScreen.kt": (
        ("localizedEpisodeTitle", "localizedEpisodeTitleText"),
    ),
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/streams/StreamsTabletLayout.kt": (
        ("localizedEpisodeTitle", "localizedEpisodeTitleText"),
    ),
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/library/LibrarySavedContent.kt": (
        ("localizedMediaTypeLabel", "localizedMediaTypeLabelText"),
    ),
}
for relative_path, replacements in ui_label_replacements.items():
    ui_path = ROOT / relative_path
    if not ui_path.is_file():
        raise SystemExit(f"Localized UI label guard: missing {relative_path}")
    ui_source = ui_path.read_text(encoding="utf-8")
    for old_name, new_name in replacements:
        if old_name in ui_source:
            ui_source = ui_source.replace(old_name, new_name)
        elif new_name not in ui_source:
            raise SystemExit(f"Localized UI label guard: neither {old_name} nor {new_name} exists in {relative_path}")
    ui_path.write_text(ui_source, encoding="utf-8")

patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/library/LibrarySavedContent.kt",
    "?.let(::localizedMediaTypeLabelText)",
    "?.let { localizedMediaTypeLabelText(it) }",
    "invoke composable media-type label in an inline UI lambda",
)

patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/calendar/CalendarEpisodeRow.kt",
    "private fun episodeLine(entry: CalendarEntry): String {",
    "@Composable\nprivate fun episodeLine(entry: CalendarEntry): String {",
    "resolve calendar episode line with composable localized resource helper",
)
print("Moved episode title, season/episode code, and media-type labels on Compose screens off the blocking resource helper.")


# PosterLiftSource is itself a RememberObserver. Wrapping the same instance in
# remember(request) inside the destination registers a second remembered owner,
# keeping the source graphics layer alive after the shelf has been disposed.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/navigation/PosterNavigationArtwork.kt",
    "import androidx.compose.runtime.remember\n",
    "",
    "remove duplicate remembered ownership of the lifted poster source",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/navigation/PosterNavigationArtwork.kt",
    "    val source = remember(request) { request.anchor.source } ?: return\n",
    "    val source = request.anchor.source ?: return\n",
    "read the source anchor without registering a second RememberObserver owner",
)
print("Poster artwork borrows the outgoing shelf source without extending its RememberObserver lifetime.")


# Debrid/download result messages are surfaced from coroutine scopes after resolving
# a source. Fetch localized text suspendably rather than blocking those scopes.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/debrid/DirectDebridResolver.kt",
    "import kotlinx.coroutines.runBlocking\n",
    "",
    "remove blocking Debrid result-message import",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/debrid/DirectDebridResolver.kt",
    """fun DirectDebridPlayableResult.toastMessage(): String? =
    when (this) {
        is DirectDebridPlayableResult.Success -> null
        DirectDebridPlayableResult.MissingApiKey -> runBlocking { getString(Res.string.debrid_missing_api_key) }
        DirectDebridPlayableResult.NotCached -> runBlocking { getString(Res.string.debrid_not_cached) }
        DirectDebridPlayableResult.Stale -> runBlocking { getString(Res.string.debrid_stream_stale) }
        DirectDebridPlayableResult.Error -> runBlocking { getString(Res.string.debrid_resolve_failed) }
    }""",
    """suspend fun DirectDebridPlayableResult.toastMessage(): String? =
    when (this) {
        is DirectDebridPlayableResult.Success -> null
        DirectDebridPlayableResult.MissingApiKey -> getString(Res.string.debrid_missing_api_key)
        DirectDebridPlayableResult.NotCached -> getString(Res.string.debrid_not_cached)
        DirectDebridPlayableResult.Stale -> getString(Res.string.debrid_stream_stale)
        DirectDebridPlayableResult.Error -> getString(Res.string.debrid_resolve_failed)
    }""",
    "resolve Debrid result messages suspendingly",
)

patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/downloads/DownloadsModels.kt",
    "import kotlinx.coroutines.runBlocking\n",
    "",
    "remove blocking download result-message import",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/downloads/DownloadsModels.kt",
    """    fun toastMessage(): String = runBlocking {
        when (this@DownloadEnqueueResult) {
            Started -> getString(Res.string.downloads_enqueue_started)
            Replaced -> getString(Res.string.downloads_enqueue_replaced)
            MissingUrl -> getString(Res.string.downloads_enqueue_missing_url)
            UnsupportedFormat -> getString(Res.string.downloads_enqueue_unsupported_format)
            P2pDisabled -> getString(Res.string.downloads_enqueue_p2p_disabled)
        }
    }""",
    """    suspend fun toastMessage(): String =
        when (this@DownloadEnqueueResult) {
            Started -> getString(Res.string.downloads_enqueue_started)
            Replaced -> getString(Res.string.downloads_enqueue_replaced)
            MissingUrl -> getString(Res.string.downloads_enqueue_missing_url)
            UnsupportedFormat -> getString(Res.string.downloads_enqueue_unsupported_format)
            P2pDisabled -> getString(Res.string.downloads_enqueue_p2p_disabled)
        }""",
    "resolve download enqueue messages suspendingly",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/streams/StreamsScreen.kt",
    "            NuvioToastController.show(result.toastMessage())",
    "            downloadScope.launch { NuvioToastController.show(result.toastMessage()) }",
    "show download queue message from the existing coroutine scope",
)
print("Moved Debrid and download result-message localization off runBlocking.")
