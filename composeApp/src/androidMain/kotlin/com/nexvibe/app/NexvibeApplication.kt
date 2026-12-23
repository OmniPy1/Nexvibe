package com.nexvibe.app

import android.app.Application
import android.content.Context
import android.os.Build
import android.os.StatFs
import coil3.ImageLoader
import coil3.SingletonImageLoader
import coil3.disk.DiskCache
import coil3.gif.AnimatedImageDecoder
import coil3.gif.GifDecoder
import coil3.memory.MemoryCache
import coil3.network.cachecontrol.CacheControlCacheStrategy
import coil3.network.ktor3.KtorNetworkFetcherFactory
import coil3.request.CachePolicy
import coil3.request.crossfade
import coil3.svg.SvgDecoder
import com.nexvibe.app.core.network.NetworkErrorInterceptor
import com.nexvibe.app.core.poster.CustomPosterFallbackInterceptor
import com.nexvibe.app.features.servers.plex.PlexArtworkInterceptor
import com.nexvibe.app.features.servers.silo.SiloArtworkInterceptor
import io.ktor.client.HttpClient
import io.ktor.client.engine.okhttp.OkHttp
import okio.Path.Companion.toOkioPath

/**
 * Creates the shared Coil loader before the first Compose image request and gives
 * artwork a bounded disk cache plus a memory cache sized to this app's heap.
 */
class NexvibeApplication : Application(), SingletonImageLoader.Factory {

    override fun newImageLoader(context: Context): ImageLoader {
        val artworkCacheBytes = artworkDiskCacheLimit(context)

        return ImageLoader.Builder(context)
            .crossfade(true)
            .memoryCache {
                MemoryCache.Builder()
                    // Scale to the app's available heap, not the phone's advertised RAM.
                    .maxSizePercent(context, MEMORY_CACHE_HEAP_FRACTION)
                    .build()
            }
            .diskCache {
                DiskCache.Builder()
                    .directory(context.cacheDir.resolve(ARTWORK_CACHE_DIRECTORY).toOkioPath())
                    .maxSizeBytes(artworkCacheBytes)
                    .build()
            }
            .diskCachePolicy(CachePolicy.ENABLED)
            .memoryCachePolicy(CachePolicy.ENABLED)
            .components {
                add(CustomPosterFallbackInterceptor())
                add(PlexArtworkInterceptor())
                add(SiloArtworkInterceptor())
                add(SvgDecoder.Factory())
                add(
                    KtorNetworkFetcherFactory(
                        httpClient = {
                            HttpClient(OkHttp) {
                                engine {
                                    addInterceptor(NetworkErrorInterceptor())
                                }
                            }
                        },
                        cacheStrategy = { CacheControlCacheStrategy() },
                    ),
                )
                if (Build.VERSION.SDK_INT >= 28) {
                    add(AnimatedImageDecoder.Factory())
                } else {
                    add(GifDecoder.Factory())
                }
            }
            .build()
    }

    private fun artworkDiskCacheLimit(context: Context): Long {
        val availableBytes = runCatching {
            StatFs(context.cacheDir.absolutePath).availableBytes
        }.getOrDefault(DEFAULT_CACHE_BYTES)

        // Keep at least 1 GiB free for Android and the rest of the app. The cache
        // is LRU-managed and shrinks automatically on devices with less free space.
        val spaceAfterReserve = (availableBytes - RESERVED_FREE_BYTES).coerceAtLeast(MIN_CACHE_BYTES)
        return minOf(MAX_CACHE_BYTES, spaceAfterReserve)
    }

    private companion object {
        const val ARTWORK_CACHE_DIRECTORY = "nexvibe_artwork"
        const val MEMORY_CACHE_HEAP_FRACTION = 0.18
        const val MIN_CACHE_BYTES = 128L * 1024L * 1024L
        const val DEFAULT_CACHE_BYTES = 512L * 1024L * 1024L
        const val RESERVED_FREE_BYTES = 1024L * 1024L * 1024L
        const val MAX_CACHE_BYTES = 3L * 1024L * 1024L * 1024L
    }
}
