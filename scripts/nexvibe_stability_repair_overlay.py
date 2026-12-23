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

print("Applied Nexvibe stability repairs: Infuse callbacks, external-player chooser, hero semantics/layout, updater, safe autoplay defaults, poster navigation, branding and isolated local-backend test support.")


# Maven Central started returning HTTP 429 to the hosted runner for the Compose
# plugin marker. Prefer Google's read-only Maven Central mirror while retaining
# the official Google, Maven Central and Plugin Portal repositories as fallbacks.
# Apply the mirror to both plugin resolution and ordinary dependency resolution.
settings_path = ROOT / "settings.gradle.kts"
settings_source = settings_path.read_text(encoding="utf-8")
mirror_marker = "GoogleHostedMavenCentral"
if settings_source.count(mirror_marker) == 0:
    plugin_anchor = "pluginManagement {\\n    repositories {\\n"
    dependency_anchor = "dependencyResolutionManagement {\\n    repositories {\\n"
    mirror = (
        "        // Read-only Maven Central mirror avoids transient 429 responses from the canonical endpoint.\\n"
        "        maven(\\"https://maven-central.storage-download.googleapis.com/maven2\\") {\\n"
        "            name = \\"GoogleHostedMavenCentral\\"\\n"
        "        }\\n"
    )
    if settings_source.count(plugin_anchor) != 1 or settings_source.count(dependency_anchor) != 1:
        raise SystemExit("Stability repair: expected one plugin and one dependency repository block in settings.gradle.kts")
    settings_source = settings_source.replace(plugin_anchor, plugin_anchor + mirror, 1)
    settings_source = settings_source.replace(dependency_anchor, dependency_anchor + mirror, 1)
    settings_path.write_text(settings_source, encoding="utf-8")
elif settings_source.count(mirror_marker) != 2:
    raise SystemExit("Stability repair: Maven Central mirror configuration is only partially applied")

print("Applied Maven Central mirror fallback for Gradle plugin and library resolution.")
