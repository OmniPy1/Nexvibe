#!/usr/bin/env python3
"""Keep portrait phone artwork, clean hero fades, and center-crop previews inside portrait frames."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: home_hero_preview_fixes.py PROJECT_ROOT")
root = Path(sys.argv[1]).resolve()

def patch(path: Path, old: str, new: str, label: str) -> None:
    if not path.is_file():
        raise SystemExit(f"Home hero / preview fixes: missing {path.relative_to(root)}")
    source = path.read_text()
    if new in source and old not in source:
        return
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"Home hero / preview fixes: expected one {label} anchor, found {count}")
    path.write_text(source.replace(old, new, 1))

hero = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/components/HomeHeroSection.kt"
patch(
    hero,
    "val bannerFirst = true // Landscape artwork first on phones; portrait poster is only a fallback.",
    "val bannerFirst = layout.isTablet || maxWidth > layout.heroHeight",
    "responsive poster/banner selection",
)

# The Liquid Glass patch already adds this fade. Remove the second, duplicate block.
duplicate_fade = """                // Home hero top edge fade
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(144.dp)
                        .align(Alignment.TopCenter)
                        .background(
                            Brush.verticalGradient(
                                colors = listOf(
                                    MaterialTheme.colorScheme.background.copy(alpha = 0.80f),
                                    MaterialTheme.colorScheme.background.copy(alpha = 0.28f),
                                    Color.Transparent,
                                ),
                            ),
                        ),
                )

"""
source = hero.read_text()
if duplicate_fade in source:
    if source.count(duplicate_fade) != 1:
        raise SystemExit("Home hero / preview fixes: duplicate top fade block is ambiguous")
    hero.write_text(source.replace(duplicate_fade, "", 1))

appearance = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/AppearanceSettingsPage.kt"
patch(
    appearance,
    "import androidx.compose.foundation.verticalScroll\n",
    "import androidx.compose.foundation.verticalScroll\nimport androidx.compose.foundation.isSystemInDarkTheme\n",
    "system appearance preview import",
)
system_auto = """    val glassDark = when (draftPreferences.appearance) {
        LiquidGlassAppearance.SYSTEM -> isSystemInDarkTheme()
        LiquidGlassAppearance.LIGHT -> false
        LiquidGlassAppearance.DARK -> true
    }
"""
palette_auto = """    val glassDark = when (draftPreferences.appearance) {
        LiquidGlassAppearance.SYSTEM -> classicPalette.background.luminance() < 0.5f
        LiquidGlassAppearance.LIGHT -> false
        LiquidGlassAppearance.DARK -> true
    }
"""
legacy_auto = "    val glassDark = draftPreferences.appearance != LiquidGlassAppearance.LIGHT\n"
appearance_source = appearance.read_text()
if system_auto not in appearance_source:
    if palette_auto in appearance_source:
        appearance.write_text(appearance_source.replace(palette_auto, system_auto, 1))
    elif legacy_auto in appearance_source:
        appearance.write_text(appearance_source.replace(legacy_auto, system_auto, 1))
    else:
        raise SystemExit("Home hero / preview fixes: cannot locate a recognized Liquid Glass Auto preview expression")
patch(
    appearance,
    """                        dark = true,
                        clarity = 100,
""",
    """                        dark = classicPalette.background.luminance() < 0.5f,
                        clarity = 100,
""",
    "Classic preview appearance",
)

verifier = root / "scripts/verify_android_source.py"
patch(
    verifier,
    'require("letterboxZoom" not in hero and "onRenderedFirstFrame" in hero and "PreviewFrame.cover" in hero and "view.reveal()" in hero,"Preview cover")',
    'require("letterboxZoom" not in hero and "onRenderedFirstFrame" in hero and "RESIZE_MODE_ZOOM" in hero and "textureTransform.reset()" in hero and "clipToBounds" in hero and "view.reveal()" in hero,"Portrait preview fill crop")',
    "preview aspect-fit verification rule",
)

# Media3 had been told to ZOOM a 16:9 trailer into the portrait hero, then a
# second custom matrix zoomed it again. FIT preserves the actual video aspect
# and lets the full-bleed poster remain visible around the landscape frame.
player = root / "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/details/components/HeroTrailerPlayerSurface.android.kt"
patch(
    player,
    "resizeMode = AspectRatioFrameLayout.RESIZE_MODE_FIT",
    "resizeMode = AspectRatioFrameLayout.RESIZE_MODE_ZOOM",
    "hero trailer portrait fill-crop mode",
)
old_sampling = """    // Sample the untouched texture behind the poster. Commit the transform once,
    // before the fade. Never move the layout when padding changes between cuts.
    LaunchedEffect(aspect, hasRenderedFirstFrame, playerContainer) {
        if (!hasRenderedFirstFrame || aspect <= 0f) return@LaunchedEffect
        val view = playerContainer ?: return@LaunchedEffect
        if (!visible) {
            while (!view.geometryReady()) androidx.compose.runtime.withFrameNanos { }
            val sampler = com.nexvibe.app.features.trailer.LetterboxSampler()
            try {
                var last: Pair<Float, Float>? = null
                var stable = 0
                for (i in 0..10) {
                    delay(if (i < 3) 50L else 86L)
                    val bands = runCatching { sampler.previewBands(view.textureView) }.getOrNull() ?: continue
                    val prior = last
                    stable = if (prior != null && kotlin.math.abs(bands.first-prior.first) < .018f &&
                        kotlin.math.abs(bands.second-prior.second) < .018f) stable + 1 else 1
                    last = bands
                    if (stable >= 3) {
                        view.setBands(bands.first, bands.second)
                        break
                    }
                }
            } finally { sampler.release() }
        }
        view.reveal()
        androidx.compose.runtime.withFrameNanos { }
        visible = true
        latestOnReady.value()
    }
"""
new_sampling = """    // Wait for Media3's portrait cover viewport before revealing the first frame.
    // RESIZE_MODE_ZOOM fills the poster bounds and center-crops excess sides without stretching.
    LaunchedEffect(aspect, hasRenderedFirstFrame, playerContainer) {
        if (!hasRenderedFirstFrame || aspect <= 0f) return@LaunchedEffect
        val view = playerContainer ?: return@LaunchedEffect
        if (!visible) {
            while (!view.geometryReady()) androidx.compose.runtime.withFrameNanos { }
        }
        view.reveal()
        androidx.compose.runtime.withFrameNanos { }
        visible = true
        latestOnReady.value()
    }
"""
patch(player, old_sampling, new_sampling, "hero trailer letterbox crop sampler")

patch(
    player,
    """    private var revealed = false
    private var xBand = 0f
    private var yBand = 0f
    fun setBands(x: Float, y: Float) {
        xBand = if (x > 0f) x + .008f else 0f
        yBand = if (y > 0f) y + .005f else 0f
    }
    fun reveal() {
""",
    """    private var revealed = false
    fun reveal() {
""",
    "remove custom trailer crop bands",
)
patch(
    player,
    """    private fun updateTextureTransform() {
        if (!revealed || width <= 0 || height <= 0 || textureView.width <= 0 || textureView.height <= 0) return
        val (sx, sy) = com.nexvibe.app.features.trailer.PreviewFrame.cover(
            width.toFloat() / height, videoAspectRatio, xBand, yBand)
        // The frame already performs ZOOM. Only compensate for pixel rounding,
        // Media3's 1% aspect tolerance and any stable bars encoded in the picture.
        val tw = textureView.width.toFloat()
        val th = textureView.height.toFloat()
        textureTransform.setScale(sx * width / tw, sy * height / th, tw / 2f, th / 2f)
        textureView.setTransform(textureTransform)
    }
""",
    """    private fun updateTextureTransform() {
        if (!revealed || textureView.width <= 0 || textureView.height <= 0) return
        // RESIZE_MODE_ZOOM performs the center crop inside the clipped poster viewport.
        // Reset stale texture matrices so the decoded frame is never stretched or double-zoomed.
        textureTransform.reset()
        textureView.setTransform(textureTransform)
    }
""",
    "remove second hero trailer zoom transform",
)

# Keep Liquid Glass controls in the dedicated Theme Studio only. The old inline switch
# applies immediately and bypasses the preview/Apply workflow.
appearance_source = appearance.read_text()
legacy_start = appearance_source.find(
    "    item {\n        val glassPreferences by ThemeSettingsRepository.liquidGlassPreferences.collectAsStateWithLifecycle()\n"
)
legacy_end_anchor = "    item {\n        var showLanguageSheet by remember { mutableStateOf(false) }\n"
if legacy_start >= 0:
    legacy_end = appearance_source.find(legacy_end_anchor, legacy_start)
    if legacy_end < 0:
        raise SystemExit("Home hero / preview fixes: cannot find the Appearance section after legacy Liquid Glass controls")
    appearance.write_text(appearance_source[:legacy_start] + appearance_source[legacy_end:])

# Persist before publishing the new Compose state so an app recreation cannot lose the switch.
storage = root / "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/settings/ThemeSettingsStorage.android.kt"
patch(
    storage,
    """    actual fun saveLiquidGlassPreferences(value: String) {
        preferences
            ?.edit()
            ?.putString(ProfileScopedKey.of(liquidGlassPreferencesKey), value)
            ?.apply()
    }
""",
    """    actual fun saveLiquidGlassPreferences(value: String) {
        // This preference changes the root theme. Commit before the UI transition so an
        // activity/process recreation cannot bring the app back in Classic mode.
        preferences
            ?.edit()
            ?.putString(ProfileScopedKey.of(liquidGlassPreferencesKey), value)
            ?.commit()
    }
""",
    "durable Liquid Glass preference write",
)
repository = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/ThemeSettingsRepository.kt"
patch(
    repository,
    """        _liquidGlassPreferences.value = normalized
        ThemeSettingsStorage.saveLiquidGlassPreferences(normalized.encode())
""",
    """        ThemeSettingsStorage.saveLiquidGlassPreferences(normalized.encode())
        _liquidGlassPreferences.value = normalized
""",
    "persist before applying Liquid Glass root state",
)

# Avoid a device-specific RuntimeShader/RenderEffect failure when the theme is first enabled.
# Haze's existing blur/tint path remains active and is the safe fallback on every Android version.
glass_bar = root / "composeApp/src/androidMain/kotlin/com/nexvibe/app/core/ui/glass/GlassBarSurface.kt"
patch(
    glass_bar,
    "if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU && hazeState?.blurEnabled == true && glowStrength > 0f)",
    "if (false && Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU && hazeState?.blurEnabled == true && glowStrength > 0f)",
    "guard RuntimeShader glass-bar path",
)

print("Portrait poster restored on phones; duplicate fade removed; autoplay trailers fill the poster viewport with a non-distorting center crop.")
# Rebuild trigger: validate portrait trailer center-crop behavior against source checks.
# Rebuild trigger: validate current Theme Studio and Media3 ZOOM changes with plugin-resolution retry.
