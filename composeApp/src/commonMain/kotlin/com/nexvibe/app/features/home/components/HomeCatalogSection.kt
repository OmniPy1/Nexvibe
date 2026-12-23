package com.nexvibe.app.features.home.components

import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.Dp
import coil3.SingletonImageLoader
import coil3.compose.LocalPlatformContext
import coil3.request.CachePolicy
import coil3.request.ImageRequest
import com.nexvibe.app.core.poster.CustomPosterFallbackInterceptor
import com.nexvibe.app.core.ui.NuvioShelfSection
import com.nexvibe.app.core.ui.NuvioViewAllPillSize
import com.nexvibe.app.core.ui.rememberPosterCardStyleUiState
import com.nexvibe.app.features.home.HomeCatalogSection
import com.nexvibe.app.features.home.MetaPreview
import com.nexvibe.app.features.home.stableKey
import com.nexvibe.app.features.watching.application.WatchingState
import kotlinx.coroutines.delay
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

@Composable
fun HomeCatalogRowSection(
    section: HomeCatalogSection,
    modifier: Modifier = Modifier,
    entries: List<MetaPreview> = section.items,
    watchedKeys: Set<String> = emptySet(),
    fullyWatchedSeriesKeys: Set<String> = emptySet(),
    sectionPadding: Dp? = null,
    onViewAllClick: (() -> Unit)? = null,
    onPosterClick: ((MetaPreview) -> Unit)? = null,
    onPosterLongClick: ((MetaPreview) -> Unit)? = null,
) {
    if (sectionPadding != null) {
        HomeCatalogRowSectionContent(
            section = section,
            entries = entries,
            watchedKeys = watchedKeys,
            fullyWatchedSeriesKeys = fullyWatchedSeriesKeys,
            modifier = modifier.fillMaxWidth(),
            sectionPadding = sectionPadding,
            onViewAllClick = onViewAllClick,
            onPosterClick = onPosterClick,
            onPosterLongClick = onPosterLongClick,
        )
    } else {
        BoxWithConstraints(modifier = modifier.fillMaxWidth()) {
            HomeCatalogRowSectionContent(
                section = section,
                entries = entries,
                watchedKeys = watchedKeys,
                fullyWatchedSeriesKeys = fullyWatchedSeriesKeys,
                modifier = Modifier.fillMaxWidth(),
                sectionPadding = homeSectionHorizontalPaddingForWidth(maxWidth.value),
                onViewAllClick = onViewAllClick,
                onPosterClick = onPosterClick,
                onPosterLongClick = onPosterLongClick,
            )
        }
    }
}

@Composable
private fun HomeCatalogRowSectionContent(
    section: HomeCatalogSection,
    entries: List<MetaPreview>,
    watchedKeys: Set<String>,
    fullyWatchedSeriesKeys: Set<String>,
    modifier: Modifier,
    sectionPadding: Dp,
    onViewAllClick: (() -> Unit)?,
    onPosterClick: ((MetaPreview) -> Unit)?,
    onPosterLongClick: ((MetaPreview) -> Unit)?,
) {
    val posterCardStyle = rememberPosterCardStyleUiState()
    val platformContext = LocalPlatformContext.current
    val imageLoader = remember(platformContext) { SingletonImageLoader.get(platformContext) }

    // Warm only the next few off-screen posters. Requests go to disk cache, not
    // memory, and a shared queue prevents every home row from bursting at once.
    LaunchedEffect(section.key, entries, imageLoader) {
        HomeArtworkPrefetcher.prefetch(platformContext, imageLoader, entries)
    }

    NuvioShelfSection(
        title = section.title,
        entries = entries,
        modifier = modifier,
        headerHorizontalPadding = sectionPadding,
        rowContentPadding = PaddingValues(horizontal = sectionPadding),
        onViewAllClick = onViewAllClick,
        viewAllPillSize = NuvioViewAllPillSize.Compact,
        key = { item -> item.stableKey() },
    ) { item ->
        HomePosterCard(
            item = item,
            useLandscapeBackdropMode = posterCardStyle.catalogLandscapeModeEnabled,
            isWatched = WatchingState.isPosterWatched(
                watchedKeys = watchedKeys,
                item = item,
                fullyWatchedSeriesKeys = fullyWatchedSeriesKeys,
            ),
            onClick = onPosterClick?.let { { it(item) } },
            onLongClick = onPosterLongClick?.let { { it(item) } },
        )
    }
}

private object HomeArtworkPrefetcher {
    private const val PREFETCH_START_INDEX = 3
    private const val PREFETCH_COUNT = 3
    private const val QUEUE_SPACING_MS = 35L
    private const val MAX_REMEMBERED_KEYS = 384

    private val queueMutex = Mutex()
    private val prefetchedKeys = LinkedHashSet<String>()

    suspend fun prefetch(
        context: coil3.PlatformContext,
        imageLoader: coil3.ImageLoader,
        entries: List<MetaPreview>,
    ) = queueMutex.withLock {
        entries.drop(PREFETCH_START_INDEX).take(PREFETCH_COUNT).forEach { item ->
            val poster = item.poster?.trim()?.takeIf { it.isNotEmpty() } ?: return@forEach
            if (!prefetchedKeys.add(poster)) return@forEach

            if (prefetchedKeys.size > MAX_REMEMBERED_KEYS) {
                prefetchedKeys.remove(prefetchedKeys.first())
            }

            val request = ImageRequest.Builder(context)
                .data(poster)
                .diskCachePolicy(CachePolicy.ENABLED)
                .networkCachePolicy(CachePolicy.ENABLED)
                .memoryCachePolicy(CachePolicy.DISABLED)
                .apply {
                    val fallback = item.rawPosterUrl?.trim()
                        ?.takeIf { it.isNotEmpty() && it != poster }
                    if (fallback != null) {
                        memoryCacheKeyExtras(
                            mapOf(CustomPosterFallbackInterceptor.FALLBACK_URL_KEY to fallback),
                        )
                    }
                }
                .build()

            imageLoader.enqueue(request)
            delay(QUEUE_SPACING_MS)
        }
    }
}
