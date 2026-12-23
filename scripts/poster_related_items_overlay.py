#!/usr/bin/env python3
"""Restore portrait title posters and make the detail-page related-title rail resilient."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: poster_related_items_overlay.py PROJECT_ROOT")

ROOT = Path(sys.argv[1]).resolve()


def patch(rel: str, old: str, new: str, label: str) -> None:
    path = ROOT / rel
    if not path.is_file():
        raise SystemExit(f"Poster/related overlay: missing {rel}")
    source = path.read_text()
    if new in source:
        return
    count = source.count(old)
    if count != 1:
        raise SystemExit(
            f"Poster/related overlay: expected one {label} anchor in {rel}, found {count}"
        )
    path.write_text(source.replace(old, new, 1))


# Every movie, series and anime title card uses the actual portrait poster.
# The backdrop/landscape artwork remains available to hero and trailer surfaces.
home_poster = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/components/HomePosterCard.kt"
patch(
    home_poster,
    """    val isLandscapeMode = useLandscapeBackdropMode || posterCardStyle.catalogLandscapeModeEnabled
    val effectiveLandscapePoster = if (posterCardStyle.alwaysShowLandscapeClearlogo) null else item.landscapePoster
    val imageUrl = if (isLandscapeMode) {
        effectiveLandscapePoster ?: item.banner ?: item.poster
    } else item.poster
    val fallbackImageUrl = if (isLandscapeMode && !effectiveLandscapePoster.isNullOrBlank()) {
        // Landscape custom poster -> fall back to original backdrop, then portrait
        item.banner ?: item.rawPosterUrl
    } else {
        item.rawPosterUrl
    }
""",
    """    // Title artwork is always portrait, regardless of catalog layout preferences
    // or a provider's optional landscape-banner metadata.
    val isLandscapeMode = false
    val effectiveLandscapePoster: String? = null
    val imageUrl = item.poster
    val fallbackImageUrl = item.rawPosterUrl
""",
    "portrait-only home poster source",
)
patch(
    home_poster,
    "        shape = if (isLandscapeMode) NuvioPosterShape.Landscape else item.posterShape.toNuvioPosterShape(),\n",
    "        shape = NuvioPosterShape.Poster,\n",
    "portrait-only home poster shape",
)

# The full-screen catalog grid has its own ratio mapping; normalize every title tile
# to the same approximately 2:3 portrait frame as the horizontal shelves.
catalog = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/catalog/CatalogScreen.kt"
patch(
    catalog,
    """private fun PosterShape.catalogAspectRatio(): Float =
    when (this) {
        PosterShape.Poster -> 0.68f
        PosterShape.Square -> 1f
        PosterShape.Landscape -> 1.78f
    }
""",
    """internal fun PosterShape.catalogAspectRatio(): Float = 0.68f
""",
    "portrait catalog grid ratio",
)

# Related-title rows use the same portrait card geometry, including their loading placeholders.
detail_rail = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailPosterRailSection.kt"
patch(
    detail_rail,
    "            val landscape = posterCardStyle.catalogLandscapeModeEnabled || item.posterShape == PosterShape.Landscape\n",
    "            val landscape = false\n",
    "portrait related-title row mode",
)
patch(
    detail_rail,
    """                    modifier = Modifier.width(landscapePosterWidth(posterCardStyle.widthDp)),
                    aspectRatio = PosterLandscapeAspectRatio,
""",
    """                    modifier = Modifier.width(posterCardStyle.widthDp.dp),
                    aspectRatio = 0.68f,
""",
    "portrait related-title loading placeholder",
)

# Anime catalogs commonly label TV anime as "anime" rather than "series"/"tv".
# Resolve those entries with TMDB's TV endpoints and Trakt's show endpoints.
tmdb_service = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/tmdb/TmdbMetadataService.kt"
patch(
    tmdb_service,
    """    suspend fun enrichMeta(
        meta: MetaDetails,
""",
    """    suspend fun fetchRelatedTitles(
        meta: MetaDetails,
        fallbackItemId: String,
        language: String,
    ): List<MetaPreview> {
        val mediaType = normalizeMetaType(meta.type)
        val tmdbId = TmdbService.ensureTmdbId(
            videoId = meta.id,
            mediaType = mediaType,
            fallbackImdbId = meta.imdbId,
        ) ?: TmdbService.ensureTmdbId(
            videoId = fallbackItemId,
            mediaType = mediaType,
            fallbackImdbId = meta.imdbId,
        ) ?: return emptyList()
        val numericId = tmdbId.toIntOrNull() ?: return emptyList()
        return fetchMoreLikeThis(
            tmdbId = numericId,
            mediaType = mediaType,
            language = normalizeTmdbLanguage(language),
        )
    }

    suspend fun enrichMeta(
        meta: MetaDetails,
""",
    "standalone related-title fetcher",
)
patch(
    tmdb_service,
    """        val response = fetch<TmdbRecommendationResponse>(
            endpoint = "$mediaType/$tmdbId/recommendations",
            query = mapOf("language" to language),
        ) ?: return emptyList()

        val items = response.results
""",
    """        val query = mapOf("language" to language)
        val recommendations = fetch<TmdbRecommendationResponse>(
            endpoint = "$mediaType/$tmdbId/recommendations",
            query = query,
        )?.results.orEmpty()
        // TMDB's similar endpoint is a useful fallback when recommendations are empty
        // or unavailable for a particular title.
        val related = if (recommendations.isEmpty()) {
            fetch<TmdbRecommendationResponse>(
                endpoint = "$mediaType/$tmdbId/similar",
                query = query,
            )?.results.orEmpty()
        } else {
            emptyList()
        }

        val items = (recommendations.ifEmpty { related })
""",
    "TMDB similar-titles fallback",
)
patch(
    tmdb_service,
    """private fun normalizeMetaType(type: String): String =
    when (type.trim().lowercase()) {
        "series", "tv", "show", "tvshow" -> "tv"
        else -> "movie"
    }
""",
    """internal fun normalizeMetaType(type: String): String =
    when (type.trim().lowercase()) {
        "series", "tv", "show", "tvshow", "anime", "animes" -> "tv"
        else -> "movie"
    }
""",
    "anime to TV metadata type",
)

# Use anime-prefixed IDs as TV IDs rather than trying to parse "anime" as the numeric ID.
tmdb_ids = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/tmdb/TmdbService.kt"
patch(
    tmdb_ids,
    """        val normalized = videoId
            .removePrefix("tmdb:")
            .removePrefix("movie:")
            .removePrefix("series:")
""",
    """        val normalized = videoId
            .removePrefix("anime:")
            .removePrefix("tmdb:")
            .removePrefix("movie:")
            .removePrefix("series:")
""",
    "anime-prefixed TMDB identifier",
)

# A preferred third-party provider must not suppress TMDB results when it returns no rows.
details_repository = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsRepository.kt"
patch(
    details_repository,
    """            return meta.copy(
                moreLikeThis = items,
                moreLikeThisSource = MoreLikeThisSource.SIMKL.takeIf { items.isNotEmpty() },
            )
""",
    """            if (items.isNotEmpty()) {
                return meta.copy(
                    moreLikeThis = items,
                    moreLikeThisSource = MoreLikeThisSource.SIMKL,
                )
            }
""",
    "Simkl empty-result fallback",
)
patch(
    details_repository,
    """            return meta.copy(
                moreLikeThis = items,
                moreLikeThisSource = MoreLikeThisSource.TRAKT.takeIf { items.isNotEmpty() },
            )
""",
    """            if (items.isNotEmpty()) {
                return meta.copy(
                    moreLikeThis = items,
                    moreLikeThisSource = MoreLikeThisSource.TRAKT,
                )
            }
""",
    "Trakt empty-result fallback",
)
patch(
    details_repository,
    """        val tmdbSettings = TmdbSettingsRepository.snapshot()
        if (!tmdbSettings.enabled || !tmdbSettings.useMoreLikeThis) {
            return meta.copy(moreLikeThis = emptyList(), moreLikeThisSource = null)
        }

        return meta.copy(
            moreLikeThisSource = MoreLikeThisSource.TMDB.takeIf { meta.moreLikeThis.isNotEmpty() },
        )
""",
    """        val tmdbSettings = TmdbSettingsRepository.snapshot()
        if (!tmdbSettings.useMoreLikeThis) {
            return meta.copy(moreLikeThis = emptyList(), moreLikeThisSource = null)
        }

        val tmdbItems = meta.moreLikeThis.ifEmpty {
            runCatching {
                TmdbMetadataService.fetchRelatedTitles(
                    meta = meta,
                    fallbackItemId = fallbackItemId,
                    language = tmdbSettings.language,
                )
            }.onFailure { error ->
                log.w { "Failed to load TMDB related titles: " + error.message }
            }.getOrDefault(emptyList())
        }
        return meta.copy(
            moreLikeThis = tmdbItems,
            moreLikeThisSource = MoreLikeThisSource.TMDB.takeIf { tmdbItems.isNotEmpty() },
        )
""",
    "TMDB related-title fallback",
)
patch(
    details_repository,
    """        ) || !tmdbSettings.enabled || !tmdbSettings.useMoreLikeThis || meta.moreLikeThisSource == null && meta.moreLikeThis.isNotEmpty()
""",
    """        ) || !tmdbSettings.enabled || !tmdbSettings.useMoreLikeThis || meta.moreLikeThis.isEmpty() || meta.moreLikeThisSource == null && meta.moreLikeThis.isNotEmpty()
""",
    "load related titles when metadata has none",
)
patch(
    details_repository,
    """            "series", "show", "tv", "tvshow" -> "series"
""",
    """            "series", "show", "tv", "tvshow", "anime", "animes" -> "series"
""",
    "anime detail type normalization",
)

# Keep the optional Trakt provider compatible with catalogs that use the "anime" type.
trakt_related = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/trakt/TraktRelatedRepository.kt"
patch(
    trakt_related,
    """            "series", "show", "tv", "tvshow" -> TraktRelatedType.SHOW
""",
    """            "series", "show", "tv", "tvshow", "anime", "animes" -> TraktRelatedType.SHOW
""",
    "Trakt anime show normalization",
)

# Fast regression tests for portrait catalog geometry and anime TV endpoint routing.
catalog_test = ROOT / "composeApp/src/commonTest/kotlin/com/nexvibe/app/features/catalog/CatalogPosterAspectRatioTest.kt"
catalog_test.parent.mkdir(parents=True, exist_ok=True)
if not catalog_test.exists():
    catalog_test.write_text('''package com.nexvibe.app.features.catalog

import com.nexvibe.app.features.home.PosterShape
import kotlin.test.Test
import kotlin.test.assertEquals

class CatalogPosterAspectRatioTest {
    @Test
    fun allCatalogTitleShapesUsePortraitPosters() {
        assertEquals(0.68f, PosterShape.Poster.catalogAspectRatio())
        assertEquals(0.68f, PosterShape.Square.catalogAspectRatio())
        assertEquals(0.68f, PosterShape.Landscape.catalogAspectRatio())
    }
}
''')

anime_test = ROOT / "composeApp/src/commonTest/kotlin/com/nexvibe/app/features/tmdb/TmdbAnimeTypeTest.kt"
anime_test.parent.mkdir(parents=True, exist_ok=True)
if not anime_test.exists():
    anime_test.write_text('''package com.nexvibe.app.features.tmdb

import kotlin.test.Test
import kotlin.test.assertEquals

class TmdbAnimeTypeTest {
    @Test
    fun animeSeriesUseTelevisionMetadataEndpoints() {
        assertEquals("tv", normalizeMetaType("anime"))
        assertEquals("tv", normalizeMetaType("animes"))
        assertEquals("tv", normalizeMetaType("series"))
        assertEquals("movie", normalizeMetaType("movie"))
    }
}
''')

print("Poster/related overlay applied: portrait title cards, anime TV routing, TMDB similar fallback, and provider fallback.")
