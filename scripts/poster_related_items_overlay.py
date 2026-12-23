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



# ─── Portrait detail hero, actor poster profiles, and reliable recommendations ───

# The detail-page hero used a landscape backdrop and a shorter mobile viewport.
# On phones it now uses the title's real portrait poster with a 2:3 frame; the
# same clipped bounds contain the autoplay trailer, which uses Media3 ZOOM.
detail_hero = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailHero.kt"
patch(
    detail_hero,
    "                    val imageUrl = meta.background ?: meta.poster\n",
    """                    val imageUrl = if (isTablet) {
                        meta.background?.takeIf { it.isNotBlank() } ?: meta.poster
                    } else {
                        meta.poster?.takeIf { it.isNotBlank() } ?: meta.background
                    }
""",
    "phone detail hero portrait artwork",
)
patch(
    detail_hero,
    """private fun detailHeroHeight(maxWidth: Dp, isTablet: Boolean): Dp =
    if (!isTablet) {
        (maxWidth * 1.33f).coerceIn(420.dp, 760.dp)
    } else {
""",
    """private fun detailHeroHeight(maxWidth: Dp, isTablet: Boolean): Dp =
    if (!isTablet) {
        // Match the 0.68 portrait poster ratio used by movie and series cards.
        (maxWidth * (1f / 0.68f)).coerceIn(460.dp, 800.dp)
    } else {
""",
    "phone detail hero exact poster ratio",
)

# Person profile images are a real poster surface, not a 140dp circular avatar.
person_screen = "composeApp/src/commonMain/kotlin/com/nuvio/app/features/details/PersonDetailScreen.kt"
patch(
    person_screen,
    "import androidx.compose.foundation.layout.Arrangement\n",
    "import androidx.compose.foundation.layout.Arrangement\nimport androidx.compose.foundation.layout.aspectRatio\n",
    "person poster aspect ratio import",
)
patch(
    person_screen,
    "    val avatarSize = lerp(140.dp, 72.dp, collapseProgress)\n",
    "    val posterWidth = lerp(232.dp, 156.dp, collapseProgress)\n",
    "person hero poster width",
)
patch(
    person_screen,
    """                .then(avatarSharedElementModifier)
                .size(avatarSize)
                .clip(CircleShape)
                .background(MaterialTheme.colorScheme.surfaceVariant),
""",
    """                .then(avatarSharedElementModifier)
                .width(posterWidth)
                .aspectRatio(0.68f)
                .clip(RoundedCornerShape(22.dp))
                .border(
                    1.dp,
                    MaterialTheme.colorScheme.outline.copy(alpha = 0.40f),
                    RoundedCornerShape(22.dp),
                )
                .background(MaterialTheme.colorScheme.surfaceVariant),
""",
    "person hero full poster frame",
)
patch(
    person_screen,
    """                                .then(avatarSharedElementModifier)
                                .size(140.dp)
                                .skeleton(CircleShape),
""",
    """                                .then(avatarSharedElementModifier)
                                .width(232.dp)
                                .aspectRatio(0.68f)
                                .clip(RoundedCornerShape(22.dp))
                                .skeleton(RoundedCornerShape(22.dp)),
""",
    "person loading poster frame",
)

# The wide-layout identity sidebar and its skeleton must use the same image frame.
patch(
    person_screen,
    """        Box(
            modifier = Modifier.size(162.dp),
            contentAlignment = Alignment.Center,
        ) {
            Box(
                modifier = Modifier
                    .matchParentSize()
                    .clip(CircleShape)
                    .background(accentColor.copy(alpha = 0.14f)),
            )
            Box(
                modifier = Modifier
                    .then(avatarSharedElementModifier)
                    .size(148.dp)
                    .clip(CircleShape)
                    .border(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.40f), CircleShape)
                    .background(MaterialTheme.colorScheme.surfaceVariant),
""",
    """        Box(
            modifier = Modifier
                .width(220.dp)
                .aspectRatio(0.68f),
            contentAlignment = Alignment.Center,
        ) {
            Box(
                modifier = Modifier
                    .matchParentSize()
                    .clip(RoundedCornerShape(22.dp))
                    .background(accentColor.copy(alpha = 0.14f)),
            )
            Box(
                modifier = Modifier
                    .then(avatarSharedElementModifier)
                    .fillMaxSize()
                    .clip(RoundedCornerShape(22.dp))
                    .border(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.40f), RoundedCornerShape(22.dp))
                    .background(MaterialTheme.colorScheme.surfaceVariant),
""",
    "wide person identity poster frame",
)
patch(
    person_screen,
    """            Box(
                modifier = Modifier.size(162.dp),
                contentAlignment = Alignment.Center,
            ) {
                Box(
                    modifier = Modifier
                        .matchParentSize()
                        .clip(CircleShape)
                        .background(MaterialTheme.colorScheme.primary.copy(alpha = 0.14f)),
                )
                Box(
                    modifier = Modifier
                        .then(avatarSharedElementModifier)
                        .size(148.dp)
                        .border(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.40f), CircleShape)
                        .skeleton(CircleShape),
""",
    """            Box(
                modifier = Modifier
                    .width(220.dp)
                    .aspectRatio(0.68f),
                contentAlignment = Alignment.Center,
            ) {
                Box(
                    modifier = Modifier
                        .matchParentSize()
                        .clip(RoundedCornerShape(22.dp))
                        .background(MaterialTheme.colorScheme.primary.copy(alpha = 0.14f)),
                )
                Box(
                    modifier = Modifier
                        .then(avatarSharedElementModifier)
                        .fillMaxSize()
                        .clip(RoundedCornerShape(22.dp))
                        .border(1.dp, MaterialTheme.colorScheme.outline.copy(alpha = 0.40f), RoundedCornerShape(22.dp))
                        .skeleton(RoundedCornerShape(22.dp)),
""",
    "wide person loading poster frame",
)

# TMDB's supported portrait profile size is h632; w500 is not a profile size.
# Use that source size for the actor page and all cast/crew profile images.
tmdb_path = ROOT / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/tmdb/TmdbMetadataService.kt"
if not tmdb_path.is_file():
    raise SystemExit("Poster/related overlay: missing TmdbMetadataService.kt for profile image upgrade.")
tmdb_source = tmdb_path.read_text()
profile_replacements = (
    ('buildImageUrl(person.profilePath, "w500")', 'buildImageUrl(person.profilePath, "h632")'),
    ('buildImageUrl(creator.profilePath, "w500")', 'buildImageUrl(creator.profilePath, "h632")'),
    ('buildImageUrl(crew.profilePath, "w500")', 'buildImageUrl(crew.profilePath, "h632")'),
    ('buildImageUrl(castMember.profilePath, "w500")', 'buildImageUrl(castMember.profilePath, "h632")'),
)
changed_profile_images = 0
for old_url, new_url in profile_replacements:
    changed_profile_images += tmdb_source.count(old_url)
    tmdb_source = tmdb_source.replace(old_url, new_url)
if changed_profile_images < 2:
    raise SystemExit(
        "Poster/related overlay: expected actor and cast profile image URLs to upgrade, "
        f"found {changed_profile_images}."
    )
tmdb_path.write_text(tmdb_source)

# A custom catalog ID may not be an IMDb or TMDB ID. Resolve recommendations by
# title + release year as a second path, then fall back to TMDB's similar endpoint.
old_fetch_related = """    suspend fun fetchRelatedTitles(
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
"""
new_fetch_related = """    suspend fun fetchRelatedTitles(
        meta: MetaDetails,
        fallbackItemId: String,
        language: String,
    ): List<MetaPreview> {
        val mediaType = normalizeMetaType(meta.type)
        val normalizedLanguage = normalizeTmdbLanguage(language)
        val tmdbId = TmdbService.ensureTmdbId(
            videoId = meta.id,
            mediaType = mediaType,
            fallbackImdbId = meta.imdbId,
        ) ?: TmdbService.ensureTmdbId(
            videoId = fallbackItemId,
            mediaType = mediaType,
            fallbackImdbId = meta.imdbId,
        ) ?: searchTmdbIdByTitle(
            title = meta.name,
            mediaType = mediaType,
            releaseInfo = meta.releaseInfo,
            language = normalizedLanguage,
        ) ?: return emptyList()
        val numericId = tmdbId.toIntOrNull() ?: return emptyList()
        return fetchMoreLikeThis(
            tmdbId = numericId,
            mediaType = mediaType,
            language = normalizedLanguage,
        )
    }

    private suspend fun searchTmdbIdByTitle(
        title: String,
        mediaType: String,
        releaseInfo: String?,
        language: String,
    ): String? {
        val normalizedTitle = title.trim()
        if (normalizedTitle.isBlank()) return null
        val year = Regex("\\\\b(19|20)\\\\d{2}\\\\b")
            .find(releaseInfo.orEmpty())?.value
        val yearKey = if (mediaType == "tv") "first_air_date_year" else "year"
        val baseQuery = mapOf(
            "query" to normalizedTitle,
            "language" to language,
            "include_adult" to "false",
        )
        val withYear = if (year == null) baseQuery else baseQuery + (yearKey to year)
        val firstPage = fetch<TmdbDiscoverResponse>(
            endpoint = "search/$mediaType",
            query = withYear,
        )?.results.orEmpty()
        val firstMatch = selectRelatedTmdbSearchId(firstPage, normalizedTitle, year)
        if (firstMatch != null) return firstMatch.toString()

        if (year != null) {
            val broaderPage = fetch<TmdbDiscoverResponse>(
                endpoint = "search/$mediaType",
                query = baseQuery,
            )?.results.orEmpty()
            return selectRelatedTmdbSearchId(broaderPage, normalizedTitle, year)?.toString()
        }
        return null
    }
"""
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/tmdb/TmdbMetadataService.kt",
    old_fetch_related,
    new_fetch_related,
    "related-title ID lookup by title and year",
)

# Exact-title matching prevents a provider's custom ID from hiding the related rail.
# Prefer an exact title/year result, but accept close normalized title matches if a
# translation or subtitle differs between the catalog and TMDB.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/tmdb/TmdbMetadataService.kt",
    """internal fun normalizeMetaType(type: String): String =
    when (type.trim().lowercase()) {
        "series", "tv", "show", "tvshow", "anime", "animes" -> "tv"
        else -> "movie"
    }
""",
    """internal fun normalizeMetaType(type: String): String =
    when (type.trim().lowercase()) {
        "series", "tv", "show", "tvshow", "anime", "animes" -> "tv"
        else -> "movie"
    }

internal fun selectRelatedTmdbSearchId(
    results: List<TmdbDiscoverResult>,
    title: String,
    year: String?,
): Int? {
    fun normalize(value: String?): String = value.orEmpty()
        .trim()
        .lowercase()
        .filter(Char::isLetterOrDigit)

    val target = normalize(title)
    if (target.isBlank()) return null
    data class Candidate(
        val result: TmdbDiscoverResult,
        val exactTitle: Boolean,
        val titleScore: Int,
        val yearMatch: Boolean,
    )

    val candidates = results.mapNotNull { result ->
        if (result.id <= 0) return@mapNotNull null
        val titleVariants = listOf(
            result.title, result.name, result.originalTitle, result.originalName,
        ).map(::normalize).filter(String::isNotBlank)
        val exact = titleVariants.any { it == target }
        val close = titleVariants.any {
            it.length >= 4 && (it.startsWith(target) || target.startsWith(it) || it.contains(target) || target.contains(it))
        }
        if (!exact && !close) return@mapNotNull null
        val resultYear = (result.releaseDate ?: result.firstAirDate)?.take(4)
        Candidate(
            result = result,
            exactTitle = exact,
            titleScore = if (exact) 100 else 80,
            yearMatch = year != null && resultYear == year,
        )
    }

    return candidates
        .sortedWith(
            compareByDescending<Candidate> { it.yearMatch }
                .thenByDescending { it.exactTitle }
                .thenByDescending { it.titleScore }
                .thenByDescending { it.result.voteCount ?: 0 }
                .thenByDescending { it.result.voteAverage ?: 0.0 },
        )
        .firstOrNull()
        ?.result
        ?.id
}
""",
    "TMDB title-search match selector",
)

# Always keep More Like This in the configured section list. It should not disappear
# because an old saved layout had it disabled or the first metadata response is sparse.
meta_screen = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt"
patch(
    meta_screen,
    """                val hasMoreLikeThisSection = remember(meta) {
                    meta.moreLikeThis.isNotEmpty()
                }
""",
    """                val hasMoreLikeThisSection = remember(meta) {
                    meta.moreLikeThis.isNotEmpty() ||
                        meta.type.trim().lowercase() in setOf(
                            "movie", "film", "series", "show", "tv", "tvshow", "anime", "animes",
                        )
                }
""",
    "always expose supported related-title section",
)
patch(
    meta_screen,
    """    val enabledItems = settings.items.filter { it.enabled }
""",
    """    // Keep More Like This visible and put it after all other configured sections.
    val enabledItems = settings.items.filter {
        it.enabled && it.key != MetaScreenSectionKey.MORE_LIKE_THIS
    } + settings.items.filter { it.key == MetaScreenSectionKey.MORE_LIKE_THIS }
""",
    "keep related-title tab enabled and ordered last",
)
patch(
    meta_screen,
    """        val groupId = if (settings.tabLayout) section.tabGroupForRendering(settings.episodeCardStyle) else null
""",
    """        val groupId = if (
            settings.tabLayout && section.key != MetaScreenSectionKey.MORE_LIKE_THIS
        ) section.tabGroupForRendering(settings.episodeCardStyle) else null
""",
    "render related titles as a standalone final section",
)
patch(
    meta_screen,
    """            MetaScreenSectionKey.MORE_LIKE_THIS -> {
                if (hasMoreLikeThisSection) {
                    val sourceLabel = when (meta.moreLikeThisSource) {
                        MoreLikeThisSource.TMDB -> stringResource(Res.string.detail_more_like_this_powered_by_tmdb)
                        MoreLikeThisSource.TRAKT -> stringResource(Res.string.detail_more_like_this_powered_by_trakt)
                        MoreLikeThisSource.SIMKL -> stringResource(Res.string.detail_more_like_this_powered_by_simkl)
                        null -> null
                    }
                    DetailPosterRailSection(
                        title = stringResource(Res.string.details_more_like_this),
                        items = meta.moreLikeThis,
                        watchedKeys = watchedKeys,
                        fullyWatchedSeriesKeys = fullyWatchedSeriesKeys,
                        showHeader = showHeader,
                        horizontalScrollPadding = horizontalScrollPadding,
                        sourceLabel = sourceLabel,
                        onPosterClick = onOpenMeta,
                    )
                }
            }
""",
    """            MetaScreenSectionKey.MORE_LIKE_THIS -> {
                if (hasMoreLikeThisSection) {
                    if (meta.moreLikeThis.isEmpty()) {
                        Text(
                            text = "Looking for related movies and shows…",
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(horizontal = horizontalScrollPadding),
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    } else {
                        val sourceLabel = when (meta.moreLikeThisSource) {
                            MoreLikeThisSource.TMDB -> stringResource(Res.string.detail_more_like_this_powered_by_tmdb)
                            MoreLikeThisSource.TRAKT -> stringResource(Res.string.detail_more_like_this_powered_by_trakt)
                            MoreLikeThisSource.SIMKL -> stringResource(Res.string.detail_more_like_this_powered_by_simkl)
                            null -> null
                        }
                        DetailPosterRailSection(
                            title = stringResource(Res.string.details_more_like_this),
                            items = meta.moreLikeThis,
                            watchedKeys = watchedKeys,
                            fullyWatchedSeriesKeys = fullyWatchedSeriesKeys,
                            showHeader = showHeader,
                            horizontalScrollPadding = horizontalScrollPadding,
                            sourceLabel = sourceLabel,
                            onPosterClick = onOpenMeta,
                        )
                    }
                }
            }
""",
    "visible related-title loading state",
)

# A regression test for title/year disambiguation and anime TV routing.
related_test = ROOT / "composeApp/src/commonTest/kotlin/com/nexvibe/app/features/tmdb/TmdbRelatedSearchTest.kt"
related_test.parent.mkdir(parents=True, exist_ok=True)
related_test.write_text('''package com.nuvio.app.features.tmdb

import kotlin.test.Test
import kotlin.test.assertEquals

class TmdbRelatedSearchTest {
    @Test
    fun titleLookupPrefersTheMatchingReleaseYear() {
        val results = listOf(
            TmdbDiscoverResult(
                id = 10,
                title = "The Example",
                releaseDate = "1998-01-01",
                voteCount = 900,
            ),
            TmdbDiscoverResult(
                id = 20,
                title = "The Example",
                releaseDate = "2025-01-01",
                voteCount = 20,
            ),
        )
        assertEquals(20, selectRelatedTmdbSearchId(results, "The Example", "2025"))
    }

    @Test
    fun titleLookupMatchesOriginalTitles() {
        val results = listOf(
            TmdbDiscoverResult(
                id = 30,
                name = "A Localized Title",
                originalName = "Original Anime Name",
                firstAirDate = "2024-04-01",
            ),
        )
        assertEquals(30, selectRelatedTmdbSearchId(results, "Original Anime Name", "2024"))
    }

    @Test
    fun unrelatedSearchResultsAreRejected() {
        val results = listOf(
            TmdbDiscoverResult(id = 40, title = "An Unrelated Film", releaseDate = "2025-01-01"),
        )
        assertEquals(null, selectRelatedTmdbSearchId(results, "The Wanted Film", "2025"))
    }

    @Test
    fun animeSeriesUsesTelevisionSearch() {
        assertEquals("tv", normalizeMetaType("anime"))
        assertEquals("tv", normalizeMetaType("series"))
    }
}
''')

print("Portrait detail hero, poster-style actor profiles, and title-resolved related recommendations applied.")

print("Poster/related overlay applied: portrait title cards, anime TV routing, TMDB similar fallback, and provider fallback.")
