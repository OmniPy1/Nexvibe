#!/usr/bin/env python3
"""Make hero trailers cover the pill and feather into the page."""
import sys
from pathlib import Path


def patch_once(path: Path, marker: str, old: str, new: str) -> bool:
    if not path.is_file():
        print("Missing", path)
        return False
    text = path.read_text(encoding="utf-8")
    if marker in text:
        print("Already applied", marker)
        return False
    if old not in text:
        print("Target missing for", marker)
        return False
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    print("Applied", marker)
    return True


def main(project: Path) -> None:
    surface = project / "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/details/components/HeroTrailerPlayerSurface.android.kt"
    hero = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailHero.kt"

    # 2.39:1 picture inside a 16:9 frame needs about 1.35x to cover.
    # Match either the original block or the first fill pass.
    zoom_new = '''        // HERO_TRAILER_FILL_V2
        // Cover the hero. Cinematic trailers are often 2.39:1 inside a 16:9
        // frame, which leaves bars a 1.18x crop does not remove.
        val baseX = LetterboxDetector.zoomFor(embeddedXBand)
        val baseY = LetterboxDetector.zoomFor(embeddedYBand)
        val scaleX = maxOf(baseX, 1.36f)
        val scaleY = maxOf(baseY, 1.36f)
        textureTransform.setScale(
            scaleX,
            scaleY,
            textureView.width / 2f,
            textureView.height / 2f,
        )'''
    originals = [
        '''        val scaleX = LetterboxDetector.zoomFor(embeddedXBand)
        val scaleY = LetterboxDetector.zoomFor(embeddedYBand)
        textureTransform.setScale(
            scaleX,
            scaleY,
            textureView.width / 2f,
            0f,
        )''',
        '''        // // HERO_TRAILER_FILL_V1
        // Always crop a little past the edges so the trailer fills the hero
        // pill with no letterbox or pillarbox visible under the logo.
        val baseX = LetterboxDetector.zoomFor(embeddedXBand)
        val baseY = LetterboxDetector.zoomFor(embeddedYBand)
        val scaleX = maxOf(baseX, 1.18f)
        val scaleY = maxOf(baseY, 1.18f)
        textureTransform.setScale(
            scaleX,
            scaleY,
            textureView.width / 2f,
            textureView.height / 2f,
        )''',
        '''        // HERO_TRAILER_FILL_V1
        // Always crop a little past the edges so the trailer fills the hero
        // pill with no letterbox or pillarbox visible under the logo.
        val baseX = LetterboxDetector.zoomFor(embeddedXBand)
        val baseY = LetterboxDetector.zoomFor(embeddedYBand)
        val scaleX = maxOf(baseX, 1.18f)
        val scaleY = maxOf(baseY, 1.18f)
        textureTransform.setScale(
            scaleX,
            scaleY,
            textureView.width / 2f,
            textureView.height / 2f,
        )''',
    ]
    changed = False
    surface_text = surface.read_text(encoding="utf-8") if surface.is_file() else ""
    if "HERO_TRAILER_FILL_V2" in surface_text:
        print("Already applied HERO_TRAILER_FILL_V2")
    else:
        for old in originals:
            if old in surface_text:
                surface.write_text(surface_text.replace(old, zoom_new, 1), encoding="utf-8")
                print("Applied HERO_TRAILER_FILL_V2")
                changed = True
                break
        else:
            print("Target missing for HERO_TRAILER_FILL_V2")

    changed |= patch_once(
        hero,
        "HERO_TRAILER_FEATHER_V2",
        ".then(if (cinematicBackground) Modifier.featherArtwork() else Modifier),",
        ".then(Modifier.featherArtwork()), // HERO_TRAILER_FEATHER_V2",
    )
    changed |= patch_once(
        hero,
        "HERO_TRAILER_PLAYER_FILL_V2",
        """                            modifier = Modifier
                                .align(Alignment.TopCenter)
                                .fillMaxWidth()
                                .height(heroHeight)
                                .heroStretchZoom(stretchPx)
                                .graphicsLayer {
                                    translationY = scrollOffset() * 0.25f
                                },""",
        """                            modifier = Modifier
                                .align(Alignment.TopCenter)
                                .fillMaxSize()
                                .graphicsLayer {
                                    // HERO_TRAILER_PLAYER_FILL_V2
                                    alpha = trailerAlpha
                                    translationY = scrollOffset() * 0.25f
                                    clip = true
                                },""",
    )
    changed |= patch_once(
        hero,
        "HERO_TRAILER_FADE_V2",
        """            targetValue = if (trailerVisible) {
                if (isTablet) 200.dp else 156.dp
            } else {""",
        """            targetValue = if (trailerVisible) {
                // HERO_TRAILER_FADE_V2
                if (isTablet) 280.dp else 260.dp
            } else {""",
    )
    if not changed and "HERO_TRAILER_FILL_V2" not in (surface.read_text(encoding="utf-8") if surface.is_file() else ""):
        raise SystemExit(1)
    print("Hero trailer fill overlay finished")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
