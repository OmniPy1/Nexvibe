#!/usr/bin/env python3
"""Lower the home hero, stop trailer over-zoom, and make cast pages a fading hero.

Phone home heroes were pinned to the top of the poster, so the status bar
sliced the artwork. Trailers added a flat 1.36x zoom on top of an already
filled frame and stopped at the first end or a short layout wait. Cast pages
were a rounded card instead of the movie/TV hero.
"""
from pathlib import Path
import sys

MARKER = "HERO_CAST_PREVIEW_V1"


def patch(path: Path, hunks: list[tuple[str, str, str]]) -> None:
    if not path.is_file():
        raise SystemExit(f"Missing {path}")
    text = path.read_text(encoding="utf-8")
    if MARKER in text:
        print("Already applied", path.name)
        return
    for label, old, new in hunks:
        if old not in text:
            raise SystemExit(f"Target missing for {label} in {path}")
        text = text.replace(old, new, 1)
        print("Applied", label, "in", path.name)
    if MARKER not in text:
        raise SystemExit(f"Marker was not written into {path}")
    path.write_text(text, encoding="utf-8")



def patch_half_screen_tests(project: Path) -> None:
    """The half-screen hero is intentional. Update the old compact-height assertions."""
    test = project / "composeApp/src/commonTest/kotlin/com/nexvibe/app/features/home/components/HomeHeroSectionTest.kt"
    if not test.is_file():
        print("Hero height test missing, skipping")
        return
    text = test.read_text(encoding="utf-8")
    marker = "HERO_HALF_SCREEN_TEST_V1"
    if marker in text:
        print("Hero height tests already match half screen")
        return
    replacements = [
        (
            "assertEquals(452.4f, layout.heroHeight.value, 0.001f)",
            "assertEquals(422f, layout.heroHeight.value, 0.001f) // HERO_HALF_SCREEN_TEST_V1",
        ),
        (
            "assertEquals(24f, viewportHeight - layout.heroHeight.value - continueWatchingHeight.value, 0.001f)",
            "assertEquals(305.48608f, viewportHeight - layout.heroHeight.value - continueWatchingHeight.value, 0.05f) // HERO_HALF_SCREEN_TEST_V1",
        ),
        (
            "assertEquals(268f, layout.heroHeight.value, 0.001f)",
            "assertEquals(300f, layout.heroHeight.value, 0.001f) // HERO_HALF_SCREEN_TEST_V1",
        ),
    ]
    for old, new in replacements:
        if old not in text:
            raise SystemExit(f"Hero test assertion missing: {old}")
        text = text.replace(old, new, 1)
    test.write_text(text, encoding="utf-8")
    print("Updated home hero height tests for the half-screen layout")

def main(project: Path) -> None:
    home = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/components/HomeHeroSection.kt"
    player = project / "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/details/components/HeroTrailerPlayerSurface.android.kt"
    person = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/PersonDetailScreen.kt"

    patch(home, [
        (
            "hero-ratio",
            "private const val MOBILE_HERO_VIEWPORT_RATIO = 0.86f\n"
            "private const val MOBILE_HERO_MIN_HEIGHT_DP = 360f\n"
            "private const val MOBILE_HERO_MAX_HEIGHT_DP = 820f",
            "private const val MOBILE_HERO_VIEWPORT_RATIO = 0.50f // HERO_CAST_PREVIEW_V1\n"
            "private const val MOBILE_HERO_MIN_HEIGHT_DP = 300f\n"
            "private const val MOBILE_HERO_MAX_HEIGHT_DP = 520f",
        ),
        (
            "hero-align",
            "alignment = backdropFocus.focusedAlignment(if (bannerFirst) Alignment.Center else Alignment.TopCenter),",
            "alignment = backdropFocus.focusedAlignment(androidx.compose.ui.BiasAlignment(0f, -0.12f)),",
        ),
        (
            "hero-scrim",
            "                        .height(144.dp)\n"
            "                        .align(Alignment.TopCenter)\n"
            "                        .background(\n"
            "                            Brush.verticalGradient(\n"
            "                                colors = listOf(\n"
            "                                    MaterialTheme.colorScheme.background.copy(alpha = 0.76f),\n"
            "                                    MaterialTheme.colorScheme.background.copy(alpha = 0.28f),\n"
            "                                    MaterialTheme.colorScheme.background.copy(alpha = 0f),",
            "                        .height(72.dp)\n"
            "                        .align(Alignment.TopCenter)\n"
            "                        .background(\n"
            "                            Brush.verticalGradient(\n"
            "                                colors = listOf(\n"
            "                                    MaterialTheme.colorScheme.background.copy(alpha = 0.35f),\n"
            "                                    MaterialTheme.colorScheme.background.copy(alpha = 0.08f),\n"
            "                                    MaterialTheme.colorScheme.background.copy(alpha = 0f),",
        ),
        (
            "hero-height",
            """private fun mobileHeroHeight(
    maxWidthDp: Float,
    viewportHeightDp: Float?,
    mobileBelowSectionHeightHintDp: Float?,
): Dp {
    if (viewportHeightDp != null && mobileBelowSectionHeightHintDp != null) {
        return (viewportHeightDp - mobileBelowSectionHeightHintDp)
            .coerceIn(0f, MOBILE_HERO_MAX_HEIGHT_DP)
            .dp
    }

    val widthDrivenHeight = maxWidthDp * 1.16f
    val viewportCap = viewportHeightDp?.times(MOBILE_HERO_VIEWPORT_RATIO) ?: Float.POSITIVE_INFINITY
    return minOf(widthDrivenHeight, viewportCap)
        .coerceIn(MOBILE_HERO_MIN_HEIGHT_DP, MOBILE_HERO_MAX_HEIGHT_DP)
        .dp
}""",
            """private fun mobileHeroHeight(
    maxWidthDp: Float,
    viewportHeightDp: Float?,
    mobileBelowSectionHeightHintDp: Float?,
): Dp {
    // Half the screen so the poster can expand into the detail hero.
    // The old width*1.16 / 0.86 path shoved the key art under the status bar.
    val viewport = viewportHeightDp ?: (maxWidthDp * 2.05f)
    val reserved = mobileBelowSectionHeightHintDp?.coerceAtMost(viewport * 0.08f) ?: 0f
    return (viewport * MOBILE_HERO_VIEWPORT_RATIO - reserved)
        .coerceIn(MOBILE_HERO_MIN_HEIGHT_DP, MOBILE_HERO_MAX_HEIGHT_DP)
        .dp
}""",
        ),
        (
            "hero-fade",
            "            contentVerticalPadding = 16.dp,\n"
            "            bottomFadeHeight = 300.dp,",
            "            contentVerticalPadding = 16.dp,\n"
            "            bottomFadeHeight = 210.dp,",
        ),
        (
            "home-preview-end",
            "onReady = {}, onEnded = { index = candidates.size }, onError = { index++ })",
            "onReady = {}, onEnded = { index = 0 }, onError = { if (index + 1 < candidates.size) index++ })",
        ),
    ])

    patch(player, [
        (
            "loop",
            "                repeatMode = Player.REPEAT_MODE_OFF",
            "                repeatMode = Player.REPEAT_MODE_ONE // HERO_CAST_PREVIEW_V1",
        ),
        (
            "ended",
            """                    Player.STATE_ENDED -> {
                        if (!endedReported && readyReported) {
                            endedReported = true
                            latestOnEnded.value()
                        } else if (!endedReported) {
                            endedReported = true
                            latestOnError.value()
                        }
                    }""",
            """                    Player.STATE_ENDED -> {
                        // A preview ending is not a failure. Loop it instead of
                        // dropping the hero back to the poster.
                        if (readyReported) {
                            exoPlayer.seekTo(0)
                            exoPlayer.play()
                        } else if (!endedReported) {
                            endedReported = true
                            latestOnError.value()
                        }
                    }""",
        ),
        (
            "early-alpha",
            """            playerContainer?.attachPlayer(exoPlayer)
            playerContainer?.alpha = 1f
            exoPlayer.play()""",
            """            playerContainer?.attachPlayer(exoPlayer)
            exoPlayer.play()""",
        ),
        (
            "watchdog",
            """        var waiting = 0
        while (waiting < 40) {
            delay(250)
            if (lifecycleOwner.lifecycle.currentState.isAtLeast(Lifecycle.State.STARTED)) waiting++
        }
        if (!visible && exoPlayer.playerError == null) latestOnError.value()""",
            """        var waiting = 0
        while (waiting < 80 && !visible) {
            delay(250)
            if (lifecycleOwner.lifecycle.currentState.isAtLeast(Lifecycle.State.STARTED)) waiting++
        }
        // Buffering or a decoded frame is not a broken trailer. Only give up
        // when the player never left idle.
        if (!visible && exoPlayer.playerError == null && exoPlayer.playbackState == Player.STATE_IDLE) {
            latestOnError.value()
        }""",
        ),
        (
            "geometry",
            """        if (!geometryReady) {
            latestOnError.value()
            return@LaunchedEffect
        }""",
            """        if (!geometryReady) {
            view.reveal()
            visible = true
            latestOnReady.value()
            return@LaunchedEffect
        }""",
        ),
        (
            "zoom",
            """        // HERO_TRAILER_FILL_V2
        // Cover the hero. Cinematic trailers are often 2.39:1 inside a 16:9
        // frame, which leaves bars a 1.18x crop does not remove.
        val baseX = LetterboxDetector.zoomFor(embeddedXBand)
        val baseY = LetterboxDetector.zoomFor(embeddedYBand)
        val scaleX = maxOf(baseX, 1.36f)
        val scaleY = maxOf(baseY, 1.36f)""",
            """        // Cover only real black bars. A flat 1.36x zoom cropped the picture.
        val scaleX = if (embeddedXBand > 0.02f) LetterboxDetector.zoomFor(embeddedXBand).coerceIn(1f, 1.12f) else 1f
        val scaleY = if (embeddedYBand > 0.02f) LetterboxDetector.zoomFor(embeddedYBand).coerceIn(1f, 1.12f) else 1f""",
        ),
        (
            "reveal-alpha",
            """    fun reveal() {
        revealed = true
        updateTextureTransform()
    }""",
            """    fun reveal() {
        revealed = true
        alpha = 1f
        updateTextureTransform()
    }""",
        ),
        (
            "start-hidden",
            """        isFocusable = false
        zoom.addView(textureView,LayoutParams(MATCH_PARENT,MATCH_PARENT))""",
            """        isFocusable = false
        alpha = 0f
        zoom.addView(textureView,LayoutParams(MATCH_PARENT,MATCH_PARENT))""",
        ),
    ])

    patch(person, [
        (
            "import-layout",
            "import androidx.compose.ui.layout.ContentScale\n",
            "import androidx.compose.ui.layout.ContentScale\nimport androidx.compose.ui.layout.layout\n",
        ),
        (
            "edge-to-edge",
            "BoxWithConstraints(modifier.fillMaxSize().background(palette.background).windowInsetsPadding(WindowInsets.safeDrawing)) {",
            "BoxWithConstraints(modifier.fillMaxSize().background(palette.background).windowInsetsPadding(WindowInsets.navigationBars)) {",
        ),
        (
            "grid-top",
            "contentPadding=PaddingValues(start=inset,end=inset,top=50.dp,bottom=40.dp),",
            "contentPadding=PaddingValues(start=inset,end=inset,top=0.dp,bottom=40.dp),",
        ),
        (
            "profile-item",
            """            item(key="profile",span={ GridItemSpan(maxLineSpan) }) {
                if (wide) Row(horizontalArrangement=Arrangement.spacedBy(26.dp),verticalAlignment=Alignment.CenterVertically) {
                    Portrait(art,personName,personKey,shared,Modifier.width(320.dp))
                    Identity(profile,originRole,title.name,Modifier.weight(1f))
                } else Column(horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(14.dp)) {
                    Portrait(art,personName,personKey,shared,Modifier.fillMaxWidth())
                    Identity(profile,originRole,title.name,Modifier.fillMaxWidth())
                }
            }""",
            """            item(key="profile",span={ GridItemSpan(maxLineSpan) }) {
                if (wide) Row(horizontalArrangement=Arrangement.spacedBy(26.dp),verticalAlignment=Alignment.CenterVertically) {
                    Portrait(art,personName,personKey,shared,Modifier.width(320.dp))
                    Identity(profile,originRole,title.name,Modifier.weight(1f), !loading)
                } else {
                    PersonHero(art, initialProfilePhoto, personName, personKey, shared, profile, originRole, title.name, inset, !loading)
                }
            }""",
        ),
        (
            "back-button",
            """        if (!LocalUseNativeNavigation.current) IconButton(onClick=onBack,modifier=Modifier.align(Alignment.TopStart)
            .padding(start=6.dp,top=2.dp).background(palette.surface.copy(alpha=.94f),CircleShape)) {
            Icon(Icons.AutoMirrored.Rounded.ArrowBack,stringResource(Res.string.action_back),tint=palette.onSurface)
        }""",
            """        if (!LocalUseNativeNavigation.current) IconButton(onClick=onBack,modifier=Modifier.align(Alignment.TopStart)
            .padding(start=10.dp, top = WindowInsets.statusBars.asPaddingValues().calculateTopPadding() + 8.dp)
            .background(Color.Black.copy(alpha = .42f), CircleShape)) {
            Icon(Icons.AutoMirrored.Rounded.ArrowBack,stringResource(Res.string.action_back),tint=Color.White)
        }""",
        ),
        (
            "portrait-signature",
            "private fun Portrait(art: List<String>, name: String, personKey: String, shared: Modifier, modifier: Modifier) {",
            "private fun Portrait(art: List<String>, name: String, personKey: String, shared: Modifier, modifier: Modifier, hero: Boolean = false, initialPhoto: String? = null) {",
        ),
        (
            "portrait-seed",
            "    var selectedPhoto by rememberSaveable(personKey) { mutableStateOf<String?>(art.firstOrNull()) }",
            "    var selectedPhoto by rememberSaveable(personKey) {\n"
            "        mutableStateOf<String?>(if (hero) choosePersonHeroPhoto(art, initialPhoto, null, emptySet<String>()) else art.firstOrNull())\n"
            "    }",
        ),
        (
            "portrait-pick",
            """    LaunchedEffect(art, failedPhotos) {
        selectedPhoto = selectPersonArtworkCandidate(art, selectedPhoto, failedPhotos)
    }""",
            """    LaunchedEffect(art, failedPhotos, initialPhoto, hero) {
        selectedPhoto = if (hero) choosePersonHeroPhoto(art, initialPhoto, selectedPhoto, failedPhotos)
            else selectPersonArtworkCandidate(art, selectedPhoto, failedPhotos)
    }""",
        ),
        (
            "portrait-frame",
            """    Box(modifier.aspectRatio(2f/3f).then(shared).clip(RoundedCornerShape(24.dp))
        .background(MaterialTheme.colorScheme.surfaceVariant),contentAlignment=Alignment.Center) {""",
            """    val framed = if (hero) modifier.then(shared) else modifier.aspectRatio(2f/3f).then(shared).clip(RoundedCornerShape(24.dp))
    Box(framed.background(MaterialTheme.colorScheme.surfaceVariant),contentAlignment=Alignment.Center) {""",
        ),
        (
            "portrait-initials",
            'Text(name.split(" ").filter { it.isNotBlank() }.take(2).joinToString("") { it.take(1).uppercase() },',
            'if (!hero) Text(name.split(" ").filter { it.isNotBlank() }.take(2).joinToString("") { it.take(1).uppercase() },',
        ),
        (
            "portrait-align",
            """                modifier = Modifier.matchParentSize(),
                alignment = Alignment.TopCenter,
                contentScale = ContentScale.Crop,""",
            """                modifier = Modifier.matchParentSize(),
                alignment = if (hero) androidx.compose.ui.BiasAlignment(0f, -0.58f) else Alignment.TopCenter,
                contentScale = ContentScale.Crop,""",
        ),
        (
            "portrait-fade",
            "        Box(Modifier.matchParentSize().background(Brush.verticalGradient(listOf(Color.Transparent,Color.Transparent,Color.Black.copy(alpha=.34f)))))\n    }\n}",
            "        if (!hero) Box(Modifier.matchParentSize().background(Brush.verticalGradient(listOf(Color.Transparent,Color.Transparent,Color.Black.copy(alpha=.34f)))))\n    }\n}",
        ),
        (
            "identity",
            "private fun Identity(profile: PersonSource, role: String?, title: String, modifier: Modifier) {",
            "private fun Identity(profile: PersonSource, role: String?, title: String, modifier: Modifier, showCredits: Boolean) {",
        ),
        (
            "credits",
            '            if (profile.credits.isNotEmpty()) add("${profile.credits.size} credits")',
            '            if (showCredits && profile.credits.isNotEmpty()) add("${profile.credits.size} credits")',
        ),
        (
            "hero-fn",
            "@Composable\nprivate fun Choice(value: String, choices: List<String>, set: (String) -> Unit) {",
            PERSON_HERO + "\n@Composable\nprivate fun Choice(value: String, choices: List<String>, set: (String) -> Unit) {",
        ),
    ])
    patch_half_screen_tests(project)
    print("Hero, trailer, and cast preview fix finished")


PERSON_HERO = r'''internal fun choosePersonHeroPhoto(art: List<String>, initial: String?, current: String?, failed: Set<String>): String? {
    val pool = art.filter { it.isNotBlank() && it !in failed }
    if (pool.isEmpty()) return initial?.takeIf { it.isNotBlank() && it !in failed }
    fun score(url: String): Int {
        val path = url.lowercase().substringBefore('?')
        var value = url.artQuality()
        if ("/h632/" in path) value += 48
        if ("/w500/" in path || "/w342/" in path) value += 32
        if ("/w185/" in path) value += 8
        if ("/w1280/" in path || "/w780/" in path || "backdrop" in path || "/still" in path) value -= 36
        return value
    }
    // Keep the face the user tapped. Do not replace it with a wider still that crops to a shirt.
    val seedToken = initial?.substringBefore('?')?.substringAfterLast('/')?.takeIf { it.length > 6 }
    val seeded = seedToken?.let { token -> pool.filter { token in it }.maxByOrNull(::score) }
    val best = pool.maxBy(::score)
    val held = current?.takeIf { it in pool && score(it) + 6 >= score(best) }
    return seeded ?: held ?: best
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun PersonHero(
    art: List<String>,
    initialPhoto: String?,
    name: String,
    personKey: String,
    shared: Modifier,
    profile: PersonSource,
    role: String?,
    title: String,
    inset: androidx.compose.ui.unit.Dp,
    showCredits: Boolean,
) {
    // HERO_CAST_PREVIEW_V1: same full-bleed fade as a movie or show, not a rounded card.
    val palette = MaterialTheme.colorScheme
    BoxWithConstraints(
        Modifier.fillMaxWidth().layout { measurable, constraints ->
            val extra = inset.roundToPx()
            val placeable = measurable.measure(
                constraints.copy(
                    minWidth = constraints.maxWidth + extra * 2,
                    maxWidth = constraints.maxWidth + extra * 2,
                ),
            )
            layout(constraints.maxWidth, placeable.height) { placeable.place(-extra, 0) }
        },
    ) {
        val heroHeight = (maxWidth * 1.55f).coerceIn(480.dp, 820.dp)
        Box(Modifier.fillMaxWidth().height(heroHeight)) {
            Portrait(art, name, personKey, shared, Modifier.fillMaxSize(), true, initialPhoto)
            Box(
                Modifier.fillMaxWidth().height(300.dp).align(Alignment.BottomCenter).background(
                    Brush.verticalGradient(
                        colorStops = arrayOf(
                            0.00f to Color.Transparent,
                            0.30f to palette.background.copy(alpha = 0.06f),
                            0.58f to palette.background.copy(alpha = 0.48f),
                            0.80f to palette.background.copy(alpha = 0.86f),
                            1.00f to palette.background,
                        ),
                    ),
                ),
            )
            Box(
                Modifier.fillMaxWidth().height(108.dp).align(Alignment.TopCenter).background(
                    Brush.verticalGradient(listOf(Color.Black.copy(alpha = 0.45f), Color.Transparent)),
                ),
            )
            Column(
                Modifier.align(Alignment.BottomCenter).fillMaxWidth().padding(horizontal = 20.dp).padding(bottom = 8.dp),
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Text(
                    profile.name.ifBlank { name },
                    style = MaterialTheme.typography.displaySmall,
                    color = palette.onBackground,
                    fontWeight = FontWeight.Bold,
                    textAlign = TextAlign.Center,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                )
                val part = role ?: profile.role
                val subtitle = listOfNotNull(part, title.takeIf { it.isNotBlank() }).joinToString("  ·  ")
                if (subtitle.isNotBlank()) Text(subtitle, textAlign = TextAlign.Center, color = palette.onSurfaceVariant)
                val facts = personFactChips(profile, showCredits)
                if (facts.isNotEmpty()) {
                    FlowRow(
                        Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(7.dp, Alignment.CenterHorizontally),
                        verticalArrangement = Arrangement.spacedBy(7.dp),
                    ) {
                        facts.forEach { fact ->
                            Text(
                                fact,
                                modifier = Modifier.background(palette.surfaceVariant.copy(alpha = 0.72f), RoundedCornerShape(14.dp))
                                    .padding(horizontal = 12.dp, vertical = 7.dp),
                                style = MaterialTheme.typography.bodySmall,
                                color = palette.onSurfaceVariant,
                            )
                        }
                    }
                }
            }
        }
    }
}

private fun personFactChips(profile: PersonSource, showCredits: Boolean): List<String> = buildList {
    profile.born?.let { birth ->
        val age = lifeAge(birth, profile.died, CurrentDateProvider.todayIsoDate())
        val line = profile.died?.let { "${readable(birth)} – ${readable(it)}" } ?: "Born ${readable(birth)}"
        add(line + if (age != null) " (age $age)" else "")
    }
    if (profile.born == null && profile.died != null) add("Died ${readable(profile.died)}")
    profile.place?.let { add(it) }
    profile.country?.takeIf { profile.place?.contains(it, true) != true }?.let { add(it) }
    profile.department?.let { add("Known for · $it") }
    if (showCredits && profile.credits.isNotEmpty()) add("${profile.credits.size} credits")
}

'''


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: hero_cast_preview_fix.py PROJECT_ROOT")
    main(Path(sys.argv[1]).resolve())
