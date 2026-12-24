#!/usr/bin/env python3
from pathlib import Path
import sys
if len(sys.argv)!=2: raise SystemExit("usage: final_poster_cast_recommendations.py PROJECT_ROOT")
ROOT=Path(sys.argv[1]).resolve()
def patch(rel,old,new,label):
    p=ROOT/rel
    if not p.is_file(): raise SystemExit(f"Final poster/cast overlay: missing {rel}")
    s=p.read_text()
    if new in s and old not in s: return
    n=s.count(old)
    if n!=1: raise SystemExit(f"Final poster/cast overlay: {label}: expected one anchor in {rel}, found {n}")
    p.write_text(s.replace(old,new,1))

# Media3 ZOOM is the only scaler. Remove the second letterbox-sampling TextureView zoom.
player="composeApp/src/androidMain/kotlin/com/nexvibe/app/features/details/components/HeroTrailerPlayerSurface.android.kt"
patch(player,'    var aspect by remember { mutableStateOf(0f) }\n',"","remove secondary aspect state")
patch(player,'''            override fun onVideoSizeChanged(videoSize: VideoSize) {
                playerContainer?.setVideoSize(videoSize)
                if (videoSize.width > 0 && videoSize.height > 0) {
                    val ratio = videoSize.width * videoSize.pixelWidthHeightRatio / videoSize.height
                    if (ratio.isFinite() && ratio > 0f && kotlin.math.abs(aspect - ratio) > .005f) {
                        aspect = ratio
                    }
                }
            }
''','''            override fun onVideoSizeChanged(videoSize: VideoSize) {
                playerContainer?.setVideoSize(videoSize)
            }
''',"single Media3 aspect-ratio path")

patch(player,"    private var videoAspectRatio = 16f / 9f\n","","remove unused secondary video ratio")
patch(player,'''        videoAspectRatio = ratio
        zoom.setAspectRatio(ratio)
        updateTextureTransform()
''','''        zoom.setAspectRatio(ratio)
        updateTextureTransform()
''',"Media3 owns crop measurement")
player_source = (ROOT / player).read_text()
if "resizeMode = AspectRatioFrameLayout.RESIZE_MODE_ZOOM" not in player_source or "textureTransform.reset()" not in player_source:
    raise SystemExit("Final poster/cast overlay: expected single Media3 ZOOM crop path")


patch(player,'''    // Wait for Media3's portrait cover viewport before revealing the first frame.
    // RESIZE_MODE_ZOOM fills the poster bounds and center-crops excess sides without stretching.
    LaunchedEffect(aspect, hasRenderedFirstFrame, playerContainer) {
        if (!hasRenderedFirstFrame || aspect <= 0f) return@LaunchedEffect
''','''    // Wait for Media3's portrait cover viewport before revealing the first frame.
    // RESIZE_MODE_ZOOM fills the poster bounds and center-crops excess sides without stretching.
    LaunchedEffect(hasRenderedFirstFrame, playerContainer) {
        if (!hasRenderedFirstFrame) return@LaunchedEffect
''',"remove stale aspect dependency from first-frame reveal")

# Actor profile artwork becomes the same tall 2:3 poster geometry as movie cards.
person="composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/PersonDetailScreen.kt"
patch(person,"Portrait(art,personName,shared,Modifier.width(180.dp))","Portrait(art,personName,shared,Modifier.width(220.dp))","wide actor poster width")
patch(person,"Portrait(art,personName,shared,Modifier.width(138.dp))","Portrait(art,personName,shared,Modifier.width(160.dp))","phone actor poster width")
patch(person,"Box(modifier.aspectRatio(.82f).then(shared).clip(RoundedCornerShape(28.dp))",
            "Box(modifier.aspectRatio(2f/3f).then(shared).clip(RoundedCornerShape(24.dp))","actor poster ratio")

# Ask TMDB for the high-resolution h632 profile source, not a small square thumbnail.
cast="composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/CastAddons.kt"
patch(cast,'''private fun String.pathImage() = if (startsWith("/") && !startsWith("//")) "https://image.tmdb.org/t/p/w500$this"
    else if (startsWith("//")) "https:$this" else this
''','''private fun String.pathImage(size: String = "w500") = if (startsWith("/") && !startsWith("//")) "https://image.tmdb.org/t/p/$size$this"
    else if (startsWith("//")) "https:$this" else this

private fun String.profileImage(): String {
    val image = pathImage("h632")
    return if (image.contains("image.tmdb.org/t/p/")) {
        image.replace(Regex("/t/p/(?:w[0-9]+|h[0-9]+)/"), "/t/p/h632/")
    } else image
}
''',"cast profile URL size helper")
patch(cast,'''    val portrait = str("profile_path","profilePath","profile","photo","avatar","image","portrait")?.pathImage()
        ?: obj("image").str("original","large","medium","url") ?: obj("primaryImage").str("url")
''','''    val portrait = str("profile_path","profilePath")?.profileImage()
        ?: str("profile","photo","avatar","image","portrait")?.pathImage()
        ?: obj("image").str("original","large","medium","url") ?: obj("primaryImage").str("url")
''',"prefer high-res TMDB profile_path")
patch("composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/CastMerge.kt",
'''        listOf("/original/", "/large/", "/w780/", "/w500/", "m.media-amazon.com").any(path::contains) -> 18
''','''        listOf("/original/", "/h632/").any(path::contains) -> 22
        listOf("/large/", "/w780/", "/w500/", "m.media-amazon.com").any(path::contains) -> 18
''',"prefer h632 image during cast-source merge")
patch("composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsParser.kt",
'''                                            "https://image.tmdb.org/t/p/w185$path"
''','''                                            "https://image.tmdb.org/t/p/h632$path"
''',"high-resolution parsed cast photo")

patch("composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsParser.kt",
'''                                        path.startsWith("https://") -> path
                                        path.startsWith("//") -> "https:$path"
''','''                                        path.startsWith("https://") && path.contains("image.tmdb.org/t/p/") ->
                                            path.replace(Regex("/t/p/(?:w[0-9]+|h[0-9]+)/"), "/t/p/h632/")
                                        path.startsWith("//") && path.contains("image.tmdb.org/t/p/") ->
                                            ("https:$path").replace(Regex("/t/p/(?:w[0-9]+|h[0-9]+)/"), "/t/p/h632/")
                                        path.startsWith("https://") -> path
                                        path.startsWith("//") -> "https:$path"
''',"upgrade full TMDB cast profile URLs")

tmdb=ROOT/"composeApp/src/commonMain/kotlin/com/nexvibe/app/features/tmdb/TmdbMetadataService.kt"
if not tmdb.is_file(): raise SystemExit("Final poster/cast overlay: missing TmdbMetadataService.kt")
s=tmdb.read_text()
pairs=(('buildImageUrl(person.profilePath, "w500")','buildImageUrl(person.profilePath, "h632")'),
       ('buildImageUrl(creator.profilePath, "w500")','buildImageUrl(creator.profilePath, "h632")'),
       ('buildImageUrl(crew.profilePath, "w500")','buildImageUrl(crew.profilePath, "h632")'),
       ('buildImageUrl(castMember.profilePath, "w500")','buildImageUrl(castMember.profilePath, "h632")'))
count=0
for old,new in pairs: count+=s.count(old); s=s.replace(old,new)
if count<2 and "buildImageUrl(person.profilePath, \"h632\")" not in s:
    raise SystemExit(f"Final poster/cast overlay: only upgraded {count} metadata profile mappings")
tmdb.write_text(s)

# Related titles stay enabled as a standalone final section even with grouped tabs.
meta="composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt"
patch(meta,'''    // Keep More Like This visible and put it after all other configured sections.
    val enabledItems = settings.items.filter {
        it.enabled || it.key == MetaScreenSectionKey.MORE_LIKE_THIS
    }
''','''    val enabledItems = settings.items.filter {
        it.enabled && it.key != MetaScreenSectionKey.MORE_LIKE_THIS
    } + settings.items.filter { it.key == MetaScreenSectionKey.MORE_LIKE_THIS }
''',"force Related section enabled and order last")

player_source = (ROOT / player).read_text()
if "var aspect by remember" in player_source or "kotlin.math.abs(aspect" in player_source:
    raise SystemExit("Final poster/cast overlay: duplicate player aspect state remains")


# Final integration pass: recommendations must terminate, detail cast must be poster-shaped,
# and the theme switch must retain the same Compose content subtree.
def patch_many(rel, old, new, expected, label):
    path = ROOT / rel
    if not path.is_file():
        raise SystemExit(f"Final integration overlay: missing {rel}")
    source = path.read_text()
    if source.count(new) >= expected and old not in source:
        return
    count = source.count(old)
    if count != expected:
        raise SystemExit(f"Final integration overlay: {label}: expected {expected} anchors, found {count}")
    path.write_text(source.replace(old, new))

# Recommendations: use the real metadata enrichment state for the loading label.
meta_screen = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt"
patch(meta_screen,
'''                                        meta = meta,
                                        isTablet = isTablet,
''',
'''                                        meta = meta,
                                        isRelatedLoading = uiState.isLoading,
                                        isTablet = isTablet,
''',
"pass recommendation loading state to detail sections")
patch_many(
    meta_screen,
'''    ratingOrder: List<String>,
    meta: MetaDetails,
    isTablet: Boolean,
''',
'''    ratingOrder: List<String>,
    meta: MetaDetails,
    isRelatedLoading: Boolean,
    isTablet: Boolean,
''',
2,
"related loading state in section renderers",
)
patch(meta_screen,
'''                    ratingOrder = ratingOrder,
                    meta = meta,
                    isTablet = isTablet,
''',
'''                    ratingOrder = ratingOrder,
                    meta = meta,
                    isRelatedLoading = isRelatedLoading,
                    isTablet = isTablet,
''',
"forward recommendation loading state")
patch(meta_screen,
'''                    if (meta.moreLikeThis.isEmpty()) {
                        Text(
                            text = "Looking for related movies and shows…",
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(horizontal = horizontalScrollPadding),
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    } else {
''',
'''                    if (meta.moreLikeThis.isEmpty()) {
                        Text(
                            text = if (isRelatedLoading) {
                                "Finding related titles…"
                            } else {
                                "No related titles are available. Check your TMDB, Trakt, or Simkl recommendation settings."
                            },
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(horizontal = horizontalScrollPadding),
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                        )
                    } else {
''',
"stop displaying an infinite loading message after provider completion")

# Bound all recommendation lookups and preserve coroutine cancellation.
repository = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsRepository.kt"
patch(repository,
'''    private const val TMDB_ENRICH_TIMEOUT_MS = 15_000L
    private const val MDBLIST_ENRICH_TIMEOUT_MS = 5_000L
''',
'''    private const val TMDB_ENRICH_TIMEOUT_MS = 15_000L
    private const val MDBLIST_ENRICH_TIMEOUT_MS = 5_000L
    private const val RELATED_PROVIDER_TIMEOUT_MS = 4_000L
    private const val RELATED_TOTAL_TIMEOUT_MS = 12_000L
''',
"recommendation timeout constants")
patch(repository,
'''        val enrichedMeta = optionalDetails {
            applyMoreLikeThisSource(
                meta = mdbListEnrichedMeta,
                fallbackItemId = fallbackItemId,
                fallbackItemType = fallbackItemType,
            )
        } ?: mdbListEnrichedMeta
''',
'''        val enrichedMeta = optionalDetails {
            withTimeoutOrNull(RELATED_TOTAL_TIMEOUT_MS) {
                applyMoreLikeThisSource(
                    meta = mdbListEnrichedMeta,
                    fallbackItemId = fallbackItemId,
                    fallbackItemType = fallbackItemType,
                )
            }
        } ?: mdbListEnrichedMeta
''',
"bound total recommendation resolution")

def replace_provider_call(rel, section_marker, new_block, label):
    path = ROOT / rel
    if not path.is_file():
        raise SystemExit(f"Final integration overlay: missing {rel}")
    source = path.read_text()
    section = source.find(section_marker)
    if section < 0:
        raise SystemExit(f"Final integration overlay: missing {label} section")
    begin = source.find("            val items = runCatching {", section)
    if begin < 0:
        if new_block.strip() in source[section:]:
            return
        raise SystemExit(f"Final integration overlay: missing {label} call")
    end_marker = "            }.getOrDefault(emptyList())"
    end = source.find(end_marker, begin)
    if end < 0:
        raise SystemExit(f"Final integration overlay: incomplete {label} call")
    end += len(end_marker)
    source = source[:begin] + new_block + source[end:]
    path.write_text(source)

replace_provider_call(
    repository,
    "        // Simkl source",
'''            val items = try {
                withTimeoutOrNull(RELATED_PROVIDER_TIMEOUT_MS) {
                    com.nexvibe.app.features.simkl.SimklRelatedRepository.getRelated(
                        meta = meta,
                        fallbackItemId = fallbackItemId,
                        fallbackItemType = fallbackItemType,
                    )
                }.orEmpty()
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                log.w { "Failed to load Simkl related titles: " + error.message }
                emptyList()
            }''',
    "Simkl recommendation",
)
replace_provider_call(
    repository,
    "        // Trakt source",
'''            val items = try {
                withTimeoutOrNull(RELATED_PROVIDER_TIMEOUT_MS) {
                    TraktRelatedRepository.getRelated(
                        meta = meta,
                        fallbackItemId = fallbackItemId,
                        fallbackItemType = fallbackItemType,
                    )
                }.orEmpty()
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                log.w { "Failed to load Trakt related titles: " + error.message }
                emptyList()
            }''',
    "Trakt recommendation",
)
patch(repository,
'''        val tmdbItems = meta.moreLikeThis.ifEmpty {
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
''',
'''        val tmdbItems = meta.moreLikeThis.ifEmpty {
            try {
                withTimeoutOrNull(RELATED_PROVIDER_TIMEOUT_MS + 3_000L) {
                    TmdbMetadataService.fetchRelatedTitles(
                        meta = meta,
                        fallbackItemId = fallbackItemId,
                        language = tmdbSettings.language,
                    )
                }.orEmpty()
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (error: Exception) {
                log.w { "Failed to load TMDB related titles: " + error.message }
                emptyList()
            }
        }
''',
"bounded cancellation-safe TMDB recommendation fetch")

# Re-run enrichment when Simkl is the selected and authenticated recommendation provider.
# The prior predicate only considered Trakt/TMDB, so Simkl could be skipped when TMDB was enabled.
patch(repository,
'''        return shouldUseTraktMoreLikeThis(
            isAuthenticated = isTraktAuthenticated,
            source = trackingSettings.moreLikeThisSource,
        ) || !tmdbSettings.enabled || !tmdbSettings.useMoreLikeThis || meta.moreLikeThis.isEmpty() || meta.moreLikeThisSource == null && meta.moreLikeThis.isNotEmpty()
''',
'''        return shouldUseSimklMoreLikeThis(trackingSettings.moreLikeThisSource) &&
            supportsMoreLikeThis(meta, meta.type) ||
            shouldUseTraktMoreLikeThis(
                isAuthenticated = isTraktAuthenticated,
                source = trackingSettings.moreLikeThisSource,
            ) || !tmdbSettings.enabled || !tmdbSettings.useMoreLikeThis || meta.moreLikeThis.isEmpty() || meta.moreLikeThisSource == null && meta.moreLikeThis.isNotEmpty()
''',
"Simkl recommendation enrichment trigger")

# Cast carousel: use real tall portrait cards rather than small circular avatars.
cast = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailCastSection.kt"
patch(cast,
'''                    Box(Modifier.size(sizing.avatarSize).skeleton(CircleShape))
''',
'''                    Box(
                        Modifier.width(sizing.portraitWidth)
                            .aspectRatio(CAST_PORTRAIT_ASPECT_RATIO)
                            .skeleton(RoundedCornerShape(16.dp)),
                    )
''',
"poster-shaped cast loading placeholder")
patch(cast,
'''                .size(sizing.avatarSize)
                .clip(CircleShape)
                .background(
                    color = MaterialTheme.colorScheme.surfaceVariant,
                    shape = CircleShape,
                )
                .nuvioCardDepth(
                    shape = CircleShape,
                    surface = NuvioCardDepthSurface.Cast,
                ),
''',
'''                .width(sizing.portraitWidth)
                .aspectRatio(CAST_PORTRAIT_ASPECT_RATIO)
                .clip(RoundedCornerShape(16.dp))
                .background(
                    color = MaterialTheme.colorScheme.surfaceVariant,
                    shape = RoundedCornerShape(16.dp),
                )
                .nuvioCardDepth(
                    shape = RoundedCornerShape(16.dp),
                    surface = NuvioCardDepthSurface.Cast,
                ),
''',
"poster-shaped cast portrait container")
patch(cast,
'''private data class CastSectionSizing(
    val avatarSize: androidx.compose.ui.unit.Dp,
''',
'''private const val CAST_PORTRAIT_ASPECT_RATIO = 2f / 3f

private data class CastSectionSizing(
    val portraitWidth: androidx.compose.ui.unit.Dp,
''',
"cast poster geometry definition")
for old, new, label in [
('''        maxWidthDp >= 1200f -> CastSectionSizing(
            avatarSize = 100.dp,
            itemWidth = 128.dp,
            avatarGap = 20.dp,
''',
'''        maxWidthDp >= 1200f -> CastSectionSizing(
            portraitWidth = 160.dp,
            itemWidth = 172.dp,
            avatarGap = 20.dp,
''', "wide cast poster dimensions"),
('''        maxWidthDp >= 840f -> CastSectionSizing(
            avatarSize = 90.dp,
            itemWidth = 118.dp,
            avatarGap = 18.dp,
''',
'''        maxWidthDp >= 840f -> CastSectionSizing(
            portraitWidth = 146.dp,
            itemWidth = 158.dp,
            avatarGap = 18.dp,
''', "large cast poster dimensions"),
('''        maxWidthDp >= 600f -> CastSectionSizing(
            avatarSize = 85.dp,
            itemWidth = 114.dp,
            avatarGap = 16.dp,
''',
'''        maxWidthDp >= 600f -> CastSectionSizing(
            portraitWidth = 132.dp,
            itemWidth = 144.dp,
            avatarGap = 16.dp,
''', "medium cast poster dimensions"),
('''        else -> CastSectionSizing(
            avatarSize = 80.dp,
            itemWidth = 106.dp,
            avatarGap = 16.dp,
''',
'''        else -> CastSectionSizing(
            portraitWidth = 120.dp,
            itemWidth = 132.dp,
            avatarGap = 14.dp,
''', "phone cast poster dimensions"),
]:
    patch(cast, old, new, label)
patch(cast,
'''import androidx.compose.foundation.layout.Arrangement
''',
'''import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.aspectRatio
''',
"cast portrait aspect ratio import")
patch(cast,
'''import androidx.compose.foundation.shape.CircleShape
''',
'''import androidx.compose.foundation.shape.RoundedCornerShape
''',
"cast poster corner shape import")

# The profile detail portrait already has the correct 2:3 shape; keep it aligned with carousel.

# Liquid Glass: keep one identical content root across every theme.
# Conditional root wrappers dispose remember state, navigation-local state, and player UI.
theme = "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/Theme.kt"
patch(theme,
'''        MaterialTheme(colorScheme = colorScheme, typography = NuvioTypography) {
            if (useGlass) {
                Box(Modifier.fillMaxSize().background(colorScheme.background)) {
                    LiquidGlassBackdrop(liquidGlassPreferences)
                    SkeletonAnimationProvider(content = content)
                }
            } else {
                SkeletonAnimationProvider(content = content)
            }
        }
''',
'''        MaterialTheme(colorScheme = colorScheme, typography = NuvioTypography) {
            // The same Box and SkeletonAnimationProvider remain mounted in every theme.
            // Liquid Glass changes only the backdrop layer, never the navigation/content root.
            Box(
                Modifier.fillMaxSize().background(
                    if (useGlass) colorScheme.background else Color.Transparent,
                ),
            ) {
                if (useGlass) {
                    LiquidGlassBackdrop(liquidGlassPreferences, Modifier.fillMaxSize())
                }
                SkeletonAnimationProvider(content = content)
            }
        }
''',
"stable Liquid Glass root content composition")


# Do not synchronously write the theme preference on the UI thread during the transition.
storage = "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/settings/ThemeSettingsStorage.android.kt"
patch(storage,
'''    actual fun saveLiquidGlassPreferences(value: String) {
        // This preference changes the root theme. Commit before the UI transition so an
        // activity/process recreation cannot bring the app back in Classic mode.
        preferences
            ?.edit()
            ?.putString(ProfileScopedKey.of(liquidGlassPreferencesKey), value)
            ?.commit()
    }
''',
'''    actual fun saveLiquidGlassPreferences(value: String) {
        // apply() updates the in-memory preference immediately and persists asynchronously.
        // Theme changes must not block the UI thread on a synchronous disk write.
        preferences
            ?.edit()
            ?.putString(ProfileScopedKey.of(liquidGlassPreferencesKey), value)
            ?.apply()
    }
''',
"non-blocking Liquid Glass preference persistence")

print("Final poster, cast, recommendation and Liquid Glass stability repairs applied.")

print("Final poster, cast and related-section overlay applied.")


# Final recording-driven fixes:
# 1) Crop only detected, symmetric black bars baked into the decoded trailer frame.
# Media3 ZOOM remains the sole aspect-ratio scaler; the TextureView matrix applies
# only the residual crop required to remove encoded letterbox/pillarbox bands.
sampler = ROOT / "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/trailer/LetterboxSampler.kt"
patch(
    "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/trailer/LetterboxSampler.kt",
    """        val yBand = PreviewFrame.activeBand(pixels, w, h) ?: return null
        for (y in 0 until h) for (x in 0 until w) rotated[x*h+y] = pixels[y*w+x]
        return (PreviewFrame.activeBand(rotated, h, w) ?: 0f) to yBand
""",
    """        // Use the detector's noise-tolerant, symmetric-edge test. A dark scene
        // at only one edge must not be mistaken for baked-in letterboxing.
        val yBand = LetterboxDetector.detectBar(pixels, w, h) ?: return null
        for (y in 0 until h) for (x in 0 until w) rotated[x*h+y] = pixels[y*w+x]
        val xBand = LetterboxDetector.detectBar(rotated, h, w) ?: 0f
        return xBand to yBand
""",
    "noise-tolerant embedded letterbox sampling",
)

player = "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/details/components/HeroTrailerPlayerSurface.android.kt"
patch(
    player,
    "import com.nexvibe.app.features.player.PlatformPlaybackDataSourceFactory\n",
    "import com.nexvibe.app.features.player.PlatformPlaybackDataSourceFactory\nimport com.nexvibe.app.features.trailer.LetterboxDetector\nimport com.nexvibe.app.features.trailer.LetterboxSampler\n",
    "letterbox sampler imports",
)
patch(
    player,
    "import kotlinx.coroutines.delay\n",
    "import kotlinx.coroutines.delay\nimport kotlinx.coroutines.withTimeoutOrNull\n",
    "bounded first-frame geometry wait import",
)
patch(
    player,
    """    // Wait for Media3's portrait cover viewport before revealing the first frame.
    // RESIZE_MODE_ZOOM fills the poster bounds and center-crops excess sides without stretching.
    LaunchedEffect(hasRenderedFirstFrame, playerContainer) {
        if (!hasRenderedFirstFrame) return@LaunchedEffect
        val view = playerContainer ?: return@LaunchedEffect
        if (!visible) {
            while (!view.geometryReady()) androidx.compose.runtime.withFrameNanos { }
        }
        view.reveal()
        androidx.compose.runtime.withFrameNanos { }
        visible = true
        latestOnReady.value()
    }
""",
    """    // Wait for a real, measurable video surface. Media3 ZOOM handles the
    // container/video aspect ratio; this short sample removes only black bars
    // encoded inside the video itself. The poster remains visible meanwhile.
    LaunchedEffect(hasRenderedFirstFrame, playerContainer) {
        if (!hasRenderedFirstFrame) return@LaunchedEffect
        val view = playerContainer ?: return@LaunchedEffect
        val geometryReady = withTimeoutOrNull(1_500L) {
            while (!view.geometryReady()) androidx.compose.runtime.withFrameNanos { }
            true
        } ?: false
        if (!geometryReady) {
            latestOnError.value()
            return@LaunchedEffect
        }

        val sampler = LetterboxSampler()
        try {
            var previous: Pair<Float, Float>? = null
            var stableSamples = 0
            for (sample in 0 until 8) {
                if (sample > 0) delay(60L)
                val bands = runCatching { sampler.previewBands(view.textureView) }.getOrNull() ?: continue
                val prior = previous
                stableSamples = if (
                    prior != null &&
                    kotlin.math.abs(bands.first - prior.first) <= 0.012f &&
                    kotlin.math.abs(bands.second - prior.second) <= 0.012f
                ) stableSamples + 1 else 1
                previous = bands
                if (stableSamples >= 3) {
                    view.setEmbeddedLetterboxBands(bands.first, bands.second)
                    break
                }
            }
        } finally {
            sampler.release()
        }
        view.reveal()
        androidx.compose.runtime.withFrameNanos { }
        visible = true
        latestOnReady.value()
    }
""",
    "first-frame geometry and embedded-bar crop",
)
patch(
    player,
    """    private val textureTransform = Matrix()
    private var attachedPlayer: ExoPlayer? = null
""",
    """    private val textureTransform = Matrix()
    private var embeddedXBand = 0f
    private var embeddedYBand = 0f
    private var attachedPlayer: ExoPlayer? = null
""",
    "single residual texture crop state",
)
patch(
    player,
    """    fun setVideoSize(videoSize: VideoSize) {
        if (videoSize.width <= 0 || videoSize.height <= 0) return
        val ratio = videoSize.width * videoSize.pixelWidthHeightRatio / videoSize.height
        if (!ratio.isFinite() || ratio <= 0f) return
        zoom.setAspectRatio(ratio)
        updateTextureTransform()
    }
""",
    """    fun setVideoSize(videoSize: VideoSize) {
        if (videoSize.width <= 0 || videoSize.height <= 0) return
        val ratio = videoSize.width * videoSize.pixelWidthHeightRatio / videoSize.height
        if (!ratio.isFinite() || ratio <= 0f) return
        zoom.setAspectRatio(ratio)
        updateTextureTransform()
    }

    fun setEmbeddedLetterboxBands(xBand: Float, yBand: Float) {
        embeddedXBand = xBand.coerceIn(0f, 0.20f)
        embeddedYBand = yBand.coerceIn(0f, 0.20f)
        updateTextureTransform()
    }
""",
    "apply residual embedded-bar crop only",
)
patch(
    player,
    """    private fun updateTextureTransform() {
        if (!revealed || textureView.width <= 0 || textureView.height <= 0) return
        // RESIZE_MODE_ZOOM performs the center crop inside the clipped poster viewport.
        // Reset stale texture matrices so the decoded frame is never stretched or double-zoomed.
        textureTransform.reset()
        textureView.setTransform(textureTransform)
    }
""",
    """    private fun updateTextureTransform() {
        if (!revealed || textureView.width <= 0 || textureView.height <= 0) return
        // Do not recalculate or repeat the aspect-ratio crop here. Media3's
        // RESIZE_MODE_ZOOM already owns that. Apply only the residual scale
        // needed to remove verified, symmetric bars baked into the source frame.
        val scaleX = LetterboxDetector.zoomFor(embeddedXBand)
        val scaleY = LetterboxDetector.zoomFor(embeddedYBand)
        textureTransform.setScale(
            scaleX,
            scaleY,
            textureView.width / 2f,
            textureView.height / 2f,
        )
        textureView.setTransform(textureTransform)
    }
""",
    "one authoritative aspect crop plus detected residual bars",
)

# 2) Preserve the full-height moving poster image; use shorter, lighter video
# fades so the trailer is not hidden by the static-artwork text treatment.
detailHero = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailHero.kt"
patch(
    detailHero,
    "import androidx.compose.animation.core.animateFloatAsState\n",
    "import androidx.compose.animation.core.animateFloatAsState\nimport androidx.compose.animation.core.animateDpAsState\n",
    "animate video-specific gradient dimensions",
)
patch(
    detailHero,
    """        val bottomGradientColor = heroGradientColor ?: MaterialTheme.colorScheme.background
""",
    """        val bottomGradientColor = heroGradientColor ?: MaterialTheme.colorScheme.background
        val trailerVisible = heroTrailerSourceUrl != null && heroTrailerReady
        val trailerTopShadeHeight by animateDpAsState(
            targetValue = if (trailerVisible) 72.dp else 114.dp,
            animationSpec = tween(220),
            label = "detail_hero_trailer_top_shade_height",
        )
        val trailerTopShadeAlpha by animateFloatAsState(
            targetValue = if (trailerVisible) 0.18f else 0.42f,
            animationSpec = tween(220),
            label = "detail_hero_trailer_top_shade_alpha",
        )
        val trailerBottomFadeHeight by animateDpAsState(
            targetValue = if (trailerVisible) {
                if (isTablet) 248.dp else 208.dp
            } else {
                if (isTablet) 360.dp else 320.dp
            },
            animationSpec = tween(260),
            label = "detail_hero_trailer_bottom_fade_height",
        )
""",
    "video-aware hero fade values",
)
patch(
    detailHero,
    """                Box(Modifier.fillMaxWidth().height(114.dp).align(Alignment.TopCenter)
                    .background(Brush.verticalGradient(listOf(Color.Black.copy(alpha = .42f), Color.Transparent))))
""",
    """                Box(
                    Modifier
                        .fillMaxWidth()
                        .height(trailerTopShadeHeight)
                        .align(Alignment.TopCenter)
                        .background(
                            Brush.verticalGradient(
                                listOf(Color.Black.copy(alpha = trailerTopShadeAlpha), Color.Transparent),
                            ),
                        ),
                )
""",
    "reduce dark top overlay while trailer is visible",
)
patch(
    detailHero,
    """                            .height(if (isTablet) 360.dp else 320.dp)
""",
    """                            .height(trailerBottomFadeHeight)
""",
    "shorter video bottom fade bounds",
)
patch(
    detailHero,
    """                                    colorStops = arrayOf(
                                        0.00f to Color.Transparent,
                                        0.16f to bottomGradientColor.copy(alpha = 0.04f),
                                        0.32f to bottomGradientColor.copy(alpha = 0.14f),
                                        0.50f to bottomGradientColor.copy(alpha = 0.34f),
                                        0.68f to bottomGradientColor.copy(alpha = 0.62f),
                                        0.84f to bottomGradientColor.copy(alpha = 0.84f),
                                        1.00f to bottomGradientColor,
                                    ),
""",
    """                                    colorStops = if (trailerVisible) {
                                        arrayOf(
                                            0.00f to Color.Transparent,
                                            0.28f to bottomGradientColor.copy(alpha = 0.02f),
                                            0.52f to bottomGradientColor.copy(alpha = 0.08f),
                                            0.72f to bottomGradientColor.copy(alpha = 0.24f),
                                            0.90f to bottomGradientColor.copy(alpha = 0.62f),
                                            1.00f to bottomGradientColor,
                                        )
                                    } else {
                                        arrayOf(
                                            0.00f to Color.Transparent,
                                            0.16f to bottomGradientColor.copy(alpha = 0.04f),
                                            0.32f to bottomGradientColor.copy(alpha = 0.14f),
                                            0.50f to bottomGradientColor.copy(alpha = 0.34f),
                                            0.68f to bottomGradientColor.copy(alpha = 0.62f),
                                            0.84f to bottomGradientColor.copy(alpha = 0.84f),
                                            1.00f to bottomGradientColor,
                                        )
                                    },
""",
    "lighter video-specific bottom fade stops",
)

# 3) Tighten poster-to-detail navigation timing. The old content delay (400ms)
# plus a 350ms content fade exceeded the 550ms transition, leaving both screens
# visibly layered. Also key the retained request so reusing a back-stack entry
# cannot accidentally preserve a stale null request.
motion = "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/PosterOpenMotion.kt"
patch(
    motion,
    """    const val DurationMillis = 550
    const val ContentDelayMillis = 400
""",
    """    const val DurationMillis = 550
    const val ContentDelayMillis = 230
    const val ContentRevealMillis = 180
    const val ArtworkFadeMillis = 260
    const val BackgroundFadeMillis = 300
""",
    "synchronize poster, background, and content transition timing",
)
patch(
    motion,
    """    fun artworkAlpha(elapsedMillis: Float): Float =
        1f - dissolve.transform((elapsedMillis / 260f).coerceIn(0f, 1f))

    fun backgroundAlpha(elapsedMillis: Float): Float =
        1f - backgroundDissolve.transform((elapsedMillis / 300f).coerceIn(0f, 1f))
""",
    """    fun artworkAlpha(elapsedMillis: Float): Float =
        1f - dissolve.transform((elapsedMillis / ArtworkFadeMillis).coerceIn(0f, 1f))

    fun backgroundAlpha(elapsedMillis: Float): Float =
        1f - backgroundDissolve.transform((elapsedMillis / BackgroundFadeMillis).coerceIn(0f, 1f))
""",
    "synchronize outgoing layer fades",
)
detailsReveal = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/DetailsContentReveal.kt"
patch(
    detailsReveal,
    "import com.nexvibe.app.supportsPosterNavigationMotion\n",
    "import com.nexvibe.app.supportsPosterNavigationMotion\nimport com.nexvibe.app.core.ui.PosterOpenMotion\n",
    "shared poster transition reveal timing import",
)
patch(
    detailsReveal,
    "opacity.animateTo(1f, tween(350, easing = CubicBezierEasing(0.5f, 0f, 0.14f, 1f)))",
    "opacity.animateTo(1f, tween(PosterOpenMotion.ContentRevealMillis, easing = CubicBezierEasing(0.5f, 0f, 0.14f, 1f)))",
    "finish detail content reveal within navigation transition",
)
navigation = "composeApp/src/commonMain/kotlin/com/nexvibe/app/navigation/PosterNavigationTransition.kt"
patch(
    navigation,
    "val openingRequest = remember { request?.takeIf { incoming } }",
    "val openingRequest = remember(request, incoming) { request?.takeIf { incoming } }",
    "refresh retained request when an existing route becomes incoming",
)

# Regression tests for the residual crop math and navigation timing.
previewTest = ROOT / "composeApp/src/commonTest/kotlin/com/nexvibe/app/features/trailer/LetterboxDetectorTest.kt"
testSource = previewTest.read_text()
if "residualCropMathDoesNotRepeatTheMedia3AspectCrop" not in testSource:
    testAnchor = """    private fun frame(color: (x: Int, y: Int) -> Int): IntArray =
"""
    if testSource.count(testAnchor) != 1:
        raise SystemExit("Final visual repair: LetterboxDetectorTest insertion anchor changed.")
    testSource = testSource.replace(
        testAnchor,
        """    @Test
    fun residualCropMathDoesNotRepeatTheMedia3AspectCrop() {
        val source = frame { x, y -> if (y < 15 || y >= height - 15) black else bright }
        val band = LetterboxDetector.detectBar(source, width, height)!!
        val residualScale = LetterboxDetector.zoomFor(band)
        assertEquals(1f / (1f - 2f * band), residualScale, 0.0001f)
        assertEquals(1f, LetterboxDetector.zoomFor(0f))
    }

""" + testAnchor,
        1,
    )
    previewTest.write_text(testSource)

navTest = ROOT / "composeApp/src/commonTest/kotlin/com/nexvibe/app/navigation/PosterOpenMotionTimingTest.kt"
navTest.parent.mkdir(parents=True, exist_ok=True)
navTest.write_text('''package com.nexvibe.app.navigation

import com.nexvibe.app.core.ui.PosterOpenMotion
import kotlin.test.Test
import kotlin.test.assertTrue

class PosterOpenMotionTimingTest {
    @Test
    fun incomingContentFinishesInsideTheNavigationTransition() {
        assertTrue(
            PosterOpenMotion.ContentDelayMillis + PosterOpenMotion.ContentRevealMillis <= PosterOpenMotion.DurationMillis,
        )
    }

    @Test
    fun outgoingLayersAreClearedBeforeIncomingContentFinishes() {
        val incomingContentComplete = PosterOpenMotion.ContentDelayMillis + PosterOpenMotion.ContentRevealMillis
        assertTrue(PosterOpenMotion.ArtworkFadeMillis <= incomingContentComplete)
        assertTrue(PosterOpenMotion.BackgroundFadeMillis <= incomingContentComplete)
    }
}
''')

# Verify all expected end-state invariants before the build script accepts the overlay.
playerSource = (ROOT / player).read_text()
heroSource = (ROOT / detailHero).read_text()
motionSource = (ROOT / motion).read_text()
navigationSource = (ROOT / navigation).read_text()
assert "RESIZE_MODE_ZOOM" in playerSource and "setEmbeddedLetterboxBands" in playerSource
assert "LetterboxDetector.zoomFor(embeddedXBand)" in playerSource
assert "trailerBottomFadeHeight" in heroSource and "if (trailerVisible)" in heroSource
assert "ContentRevealMillis" in motionSource and "remember(request, incoming)" in navigationSource
print("Recording-driven repair applied: content-aware residual crop, lighter video fades, synchronized navigation reveal, and regression tests.")


# Keep the source verifier aligned with the new single-aspect-scaler architecture.
# Media3 ZOOM owns the video-to-container crop. The TextureView matrix may only
# apply detector-derived residual crop for bars physically embedded in source pixels.
patch(
    "scripts/verify_android_source.py",
    """require("letterboxZoom" not in hero and "onRenderedFirstFrame" in hero and "RESIZE_MODE_ZOOM" in hero and "textureTransform.reset()" in hero and "clipToBounds" in hero and "view.reveal()" in hero,"Portrait preview fill crop")""",
    """require("onRenderedFirstFrame" in hero and "RESIZE_MODE_ZOOM" in hero and "setEmbeddedLetterboxBands" in hero and "LetterboxDetector.zoomFor(embeddedXBand)" in hero and "LetterboxDetector.zoomFor(embeddedYBand)" in hero and "clipToBounds" in hero and "view.reveal()" in hero and "PreviewFrame.cover" not in hero,"Portrait preview fill crop")""",
    "validate detector-only residual crop instead of obsolete identity transform",
)

# Explicitly verify that the recording-driven gradient and navigation corrections
# stay present in every assembled release source.
verifier = ROOT / "scripts/verify_android_source.py"
verifier_source = verifier.read_text()
video_check = """detail_hero = sources[common/"features/details/components/DetailHero.kt"]
require("trailerTopShadeHeight" in detail_hero and "trailerBottomFadeHeight" in detail_hero and "if (trailerVisible)" in detail_hero, "Video-aware hero gradients")
"""
if video_check not in verifier_source:
    marker = 'print("PASS 72 distinct WebP images, four new cinema categories, preview cover, source probes, cast and channel cards")'
    if verifier_source.count(marker) != 1:
        raise SystemExit("Final visual repair: cannot locate verifier summary insertion point.")
    verifier_source = verifier_source.replace(marker, video_check + marker, 1)
    verifier.write_text(verifier_source)
print("Source verifier now checks detector-derived residual crop and video-aware gradient bounds.")


# Do not let NavDisplay independently fade the outgoing screen while the
# poster-morph overlay is already shrinking and fading that same screen.
# Its default exit animation was the source of doubled text/buttons during
# poster-open navigation. Keep only the dedicated poster transition motion.
patch(
    navigation,
    """    val metadata = if (key == state.active?.to) {
        entry.metadata + NavDisplay.transitionSpec {
            EnterTransition.None togetherWith ExitTransition.KeepUntilTransitionsFinished
        }
    } else {
        entry.metadata
    }
""",
    """    val metadata = when (key) {
        state.active?.to -> entry.metadata + NavDisplay.transitionSpec {
            EnterTransition.None togetherWith ExitTransition.KeepUntilTransitionsFinished
        }
        state.active?.from -> entry.metadata + NavDisplay.transitionSpec {
            EnterTransition.None togetherWith ExitTransition.None
        }
        else -> entry.metadata
    }
""",
    "disable duplicate outgoing route fade during poster morph",
)

# The release verifier checks that the outgoing route is explicitly prevented
# from running a second NavDisplay fade during the shared-poster transition.
marker = """detail_hero = sources[common/"features/details/components/DetailHero.kt"]
require("trailerTopShadeHeight" in detail_hero and "trailerBottomFadeHeight" in detail_hero and "if (trailerVisible)" in detail_hero, "Video-aware hero gradients")
"""
replacement = """detail_hero = sources[common/"features/details/components/DetailHero.kt"]
require("trailerTopShadeHeight" in detail_hero and "trailerBottomFadeHeight" in detail_hero and "if (trailerVisible)" in detail_hero, "Video-aware hero gradients")
poster_navigation = sources[common/"navigation/PosterNavigationTransition.kt"]
require("state.active?.from" in poster_navigation and "ExitTransition.None" in poster_navigation, "No duplicate outgoing poster-navigation fade")
"""
patch(
    "scripts/verify_android_source.py",
    marker,
    replacement,
    "verify synchronized outgoing poster transition",
)
print("Poster navigation now uses one outgoing fade source, avoiding doubled screens during the hero morph.")


# Person profile: make the portrait the same full-width 2:3 poster hero used by
# movie/TV artwork. The previous 160dp phone width produced a small centered headshot.
person = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/PersonDetailScreen.kt"
patch(
    person,
    "Portrait(art,personName,shared,Modifier.width(160.dp))",
    "Portrait(art,personName,shared,Modifier.fillMaxWidth())",
    "full-width phone person poster",
)
patch(
    person,
    "Portrait(art,personName,shared,Modifier.width(220.dp))",
    "Portrait(art,personName,shared,Modifier.width(320.dp))",
    "large tablet person poster",
)
patch(
    person,
    "private fun Portrait(art: List<String>, name: String, shared: Modifier, modifier: Modifier) {",
    "private fun Portrait(art: List<String>, name: String, shared: Modifier, modifier: Modifier) {",
    "retain portrait signature",
)

# Keep the resolved portrait URL stable across theme recompositions and streaming
# provider updates. A failed image advances to the next candidate, but a successful
# URL is not silently replaced just because a higher-ranked provider arrives later.
patch(
    person,
    """    var index by remember(art) { mutableIntStateOf(0) }
    Box(modifier.aspectRatio(2f/3f).then(shared).clip(RoundedCornerShape(24.dp))
        .background(MaterialTheme.colorScheme.surfaceVariant),contentAlignment=Alignment.Center) {
        Text(name.split(" ").filter { it.isNotBlank() }.take(2).joinToString("") { it.take(1).uppercase() },
            style=MaterialTheme.typography.headlineLarge,color=MaterialTheme.colorScheme.onSurfaceVariant)
        art.getOrNull(index)?.let { photo ->
            key(photo) { AsyncImage(photo,name,Modifier.matchParentSize(),alignment=Alignment.TopCenter,
                contentScale=ContentScale.Crop,onError={ index++ }) }
        }
        Box(Modifier.matchParentSize().background(Brush.verticalGradient(listOf(Color.Transparent,Color.Transparent,Color.Black.copy(alpha=.34f)))))
    }
""",
    """    val platformContext = coil3.compose.LocalPlatformContext.current
    var failedPhotos by rememberSaveable(name) { mutableStateOf(emptySet<String>()) }
    var selectedPhoto by rememberSaveable(name) { mutableStateOf<String?>(art.firstOrNull()) }
    LaunchedEffect(art, selectedPhoto, failedPhotos) {
        if (selectedPhoto == null || selectedPhoto !in art || selectedPhoto in failedPhotos) {
            selectedPhoto = art.firstOrNull { it !in failedPhotos }
        }
    }
    val photo = selectedPhoto
    val request = remember(photo, platformContext) {
        photo?.let {
            coil3.request.ImageRequest.Builder(platformContext)
                .data(it)
                .crossfade(220)
                .build()
        }
    }
    Box(modifier.aspectRatio(2f/3f).then(shared).clip(RoundedCornerShape(24.dp))
        .background(MaterialTheme.colorScheme.surfaceVariant),contentAlignment=Alignment.Center) {
        Text(name.split(" ").filter { it.isNotBlank() }.take(2).joinToString("") { it.take(1).uppercase() },
            style=MaterialTheme.typography.headlineLarge,color=MaterialTheme.colorScheme.onSurfaceVariant)
        if (photo != null && request != null) {
            AsyncImage(
                model = request,
                contentDescription = name,
                modifier = Modifier.matchParentSize(),
                alignment = Alignment.TopCenter,
                contentScale = ContentScale.Crop,
                onError = {
                    failedPhotos = failedPhotos + photo
                    selectedPhoto = art.firstOrNull { it !in failedPhotos && it != photo }
                },
            )
        }
        Box(Modifier.matchParentSize().background(Brush.verticalGradient(listOf(Color.Transparent,Color.Transparent,Color.Black.copy(alpha=.34f)))))
    }
""",
    "stable cached person poster image with safe fallback",
)

# The image list is sorted by source quality for initial selection, while the
# saveable selected URL remains stable through theme changes and recompositions.
patch(
    person,
    """    val art=remember(profile,suppliers) {
        (listOf(profile.photo,initialProfilePhoto)+suppliers.map { it.photo }).filterNotNull().distinct()
    }
""",
    """    val art=remember(profile.photo,initialProfilePhoto,suppliers.map { it.photo }) {
        (listOf(profile.photo)+suppliers.map { it.photo }+listOfNotNull(initialProfilePhoto))
            .filterNotNull().distinct().sortedByDescending { it.artQuality() }
    }
""",
    "deterministic high-resolution person portrait candidates",
)

# Verify the final phone hero uses explicit width constraints and a stable request.
person_verifier = ROOT / "scripts/verify_android_source.py"
person_verify_source = person_verifier.read_text()
person_check = """person_screen = sources[common/"features/details/PersonDetailScreen.kt"]
require("Portrait(art,personName,shared,Modifier.fillMaxWidth())" in person_screen and "modifier.aspectRatio(2f/3f)" in person_screen and "rememberSaveable(name)" in person_screen and ".crossfade(220)" in person_screen, "Full-width stable person poster")
"""
if person_check not in person_verify_source:
    marker = 'print("PASS 72 distinct WebP images, four new cinema categories, preview cover, source probes, cast and channel cards")'
    if person_verify_source.count(marker) != 1:
        raise SystemExit("Person portrait repair: cannot locate source verifier summary.")
    person_verify_source = person_verify_source.replace(marker, person_check + marker, 1)
    person_verifier.write_text(person_verify_source)

print("Person profile repair: full-width 2:3 poster hero, saveable stable image selection, Coil crossfade and bounded fallback.")


# High-resolution actor image cache and stable source selection.
# TMDB documents original, h632 and w185 as profile sizes. Try original first,
# then use h632 and w185 as bounded fallbacks.
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/CastAddons.kt",
    """    val image = pathImage("h632")
""",
    """    val image = pathImage("original")
""",
    "prefer original-resolution TMDB actor artwork",
)
patch(
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/CastMerge.kt",
    """        listOf("/original/", "/h632/").any(path::contains) -> 22
""",
    """        "/original/" in path -> 26
        "/h632/" in path -> 22
""",
    "rank original actor artwork above h632",
)

person = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/PersonDetailScreen.kt"
patch(
    person,
    """import coil3.compose.AsyncImage
""",
    """import coil3.SingletonImageLoader
import coil3.compose.AsyncImage
import coil3.request.CachePolicy
import coil3.request.ImageRequest
import coil3.request.crossfade
""",
    "shared Coil image cache imports",
)
patch(
    person,
    """    val art=remember(profile.photo,initialProfilePhoto,suppliers.map { it.photo }) {
        (listOf(profile.photo)+suppliers.map { it.photo }+listOfNotNull(initialProfilePhoto))
            .filterNotNull().distinct().sortedByDescending { it.artQuality() }
    }
""",
    """    val art=remember(profile.photo,initialProfilePhoto,suppliers.map { it.photo }) {
        (listOf(profile.photo)+suppliers.map { it.photo }+listOfNotNull(initialProfilePhoto))
            .filterNotNull()
            .flatMap(::profileImageCandidates)
            .distinct()
            .sortedByDescending { it.artQuality() }
    }
""",
    "expand each TMDB profile into original and safe fallback sizes",
)
patch(
    person,
    """@Composable
private fun Portrait(art: List<String>, name: String, shared: Modifier, modifier: Modifier) {
    val platformContext = coil3.compose.LocalPlatformContext.current
    var failedPhotos by rememberSaveable(name) { mutableStateOf(emptySet<String>()) }
    var selectedPhoto by rememberSaveable(name) { mutableStateOf<String?>(art.firstOrNull()) }
    LaunchedEffect(art, selectedPhoto, failedPhotos) {
        if (selectedPhoto == null || selectedPhoto !in art || selectedPhoto in failedPhotos) {
            selectedPhoto = art.firstOrNull { it !in failedPhotos }
        }
    }
    val photo = selectedPhoto
    val request = remember(photo, platformContext) {
        photo?.let {
            coil3.request.ImageRequest.Builder(platformContext)
                .data(it)
                .crossfade(220)
                .build()
        }
    }
""",
    """internal fun profileImageCandidates(url: String): List<String> {
    val cleanUrl = url.substringBefore('?')
    val match = Regex(
        "^https://image[.]tmdb[.]org/t/p/(?:w[0-9]+|h[0-9]+|original)(/.*)$",
    ).matchEntire(cleanUrl) ?: return listOf(url)
    val path = match.groupValues[1]
    return listOf(
        "https://image.tmdb.org/t/p/original$path",
        "https://image.tmdb.org/t/p/h632$path",
        "https://image.tmdb.org/t/p/w185$path",
    )
}

@Composable
private fun Portrait(art: List<String>, name: String, shared: Modifier, modifier: Modifier) {
    val platformContext = coil3.compose.LocalPlatformContext.current
    // Use Coil's app-wide singleton: one memory cache, one disk cache, no per-screen loaders.
    val imageLoader = remember(platformContext) { SingletonImageLoader.get(platformContext) }
    var failedPhotos by rememberSaveable(name) { mutableStateOf(emptySet<String>()) }
    var selectedPhoto by rememberSaveable(name) { mutableStateOf<String?>(art.firstOrNull()) }

    // Keep the currently displayed valid source while provider results stream in.
    // Only choose a new URL before the first image or after a real image failure.
    LaunchedEffect(art, failedPhotos) {
        if (selectedPhoto == null || selectedPhoto in failedPhotos) {
            selectedPhoto = art.firstOrNull { it !in failedPhotos }
        }
    }

    // Warm the best source and its fallbacks into the shared on-disk cache.
    // Preloading is disk-only so it does not retain several full-size bitmaps in RAM.
    LaunchedEffect(art, imageLoader) {
        art.take(4).forEach { candidate ->
            val preload = ImageRequest.Builder(platformContext)
                .data(candidate)
                .diskCacheKey(candidate)
                .diskCachePolicy(CachePolicy.ENABLED)
                .networkCachePolicy(CachePolicy.ENABLED)
                .memoryCachePolicy(CachePolicy.DISABLED)
                .build()
            imageLoader.enqueue(preload)
        }
    }

    val photo = selectedPhoto
    val request = remember(photo, platformContext) {
        photo?.let {
            ImageRequest.Builder(platformContext)
                .data(it)
                .diskCacheKey(it)
                .diskCachePolicy(CachePolicy.ENABLED)
                .networkCachePolicy(CachePolicy.ENABLED)
                .memoryCachePolicy(CachePolicy.ENABLED)
                .crossfade(220)
                .build()
        }
    }
""",
    "stable portrait URL selection and shared persistent image cache",
)
patch(
    person,
    """                model = request,
                contentDescription = name,
""",
    """                model = request,
                imageLoader = imageLoader,
                contentDescription = name,
""",
    "use shared Coil image loader for actor portrait",
)

# Release verifier protects full-width 2:3 geometry, stable selected URLs,
# one shared Coil loader, disk caching, prefetching and original-size fallback.
verifier = ROOT / "scripts/verify_android_source.py"
verifier_source = verifier.read_text()
person_check = """person_screen = sources[common/"features/details/PersonDetailScreen.kt"]
require("Portrait(art,personName,shared,Modifier.fillMaxWidth())" in person_screen and "modifier.aspectRatio(2f/3f)" in person_screen and "rememberSaveable(name)" in person_screen and "SingletonImageLoader.get(platformContext)" in person_screen and "diskCacheKey(candidate)" in person_screen and "CachePolicy.DISABLED" in person_screen and "imageLoader = imageLoader" in person_screen and "profileImageCandidates" in person_screen, "Full-width stable cached person poster")
"""
old_person_check = """person_screen = sources[common/"features/details/PersonDetailScreen.kt"]
require("Portrait(art,personName,shared,Modifier.fillMaxWidth())" in person_screen and "modifier.aspectRatio(2f/3f)" in person_screen and "rememberSaveable(name)" in person_screen and ".crossfade(220)" in person_screen, "Full-width stable person poster")
"""
if old_person_check in verifier_source:
    verifier_source = verifier_source.replace(old_person_check, person_check, 1)
elif person_check not in verifier_source:
    marker = 'print("PASS 72 distinct WebP images, four new cinema categories, preview cover, source probes, cast and channel cards")'
    if verifier_source.count(marker) != 1:
        raise SystemExit("Person image cache: cannot locate source verifier summary.")
    verifier_source = verifier_source.replace(marker, person_check + marker, 1)
verifier.write_text(verifier_source)
print("Person image pipeline now uses original TMDB profiles, shared Coil disk/memory cache, disk preloading, stable selection and graceful size fallbacks.")

# Test URL upgrade behavior independently from the network/image loader.
person_test = ROOT / "composeApp/src/commonTest/kotlin/com/nexvibe/app/features/details/PersonProfileImageCandidatesTest.kt"
person_test.parent.mkdir(parents=True, exist_ok=True)
person_test.write_text('''package com.nexvibe.app.features.details

import kotlin.test.Test
import kotlin.test.assertEquals

class PersonProfileImageCandidatesTest {
    @Test
    fun tmdbProfilePrefersOriginalAndKeepsKnownFallbackSizes() {
        assertEquals(
            listOf(
                "https://image.tmdb.org/t/p/original/actor.jpg",
                "https://image.tmdb.org/t/p/h632/actor.jpg",
                "https://image.tmdb.org/t/p/w185/actor.jpg",
            ),
            profileImageCandidates("https://image.tmdb.org/t/p/h632/actor.jpg"),
        )
    }

    @Test
    fun nonTmdbProfileUrlsRemainUntouched() {
        val url = "https://example.com/actor.jpg?size=large"
        assertEquals(listOf(url), profileImageCandidates(url))
    }
}
''')

# Isolate saveable artwork state by person identity, not display name. A reused
# screen with the same name but a different TMDB/person ID must not keep the
# previous person's photo or provider selection.
patch(
    person,
    """    var attempt by remember(seed) { mutableIntStateOf(0) }
""",
    """    val personKey = remember(personId, personName, identifiers) {
        buildString {
            append(personId.takeIf { it > 0 }?.toString() ?: "no-tmdb-id")
            append('|')
            append(personName.trim().lowercase())
            identifiers.toSortedMap().forEach { (key, value) ->
                append('|')
                append(key)
                append(':')
                append(value)
            }
        }
    }
    var attempt by remember(seed) { mutableIntStateOf(0) }
""",
    "stable actor identity key",
)
person_path = ROOT / person
person_source = person_path.read_text()
old_key = "rememberSaveable(personName)"
new_key = "rememberSaveable(personKey)"
if old_key in person_source:
    count = person_source.count(old_key)
    if count != 4:
        raise SystemExit(f"Person artwork state: expected four person-scoped wizard keys, found {count}")
    person_source = person_source.replace(old_key, new_key)
elif person_source.count(new_key) != 4:
    raise SystemExit("Person artwork state: person-scoped saveable keys are incomplete")
old_calls = "Portrait(art,personName,shared,"
new_calls = "Portrait(art,personName,personKey,shared,"
if old_calls in person_source:
    if person_source.count(old_calls) != 2:
        raise SystemExit("Person artwork state: expected two portrait call sites")
    person_source = person_source.replace(old_calls, new_calls)
elif person_source.count(new_calls) != 2:
    raise SystemExit("Person artwork state: portrait call sites are incomplete")
person_path.write_text(person_source)
portrait_key = "rememberSaveable(name)"
portrait_key_replacement = "rememberSaveable(personKey)"
if portrait_key in person_source:
    count = person_source.count(portrait_key)
    if count != 2:
        raise SystemExit(f"Person artwork state: expected two portrait keys, found {count}")
    person_source = person_source.replace(portrait_key, portrait_key_replacement)
elif person_source.count(portrait_key_replacement) != 2:
    raise SystemExit("Person artwork state: portrait saveable keys are incomplete")
person_path.write_text(person_source)
patch(
    person,
    """private fun Portrait(art: List<String>, name: String, shared: Modifier, modifier: Modifier) {""",
    """private fun Portrait(art: List<String>, name: String, personKey: String, shared: Modifier, modifier: Modifier) {""",
    "pass identity into portrait state",
)
patch(
    person,
    """    LaunchedEffect(art, failedPhotos) {
        if (selectedPhoto == null || selectedPhoto in failedPhotos) {
            selectedPhoto = art.firstOrNull { it !in failedPhotos }
        }
    }
""",
    """    LaunchedEffect(art, failedPhotos) {
        selectedPhoto = selectPersonArtworkCandidate(art, selectedPhoto, failedPhotos)
    }
""",
    "replace stale actor photo when current identity artwork changes",
)
patch(
    person,
    """@Composable
private fun Portrait(art: List<String>, name: String, personKey: String, shared: Modifier, modifier: Modifier) {""",
    """internal fun selectPersonArtworkCandidate(
    art: List<String>,
    selectedPhoto: String?,
    failedPhotos: Set<String>,
): String? = selectedPhoto?.takeIf { it in art && it !in failedPhotos }
    ?: art.firstOrNull { it !in failedPhotos }

@Composable
private fun Portrait(art: List<String>, name: String, personKey: String, shared: Modifier, modifier: Modifier) {""",
    "testable actor artwork selection policy",
)
# A Set is not Bundle-saveable. rememberSaveable crashes on rotation or
# process death unless the failed-photo set is saved as a List.
person_source = person_path.read_text()
failed_photos_old = "    var failedPhotos by rememberSaveable(personKey) { mutableStateOf(emptySet<String>()) }\n"
failed_photos_new = """    var failedPhotos by rememberSaveable(
        personKey,
        stateSaver = listSaver(
            save = { it.toList() },
            restore = { it.toSet() },
        ),
    ) { mutableStateOf(emptySet<String>()) }
"""
if failed_photos_old in person_source:
    person_source = person_source.replace(failed_photos_old, failed_photos_new, 1)
elif failed_photos_new not in person_source:
    raise SystemExit("Person artwork state: failed-photo saveable anchor is missing")
list_saver_import = "import androidx.compose.runtime.saveable.listSaver\n"
remember_saveable_import = "import androidx.compose.runtime.saveable.rememberSaveable\n"
if list_saver_import not in person_source:
    if remember_saveable_import not in person_source:
        raise SystemExit("Person artwork state: rememberSaveable import is missing")
    person_source = person_source.replace(remember_saveable_import, remember_saveable_import + list_saver_import, 1)
person_path.write_text(person_source)
verifier_source = verifier.read_text()
updated_person_check = person_check.replace(
    "Portrait(art,personName,shared,Modifier.fillMaxWidth())",
    "Portrait(art,personName,personKey,shared,Modifier.fillMaxWidth())",
).replace("rememberSaveable(name)", "rememberSaveable(personKey)").replace(
    '"profileImageCandidates" in person_screen',
    '"profileImageCandidates" in person_screen and "selectPersonArtworkCandidate" in person_screen and "it in art && it !in failedPhotos" in person_screen',
)
if person_check in verifier_source:
    verifier_source = verifier_source.replace(person_check, updated_person_check, 1)
elif updated_person_check not in verifier_source:
    raise SystemExit("Person artwork verifier: existing identity/cache check not found")
verifier.write_text(verifier_source)

selection_test = ROOT / "composeApp/src/commonTest/kotlin/com/nexvibe/app/features/details/PersonArtworkSelectionTest.kt"
selection_test.parent.mkdir(parents=True, exist_ok=True)
selection_test.write_text('''package com.nexvibe.app.features.details

import kotlin.test.Test
import kotlin.test.assertEquals

class PersonArtworkSelectionTest {
    @Test
    fun currentPhotoIsKeptWhenStillValidForTheSamePerson() {
        val images = listOf("original.jpg", "h632.jpg")
        assertEquals("h632.jpg", selectPersonArtworkCandidate(images, "h632.jpg", emptySet()))
    }

    @Test
    fun stalePhotoFromPreviousPersonIsReplaced() {
        val images = listOf("new-person-original.jpg", "new-person-fallback.jpg")
        assertEquals(
            "new-person-original.jpg",
            selectPersonArtworkCandidate(images, "previous-person.jpg", emptySet()),
        )
    }

    @Test
    fun failedPhotoUsesNextAvailableFallback() {
        val images = listOf("original.jpg", "h632.jpg", "w185.jpg")
        assertEquals("h632.jpg", selectPersonArtworkCandidate(images, "original.jpg", setOf("original.jpg")))
    }

    @Test
    fun emptyOrFailedArtworkDoesNotReturnAnInvalidUrl() {
        assertEquals(null, selectPersonArtworkCandidate(emptyList(), "old.jpg", emptySet()))
        assertEquals(null, selectPersonArtworkCandidate(listOf("bad.jpg"), "bad.jpg", setOf("bad.jpg")))
    }
}
''')
print("Actor artwork state now follows stable person identity and replaces stale images, with regression tests.")
