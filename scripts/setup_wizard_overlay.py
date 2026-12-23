#!/usr/bin/env python3
"""Apply the profile-aware setup wizard enhancements to the selected NexVibe source tree."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: setup_wizard_overlay.py PROJECT_DIR")
root = Path(sys.argv[1]).resolve()


def replace_once(relative: str, old: str, new: str, label: str) -> None:
    path = root / relative
    if not path.is_file():
        raise SystemExit(f"Missing source for setup overlay ({label}): {relative}")
    text = path.read_text(encoding="utf-8")
    if new in text:
        return
    if old not in text:
        raise SystemExit(f"Could not find expected source marker for setup overlay ({label}): {relative}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


setup = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/NexvibeSetup.kt"
replace_once(
    setup,
    'private val steps = listOf("Style", "Home", "Sources", "Player", "Connect", "All settings")\n'
    'private val headlines = listOf("Make it yours", "Your home screen", "Where to watch", "How you watch", "Your services", "Finishing touches")',
    'private val steps = listOf("Style", "Home", "Quality", "Sources", "Player", "Connect", "Ready", "All settings")\n'
    'private val headlines = listOf("Make it yours", "Your home screen", "Choose your experience", "Where to watch", "How you watch", "Your services", "Check your setup", "Finishing touches")',
    "setup steps",
)
replace_once(
    setup,
    '''                                when (index) {
                                    0 -> SetupStyle(::open)
                                    1 -> SetupHome(::open)
                                    2 -> SetupSources(viewer, ::open) { exit(false); onLiveTv() }
                                    3 -> SetupPlayer(::open)
                                    4 -> SetupConnections(viewer, ::open, actions) { exit(false) }
                                    else -> SetupDirectory(::open)
                                }''',
    '''                                when (index) {
                                    0 -> SetupStyle(::open)
                                    1 -> SetupHome(::open)
                                    2 -> SetupQualityStep(profile, ::open)
                                    3 -> SetupSources(viewer, ::open) { exit(false); onLiveTv() }
                                    4 -> SetupPlayer(::open)
                                    5 -> SetupConnections(viewer, ::open, actions) { exit(false) }
                                    6 -> SetupReadinessStep(viewer, ::open)
                                    else -> SetupDirectory(::open)
                                }''',
    "setup page routing",
)

preferences = "composeApp/src/androidMain/kotlin/com/nexvibe/app/SetupPreferences.android.kt"
replace_once(
    preferences,
    '''    actual fun step(profile: Int) = prefs.getInt(stepKey(profile) + "_step", 0)
    actual fun saveStep(profile: Int, value: Int) {
        prefs.edit().putInt(stepKey(profile) + "_step", value).apply()
    }''',
    '''    private fun stepKey(profile: Int) = ProfileScopedKey.of("setup_v5", profile)
    actual fun step(profile: Int): Int {
        val currentKey = stepKey(profile) + "_step"
        if (prefs.contains(currentKey)) return prefs.getInt(currentKey, 0)

        // Migrate only the wizard position. Keep the setup_v4 completion flag
        // so returning users are not forced through onboarding again.
        val legacyKey = key(profile) + "_step"
        val legacyPage = prefs.getInt(legacyKey, 0)
        val migratedPage = when (legacyPage) {
            0 -> 0 // Style
            1 -> 1 // Home
            2 -> 3 // Sources
            3 -> 4 // Player
            4 -> 5 // Connect
            else -> 7 // All settings
        }
        prefs.edit().putInt(currentKey, migratedPage).apply()
        return migratedPage
    }
    actual fun saveStep(profile: Int, value: Int) {
        prefs.edit().putInt(stepKey(profile) + "_step", value).apply()
    }''',
    "setup progress migration",
)

replace_once(
    preferences,
    '''    actual fun close(profile: Int, finished: Boolean) {
        val edit = prefs.edit().putBoolean(key(profile), true)
        if (finished) edit.remove(key(profile) + "_step")
        edit.apply()
    }''',
    '''    actual fun close(profile: Int, finished: Boolean) {
        val edit = prefs.edit().putBoolean(key(profile), true)
        if (finished) {
            edit.remove(stepKey(profile) + "_step")
            edit.remove(key(profile) + "_step")
        }
        edit.apply()
    }''',
    "preserve setup completion while clearing migrated progress",
)
);

home = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/components/HomeCatalogSection.kt"
replace_once(
    home,
    'import com.nexvibe.app.core.poster.CustomPosterFallbackInterceptor\n',
    'import com.nexvibe.app.SetupPreferences\nimport com.nexvibe.app.core.poster.CustomPosterFallbackInterceptor\n',
    "poster preload preference import",
)
replace_once(
    home,
    'import com.nexvibe.app.features.home.stableKey\n',
    'import com.nexvibe.app.features.home.stableKey\nimport com.nexvibe.app.features.profiles.ProfileRepository\n',
    "profile preference import",
)
replace_once(
    home,
    '''    // Warm only the next few off-screen posters. Requests go to disk cache, not
    // memory, and a shared queue prevents every home row from bursting at once.
    LaunchedEffect(section.key, entries, imageLoader) {
        HomeArtworkPrefetcher.prefetch(platformContext, imageLoader, entries)
    }''',
    '''    // Warm only the next few off-screen posters when this profile allows it.
    // Requests go to disk cache, not memory, and share a bounded global queue.
    val prefetchArtwork = SetupPreferences.option(ProfileRepository.activeProfileId, "artwork_preload", true)
    LaunchedEffect(section.key, entries, imageLoader, prefetchArtwork) {
        if (prefetchArtwork) HomeArtworkPrefetcher.prefetch(platformContext, imageLoader, entries)
    }''',
    "profile-aware poster preloading",
)

tmdb = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/tmdb/TmdbImageQuality.kt"
replace_once(
    tmdb,
    'package com.nexvibe.app.features.tmdb\n',
    'package com.nexvibe.app.features.tmdb\n\nimport com.nexvibe.app.SetupPreferences\nimport com.nexvibe.app.features.profiles.ProfileRepository\n',
    "artwork preference imports",
)
replace_once(
    tmdb,
    '''    val value = this?.trim()?.takeIf(String::isNotBlank) ?: return null
    val match = TMDB_SIZED_IMAGE.matchEntire(value) ?: return value''',
    '''    val value = this?.trim()?.takeIf(String::isNotBlank) ?: return null
    if (!SetupPreferences.option(ProfileRepository.activeProfileId, "artwork_hd", true)) return value
    val match = TMDB_SIZED_IMAGE.matchEntire(value) ?: return value''',
    "original-resolution artwork preference",
)

print("Applied setup wizard enhancements: quality presets, real readiness checks, profile-aware artwork, poster preload control and progress migration.")
