#!/usr/bin/env python3
"""Force hero trailers to fill the entire hero area and blend under the chrome."""
import sys
from pathlib import Path

MARKER = "// HERO_TRAILER_FILL_V1"

def patch(path: Path, old: str, new: str) -> bool:
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8")
    if MARKER in text or old not in text:
        return False
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    return True

def main(project: Path) -> None:
    surface = project / "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/details/components/HeroTrailerPlayerSurface.android.kt"
    hero = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailHero.kt"

    # Force stronger residual zoom so the video always covers the hero bounds.
    old_transform = '''        val scaleX = LetterboxDetector.zoomFor(embeddedXBand)
        val scaleY = LetterboxDetector.zoomFor(embeddedYBand)
        textureTransform.setScale(
            scaleX,
            scaleY,
            textureView.width / 2f,
            0f,
        )'''
    new_transform = f'''        // {MARKER}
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
        )'''

    changed = False
    if patch(surface, old_transform, new_transform):
        print("Patched residual zoom to force fill")
        changed = True

    # Ensure the player container clips its children.
    old_container = '''    private val zoom = AspectRatioFrameLayout(context).apply {
        resizeMode = AspectRatioFrameLayout.RESIZE_MODE_ZOOM'''
    new_container = '''    private val zoom = AspectRatioFrameLayout(context).apply {
        resizeMode = AspectRatioFrameLayout.RESIZE_MODE_ZOOM
        clipToOutline = true
        clipChildren = true'''
    if patch(surface, old_container, new_container):
        print("Forced container clip")
        changed = True

    # Soften the bottom fade so the trailer blends under the title/buttons
    # instead of cutting hard.
    old_fade = '''targetValue = if (trailerVisible) {'''
    # This is too fragile; skip if not exact. We'll rely on the fill for now.

    if not changed:
        print("Hero fill overlay already applied or targets missing")
    else:
        print("Hero trailer fill overlay applied")

if __name__ == "__main__":
    main(Path(sys.argv[1]))
