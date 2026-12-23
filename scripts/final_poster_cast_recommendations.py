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
