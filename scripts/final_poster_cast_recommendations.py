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
patch(player,'''    // Sample the untouched texture behind the poster. Commit the transform once,
    // before the fade. Never move the layout when padding changes between cuts.
    LaunchedEffect(aspect, hasRenderedFirstFrame, playerContainer) {
        if (!hasRenderedFirstFrame || aspect <= 0f) return@LaunchedEffect
        val view = playerContainer ?: return@LaunchedEffect
        if (!visible) {
            while (!view.geometryReady()) androidx.compose.runtime.withFrameNanos { }
            val sampler = com.nexvibe.app.features.trailer.LetterboxSampler()
            try {
                var last: Pair<Float, Float>? = null
                var stable = 0
                for (i in 0..10) {
                    delay(if (i < 3) 50L else 86L)
                    val bands = runCatching { sampler.previewBands(view.textureView) }.getOrNull() ?: continue
                    val prior = last
                    stable = if (prior != null && kotlin.math.abs(bands.first-prior.first) < .018f &&
                        kotlin.math.abs(bands.second-prior.second) < .018f) stable + 1 else 1
                    last = bands
                    if (stable >= 3) {
                        view.setBands(bands.first, bands.second)
                        break
                    }
                }
            } finally { sampler.release() }
        }
        view.reveal()
        androidx.compose.runtime.withFrameNanos { }
        visible = true
        latestOnReady.value()
    }
''','''    // Keep the poster visible until a real frame is rendered. The clipped
    // RESIZE_MODE_ZOOM viewport performs the one and only fill-crop operation.
    LaunchedEffect(hasRenderedFirstFrame, playerContainer) {
        if (!hasRenderedFirstFrame || playerContainer == null) return@LaunchedEffect
        playerContainer?.reveal()
        androidx.compose.runtime.withFrameNanos { }
        visible = true
        latestOnReady.value()
    }
''',"remove second preview zoom/sampling")
patch(player,"    private var videoAspectRatio = 16f / 9f\n","","remove unused secondary video ratio")
patch(player,'''        videoAspectRatio = ratio
        zoom.setAspectRatio(ratio)
        updateTextureTransform()
''','''        zoom.setAspectRatio(ratio)
        updateTextureTransform()
''',"Media3 owns crop measurement")
patch(player,'''    private fun updateTextureTransform() {
        if (!revealed || width <= 0 || height <= 0 || textureView.width <= 0 || textureView.height <= 0) return
        val (sx, sy) = com.nexvibe.app.features.trailer.PreviewFrame.cover(
            width.toFloat() / height, videoAspectRatio, xBand, yBand)
        // The frame already performs ZOOM. Only compensate for pixel rounding,
        // Media3's 1% aspect tolerance and any stable bars encoded in the picture.
        val tw = textureView.width.toFloat()
        val th = textureView.height.toFloat()
        textureTransform.setScale(sx * width / tw, sy * height / th, tw / 2f, th / 2f)
        textureView.setTransform(textureTransform)
    }
''','''    private fun updateTextureTransform() {
        if (!revealed || textureView.width <= 0 || textureView.height <= 0) return
        // Identity transform; the clipped Media3 ZOOM frame handles all crop math.
        textureTransform.reset()
        textureView.setTransform(textureTransform)
    }
''',"identity TextureView transform")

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

private fun String.profileImage() = pathImage("h632")
''',"cast profile URL size helper")
patch(cast,'''    val portrait = str("profile_path","profilePath","profile","photo","avatar","image","portrait")?.pathImage()
        ?: obj("image").str("original","large","medium","url") ?: obj("primaryImage").str("url")
''','''    val portrait = str("profile_path","profilePath")?.profileImage()
        ?: str("profile","photo","avatar","image","portrait")?.pathImage()
        ?: obj("image").str("original","large","medium","url") ?: obj("primaryImage").str("url")
''',"prefer high-res TMDB profile_path")
patch("composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/CastMerge.kt",
'''        listOf("/original/", "/large/", "/w780/", "/w500/", "m.media-amazon.com").any(path::contains) -> 18
''','''        listOf("/original/", "/h632/", "/large/", "/w780/", "/w500/", "m.media-amazon.com").any(path::contains) -> 20
''',"prefer h632 image during cast-source merge")
patch("composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsParser.kt",
'''                                            "https://image.tmdb.org/t/p/w185$path"
''','''                                            "https://image.tmdb.org/t/p/h632$path"
''',"high-resolution parsed cast photo")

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
patch(meta,'''        val groupId = if (settings.tabLayout) section.tabGroupForRendering(settings.episodeCardStyle) else null
''','''        val groupId = if (settings.tabLayout && section.key != MetaScreenSectionKey.MORE_LIKE_THIS)
            section.tabGroupForRendering(settings.episodeCardStyle) else null
''',"keep Related independent of tab groups")

print("Final poster, cast and related-section overlay applied.")
