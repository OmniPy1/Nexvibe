#!/usr/bin/env python3
"""Keep portrait phone artwork, clean hero fades, and fit autoplay trailers without cropping."""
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
    """    val glassDark = draftPreferences.appearance != LiquidGlassAppearance.LIGHT
""",
    """    val glassDark = when (draftPreferences.appearance) {
        LiquidGlassAppearance.SYSTEM -> classicPalette.background.luminance() < 0.5f
        LiquidGlassAppearance.LIGHT -> false
        LiquidGlassAppearance.DARK -> true
    }
""",
    "Liquid Glass Auto preview appearance",
)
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

preview_frame = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/trailer/PreviewFrame.kt"
patch(
    preview_frame,
    "object PreviewFrame {\n",
    """object PreviewFrame {
    // Fit a decoded landscape frame inside the portrait hero without cropping.
    fun fit(view: Float, video: Float, xBand: Float = 0f, yBand: Float = 0f): Pair<Float, Float> {
        if (!view.isFinite() || !video.isFinite() || view <= 0f || video <= 0f) return 1f to 1f
        val scale = minOf(
            view / (video * (1f - 2f * xBand.coerceIn(0f, 0.2f))),
            1f / (1f - 2f * yBand.coerceIn(0f, 0.2f)),
        )
        return (scale * video / view) to scale
    }
\n""",
    "non-cropping preview fit transform",
)

verifier = root / "scripts/verify_android_source.py"
patch(
    verifier,
    'require("letterboxZoom" not in hero and "onRenderedFirstFrame" in hero and "PreviewFrame.cover" in hero and "view.reveal()" in hero,"Preview cover")',
    'require("letterboxZoom" not in hero and "onRenderedFirstFrame" in hero and "PreviewFrame.fit" in hero and "RESIZE_MODE_FIT" in hero and "view.reveal()" in hero,"Preview aspect fit")',
    "preview aspect-fit verification rule",
)

# Media3 had been told to ZOOM a 16:9 trailer into the portrait hero, then a
# second custom matrix zoomed it again. FIT preserves the actual video aspect
# and lets the full-bleed poster remain visible around the landscape frame.
player = root / "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/details/components/HeroTrailerPlayerSurface.android.kt"
patch(
    player,
    "resizeMode = AspectRatioFrameLayout.RESIZE_MODE_ZOOM",
    "resizeMode = AspectRatioFrameLayout.RESIZE_MODE_FIT",
    "hero trailer Media3 resize mode",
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
new_sampling = """    // Wait for Media3's aspect-fit viewport before revealing the first frame.
    // Do not sample or crop the texture: landscape video remains landscape in the portrait hero.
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
        if (!revealed || width <= 0 || height <= 0 || textureView.width <= 0 || textureView.height <= 0) return
        val (sx, sy) = com.nexvibe.app.features.trailer.PreviewFrame.fit(
            width.toFloat() / height,
            videoAspectRatio,
        )
        val tw = textureView.width.toFloat()
        val th = textureView.height.toFloat()
        textureTransform.setScale(sx * width / tw, sy * height / th, tw / 2f, th / 2f)
        textureView.setTransform(textureTransform)
    }
""",
    "remove second hero trailer zoom transform",
)
print("Portrait poster restored on phones; duplicate fade removed; autoplay trailers now fit their true aspect ratio.")
# Rebuild trigger: validate the corrected trailer fit behavior against source checks.
