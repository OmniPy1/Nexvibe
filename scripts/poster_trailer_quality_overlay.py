#!/usr/bin/env python3
"""Idempotent overlay: original-resolution artwork and working in-app trailer previews."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: poster_trailer_quality_overlay.py PROJECT_ROOT")
ROOT = Path(sys.argv[1]).resolve()

def patch(rel, old, new, label):
    path = ROOT / rel
    if not path.is_file():
        raise SystemExit(f"Poster/trailer overlay: missing {rel}")
    source = path.read_text()
    # An earlier patch in this same file introduces the fallback flag.
    # Do not treat that as "the whole thumbnail fix is done", or AsyncImage
    # stays on mqdefault and the computed maxres URL is unused.
    if new in source and (old not in source or (old in new and old not in source.replace(new, ""))):
        return
    if source.count(old) != 1:
        raise SystemExit(f"Poster/trailer overlay: expected one {label} anchor, found {source.count(old)}")
    path.write_text(source.replace(old, new, 1))

# Older preference JSON did not contain this setting. Missing now means enabled;
# a user who explicitly saved false still keeps it disabled.
settings = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaScreenSettingsRepository.kt"
patch(settings, "    val cinematicBackground: Boolean = false,\n    val heroTrailerPlayback: Boolean = false,\n",
      "    val cinematicBackground: Boolean = false,\n    val heroTrailerPlayback: Boolean = true,\n", "hero preview UI default")
patch(settings, "    @SerialName(\"hero_trailer_playback\")\n    val heroTrailerPlayback: Boolean = false,\n",
      "    @SerialName(\"hero_trailer_playback\")\n    val heroTrailerPlayback: Boolean = true,\n", "hero preview payload default")
patch(settings, "        cinematicBackground: Boolean,\n        heroTrailerPlayback: Boolean = false,\n",
      "        cinematicBackground: Boolean,\n        heroTrailerPlayback: Boolean = true,\n", "hero preview sync default")

# Promote only known TMDB-sized paths to original source resolution.
quality = ROOT / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/tmdb/TmdbImageQuality.kt"
quality.parent.mkdir(parents=True, exist_ok=True)
if not quality.exists():
    quality.write_text('''package com.nexvibe.app.features.tmdb

/** Promotes TMDB thumbnail URLs to their highest-resolution source image. */
internal fun String?.preferOriginalTmdbArtwork(): String? {
    val value = this?.trim()?.takeIf(String::isNotBlank) ?: return null
    val match = TMDB_SIZED_IMAGE.matchEntire(value) ?: return value
    return "${match.groupValues[1]}original${match.groupValues[2]}"
}

private val TMDB_SIZED_IMAGE = Regex(
    """^(https?://image\\.tmdb\\.org/t/p/)(?:w\\d+|h\\d+)(/.*)$""",
    RegexOption.IGNORE_CASE,
)
''')

home = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/HomeCatalogParser.kt"
patch(home, "import kotlinx.serialization.json.contentOrNull\n",
      "import kotlinx.serialization.json.contentOrNull\nimport com.nexvibe.app.features.tmdb.preferOriginalTmdbArtwork\n",
      "home image helper import")
patch(home, "                val landscapePoster = meta.string(\"landscapePoster\")?.takeIf { it.isNotBlank() }\n                val item = MetaPreview(\n",
      "                val landscapePoster = meta.string(\"landscapePoster\")?.takeIf { it.isNotBlank() }\n                val posterUrl = meta.string(\"poster\")\n                val bannerUrl = meta.string(\"banner\") ?: meta.string(\"background\") ?: landscapePoster\n                val logoUrl = meta.string(\"logo\")\n                val item = MetaPreview(\n",
      "home raw artwork capture")
patch(home, "                    poster = meta.string(\"poster\"),\n                    banner = meta.string(\"banner\") ?: meta.string(\"background\") ?: landscapePoster,\n                    logo = meta.string(\"logo\"),\n",
      "                    poster = posterUrl.preferOriginalTmdbArtwork(),\n                    banner = bannerUrl.preferOriginalTmdbArtwork(),\n                    logo = logoUrl.preferOriginalTmdbArtwork(),\n",
      "home original artwork URLs")
patch(home, "                    landscapePoster = landscapePoster,\n                    runtime = meta.string(\"runtime\")?.trim()?.takeIf { it.isNotBlank() },\n",
      "                    rawPosterUrl = posterUrl,\n                    landscapePoster = landscapePoster.preferOriginalTmdbArtwork(),\n                    rawLandscapePosterUrl = landscapePoster,\n                    runtime = meta.string(\"runtime\")?.trim()?.takeIf { it.isNotBlank() },\n",
      "home image fallback URLs")

details = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsParser.kt"
patch(details, "import com.nexvibe.app.features.streams.normalizeStreamType\n",
      "import com.nexvibe.app.features.streams.normalizeStreamType\nimport com.nexvibe.app.features.tmdb.preferOriginalTmdbArtwork\n",
      "details image helper import")
patch(details, "            poster = meta.string(\"poster\"),\n            background = meta.string(\"background\") ?: meta.string(\"landscapePoster\")?.takeIf(String::isNotBlank),\n            logo = meta.string(\"logo\"),\n",
      "            poster = meta.string(\"poster\").preferOriginalTmdbArtwork(),\n            background = (meta.string(\"background\") ?: meta.string(\"landscapePoster\")?.takeIf(String::isNotBlank))\n                .preferOriginalTmdbArtwork(),\n            logo = meta.string(\"logo\").preferOriginalTmdbArtwork(),\n",
      "detail artwork original URLs")
patch(details, "        return (legacy + fromStreams).map { it.normalizedPreview() }\n            .distinctBy { it.url ?: it.key }.sortedByDescending { it.url != null }\n",
      "        return (legacy + fromStreams).map { it.normalizedPreview() }\n            .filter { it.url != null || it.isPlayableYouTubeTrailerCandidate() }\n            .distinctBy { it.url ?: it.key }.sortedByDescending { it.url != null }\n",
      "exclude non-playable trailer web pages")

# The TMDB API supports original-size posters/backdrops; profile/episode stills stay unchanged.
tmdb = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/tmdb/TmdbMetadataService.kt"
for old, new, label in [
    ('                    "w1280",\n', '                    "original",\n', "localized backdrop size"),
    ('        val poster = buildImageUrl(result.posterPath, "w500")\n            ?: buildImageUrl(result.backdropPath, "w780")',
     '        val poster = buildImageUrl(result.posterPath, "original")\n            ?: buildImageUrl(result.backdropPath, "original")', "discovery poster size"),
    ('            banner = buildImageUrl(result.backdropPath, "w780"),',
     '            banner = buildImageUrl(result.backdropPath, "original"),', "discovery banner size"),
    ('            backdrop = buildImageUrl(details.backdropPath, "w1280"),',
     '            backdrop = buildImageUrl(details.backdropPath, "original"),', "detail backdrop size"),
    ('            logo = buildImageUrl(images?.logos.orEmpty().selectBestLocalizedImagePath(normalizedLanguage), "w500"),',
     '            logo = buildImageUrl(images?.logos.orEmpty().selectBestLocalizedImagePath(normalizedLanguage), "original"),', "detail logo size"),
    ('            poster = buildImageUrl(details.posterPath, "w500"),',
     '            poster = buildImageUrl(details.posterPath, "original"),', "detail poster size"),
    ('                    poster = buildImageUrl(recommendation.posterPath, "w500")\n                        ?: buildImageUrl(recommendation.backdropPath, "w780"),',
     '                    poster = buildImageUrl(recommendation.posterPath, "original")\n                        ?: buildImageUrl(recommendation.backdropPath, "original"),', "recommendation poster size"),
    ('                    banner = buildImageUrl(recommendation.backdropPath, "w1280"),',
     '                    banner = buildImageUrl(recommendation.backdropPath, "original"),', "recommendation banner size"),
    ('                    poster = buildImageUrl(part.backdropPath, "w780")\n                        ?: buildImageUrl(part.posterPath, "w500"),',
     '                    poster = buildImageUrl(part.backdropPath, "original")\n                        ?: buildImageUrl(part.posterPath, "original"),', "collection poster size"),
    ('                    banner = buildImageUrl(part.backdropPath, "w1280"),',
     '                    banner = buildImageUrl(part.backdropPath, "original"),', "collection banner size"),
]:
    patch(tmdb, old, new, label)

# Extend the external metadata and YouTube resolution windows.
patch("composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsRepository.kt",
      "    private const val TMDB_ENRICH_TIMEOUT_MS = 5_000L\n",
      "    private const val TMDB_ENRICH_TIMEOUT_MS = 15_000L\n", "TMDB enrichment timeout")
patch("composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt",
      "                            ?: kotlinx.coroutines.withTimeoutOrNull(8_000L) {\n",
      "                            ?: kotlinx.coroutines.withTimeoutOrNull(35_000L) {\n", "automatic trailer resolver timeout")
patch("composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt",
      "                                    kotlinx.coroutines.withTimeoutOrNull(12_000L) {\n                                        TrailerPlaybackResolver.resolveFromYouTubeUrl(youtubeUrl)\n",
      "                                    kotlinx.coroutines.withTimeoutOrNull(40_000L) {\n                                        TrailerPlaybackResolver.resolveFromYouTubeUrl(youtubeUrl)\n",
      "manual trailer resolver timeout")

# A normal web page is not a playable stream. Preserve direct HLS/MP4/DASH sources
# and normalize YouTube page URLs to the 11-character video ID for extractor resolution.
selector = ROOT / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/HeroTrailerSelector.kt"
selector.write_text('''package com.nexvibe.app.features.details

internal fun selectHeroTrailer(trailers: List<MetaTrailer>): MetaTrailer? =
    rankedHeroTrailers(trailers).firstOrNull()

internal fun rankedHeroTrailers(trailers: List<MetaTrailer>): List<MetaTrailer> =
    trailers.asSequence()
        .map { it.normalizedPreview() }
        .filter { it.url != null || it.isPlayableYouTubeTrailerCandidate() }
        .sortedWith(compareBy<MetaTrailer>(
            { it.url != null }, { it.fromTmdb }, { it.heroTrailerPriority() },
            { it.publishedAt.orEmpty() }, { it.size ?: 0 }, { it.name },
        ).reversed())
        .distinctBy { it.url ?: it.key }
        .toList()

internal fun MetaTrailer.youtubePlaybackUrl(): String =
    key.takeIf { it.startsWith("http://") || it.startsWith("https://") }
        ?: "https://www.youtube.com/watch?v=$key"

internal fun MetaTrailer.isPlayableYouTubeTrailerCandidate(): Boolean =
    key.isNotBlank() && site.equals("YouTube", ignoreCase = true) &&
        !key.startsWith("http://") && !key.startsWith("https://")

private fun MetaTrailer.heroTrailerPriority(): Int {
    val series = seasonNumber != null
    val isTrailer = type.equals("Trailer", ignoreCase = true)
    return when {
        !series && isTrailer && official -> 70
        !series && isTrailer -> 60
        !series && official -> 50
        !series -> 40
        isTrailer && official -> 30
        isTrailer -> 20
        official -> 10
        else -> 0
    }
}

internal fun MetaTrailer.normalizedPreview(): MetaTrailer {
    val raw = (url ?: key).trim()
    if (!raw.startsWith("https://", true) && !raw.startsWith("http://", true)) {
        return if (url == null && raw.isDirectVideoStreamUrl()) copy(site = "Direct", url = raw) else this
    }
    val host = raw.substringAfter("://").substringBefore('/').substringBefore('?')
        .lowercase().removePrefix("www.")
    val path = raw.substringAfter("://").substringAfter('/', "").substringBefore('#')
    val youtubeId = when (host) {
        "youtu.be" -> path.substringBefore('?').substringBefore('/')
        "youtube.com", "m.youtube.com", "music.youtube.com", "youtube-nocookie.com" -> when {
            path.startsWith("watch?") -> path.substringAfter('?').split('&')
                .firstOrNull { it.startsWith("v=") }?.drop(2)
            path.substringBefore('/') in setOf("shorts", "embed", "live", "v") ->
                path.substringAfter('/').substringBefore('?').substringBefore('/')
            else -> null
        }
        else -> null
    }
    if (youtubeId != null && youtubeId.matches(Regex("[a-zA-Z0-9_-]{11}"))) {
        return copy(key = youtubeId, site = "YouTube", url = null)
    }
    return when {
        raw.isDirectVideoStreamUrl() -> copy(site = "Direct", url = raw)
        url != null -> copy(url = null)
        else -> this
    }
}

private fun String.isDirectVideoStreamUrl(): Boolean {
    val withoutFragment = substringBefore('#')
    val path = withoutFragment.substringBefore('?')
    val ext = path.substringAfterLast('/').substringAfterLast('.', "").lowercase()
    if (ext in setOf("mp4", "m3u8", "mpd", "webm", "mov", "m4v", "mkv", "ts")) return true
    return Regex("""[?&](?:format|type|ext)=(mp4|m3u8|mpd|webm|mov|m4v|mkv)(?:&|$)""",
        RegexOption.IGNORE_CASE).containsMatchIn(withoutFragment)
}
''')

# Request maxres YouTube thumbnails and fall back to hqdefault on providers which
# don't expose a max-resolution thumbnail for a particular video.
trailers = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailTrailersSection.kt"
patch(trailers,
      """    Column(
        modifier = Modifier.width(cardWidth),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Box(
""",
      """    var highQualityYouTubeThumbnailFailed by remember(trailer.key) { mutableStateOf(false) }
    val isYouTubeTrailer = trailer.site.equals("YouTube", ignoreCase = true)
    val thumbnailUrl = if (isYouTubeTrailer) {
        "https://img.youtube.com/vi/${trailer.key}/${if (highQualityYouTubeThumbnailFailed) "hqdefault" else "maxresdefault"}.jpg"
    } else {
        trailer.thumbnail ?: fallbackThumbnail
    }
    Column(
        modifier = Modifier.width(cardWidth),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Box(
""",
      "trailer thumbnail quality state")
patch(trailers,
      """            AsyncImage(
                model = if (trailer.url != null) {
                    trailer.thumbnail ?: fallbackThumbnail
                } else {
                    "https://img.youtube.com/vi/${trailer.key}/mqdefault.jpg"
                },
""",
      """            AsyncImage(
                model = thumbnailUrl,
""",
      "trailer thumbnail model")
patch(trailers,
      """                contentScale = ContentScale.Crop,
            )
""",
      """                contentScale = ContentScale.Crop,
                onError = { if (isYouTubeTrailer && !highQualityYouTubeThumbnailFailed) highQualityYouTubeThumbnailFailed = true },
            )
""",
      "trailer thumbnail fallback")

tests = ROOT / "composeApp/src/commonTest/kotlin/com/nexvibe/app/features/details/HeroTrailerSelectorTest.kt"
test_source = tests.read_text()
if "ignoresNonMediaWebpageLinksForAutomaticPreviews" not in test_source:
    marker = "    private fun trailer(\n"
    if test_source.count(marker) != 1:
        raise SystemExit("Poster/trailer overlay: missing selector test insertion point")
    test_source = test_source.replace(marker, '''    @Test
    fun ignoresNonMediaWebpageLinksForAutomaticPreviews() {
        val items = listOf(
            trailer(id = "web", site = "Direct", url = "https://example.com/trailers/title"),
            trailer(id = "youtube", type = "Trailer", official = true),
        )
        assertEquals("youtube", selectHeroTrailer(items)?.id)
    }

    @Test
    fun acceptsDirectHlsLinksWithQueryParameters() {
        val item = trailer(id = "hls", site = "Direct", url = "https://cdn.example/trailer.m3u8?token=abc")
        assertEquals("hls", selectHeroTrailer(listOf(item))?.id)
    }

''' + marker, 1)
    tests.write_text(test_source)

image_test = ROOT / "composeApp/src/commonTest/kotlin/com/nexvibe/app/features/tmdb/TmdbImageQualityTest.kt"
image_test.parent.mkdir(parents=True, exist_ok=True)
if not image_test.exists():
    image_test.write_text('''package com.nexvibe.app.features.tmdb

import kotlin.test.Test
import kotlin.test.assertEquals

class TmdbImageQualityTest {
    @Test
    fun promotesTmdbThumbnailToOriginalImage() {
        assertEquals(
            "https://image.tmdb.org/t/p/original/abc123.jpg",
            "https://image.tmdb.org/t/p/w500/abc123.jpg".preferOriginalTmdbArtwork(),
        )
    }

    @Test
    fun doesNotRewriteNonTmdbImages() {
        val value = "https://cdn.example/poster.jpg"
        assertEquals(value, value.preferOriginalTmdbArtwork())
    }
}
''')
print("Poster/trailer overlay applied.")
