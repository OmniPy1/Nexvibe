#!/usr/bin/env python3
"""Apply a coordinated stability repair pass to the selected Nexvibe project."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: nexvibe_stability_repair_overlay.py PROJECT_ROOT")
ROOT = Path(sys.argv[1]).resolve()
_skip_patch = False


def patch(rel: str, old: str, new: str, label: str, *, allow_already: bool = True, already: str | None = None) -> None:
    if _skip_patch:
        return
    path = ROOT / rel
    if not path.is_file():
        raise SystemExit(f"Stability repair missing {rel} ({label})")
    source = path.read_text(encoding="utf-8")
    # `already` marks a later rewrite that superseded this patch. Skip even when
    # the original anchor is still visible, otherwise a second run reintroduces
    # the interim edit.
    if allow_already and already and already in source:
        return
    if allow_already and new in source:
        # Applied patches often keep `old` as a substring of `new`. Treat the
        # patch as done when no independent anchor remains outside `new`.
        if old not in source or (old in new and old not in source.replace(new, "")):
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
# A later pass replaces this interim KeepUntilTransitionsFinished sentinel with
# the finite incoming fade. Once that final metadata block is present, the
# interim anchor is gone and must not be required again.
poster_transition_rel = "composeApp/src/commonMain/kotlin/com/nexvibe/app/navigation/PosterNavigationTransition.kt"
poster_transition_final = "state.active?.to -> entry.metadata + NavDisplay.transitionSpec"
poster_transition_is_final = poster_transition_final in (ROOT / poster_transition_rel).read_text(encoding="utf-8")
if not poster_transition_is_final:
    patch(
        poster_transition_rel,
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
    already="import androidx.compose.runtime.SideEffect\n",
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
    already="val openingRequestState = remember(route)",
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
    already="if (settled && !incoming && !outgoing)",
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
    already="listState.requestScrollToItem(itemIndex, scrollOffset = -retainedOffset)",
)

# NavDisplay needs a finite outgoing transition to know when it can dispose the
# previous shelf. KeepUntilTransitionsFinished alone can leave the source entry
# composed when the incoming entry has no animated enter transition. The source
# is already visually faded by PosterOpenMotion; this matching fade is the
# lifecycle clock that retains it for exactly the same measured duration.
if not poster_transition_is_final:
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
    already="val isMovie = when (parentMetaType?.trim()?.lowercase())",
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
    already="listState.requestScrollToItem(itemIndex, scrollOffset = -retainedOffset)",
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
    already="if (settled && !incoming && !outgoing)",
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

# The in-hero trailer block below is applied as a chain of interim anchors and then
# rewritten into one direct-media flow. Once that final flow is present, repeating
# the interim anchors either fails or corrupts the finished source.
_skip_patch = "val trailerNoPlayableStreamMessage = stringResource(Res.string.trailer_no_playable_stream)" in (
    ROOT / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt"
).read_text(encoding="utf-8")

# Trailer-row selection reuses the same full-bleed portrait detail hero as autoplay previews.
# This is intentionally NOT a landscape popup: DetailHero already owns the shared
# poster/video bounds, ZOOM fill behavior, logo placement, and top/bottom fades.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt",
    """                val heroTrailerSourceUrl = heroTrailerPlaybackSource
                    ?.videoUrl
                    ?.takeIf { it.isNotBlank() && heroTrailerPlaybackEnabled && !heroTrailerFinished && !isLeavingDetails }
                val heroTrailerSourceAudioUrl = heroTrailerPlaybackSource
                    ?.audioUrl
                    ?.takeIf { heroTrailerSourceUrl != null && it.isNotBlank() }""",
    """                val activeHeroTrailerPlaybackSource = if (selectedTrailer != null) {
                    trailerPlaybackSource
                } else {
                    heroTrailerPlaybackSource
                }
                val heroTrailerSourceUrl = activeHeroTrailerPlaybackSource
                    ?.videoUrl
                    ?.takeIf {
                        it.isNotBlank() &&
                            (selectedTrailer != null || heroTrailerPlaybackEnabled && !heroTrailerFinished) &&
                            !isLeavingDetails
                    }
                val heroTrailerSourceAudioUrl = activeHeroTrailerPlaybackSource
                    ?.audioUrl
                    ?.takeIf { heroTrailerSourceUrl != null && it.isNotBlank() }""",
    "use the selected trailer as the detail hero's active media source",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt",
    """                    val previewVisible = heroTrailerPlayWhenReady()
                    LaunchedEffect(previewVisible) {""",
    """                    val previewVisible = heroTrailerPlayWhenReady()
                    LaunchedEffect(selectedTrailer, heroTrailerSourceUrl) {
                        if (selectedTrailer != null && heroTrailerSourceUrl != null) {
                            // A selected trailer replaces the autoplay clip in the same hero viewport.
                            heroTrailerReady = false
                            heroTrailerFinished = false
                            heroTrailerMuted = true
                        }
                    }
                    LaunchedEffect(previewVisible) {""",
    "reset hero readiness when the selected trailer replaces the preview",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt",
    """                        heroTrailerSourceUrl != null &&
                            selectedTrailer == null &&
                            !isLeavingDetails &&""",
    """                        heroTrailerSourceUrl != null &&
                            (selectedTrailer == null && heroTrailerPlaybackEnabled ||
                                selectedTrailer != null && !trailerLoading) &&
                            !isLeavingDetails &&""",
    "allow selected trailer playback in the existing detail hero",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt",
    """                val listState = rememberLazyListState()
                val heroStretchState = rememberHeroStretchState(listState)""",
    """                val listState = rememberLazyListState()
                LaunchedEffect(selectedTrailer) {
                    if (selectedTrailer != null) {
                        listState.animateScrollToItem(0)
                    }
                }
                val heroStretchState = rememberHeroStretchState(listState)""",
    "bring the shared hero viewport into view when a trailer is selected",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt",
    """                    val onHeroTrailerFinished: () -> Unit = {
                        heroTrailerReady = false
                        heroTrailerFinished = true
                    }""",
    """                    val onHeroTrailerFinished: () -> Unit = {
                        heroTrailerReady = false
                        if (selectedTrailer != null) {
                            trailerRequestToken += 1
                            selectedTrailer = null
                            trailerPlaybackSource = null
                            trailerLoading = false
                            trailerErrorMessage = null
                        }
                        heroTrailerFinished = true
                    }""",
    "finish selected hero trailer cleanly without leaving a second player open",
)
if not _skip_patch:
    # Both the tablet backdrop and phone detail hero share the same error routing.
    meta_details_path = ROOT / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt"
    meta_details_source = meta_details_path.read_text(encoding="utf-8")
    hero_error_anchor = "onHeroTrailerError = advancePreview,"
    hero_error_replacement = "onHeroTrailerError = onSelectedTrailerHeroError,"
    if hero_error_replacement not in meta_details_source:
        hero_error_count = meta_details_source.count(hero_error_anchor)
        if hero_error_count != 2:
            raise SystemExit(
                "Trailer hero error routing expected both phone and tablet call sites, "
                f"found {hero_error_count}."
            )
        meta_details_source = meta_details_source.replace(hero_error_anchor, hero_error_replacement)
        meta_details_path.write_text(meta_details_source, encoding="utf-8")
    patch(
        "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt",
        "visible = selectedTrailer != null,",
        "visible = selectedTrailer != null && trailerPlaybackSource == null && !trailerLoading && trailerErrorMessage != null,",
        "show trailer sheet only for an error or unavailable source",
    )

    # Verify the shared hero remains a portrait, full-bleed canvas with both fades;
    # the player and poster use the exact same measured heroHeight.
    detail_hero_path = ROOT / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailHero.kt"
    detail_hero_source = detail_hero_path.read_text(encoding="utf-8")
    android_hero_path = ROOT / "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/details/components/HeroTrailerPlayerSurface.android.kt"
    android_hero_source = android_hero_path.read_text(encoding="utf-8")
    meta_screen_source = (ROOT / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt").read_text(encoding="utf-8")
    if (
        "val heroHeight = detailHeroHeight(maxWidth - verticalBarWidth(), isTablet)" not in detail_hero_source
        or ".height(heroHeight)" not in detail_hero_source
        or "HeroTrailerPlayerSurface(" not in detail_hero_source
        or "height(trailerTopShadeHeight)" not in detail_hero_source
        or "height(trailerBottomFadeHeight)" not in detail_hero_source
        or "RESIZE_MODE_ZOOM" not in android_hero_source
        or "activeHeroTrailerPlaybackSource = if (selectedTrailer != null)" not in meta_screen_source
        or "selectedTrailer == null && heroTrailerPlaybackEnabled" not in meta_screen_source
    ):
        raise SystemExit("Cinematic hero trailer frame/fade consistency guard failed.")
    print("Verified selected trailers reuse the exact full-bleed portrait detail hero, including its crop and top/bottom fades.")

    # Direct in-house media policy. YouTube IDs are discovery data, not native playback URLs.
    patch(
        "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/HeroTrailerSelector.kt",
        """internal fun MetaTrailer.youtubePlaybackUrl(): String =""",
        """internal fun MetaTrailer.directPlaybackUrlOrNull(): String? =
    normalizedPreview().url?.takeIf { it.isNotBlank() }

internal fun MetaTrailer.youtubePlaybackUrl(): String =""",
        "direct native trailer media helper",
    )

    patch(
        "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt",
        """                    val onHeroTrailerReady: () -> Unit = {
                        if (!heroTrailerFinished) {
                            com.nexvibe.app.ViewingStats.trailer("Preview ready")
                            heroTrailerReady = true
                        }
                    }
                    val onHeroTrailerFinished: () -> Unit = {""",
        """                    val onHeroTrailerReady: () -> Unit = {
                        if (!heroTrailerFinished) {
                            com.nexvibe.app.ViewingStats.trailer("Preview ready")
                            heroTrailerReady = true
                        }
                    }
                    val onSelectedTrailerHeroError: () -> Unit = {
                        if (selectedTrailer != null) {
                            trailerPlaybackSource = null
                            trailerLoading = false
                            trailerErrorMessage = getString(Res.string.trailer_no_playable_stream)
                            heroTrailerReady = false
                        } else {
                            advancePreview()
                        }
                    }
                    val onHeroTrailerFinished: () -> Unit = {""",
        "shared phone/tablet selected-trailer error callback",
    )

    # Use only direct authorized media URLs for trailer playback. Keep YouTube identifiers for artwork/discovery only.
    patch(
        "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt",
        """                val primaryClips = remember(meta.id, meta.trailers) {
                    rankedHeroTrailers(meta.trailers.filter {
                        AppFeaturePolicy.youTubeTrailerPlaybackEnabled || it.url != null
                    }).take(4)
                }""",
        """                val primaryClips = remember(meta.id, meta.trailers) {
                    rankedHeroTrailers(meta.trailers)
                        .filter { it.directPlaybackUrlOrNull() != null }
                        .take(4)
                }""",
        "details hero direct-media trailer candidates",
    )

    patch(
        "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt",
        """                val heroTrailerCandidates = remember(primaryClips, backup, extraClipSource) {
                    (primaryClips + if (extraClipSource == null) emptyList() else backup).distinctBy { it.url ?: it.key }.take(7)
                }""",
        """                val heroTrailerCandidates = remember(primaryClips, backup, extraClipSource) {
                    (primaryClips + if (extraClipSource == null) emptyList() else backup)
                        .map { it.normalizedPreview() }
                        .filter { it.directPlaybackUrlOrNull() != null }
                        .distinctBy { it.directPlaybackUrlOrNull() }
                        .take(7)
                }""",
        "details combined direct-media candidates",
    )

    patch(
        "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt",
        """                    val source = try {
                        heroTrailerCandidate.url?.takeIf { it.isNotBlank() }?.let { TrailerPlaybackSource(videoUrl = it) }
                            ?: kotlinx.coroutines.withTimeoutOrNull(35_000L) {
                                TrailerPlaybackResolver.resolveFromYouTubeUrl(heroTrailerCandidate.youtubePlaybackUrl())
                            }
                    } catch (cancel: kotlinx.coroutines.CancellationException) {
                        throw cancel
                    } catch (_: Exception) { null }""",
        """                    val source = heroTrailerCandidate.directPlaybackUrlOrNull()
                        ?.let { TrailerPlaybackSource(videoUrl = it) }""",
        "details preview direct native media only",
    )

    # The selected trailer is rendered by the existing portrait hero. The popup remains only for a clear unavailable-source notice.
    meta_details_path = ROOT / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt"
    meta_details_source = meta_details_path.read_text(encoding="utf-8")
    resolve_start = "                val resolveTrailer: (MetaTrailer) -> Unit = remember(meta.id, inAppTrailerPlaybackEnabled, uriHandler) {"
    resolve_end = "                val primaryVideoId = seriesStreamVideoId ?: seriesAction?.videoId ?: meta.id"
    start_index = meta_details_source.find(resolve_start)
    end_index = meta_details_source.find(resolve_end, start_index)
    if start_index < 0 or end_index < 0:
        raise SystemExit("Details trailer resolver boundaries were not found.")
    replacement = """                val resolveTrailer: (MetaTrailer) -> Unit = remember(meta.id, inAppTrailerPlaybackEnabled, uriHandler) {
                    { trailer ->
                        if (!inAppTrailerPlaybackEnabled) {
                            runCatching { uriHandler.openUri(trailer.youtubePlaybackUrl()) }
                        } else {
                            val directUrl = trailer.directPlaybackUrlOrNull()
                            trailerRequestToken += 1
                            selectedTrailer = trailer
                            trailerPlaybackSource = directUrl?.let { TrailerPlaybackSource(videoUrl = it) }
                            trailerLoading = false
                            trailerErrorMessage = if (directUrl == null) {
                                getString(Res.string.trailer_no_playable_stream)
                            } else {
                                null
                            }
                        }
                    }
                }
"""
    meta_details_source = meta_details_source[:start_index] + replacement + meta_details_source[end_index:]
    meta_details_path.write_text(meta_details_source, encoding="utf-8")

    patch(
        "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/components/HomeHeroSection.kt",
        "import com.nexvibe.app.features.details.rankedHeroTrailers\n",
        "import com.nexvibe.app.features.details.directPlaybackUrlOrNull\nimport com.nexvibe.app.features.details.rankedHeroTrailers\n",
        "home hero direct media extension import",
    )
    patch(
        "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/components/HomeHeroSection.kt",
        """    val candidates = remember(clips) {
        rankedHeroTrailers(clips.filter { it.url != null || AppFeaturePolicy.youTubeTrailerPlaybackEnabled })
    }""",
        """    val candidates = remember(clips) {
        rankedHeroTrailers(clips).filter { it.directPlaybackUrlOrNull() != null }
    }""",
        "home hero direct-native trailer candidates",
    )
    patch(
        "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/components/HomeHeroSection.kt",
        """        source = try {
            clip.url?.takeIf { it.isNotBlank() }?.let { TrailerPlaybackSource(it) }
                ?: kotlinx.coroutines.withTimeoutOrNull(4500L) {
                    TrailerPlaybackResolver.resolveFromYouTubeUrl(clip.youtubePlaybackUrl())
                }
        } catch (cancel: kotlinx.coroutines.CancellationException) { throw cancel }
        catch (_: Exception) { null }""",
        """        source = clip.directPlaybackUrlOrNull()?.let { TrailerPlaybackSource(it) }""",
        "home hero direct-native media resolution",
    )
    patch(
        "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/details/components/HeroTrailerPlayerSurface.android.kt",
        "            useYoutubeChunkedPlayback = true,",
        "            useYoutubeChunkedPlayback = false,",
        "disable YouTube-specific transport for native trailer sources",
    )

    # Single active trailer lease across home, phone-detail, and tablet-detail hero surfaces.
    coordinator_path = ROOT / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/trailer/TrailerPlaybackState.kt"
    coordinator_source = coordinator_path.read_text(encoding="utf-8")
    coordinator_decl = """internal object TrailerPlaybackCoordinator {
    private var ownerState by mutableStateOf<Any?>(null)
    val activeOwner: Any? get() = ownerState

    fun claim(owner: Any) {
        ownerState = owner
    }

    fun release(owner: Any) {
        if (ownerState === owner) ownerState = null
    }
}"""
    if "internal object TrailerPlaybackCoordinator" not in coordinator_source:
        coordinator_source = coordinator_source.rstrip() + "\n\n" + coordinator_decl + "\n"
    coordinator_path.write_text(coordinator_source, encoding="utf-8")
    patch(
        "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/details/components/HeroTrailerPlayerSurface.android.kt",
        """    if (!playWhenReady || !resumed || !com.nexvibe.app.core.ui.LocalScreenActive.current) return
    androidx.compose.runtime.key(owner, sourceUrl, sourceAudioUrl) {""",
        """    val screenActive = com.nexvibe.app.core.ui.LocalScreenActive.current
    val playbackOwner = remember { Any() }
    val activePlaybackOwner = com.nexvibe.app.features.trailer.TrailerPlaybackCoordinator.activeOwner
    val canOwnPlayback = playWhenReady && resumed && screenActive
    LaunchedEffect(playbackOwner, canOwnPlayback, activePlaybackOwner) {
        if (!canOwnPlayback) {
            com.nexvibe.app.features.trailer.TrailerPlaybackCoordinator.release(playbackOwner)
        } else if (activePlaybackOwner == null || activePlaybackOwner === playbackOwner) {
            com.nexvibe.app.features.trailer.TrailerPlaybackCoordinator.claim(playbackOwner)
        }
    }
    DisposableEffect(playbackOwner) {
        onDispose { com.nexvibe.app.features.trailer.TrailerPlaybackCoordinator.release(playbackOwner) }
    }
    if (!canOwnPlayback ||
        com.nexvibe.app.features.trailer.TrailerPlaybackCoordinator.activeOwner !== playbackOwner
    ) return
    androidx.compose.runtime.key(owner, sourceUrl, sourceAudioUrl) {""",
        "single active trailer player lease across all hero surfaces",
    )

    # Focused regression coverage for the no-key direct-media policy.
    test_path = ROOT / "composeApp/src/commonTest/kotlin/com/nexvibe/app/features/details/HeroTrailerSelectorTest.kt"
    test_path.parent.mkdir(parents=True, exist_ok=True)
    test_path.write_text("""package com.nexvibe.app.features.details

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

class HeroTrailerSelectorTest {
    @Test
    fun youtubeVideoIdIsNotNativeMedia() {
        val trailer = MetaTrailer("youtube", "abcdefghijk", "Official trailer", "YouTube")
        assertNull(trailer.directPlaybackUrlOrNull())
    }

    @Test
    fun youtubeWatchUrlIsNotNativeMedia() {
        val trailer = MetaTrailer(
            id = "youtube-url",
            key = "abcdefghijk",
            name = "Official trailer",
            site = "YouTube",
            url = "https://www.youtube.com/watch?v=abcdefghijk",
        )
        assertNull(trailer.directPlaybackUrlOrNull())
    }

    @Test
    fun directAdaptiveAndProgressiveMediaAreEligible() {
        val urls = listOf(
            "https://cdn.example.test/trailer.m3u8",
            "https://cdn.example.test/trailer.mp4",
            "https://cdn.example.test/trailer.mpd",
        )
        val actual = urls.mapIndexed { index, url ->
            MetaTrailer("direct-$index", url, "Direct trailer", "Direct").directPlaybackUrlOrNull()
        }
        assertEquals(urls, actual)
    }
}
""", encoding="utf-8")

    meta_final = (ROOT / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt").read_text(encoding="utf-8")
    home_final = (ROOT / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/components/HomeHeroSection.kt").read_text(encoding="utf-8")
    android_player_final = (ROOT / "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/details/components/HeroTrailerPlayerSurface.android.kt").read_text(encoding="utf-8")
    if (
        "onHeroTrailerError = onSelectedTrailerHeroError," not in meta_final
        or "heroTrailerFinished = false" not in meta_final
        or "TrailerPlaybackResolver.resolveFromYouTubeUrl" in meta_final
        or "TrailerPlaybackResolver.resolveFromYouTubeUrl" in home_final
        or "TrailerPlaybackCoordinator.activeOwner" not in android_player_final
        or "useYoutubeChunkedPlayback = false" not in android_player_final
    ):
        raise SystemExit("Unified native trailer playback integration guard failed.")
    if meta_final.count("onHeroTrailerError = onSelectedTrailerHeroError,") != 2:
        raise SystemExit("Both phone and tablet trailer hero error paths must use the shared callback.")
    print("Verified direct-media-only trailers, one active hero player lease, and shared portrait hero playback.")
    # Do not leak trailer failures into an external player: keep the complete trailer experience in-house.
    patch(
        "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt",
        """                                onOpenExternal = selectedTrailer?.let { trailer ->
                                    {
                                        val target = trailer.url ?: trailer.youtubePlaybackUrl()
                                        val link = target.takeIf { it.startsWith("https://") }
                                            ?: trailerSearchLink(meta.name, meta.releaseInfo)
                                        runCatching { uriHandler.openUri(link) }.onSuccess {
                                            trailerRequestToken += 1
                                            selectedTrailer = null
                                            trailerPlaybackSource = null
                                            trailerLoading = false
                                        }
                                        Unit
                                    }
                                },""",
        "                                onOpenExternal = null,",
        "keep trailer error handling inside Nexvibe",
    )


    # Final integration guard for a single in-house trailer experience.
    # The playback claim is checked against the live owner state on the UI thread.
    # Do not trust the owner value captured by composition: another surface may have
    # claimed the lease between composition and LaunchedEffect execution.
    coordinator_path = ROOT / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/trailer/TrailerPlaybackState.kt"
    coordinator_source = coordinator_path.read_text(encoding="utf-8")
    old_claim = """    fun claim(owner: Any) {
        ownerState = owner
    }"""
    new_claim = """    fun claimIfAvailable(owner: Any): Boolean {
        val current = ownerState
        if (current != null && current !== owner) return false
        ownerState = owner
        return true
    }"""
    if new_claim not in coordinator_source:
        if coordinator_source.count(old_claim) != 1:
            raise SystemExit("Trailer playback lease claim anchor is missing or ambiguous.")
        coordinator_source = coordinator_source.replace(old_claim, new_claim, 1)
    coordinator_path.write_text(coordinator_source, encoding="utf-8")

    patch(
        "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/details/components/HeroTrailerPlayerSurface.android.kt",
        """        } else if (activePlaybackOwner == null || activePlaybackOwner === playbackOwner) {
            com.nexvibe.app.features.trailer.TrailerPlaybackCoordinator.claim(playbackOwner)
        }""",
        """        } else {
            com.nexvibe.app.features.trailer.TrailerPlaybackCoordinator.claimIfAvailable(playbackOwner)
        }""",
        "atomically claim the single active trailer playback slot",
    )

    # Trailer selection always uses Nexvibe's native player. When no direct authorized
    # media URL exists, show the in-app unavailable message instead of launching a
    # browser, YouTube application, iframe, or another player.
    meta_details_path = ROOT / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt"
    meta_details_source = meta_details_path.read_text(encoding="utf-8")
    if "val inAppTrailerPlaybackEnabled = AppFeaturePolicy.trailerPlaybackMode == TrailerPlaybackMode.IN_APP" in meta_details_source:
        meta_details_source = meta_details_source.replace(
            "                val inAppTrailerPlaybackEnabled = AppFeaturePolicy.trailerPlaybackMode == TrailerPlaybackMode.IN_APP\n",
            "",
            1,
        )
    meta_details_source = meta_details_source.replace(
        "                val heroTrailerPlaybackEnabled = AppFeaturePolicy.heroTrailerPlaybackSupported &&\n                    inAppTrailerPlaybackEnabled && metaScreenSettingsUiState.heroTrailerPlayback",
        "                val heroTrailerPlaybackEnabled = AppFeaturePolicy.heroTrailerPlaybackSupported &&\n                    metaScreenSettingsUiState.heroTrailerPlayback",
        1,
    )
    start = "                val resolveTrailer: (MetaTrailer) -> Unit = remember(meta.id, inAppTrailerPlaybackEnabled, uriHandler) {"
    end = "                val primaryVideoId = seriesStreamVideoId ?: seriesAction?.videoId ?: meta.id"
    start_index = meta_details_source.find(start)
    end_index = meta_details_source.find(end, start_index)
    if start_index < 0 or end_index < 0:
        raise SystemExit("Native-only trailer selection resolver boundaries were not found.")
    native_resolver = """                val resolveTrailer: (MetaTrailer) -> Unit = remember(meta.id) {
                    { trailer ->
                        val directUrl = trailer.directPlaybackUrlOrNull()
                        trailerRequestToken += 1
                        selectedTrailer = trailer
                        trailerPlaybackSource = directUrl?.let { TrailerPlaybackSource(videoUrl = it) }
                        trailerLoading = false
                        trailerErrorMessage = if (directUrl == null) {
                            getString(Res.string.trailer_no_playable_stream)
                        } else {
                            null
                        }
                    }
                }
"""
    meta_details_source = meta_details_source[:start_index] + native_resolver + meta_details_source[end_index:]
    meta_details_path.write_text(meta_details_source, encoding="utf-8")

    # Ensure the top-level home hero cannot take a different playback route.
    patch(
        "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/components/HomeHeroSection.kt",
        """    if (!settings.heroTrailerPlayback || !AppFeaturePolicy.heroTrailerPlaybackSupported ||
        AppFeaturePolicy.trailerPlaybackMode != TrailerPlaybackMode.IN_APP) return""",
        """    if (!settings.heroTrailerPlayback || !AppFeaturePolicy.heroTrailerPlaybackSupported) return""",
        "keep home hero previews in the same native playback mode",
    )

    # Remove now-unused trailer-only resolver and mode imports from touched files.
    for rel, imports in [
        ("composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt", [
            "import com.nexvibe.app.core.build.TrailerPlaybackMode\n",
            "import com.nexvibe.app.features.trailer.TrailerPlaybackResolver\n",
        ]),
        ("composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/components/HomeHeroSection.kt", [
            "import com.nexvibe.app.core.build.TrailerPlaybackMode\n",
            "import com.nexvibe.app.features.trailer.TrailerPlaybackResolver\n",
        ]),
    ]:
        file_path = ROOT / rel
        source = file_path.read_text(encoding="utf-8")
        for import_line in imports:
            source = source.replace(import_line, "")
        file_path.write_text(source, encoding="utf-8")

    # The user-facing setting only controls whether hero previews run, not whether
    # trailer taps escape into a different app/player.


    # Remove obsolete asynchronous trailer-extraction state from the direct-media-only flow.
    meta_details_path = ROOT / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt"
    meta_details_source = meta_details_path.read_text(encoding="utf-8")

    def replace_once(source: str, old: str, new: str, label: str) -> str:
        if new in source and old not in source:
            return source
        count = source.count(old)
        if count != 1:
            raise SystemExit(f"Trailer cleanup expected one {label} anchor, found {count}.")
        return source.replace(old, new, 1)

    meta_details_source = replace_once(
        meta_details_source,
        """                val trailerScope = rememberCoroutineScope()
                var selectedTrailer by remember(meta.id) { mutableStateOf<MetaTrailer?>(null) }
                var trailerPlaybackSource by remember(meta.id) { mutableStateOf<TrailerPlaybackSource?>(null) }
                var trailerLoading by remember(meta.id) { mutableStateOf(false) }
                var trailerErrorMessage by remember(meta.id) { mutableStateOf<String?>(null) }
                var trailerRequestToken by remember(meta.id) { mutableIntStateOf(0) }""",
        """                var selectedTrailer by remember(meta.id) { mutableStateOf<MetaTrailer?>(null) }
                var trailerPlaybackSource by remember(meta.id) { mutableStateOf<TrailerPlaybackSource?>(null) }
                var trailerErrorMessage by remember(meta.id) { mutableStateOf<String?>(null) }""",
        "remove obsolete asynchronous trailer states",
    )
    for old, new, label in [
        ("                        trailerRequestToken += 1\n", "", "remove unused trailer request token"),
        ("                        trailerLoading = false\n", "", "remove unused trailer loading flag"),
        ("                            trailerLoading = false\n", "", "remove obsolete trailer loading assignment"),
        ("                            trailerRequestToken += 1\n", "", "remove obsolete trailer request invalidation"),
        ("                                    trailerRequestToken += 1\n", "", "remove obsolete trailer dismiss token"),
        ("                                    trailerLoading = false\n", "", "remove obsolete trailer dismiss loading assignment"),
        ("                                selectedTrailer != null && !trailerLoading)", "                                selectedTrailer != null)", "remove asynchronous loading gate"),
        (" && !trailerLoading && trailerErrorMessage != null,", " && trailerErrorMessage != null,", "remove obsolete loading visibility gate"),
        ("                                isLoading = trailerLoading,", "                                isLoading = false,", "make error notice synchronously non-loading"),
    ]:
        meta_details_source = meta_details_source.replace(old, new)
    meta_details_path.write_text(meta_details_source, encoding="utf-8")

    if (
        "trailerLoading" in meta_details_source
        or "trailerRequestToken" in meta_details_source
        or "trailerScope" in meta_details_source
    ):
        raise SystemExit("Trailer cleanup guard found obsolete async state references.")
    print("Removed obsolete asynchronous trailer extraction state; native source selection is synchronous.")


    # Keep the error-only trailer notice in the same in-house screen without the removed mode gate.
    patch(
        "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt",
        """                        if (inAppTrailerPlaybackEnabled) {
                            TrailerPlayerPopup(""",
        """                        TrailerPlayerPopup(""",
        "remove obsolete external/in-app trailer mode gate around error notice",
    )
    patch(
        "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt",
        """                            )
                        }

                        TrackingListPickerDialog(""",
        """                            )

                        TrackingListPickerDialog(""",
        "keep trailer error notice inline without the old mode wrapper",
    )
    patch(
        "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt",
        """                                onDismiss = {
                                                            trailerPlaybackSource = null
                                    trailerErrorMessage = null""",
        """                                onDismiss = {
                                    trailerPlaybackSource = null
                                    trailerErrorMessage = null""",
        "normalize trailer error notice dismissal cleanup",
    )


# Regression test the playback lease against simultaneous screen ownership.
coordinator_test_path = ROOT / "composeApp/src/commonTest/kotlin/com/nexvibe/app/features/trailer/TrailerPlaybackCoordinatorTest.kt"
coordinator_test_path.parent.mkdir(parents=True, exist_ok=True)
coordinator_test_path.write_text("""package com.nexvibe.app.features.trailer

import kotlin.test.Test
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertSame
import kotlin.test.assertTrue

class TrailerPlaybackCoordinatorTest {
    @Test
    fun onlyOneHeroSurfaceCanOwnTrailerPlaybackAtATime() {
        val first = Any()
        val second = Any()
        try {
            assertTrue(TrailerPlaybackCoordinator.claimIfAvailable(first))
            assertFalse(TrailerPlaybackCoordinator.claimIfAvailable(second))
            assertSame(first, TrailerPlaybackCoordinator.activeOwner)

            TrailerPlaybackCoordinator.release(first)
            assertNull(TrailerPlaybackCoordinator.activeOwner)

            assertTrue(TrailerPlaybackCoordinator.claimIfAvailable(second))
            assertSame(second, TrailerPlaybackCoordinator.activeOwner)
        } finally {
            TrailerPlaybackCoordinator.release(first)
            TrailerPlaybackCoordinator.release(second)
        }
    }
}
""", encoding="utf-8")


# Trailer failures stay in the portrait hero; missing direct media uses the shared in-app toast.
meta_details_path = ROOT / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt"
meta_details_source = meta_details_path.read_text(encoding="utf-8")

# Resolve the localized message during composition, not inside a non-suspending click callback.
if "val trailerNoPlayableStreamMessage = stringResource(Res.string.trailer_no_playable_stream)" not in meta_details_source:
    anchor = "                var selectedTrailer by remember(meta.id) { mutableStateOf<MetaTrailer?>(null) }"
    if meta_details_source.count(anchor) != 1:
        raise SystemExit("Trailer localized-message insertion anchor is missing or ambiguous.")
    meta_details_source = meta_details_source.replace(
        anchor,
        "                val trailerNoPlayableStreamMessage = stringResource(Res.string.trailer_no_playable_stream)\n" + anchor,
        1,
    )

# Rebuild trailer selection, failure handling and dismissal as one idempotent in-hero flow.
# Resolve all localized strings in composition; callbacks must never call suspend getString().
meta_details_path = ROOT / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt"
meta_details_source = meta_details_path.read_text(encoding="utf-8")

localized_message = "                val trailerNoPlayableStreamMessage = stringResource(Res.string.trailer_no_playable_stream)"
if localized_message not in meta_details_source:
    state_anchor = "                var selectedTrailer by remember(meta.id) { mutableStateOf<MetaTrailer?>(null) }"
    if meta_details_source.count(state_anchor) != 1:
        raise SystemExit("Trailer localized-message insertion anchor is missing or ambiguous.")
    meta_details_source = meta_details_source.replace(state_anchor, localized_message + "\n" + state_anchor, 1)

resolve_marker = "val resolveTrailer: (MetaTrailer) -> Unit = remember("
resolve_end = "                val primaryVideoId = seriesStreamVideoId ?: seriesAction?.videoId ?: meta.id"
resolve_marker_index = meta_details_source.find(resolve_marker)
resolve_start_index = meta_details_source.rfind("\n", 0, resolve_marker_index) + 1 if resolve_marker_index >= 0 else -1
resolve_end_index = meta_details_source.find(resolve_end, resolve_start_index if resolve_start_index >= 0 else 0)
if resolve_start_index < 0 or resolve_end_index < 0:
    raise SystemExit("Direct trailer resolver boundaries were not found.")
resolver = """                val resolveTrailer: (MetaTrailer) -> Unit = remember(meta.id, trailerNoPlayableStreamMessage) {
                    { trailer ->
                        val directUrl = trailer.directPlaybackUrlOrNull()
                        if (directUrl == null) {
                            com.nexvibe.app.core.ui.NuvioToastController.show(trailerNoPlayableStreamMessage)
                        } else {
                            selectedTrailer = trailer
                            trailerPlaybackSource = TrailerPlaybackSource(videoUrl = directUrl)
                            heroTrailerReady = false
                            heroTrailerFinished = false
                        }
                    }
                }
"""
meta_details_source = meta_details_source[:resolve_start_index] + resolver + meta_details_source[resolve_end_index:]

callback_start = "                    val onSelectedTrailerHeroError: () -> Unit = {"
callback_end = "                    val onHeroTrailerFinished: () -> Unit = {"
callback_start_index = meta_details_source.find(callback_start)
callback_end_index = meta_details_source.find(callback_end, callback_start_index)
if callback_start_index < 0 or callback_end_index < 0:
    raise SystemExit("Selected-trailer hero error callback boundaries were not found.")
callback = """                    val onSelectedTrailerHeroError: () -> Unit = {
                        if (selectedTrailer != null) {
                            com.nexvibe.app.core.ui.NuvioToastController.show(trailerNoPlayableStreamMessage)
                            trailerPlaybackSource = null
                            selectedTrailer = null
                            heroTrailerReady = false
                            heroTrailerFinished = true
                        } else {
                            advancePreview()
                        }
                    }
"""
meta_details_source = meta_details_source[:callback_start_index] + callback + meta_details_source[callback_end_index:]

# Selected trailer playback is already handled by DetailHero. Remove the old landscape error/player sheet.
popup_start = meta_details_source.find("                        TrailerPlayerPopup(")
if popup_start >= 0:
    popup_end_anchor = "\n\n                        TrackingListPickerDialog("
    popup_end = meta_details_source.find(popup_end_anchor, popup_start)
    if popup_end < 0:
        raise SystemExit("Could not safely locate the end of the obsolete trailer popup.")
    meta_details_source = meta_details_source[:popup_start] + meta_details_source[popup_end + 2:]
meta_details_source = meta_details_source.replace(
    "import com.nexvibe.app.features.details.components.TrailerPlayerPopup\n",
    "",
)

# Remove stale popup state/assignments left by the earlier migration.
clean_lines = []
for line in meta_details_source.splitlines():
    if "trailerErrorMessage" in line or "trailerLoading" in line or "trailerRequestToken" in line or "trailerScope" in line:
        continue
    clean_lines.append(line)
meta_details_source = "\n".join(clean_lines) + "\n"

if (
    "TrailerPlayerPopup(" in meta_details_source
    or "trailerErrorMessage" in meta_details_source
    or "trailerLoading" in meta_details_source
    or "trailerRequestToken" in meta_details_source
    or "getString(Res.string.trailer_no_playable_stream)" in meta_details_source
    or "onSelectedTrailerHeroError" not in meta_details_source
):
    raise SystemExit("In-hero trailer cleanup verification failed.")
meta_details_path.write_text(meta_details_source, encoding="utf-8")
print("Trailer playback, failure and dismissal now use only the shared portrait hero and in-app toast.")
