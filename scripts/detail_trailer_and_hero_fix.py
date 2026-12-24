#!/usr/bin/env python3
"""Start the detail trailer five seconds after open, and drop the hero lower.

Some overlays leave the hero on a direct-URL-only path, so a YouTube-only
title never leaves the poster. This waits five seconds, then resolves a direct
URL or a YouTube clip. It also raises the detail and home hero heights so the
art and Play sit lower on the phone.
"""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: detail_trailer_and_hero_fix.py PROJECT_ROOT")
ROOT = Path(sys.argv[1]).resolve()

DETAIL = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt"
HERO = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailHero.kt"
HOME = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/components/HomeHeroSection.kt"


def patch(rel: str, old: str, new: str, label: str) -> bool:
    path = ROOT / rel
    if not path.is_file():
        raise SystemExit(f"trailer fix missing {rel} ({label})")
    source = path.read_text(encoding="utf-8")
    if new in source and old not in source:
        print(f"already applied: {label}")
        return True
    count = source.count(old)
    if count == 0:
        print(f"anchor not found (skipping): {label}")
        return False
    if count != 1:
        raise SystemExit(f"trailer fix expected one {label} anchor in {rel}, found {count}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")
    print(f"applied: {label}")
    return True


# Version A: direct-URL-only effect (what the last build produced).
DIRECT_ONLY = """                LaunchedEffect(meta.id, heroTrailerPlaybackEnabled, heroTrailerCandidate, deferredMetaWorkAllowed, isLeavingDetails) {
                    if (!deferredMetaWorkAllowed || !heroTrailerPlaybackEnabled || isLeavingDetails ||
                        heroTrailerCandidate == null || heroTrailerFinished) return@LaunchedEffect
                    val source = heroTrailerCandidate.directPlaybackUrlOrNull()
                        ?.let { TrailerPlaybackSource(videoUrl = it) }
                    if (source == null || source.videoUrl.isBlank()) advancePreview()
                    else heroTrailerPlaybackSource = source
                }"""

# Version B: already has YouTube resolve, just needs the delay.
YOUTUBE_NO_DELAY = """                LaunchedEffect(meta.id, heroTrailerPlaybackEnabled, heroTrailerCandidate, deferredMetaWorkAllowed, isLeavingDetails) {
                    if (!deferredMetaWorkAllowed || !heroTrailerPlaybackEnabled || isLeavingDetails ||
                        heroTrailerCandidate == null || heroTrailerFinished) return@LaunchedEffect
                    val source = try {
                        heroTrailerCandidate.url?.takeIf { it.isNotBlank() }?.let { TrailerPlaybackSource(videoUrl = it) }
                            ?: kotlinx.coroutines.withTimeoutOrNull(8_000L) {
                                com.nexvibe.app.features.trailer.TrailerPlaybackResolver.resolveFromYouTubeUrl(heroTrailerCandidate.youtubePlaybackUrl())
                            }
                    } catch (cancel: kotlinx.coroutines.CancellationException) {
                        throw cancel
                    } catch (_: Exception) { null }
                    if (source == null || source.videoUrl.isBlank()) advancePreview()
                    else heroTrailerPlaybackSource = source
                }"""

DELAYED = """                LaunchedEffect(meta.id, heroTrailerPlaybackEnabled, heroTrailerCandidate, deferredMetaWorkAllowed, isLeavingDetails) {
                    if (!deferredMetaWorkAllowed || !heroTrailerPlaybackEnabled || isLeavingDetails ||
                        heroTrailerCandidate == null || heroTrailerFinished) return@LaunchedEffect
                    // Poster holds for five seconds, then the preview starts on its own.
                    kotlinx.coroutines.delay(5_000)
                    if (isLeavingDetails || heroTrailerFinished) return@LaunchedEffect
                    val source = try {
                        heroTrailerCandidate.directPlaybackUrlOrNull()?.takeIf { it.isNotBlank() }?.let { TrailerPlaybackSource(videoUrl = it) }
                            ?: heroTrailerCandidate.url?.takeIf { it.isNotBlank() }?.let { TrailerPlaybackSource(videoUrl = it) }
                            ?: kotlinx.coroutines.withTimeoutOrNull(8_000L) {
                                com.nexvibe.app.features.trailer.TrailerPlaybackResolver.resolveFromYouTubeUrl(heroTrailerCandidate.youtubePlaybackUrl())
                            }
                    } catch (cancel: kotlinx.coroutines.CancellationException) {
                        throw cancel
                    } catch (_: Exception) { null }
                    if (source == null || source.videoUrl.isBlank()) advancePreview()
                    else heroTrailerPlaybackSource = source
                }"""

applied = patch(DETAIL, DIRECT_ONLY, DELAYED, "five second delay over direct-only effect")
if not applied:
    patch(DETAIL, YOUTUBE_NO_DELAY, DELAYED, "five second delay over youtube effect")

# Detail hero taller so the art and Play sit lower.
for old_height in [
    "        (maxWidth * 1.12f).coerceIn(400.dp, 500.dp)",
    "        (maxWidth * 1.33f).coerceIn(420.dp, 760.dp)",
    "        (maxWidth * 1.45f).coerceIn(420.dp, 720.dp)",
    "        (maxWidth * 1.55f).coerceIn(480.dp, 820.dp)",
]:
    if patch(HERO, old_height, "        (maxWidth * 1.55f).coerceIn(480.dp, 820.dp)", f"detail hero from {old_height.strip()}"):
        break

# Home hero covers more of the viewport.
for old_ratio in [
    "private const val MOBILE_HERO_VIEWPORT_RATIO = 0.62f",
    "private const val MOBILE_HERO_VIEWPORT_RATIO = 0.74f",
    "private const val MOBILE_HERO_VIEWPORT_RATIO = 0.82f",
    "private const val MOBILE_HERO_VIEWPORT_RATIO = 0.86f",
]:
    if patch(HOME, old_ratio, "private const val MOBILE_HERO_VIEWPORT_RATIO = 0.86f", f"home hero ratio from {old_ratio}"):
        break

for old_max in [
    "private const val MOBILE_HERO_MAX_HEIGHT_DP = 640f",
    "private const val MOBILE_HERO_MAX_HEIGHT_DP = 720f",
    "private const val MOBILE_HERO_MAX_HEIGHT_DP = 760f",
    "private const val MOBILE_HERO_MAX_HEIGHT_DP = 820f",
]:
    if patch(HOME, old_max, "private const val MOBILE_HERO_MAX_HEIGHT_DP = 820f", f"home hero max from {old_max}"):
        break


# If a previous pass left an unqualified name, qualify it so the compile succeeds.
detail_path = ROOT / DETAIL
if detail_path.is_file():
    text = detail_path.read_text(encoding="utf-8")
    bare = "TrailerPlaybackResolver.resolveFromYouTubeUrl"
    fq = "com.nexvibe.app.features.trailer.TrailerPlaybackResolver.resolveFromYouTubeUrl"
    if bare in text and fq not in text:
        detail_path.write_text(text.replace(bare, fq), encoding="utf-8")
        print("qualified bare TrailerPlaybackResolver")
    elif fq in text:
        print("resolver already qualified")

print("detail_trailer_and_hero_fix: done")
