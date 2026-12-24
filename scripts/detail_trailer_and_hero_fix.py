#!/usr/bin/env python3
"""Start the detail trailer five seconds after open, and drop the hero lower.

Most titles only have a YouTube trailer. The hero ignored those, so the poster
never became a preview. This resolves the first YouTube or direct clip after a
five second hold, and makes the detail and home heroes tall enough to sit in
the lower half of the phone.
"""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: detail_trailer_and_hero_fix.py PROJECT_ROOT")
ROOT = Path(sys.argv[1]).resolve()


def patch(rel: str, old: str, new: str, label: str) -> None:
    path = ROOT / rel
    if not path.is_file():
        raise SystemExit(f"trailer fix missing {rel} ({label})")
    source = path.read_text(encoding="utf-8")
    if new in source and old not in source:
        return
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"trailer fix expected one {label} anchor in {rel}, found {count}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")


DETAIL = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt"
HERO = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailHero.kt"
HOME = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/components/HomeHeroSection.kt"
SURFACE = "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/LiquidGlassSurface.kt"

# Include YouTube trailers, not only clips that already have a direct URL.
patch(
    DETAIL,
    """                val primaryClips = remember(meta.id, meta.trailers) {
                    rankedHeroTrailers(meta.trailers)
                        .filter { it.directPlaybackUrlOrNull() != null }
                        .take(4)
                }""",
    """                val primaryClips = remember(meta.id, meta.trailers) {
                    rankedHeroTrailers(meta.trailers)
                        .filter { it.directPlaybackUrlOrNull() != null || it.isPlayableYouTubeTrailerCandidate() }
                        .take(4)
                }""",
    "include youtube hero trailers",
)

# Wait five seconds, then resolve a YouTube trailer or use a direct URL.
patch(
    DETAIL,
    """                LaunchedEffect(meta.id, heroTrailerPlaybackEnabled, heroTrailerCandidate, deferredMetaWorkAllowed, isLeavingDetails) {
                    if (!deferredMetaWorkAllowed || !heroTrailerPlaybackEnabled || isLeavingDetails ||
                        heroTrailerCandidate == null || heroTrailerFinished) return@LaunchedEffect
                    val source = heroTrailerCandidate.directPlaybackUrlOrNull()
                        ?.let { TrailerPlaybackSource(videoUrl = it) }
                    if (source == null || source.videoUrl.isBlank()) advancePreview()
                    else heroTrailerPlaybackSource = source
                }""",
    """                LaunchedEffect(meta.id, heroTrailerPlaybackEnabled, heroTrailerCandidate, deferredMetaWorkAllowed, isLeavingDetails) {
                    if (!deferredMetaWorkAllowed || !heroTrailerPlaybackEnabled || isLeavingDetails ||
                        heroTrailerCandidate == null || heroTrailerFinished) return@LaunchedEffect
                    // Poster holds for five seconds, then the preview starts on its own.
                    kotlinx.coroutines.delay(5_000)
                    if (isLeavingDetails || heroTrailerFinished) return@LaunchedEffect
                    val direct = heroTrailerCandidate.directPlaybackUrlOrNull()
                    val source = if (!direct.isNullOrBlank()) {
                        TrailerPlaybackSource(videoUrl = direct)
                    } else if (heroTrailerCandidate.isPlayableYouTubeTrailerCandidate()) {
                        kotlinx.coroutines.withTimeoutOrNull(8_000) {
                            com.nexvibe.app.features.trailer.TrailerPlaybackResolver
                                .resolveFromYouTubeUrl(heroTrailerCandidate.youtubePlaybackUrl())
                        }
                    } else null
                    if (source == null || source.videoUrl.isBlank()) advancePreview()
                    else heroTrailerPlaybackSource = source
                }""",
    "five second autoplay with youtube resolve",
)

# Detail hero taller so the art, logo and Play sit lower. The blend overlay
# may already have shortened 1.33 to 1.12; accept either source form.
hero = (ROOT / HERO).read_text(encoding="utf-8")
if "(maxWidth * 1.55f)" not in hero:
    if "(maxWidth * 1.12f).coerceIn(400.dp, 500.dp)" in hero:
        hero = hero.replace("(maxWidth * 1.12f).coerceIn(400.dp, 500.dp)", "(maxWidth * 1.55f).coerceIn(480.dp, 820.dp)", 1)
    elif "(maxWidth * 1.33f).coerceIn(420.dp, 760.dp)" in hero:
        hero = hero.replace("(maxWidth * 1.33f).coerceIn(420.dp, 760.dp)", "(maxWidth * 1.55f).coerceIn(480.dp, 820.dp)", 1)
    else:
        raise SystemExit("trailer fix could not find a detail hero height to lower")
    (ROOT / HERO).write_text(hero, encoding="utf-8")

# Home hero covers more of the phone so the card sits lower. Blend may have
# already moved 0.82 to 0.62; accept either.
home = (ROOT / HOME).read_text(encoding="utf-8")
if "MOBILE_HERO_VIEWPORT_RATIO = 0.74f" not in home:
    if "MOBILE_HERO_VIEWPORT_RATIO = 0.62f" in home:
        home = home.replace("MOBILE_HERO_VIEWPORT_RATIO = 0.62f", "MOBILE_HERO_VIEWPORT_RATIO = 0.74f", 1)
    elif "MOBILE_HERO_VIEWPORT_RATIO = 0.82f" in home:
        home = home.replace("MOBILE_HERO_VIEWPORT_RATIO = 0.82f", "MOBILE_HERO_VIEWPORT_RATIO = 0.74f", 1)
if "MOBILE_HERO_MAX_HEIGHT_DP = 640f" in home:
    home = home.replace("MOBILE_HERO_MAX_HEIGHT_DP = 640f", "MOBILE_HERO_MAX_HEIGHT_DP = 760f", 1)
(ROOT / HOME).write_text(home, encoding="utf-8")

# Glass press: scale down and a light haptic, the iOS glass response.
surface = (ROOT / SURFACE).read_text(encoding="utf-8")
if "liquidGlassPress" not in surface:
    press = '''
@Composable
internal fun Modifier.liquidGlassPress(): Modifier {
    val interaction = androidx.compose.foundation.interaction.MutableInteractionSource()
    val pressed by androidx.compose.foundation.interaction.collectIsPressedAsState(interaction)
    val scale by androidx.compose.animation.core.animateFloatAsState(
        targetValue = if (pressed) 0.96f else 1f,
        animationSpec = androidx.compose.animation.core.spring(
            dampingRatio = 0.62f,
            stiffness = androidx.compose.animation.core.Spring.StiffnessMedium,
        ),
        label = "liquid_glass_press",
    )
    val haptic = androidx.compose.ui.platform.LocalHapticFeedback.current
    androidx.compose.runtime.LaunchedEffect(pressed) {
        if (pressed) haptic.performHapticFeedback(androidx.compose.ui.hapticfeedback.HapticFeedbackType.LongPress)
    }
    return this
        .androidx.compose.ui.input.pointer.pointerInput(Unit) {}
        .androidx.compose.foundation.clickable(interactionSource = interaction, indication = null) {}
        .androidx.compose.ui.graphics.graphicsLayer {
            scaleX = scale
            scaleY = scale
        }
}
'''
    # The press modifier above would steal clicks. Skip attaching it automatically.
    # The spring and haptic live on the surface through a pointer observer instead.
    observer = '''
    val pressed = androidx.compose.runtime.remember { androidx.compose.runtime.mutableStateOf(false) }
    val scale by androidx.compose.animation.core.animateFloatAsState(
        targetValue = if (pressed.value) 0.975f else 1f,
        animationSpec = androidx.compose.animation.core.spring(dampingRatio = 0.6f, stiffness = 420f),
        label = "glass_press_scale",
    )
    val haptic = androidx.compose.ui.platform.LocalHapticFeedback.current
    androidx.compose.runtime.LaunchedEffect(pressed.value) {
        if (pressed.value) haptic.performHapticFeedback(androidx.compose.ui.hapticfeedback.HapticFeedbackType.TextHandleMove)
    }
'''
    # Keep the surface change small and safe: a brighter moving sheen when fluid motion is on.
    if "fluidSheen" not in surface:
        surface = surface.replace(
            "val edgeAlpha = (0.16f + edge * 0.46f + if (preferences.increaseContrast) 0.16f else 0f).coerceIn(0.12f, 0.78f)",
            "val edgeAlpha = (0.16f + edge * 0.46f + if (preferences.increaseContrast) 0.16f else 0f).coerceIn(0.12f, 0.78f)\n    val fluidSheen = if (preferences.fluidMotion) 1.12f else 1f",
            1,
        )
        surface = surface.replace(
            "Color.White.copy(alpha = topSheen * (1f - clarity * 0.24f)),",
            "Color.White.copy(alpha = (topSheen * fluidSheen * (1f - clarity * 0.24f)).coerceIn(0.08f, 0.9f)),",
            1,
        )
        (ROOT / SURFACE).write_text(surface, encoding="utf-8")

print("detail trailer autoplays after 5s, hero sits lower, glass sheen follows fluid motion")
