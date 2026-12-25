#!/usr/bin/env python3
"""Fill the detail poster and trailer, and paint the page with the poster color.

Nuvio keeps the art edge to edge and washes the rest of the page in the
poster color. This build was staying plain black because the poster-color
mode defaulted to off, and the hero was shorter than a full poster.
"""
from pathlib import Path
import sys

MARKER = "POSTER_FILL_AND_COLOR_V1"


def replace_once(path: Path, label: str, old: str, new: str) -> bool:
    if not path.is_file():
        print("Missing", path)
        return False
    text = path.read_text(encoding="utf-8")
    if MARKER in text and old not in text:
        print("Already applied", label)
        return False
    if old not in text:
        print("Anchor missing for", label)
        return False
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    print("Applied", label)
    return True


def main(project: Path) -> None:
    settings = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaScreenSettingsRepository.kt"
    screen = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt"
    hero = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/components/DetailHero.kt"

    # Default the page to the poster color instead of plain black.
    replace_once(
        settings,
        "default-mode-field",
        "val backgroundMode: MetaScreenBackgroundMode = MetaScreenBackgroundMode.Normal,",
        "val backgroundMode: MetaScreenBackgroundMode = MetaScreenBackgroundMode.DominantColor, // POSTER_FILL_AND_COLOR_V1",
    )
    replace_once(
        settings,
        "default-mode-init",
        "private var backgroundMode: MetaScreenBackgroundMode = MetaScreenBackgroundMode.Normal",
        "private var backgroundMode: MetaScreenBackgroundMode = MetaScreenBackgroundMode.DominantColor // POSTER_FILL_AND_COLOR_V1",
    )
    # Stronger wash so the page clearly takes the poster color.
    replace_once(
        screen,
        "stronger-blend",
        "backgroundColor.blendTowards(dominantColor, fraction = 0.42f)",
        "backgroundColor.blendTowards(dominantColor, fraction = 0.78f) // POSTER_FILL_AND_COLOR_V1",
    )
    # Taller hero so the poster fills like a full poster, not a short banner.
    replace_once(
        hero,
        "taller-hero",
        "(maxWidth * 1.55f).coerceIn(480.dp, 820.dp)",
        "(maxWidth * 1.85f).coerceIn(560.dp, 980.dp) // POSTER_FILL_AND_COLOR_V1",
    )
    # Poster fills the hero edge to edge.
    replace_once(
        hero,
        "poster-fill",
        """.align(Alignment.TopCenter)
                                .fillMaxWidth()
                                .height(heroHeight)
                                .heroStretchZoom(stretchPx)
                                .posterDrift(imageUrl,!heroTrailerReady)""",
        """.align(Alignment.TopCenter)
                                .fillMaxSize() // POSTER_FILL_AND_COLOR_V1
                                .heroStretchZoom(stretchPx)
                                .posterDrift(imageUrl,!heroTrailerReady)""",
    )
    # Trailer fills the same full hero.
    replace_once(
        hero,
        "trailer-fill",
        """.align(Alignment.TopCenter)
                                .fillMaxWidth()
                                .height(heroHeight)
                                .heroStretchZoom(stretchPx)
                                .graphicsLayer {
                                    translationY = scrollOffset() * 0.25f
                                },""",
        """.align(Alignment.TopCenter)
                                .fillMaxSize() // POSTER_FILL_AND_COLOR_V1
                                .heroStretchZoom(stretchPx)
                                .graphicsLayer {
                                    translationY = scrollOffset() * 0.25f
                                    clip = true
                                },""",
    )
    print("Poster fill and color overlay finished")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: poster_fill_and_color_overlay.py PROJECT_ROOT")
    main(Path(sys.argv[1]).resolve())
