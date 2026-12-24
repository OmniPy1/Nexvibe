#!/usr/bin/env python3
"""Use the detail-page artwork on the home hero so both screens show the same file."""
from pathlib import Path
import sys

MARKER = "HERO_MATCH_DETAIL_ART_V1"

OLD = '''internal fun MetaPreview.withHeroMeta(meta: HomeHeroMeta): MetaPreview {
    val details = meta.details
    return copy(
        genres = details?.genres?.takeIf { it.isNotEmpty() } ?: genres,
        imdbRating = details?.imdbRating?.takeIf { it.isNotBlank() } ?: imdbRating,
        runtime = details?.runtime?.takeIf { it.isNotBlank() } ?: runtime,
        status = details?.status?.takeIf { it.isNotBlank() } ?: status,
        ageRating = details?.ageRating?.takeIf { it.isNotBlank() } ?: ageRating,
        language = details?.language?.takeIf { it.isNotBlank() } ?: language,
        externalRatings = meta.ratings,
    )
}'''

NEW = '''internal fun MetaPreview.withHeroMeta(meta: HomeHeroMeta): MetaPreview {
    val details = meta.details
    // HERO_MATCH_DETAIL_ART_V1: the catalog row is a small poster. The detail
    // screen loads the full file, so the home hero uses that same file.
    return copy(
        poster = details?.poster?.takeIf { it.isNotBlank() } ?: poster,
        banner = details?.background?.takeIf { it.isNotBlank() } ?: banner,
        logo = details?.logo?.takeIf { it.isNotBlank() } ?: logo,
        genres = details?.genres?.takeIf { it.isNotEmpty() } ?: genres,
        imdbRating = details?.imdbRating?.takeIf { it.isNotBlank() } ?: imdbRating,
        runtime = details?.runtime?.takeIf { it.isNotBlank() } ?: runtime,
        status = details?.status?.takeIf { it.isNotBlank() } ?: status,
        ageRating = details?.ageRating?.takeIf { it.isNotBlank() } ?: ageRating,
        language = details?.language?.takeIf { it.isNotBlank() } ?: language,
        externalRatings = meta.ratings,
    )
}'''


def main(project: Path) -> None:
    path = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/HomeHeroMetaRepository.kt"
    text = path.read_text(encoding="utf-8")
    if OLD not in text:
        if MARKER in text:
            print("Already applied", path.name)
            return
        raise SystemExit(f"Home hero metadata block missing in {path}")
    path.write_text(text.replace(OLD, NEW, 1), encoding="utf-8")
    print("Home hero now uses the detail artwork", path.name)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: hero_match_detail_art.py PROJECT_ROOT")
    main(Path(sys.argv[1]).resolve())
