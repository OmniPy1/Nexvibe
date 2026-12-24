#!/usr/bin/env python3
"""Start the detail trailer five seconds after open, and drop the hero lower.

The hero already resolves YouTube trailers, but it starts immediately and the
poster never holds. This waits five seconds, then resolves. It also makes the
detail and home heroes tall enough that the art and Play sit in the lower half
of the phone, matching the feedback that the card was sitting too high.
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


# Five-second hold before the trailer starts. The existing effect already
# resolves a direct URL or a YouTube clip; we only insert the delay.
OLD_EFFECT_START = """                LaunchedEffect(meta.id, heroTrailerPlaybackEnabled, heroTrailerCandidate, deferredMetaWorkAllowed, isLeavingDetails) {
                    if (!deferredMetaWorkAllowed || !heroTrailerPlaybackEnabled || isLeavingDetails ||
                        heroTrailerCandidate == null || heroTrailerFinished) return@LaunchedEffect
                    val source = try {"""

NEW_EFFECT_START = """                LaunchedEffect(meta.id, heroTrailerPlaybackEnabled, heroTrailerCandidate, deferredMetaWorkAllowed, isLeavingDetails) {
                    if (!deferredMetaWorkAllowed || !heroTrailerPlaybackEnabled || isLeavingDetails ||
                        heroTrailerCandidate == null || heroTrailerFinished) return@LaunchedEffect
                    // Poster holds for five seconds, then the preview starts on its own.
                    kotlinx.coroutines.delay(5_000)
                    if (isLeavingDetails || heroTrailerFinished) return@LaunchedEffect
                    val source = try {"""

patch(DETAIL, OLD_EFFECT_START, NEW_EFFECT_START, "five second trailer delay")

# Detail hero taller so the art and Play sit lower on the phone.
# nuvio_hero_blend may have set 1.12f; base is 1.33f. Either way, go to 1.55f.
for old_height in [
    "        (maxWidth * 1.12f).coerceIn(400.dp, 500.dp)",
    "        (maxWidth * 1.33f).coerceIn(420.dp, 760.dp)",
    "        (maxWidth * 1.45f).coerceIn(420.dp, 720.dp)",
]:
    if patch(
        HERO,
        old_height,
        "        (maxWidth * 1.55f).coerceIn(480.dp, 820.dp)",
        f"detail hero taller from {old_height.strip()}",
    ):
        break

# Home hero covers more of the viewport so the card sits lower.
# nuvio may set 0.62; base is 0.82. Go to 0.74 only if that is what previous
# feedback asked, but the latest feedback wants it lower/taller, so 0.86.
for old_ratio in [
    "private const val MOBILE_HERO_VIEWPORT_RATIO = 0.62f",
    "private const val MOBILE_HERO_VIEWPORT_RATIO = 0.74f",
    "private const val MOBILE_HERO_VIEWPORT_RATIO = 0.82f",
]:
    if patch(
        HOME,
        old_ratio,
        "private const val MOBILE_HERO_VIEWPORT_RATIO = 0.86f",
        f"home hero taller from {old_ratio}",
    ):
        break

for old_max in [
    "private const val MOBILE_HERO_MAX_HEIGHT_DP = 640f",
    "private const val MOBILE_HERO_MAX_HEIGHT_DP = 720f",
    "private const val MOBILE_HERO_MAX_HEIGHT_DP = 760f",
]:
    if patch(
        HOME,
        old_max,
        "private const val MOBILE_HERO_MAX_HEIGHT_DP = 820f",
        f"home hero max from {old_max}",
    ):
        break

print("detail_trailer_and_hero_fix: done")
