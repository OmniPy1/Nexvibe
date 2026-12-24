#!/usr/bin/env python3
"""Show the hero artwork 1:1. A 1.34x layer scale enlarges the decoded bitmap and makes HD art look soft."""
from pathlib import Path
import sys

MARKER = "HERO_SHARP_V1"

OLD = """                                    .fillMaxSize()
                                    .graphicsLayer {
                                        // Push the poster down so faces sit mid-screen, under the clock.
                                        scaleX = 1.34f
                                        scaleY = 1.34f
                                        translationY = size.height * 0.18f
                                        transformOrigin = androidx.compose.ui.graphics.TransformOrigin(0.5f, 0.5f)
                                    }
                                    .posterDrift(layerImageUrl, slide == currentItem)
"""

NEW = """                                    .fillMaxSize()
                                    // HERO_SHARP_V1: no extra scale. The bitmap is already the
                                    // original file, decoded to the hero size.
                                    .posterDrift(layerImageUrl, slide == currentItem)
"""


def main(project: Path) -> None:
    path = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/components/HomeHeroSection.kt"
    text = path.read_text(encoding="utf-8")
    if OLD not in text:
        if MARKER in text:
            print("Already applied", path.name)
            return
        raise SystemExit(f"Hero zoom block missing in {path}")
    path.write_text(text.replace(OLD, NEW, 1), encoding="utf-8")
    print("Removed hero upscale in", path.name)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: hero_sharp_fix.py PROJECT_ROOT")
    main(Path(sys.argv[1]).resolve())
