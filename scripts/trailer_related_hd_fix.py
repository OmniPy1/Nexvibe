#!/usr/bin/env python3
"""Include YouTube trailers in the hero path, force TMDB related fallback, and promote artwork to original."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: trailer_related_hd_fix.py PROJECT_ROOT")
ROOT = Path(sys.argv[1]).resolve()

def patch(rel: str, old: str, new: str, label: str) -> bool:
    path = ROOT / rel
    if not path.is_file():
        print(f"skip missing: {rel} ({label})")
        return False
    source = path.read_text(encoding="utf-8")
    if new in source and old not in source:
        print(f"already applied: {label}")
        return True
    count = source.count(old)
    if count == 0:
        print(f"anchor not found: {label}")
        return False
    if count != 1:
        raise SystemExit(f"{label}: expected one anchor in {rel}, found {count}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")
    print(f"applied: {label}")
    return True

DETAIL = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt"
REPO = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsRepository.kt"
TMDB = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/tmdb/TmdbMetadataService.kt"
PARSER = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsParser.kt"

# 1. Trailers: include YouTube candidates so the five-second resolve can run.
patch(
    DETAIL,
    """.filter { it.directPlaybackUrlOrNull() != null }
                        .take(4)""",
    """.filter { it.directPlaybackUrlOrNull() != null || it.isPlayableYouTubeTrailerCandidate() }
                        .take(4)""",
    "primary clips include YouTube",
)
patch(
    DETAIL,
    """.filter { it.directPlaybackUrlOrNull() != null }
                        .distinctBy { it.directPlaybackUrlOrNull() }
                        .take(7)""",
    """.filter { it.directPlaybackUrlOrNull() != null || it.isPlayableYouTubeTrailerCandidate() }
                        .distinctBy { it.directPlaybackUrlOrNull() ?: it.key }
                        .take(7)""",
    "hero candidates include YouTube",
)

# 2. Related: always try TMDB when other sources are empty.
patch(
    REPO,
    """        val tmdbSettings = TmdbSettingsRepository.snapshot()
        if (!tmdbSettings.useMoreLikeThis) {
            return meta.copy(moreLikeThis = emptyList(), moreLikeThisSource = null)
        }

        val tmdbItems = meta.moreLikeThis.ifEmpty {""",
    """        val tmdbSettings = TmdbSettingsRepository.snapshot()
        // Always try TMDB when Trakt/Simkl returned nothing, so related titles appear by default.
        val tmdbItems = meta.moreLikeThis.ifEmpty {""",
    "force TMDB related fallback",
)

# 3. Artwork: promote cast, filmography, and parser sizes to original.
for old, new, label in [
    ('buildImageUrl(person.profilePath, "h632")', 'buildImageUrl(person.profilePath, "original")', "person photo original"),
    ('buildImageUrl(credit.posterPath, "w500")', 'buildImageUrl(credit.posterPath, "original")', "credit poster original"),
    ('buildImageUrl(credit.backdropPath, "w780")', 'buildImageUrl(credit.backdropPath, "original")', "credit backdrop original"),
]:
    # replace_all style: do it manually
    path = ROOT / TMDB
    if path.is_file():
        src = path.read_text(encoding="utf-8")
        if old in src:
            path.write_text(src.replace(old, new), encoding="utf-8")
            print(f"applied (multi): {label}")
        elif new in src:
            print(f"already applied: {label}")
        else:
            print(f"anchor not found: {label}")

# Parser forced h632 -> original
parser = ROOT / PARSER
if parser.is_file():
    src = parser.read_text(encoding="utf-8")
    old = '/t/p/h632/'
    new = '/t/p/original/'
    if old in src:
        parser.write_text(src.replace(old, new), encoding="utf-8")
        print("applied: parser cast size original")
    elif new in src:
        print("already applied: parser cast size original")

print("trailer_related_hd_fix: done")
