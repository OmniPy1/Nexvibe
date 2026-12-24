#!/usr/bin/env python3
"""Request the original artwork instead of the thumbnail catalogs ship.

Cinemeta and MetaHub hand the app poster/small, which is a few dozen kilobytes.
TMDB's original file is the upload, up to 2000x3000 for posters and 3840x2160
for backdrops. MetaHub large is the high-resolution copy of the same art.
"""
from pathlib import Path
import sys

MARKER = "ARTWORK_HD_V1"


def replace_once(path: Path, label: str, old: str, new: str, repeats: int = 1) -> None:
    if not path.is_file():
        raise SystemExit(f"Missing {path}")
    text = path.read_text(encoding="utf-8")
    if old not in text:
        if MARKER in text or new.strip() in text:
            print("Already applied", label, "in", path.name)
            return
        raise SystemExit(f"Target missing for {label} in {path}")
    count = text.count(old)
    if repeats != 1 and count != repeats:
        raise SystemExit(f"{label} in {path.name} found {count}, expected {repeats}")
    text = text.replace(old, new, repeats if repeats != 1 else 1)
    path.write_text(text, encoding="utf-8")
    print("Applied", label, "in", path.name)


def main(project: Path) -> None:
    quality = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/tmdb/TmdbImageQuality.kt"
    cast = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/CastAddons.kt"
    person = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/PersonDetailScreen.kt"
    credits = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/ScreenCredits.kt"
    lists = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/mdblist/MdbListResponseValues.kt"
    library = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/mdblist/MdbListLibraryDecoder.kt"
    collection = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/collection/TmdbCollectionSourceResolver.kt"
    tmdb = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/tmdb/TmdbMetadataService.kt"
    quality_test = project / "composeApp/src/commonTest/kotlin/com/nexvibe/app/features/tmdb/TmdbImageQualityTest.kt"
    list_test = project / "composeApp/src/commonTest/kotlin/com/nexvibe/app/features/mdblist/MdbListLibraryDecoderTest.kt"

    replace_once(
        quality,
        "promote-hosts",
        '''internal fun String?.preferOriginalTmdbArtwork(): String? {
    val value = this?.trim()?.takeIf(String::isNotBlank) ?: return null
    val match = TMDB_SIZED_IMAGE.matchEntire(value) ?: return value
    return "${match.groupValues[1]}original${match.groupValues[2]}"
}

private val TMDB_SIZED_IMAGE = Regex(
    """^(https?://image\\.tmdb\\.org/t/p/)(?:w\\d+|h\\d+)(/.*)$""",
    RegexOption.IGNORE_CASE,
)
''',
        '''internal fun String?.preferOriginalTmdbArtwork(): String? {
    val value = this?.trim()?.takeIf(String::isNotBlank) ?: return null
    val tmdb = TMDB_SIZED_IMAGE.matchEntire(value)
    if (tmdb != null) return "${tmdb.groupValues[1]}original${tmdb.groupValues[2]}"
    // ARTWORK_HD_V1: MetaHub small/medium is the soft catalog thumbnail.
    val hub = METAHUB_SIZED_IMAGE.matchEntire(value)
    if (hub != null) return "${hub.groupValues[1]}${hub.groupValues[2]}/large/${hub.groupValues[3]}"
    return value
}

private val TMDB_SIZED_IMAGE = Regex(
    """^(https?://(?:image\\.tmdb\\.org|media\\.themoviedb\\.org)/t/p/)(?:w\\d+|h\\d+|w\\d+_and_h\\d+_[A-Za-z0-9]+)(/.*)$""",
    RegexOption.IGNORE_CASE,
)

private val METAHUB_SIZED_IMAGE = Regex(
    """^(https?://images\\.metahub\\.space/)(poster|background|logo|banner)/(?:small|medium)/(.+)$""",
    RegexOption.IGNORE_CASE,
)
''',
    )
    replace_once(
        cast,
        "profile-original",
        '''    return if (image.contains("image.tmdb.org/t/p/")) {
        image.replace(Regex("/t/p/(?:w[0-9]+|h[0-9]+)/"), "/t/p/h632/")
    } else image''',
        '''    return if (image.contains("image.tmdb.org/t/p/")) {
        image.replace(Regex("/t/p/(?:w[0-9]+|h[0-9]+)/"), "/t/p/original/") // ARTWORK_HD_V1
    } else image''',
    )
    replace_once(
        cast,
        "path-image-original",
        'private fun String.pathImage(size: String = "w500")',
        'private fun String.pathImage(size: String = "original")',
    )
    replace_once(
        person,
        "face-original",
        '''        if ("/h632/" in path) value += 48
        if ("/w500/" in path || "/w342/" in path) value += 32
        if ("/w185/" in path) value += 8''',
        '''        if ("/original/" in path) value += 64 // ARTWORK_HD_V1
        if ("/h632/" in path) value += 12
        if ("/large/" in path) value += 24
        if ("/w500/" in path || "/w342/" in path) value += 8''',
    )
    replace_once(
        credits,
        "credit-posters",
        '"https://image.tmdb.org/t/p/w500$it"',
        '"https://image.tmdb.org/t/p/original$it"',
    )
    replace_once(
        lists,
        "mdblist-poster",
        'poster = mdbListImageUrl(value.text("poster"), "w500"),\n    backdrop = mdbListImageUrl(value.text("backdrop", "background"), "w1280"),',
        'poster = mdbListImageUrl(value.text("poster"), "original"),\n    backdrop = mdbListImageUrl(value.text("backdrop", "background"), "original"),',
    )
    replace_once(
        library,
        "library-poster",
        'poster = mdbListImageUrl(row.text("poster"), "w500"),\n            backdrop = mdbListImageUrl(row.text("backdrop", "background"), "w1280")',
        'poster = mdbListImageUrl(row.text("poster"), "original"),\n            backdrop = mdbListImageUrl(row.text("backdrop", "background"), "original")',
    )
    replace_once(
        collection,
        "collection-posters",
        'imageUrl(posterPath, "w500") ?: imageUrl(backdropPath, "w780")',
        'imageUrl(posterPath, "original") ?: imageUrl(backdropPath, "original")',
        repeats=4,
    )
    replace_once(
        collection,
        "collection-banners",
        'banner = imageUrl(backdropPath, "w1280"),',
        'banner = imageUrl(backdropPath, "original"),',
        repeats=4,
    )
    for label, old, times in (
        ("cover-poster", 'coverImageUrl = imageUrl(body.posterPath, "w500") ?: imageUrl(body.backdropPath, "w1280"),', 1),
        ("cover-company", 'coverImageUrl = imageUrl(body.logoPath, "w500"),', 2),
        ("cover-person", 'coverImageUrl = imageUrl(body.profilePath, "w500"),', 1),
    ):
        replace_once(collection, label, old, old.replace('"w500"', '"original"').replace('"w1280"', '"original"'), repeats=times)
    replace_once(
        tmdb,
        "logos",
        'buildImageUrl(it.logoPath, "w500")',
        'buildImageUrl(it.logoPath, "original")',
        repeats=2,
    )
    replace_once(
        tmdb,
        "episode-still",
        'thumbnail = buildImageUrl(episode.stillPath, "w500"),\n'
        '                                seasonPoster = buildImageUrl(details.posterPath, "w500"),',
        'thumbnail = buildImageUrl(episode.stillPath, "original"),\n'
        '                                seasonPoster = buildImageUrl(details.posterPath, "original"),',
    )
    if quality_test.is_file():
        replace_once(
            quality_test,
            "quality-test",
            '''            "https://image.tmdb.org/t/p/original/abc123.jpg",
            "https://image.tmdb.org/t/p/w500/abc123.jpg".preferOriginalTmdbArtwork(),
        )''',
            '''            "https://image.tmdb.org/t/p/original/abc123.jpg",
            "https://image.tmdb.org/t/p/w500/abc123.jpg".preferOriginalTmdbArtwork(),
        )
        assertEquals(
            "https://images.metahub.space/poster/large/tt123/img",
            "https://images.metahub.space/poster/small/tt123/img".preferOriginalTmdbArtwork(),
        )''',
        )
    if list_test.is_file():
        replace_once(
            list_test,
            "list-test",
            '"https://image.tmdb.org/t/p/w500/poster.jpg"',
            '"https://image.tmdb.org/t/p/original/poster.jpg"',
        )
    print("Artwork HD fix finished")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: artwork_hd_fix.py PROJECT_ROOT")
    main(Path(sys.argv[1]).resolve())
