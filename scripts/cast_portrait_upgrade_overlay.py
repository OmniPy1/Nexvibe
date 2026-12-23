#!/usr/bin/env python3
"""Make Nexvibe person-detail portraits poster-sized and load the highest available image."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: cast_portrait_upgrade_overlay.py PROJECT_ROOT")
root = Path(sys.argv[1]).resolve()

person_screen = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/PersonDetailScreen.kt"
helper = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/PersonPortraitPresentation.kt"
test = root / "composeApp/src/commonTest/kotlin/com/nexvibe/app/features/details/PersonPortraitPresentationTest.kt"

helper_source = """package com.nexvibe.app.features.details

/**
 * TMDB cast payloads often start with w185/w500 profile thumbnails. The person screen is a
 * large poster-style hero, so ask TMDB for its original asset and keep the supplied URL as a
 * fallback in PersonDetailScreen if the original rendition is unavailable.
 */
internal fun String.highResolutionPersonPortraitUrl(): String {
    if (!contains("image.tmdb.org", ignoreCase = true)) return this
    val marker = "/t/p/"
    val markerIndex = indexOf(marker)
    if (markerIndex < 0) return this
    val sizeStart = markerIndex + marker.length
    val sizeEnd = indexOf('/', startIndex = sizeStart)
    if (sizeEnd < 0) return this
    val size = substring(sizeStart, sizeEnd)
    if (!(size.startsWith('w') || size.startsWith('h')) || size == "original") return this
    return replaceRange(sizeStart, sizeEnd, "original")
}
"""

test_source = """package com.nexvibe.app.features.details

import kotlin.test.Test
import kotlin.test.assertEquals

class PersonPortraitPresentationTest {
    @Test
    fun upgradesSmallTmdbProfileImageToOriginal() {
        assertEquals(
            "https://image.tmdb.org/t/p/original/abc123.jpg",
            "https://image.tmdb.org/t/p/w185/abc123.jpg".highResolutionPersonPortraitUrl(),
        )
    }

    @Test
    fun upgradesMediumTmdbProfileImageToOriginal() {
        assertEquals(
            "https://image.tmdb.org/t/p/original/abc123.jpg",
            "https://image.tmdb.org/t/p/w500/abc123.jpg".highResolutionPersonPortraitUrl(),
        )
    }

    @Test
    fun leavesAlreadyOriginalTmdbUrlUnchanged() {
        val url = "https://image.tmdb.org/t/p/original/abc123.jpg"
        assertEquals(url, url.highResolutionPersonPortraitUrl())
    }

    @Test
    fun leavesNonTmdbImageUrlsUnchanged() {
        val url = "https://static.tvmaze.com/uploads/images/original_untouched/1/2.jpg"
        assertEquals(url, url.highResolutionPersonPortraitUrl())
    }

    @Test
    fun leavesUnrecognizedTmdbPathUnchanged() {
        val url = "https://image.tmdb.org/t/p/not-a-size/abc123.jpg"
        assertEquals(url, url.highResolutionPersonPortraitUrl())
    }
}
"""

if helper.exists():
    if helper.read_text() != helper_source:
        raise SystemExit("Portrait overlay: helper already exists with different contents.")
else:
    helper.parent.mkdir(parents=True, exist_ok=True)
    helper.write_text(helper_source)

if test.exists():
    if test.read_text() != test_source:
        raise SystemExit("Portrait overlay: test already exists with different contents.")
else:
    test.parent.mkdir(parents=True, exist_ok=True)
    test.write_text(test_source)

if not person_screen.is_file():
    raise SystemExit("Portrait overlay: PersonDetailScreen.kt is missing.")
source = person_screen.read_text()

old_art = """    val art=remember(profile,suppliers) {
        (listOf(profile.photo,initialProfilePhoto)+suppliers.map { it.photo }).filterNotNull().distinct()
    }
"""
new_art = """    val art=remember(profile,suppliers) {
        val candidates = (listOf(profile.photo,initialProfilePhoto)+suppliers.map { it.photo })
            .filterNotNull().distinct()
        // Prefer full-resolution TMDB originals, then retain every supplied rendition as a
        // fallback so a missing original never turns a good headshot into initials.
        (candidates.map { it.highResolutionPersonPortraitUrl() } + candidates).distinct()
    }
"""
if old_art in source:
    source = source.replace(old_art, new_art, 1)
elif new_art not in source:
    raise SystemExit("Portrait overlay: person image candidate block changed; refusing partial patch.")

replacements = [
    ("Portrait(art,personName,shared,Modifier.width(180.dp))",
     "Portrait(art,personName,shared,Modifier.width(236.dp))"),
    ("Portrait(art,personName,shared,Modifier.width(138.dp))",
     "Portrait(art,personName,shared,Modifier.width(224.dp))"),
    ("Box(modifier.aspectRatio(.82f).then(shared).clip(RoundedCornerShape(28.dp))",
     "Box(modifier.aspectRatio(2f / 3f).then(shared).clip(RoundedCornerShape(28.dp))"),
]
for old, new in replacements:
    if old in source:
        source = source.replace(old, new, 1)
    elif new not in source:
        raise SystemExit(f"Portrait overlay: expected layout anchor not found: {old}")

person_screen.write_text(source)
print("Cast portrait overlay applied: 2:3 poster proportions, 224dp mobile / 236dp wide portrait, TMDB original-resolution preference with supplied-image fallbacks, and URL tests.")
