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
print("Final poster, cast and related-section overlay applied.")

# TEMPORARY SOURCE DIAGNOSTICS: print bounded excerpts after every overlay has been applied.
# This makes the assembled ZIP source inspectable from the Actions log without dumping secrets.
diagnostic_targets = {
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsRepository.kt":
        (("moreLikeThis", "tmdbSettings", "fetchRelatedTitles"), 12, 5),
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt":
        (("hasMoreLikeThisSection", "MORE_LIKE_THIS", "Looking for related", "moreLikeThis"), 14, 4),
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailPosterRailSection.kt":
        (("AsyncImage", "aspectRatio", "widthDp", "items"), 8, 3),
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/PersonDetailScreen.kt":
        (("Portrait(", "aspectRatio", "Modifier.width"), 8, 3),
    "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/details/components/HeroTrailerPlayerSurface.android.kt":
        (("RESIZE_MODE", "textureTransform", "onRenderedFirstFrame", "LaunchedEffect", "clipToBounds"), 12, 4),
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/Theme.kt":
        (("NuvioTheme", "LiquidGlass", "liquidGlassPalette", "animateColorAsState", "liquidGlassPreferences"), 12, 4),
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/LiquidGlassPreferences.kt":
        (("data class LiquidGlass", "enum class LiquidGlass", "blur", "transparency", "tint"), 8, 3),
    "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/ThemeSettingsRepository.kt":
        (("liquidGlassPreferences", "setLiquidGlass", "saveLiquidGlass"), 10, 4),
    "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/settings/ThemeSettingsStorage.android.kt":
        (("saveLiquidGlassPreferences", "commit()", "apply()"), 8, 3),
    "composeApp/src/androidMain/kotlin/com/nexvibe/app/core/ui/glass/GlassBarSurface.kt":
        (("RuntimeShader", "RenderEffect", "if (false", "liquidGlass", "haze"), 10, 4),
}
print("NEXVIBE_SOURCE_DIAGNOSTICS_BEGIN")
for relative, (terms, max_windows, radius) in diagnostic_targets.items():
    source_path = ROOT / relative
    if not source_path.is_file():
        print(f"### MISSING {relative}")
        continue
    lines = source_path.read_text(errors="replace").splitlines()
    indices = [i for i, line in enumerate(lines) if any(term.lower() in line.lower() for term in terms)]
    windows = []
    for index in indices:
        start, end = max(0, index-radius), min(len(lines), index+radius+1)
        if windows and start <= windows[-1][1]:
            windows[-1] = (windows[-1][0], max(windows[-1][1], end))
        else:
            windows.append((start, end))
    print(f"### FILE {relative} ({len(lines)} lines)")
    for start, end in windows[:max_windows]:
        print(f"--- lines {start+1}-{end} ---")
        for number in range(start, end):
            print(f"{number+1}: {lines[number]}")
print("NEXVIBE_SOURCE_DIAGNOSTICS_END")

