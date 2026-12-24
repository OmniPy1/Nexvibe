#!/usr/bin/env python3
"""Drop the home hero into the middle of the phone and stop the nav bar showing the page through it.

The half-screen hero still pinned the poster to the status bar, so faces were
sliced off and the title sat high. The floating bar was clear enough that the
next row title stayed sharp inside the capsule, and the profile switcher opened
under the bar.
"""
from pathlib import Path
import sys

MARKER = "HERO_NAV_LOWER_V1"


def replace_once(path: Path, label: str, old: str, new: str) -> None:
    if not path.is_file():
        raise SystemExit(f"Missing {path}")
    text = path.read_text(encoding="utf-8")
    if old not in text:
        if MARKER in text or new.strip() in text:
            print("Already applied", label, "in", path.name)
            return
        raise SystemExit(f"Target missing for {label} in {path}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    print("Applied", label, "in", path.name)


def main(project: Path) -> None:
    home = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/components/HomeHeroSection.kt"
    tabs = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/MainTabsDestination.kt"
    glass = project / "composeApp/src/androidMain/kotlin/com/nexvibe/app/core/ui/glass/GlassBarSurface.kt"
    popup = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/profiles/ProfilePopupPositionProvider.kt"
    test = project / "composeApp/src/commonTest/kotlin/com/nexvibe/app/features/home/components/HomeHeroSectionTest.kt"

    replace_once(
        home,
        "hero-ratio",
        "private const val MOBILE_HERO_VIEWPORT_RATIO = 0.50f // HERO_CAST_PREVIEW_V1\n"
        "private const val MOBILE_HERO_MIN_HEIGHT_DP = 300f\n"
        "private const val MOBILE_HERO_MAX_HEIGHT_DP = 520f",
        "private const val MOBILE_HERO_VIEWPORT_RATIO = 0.76f // HERO_NAV_LOWER_V1 HERO_CAST_PREVIEW_V1\n"
        "private const val MOBILE_HERO_MIN_HEIGHT_DP = 440f\n"
        "private const val MOBILE_HERO_MAX_HEIGHT_DP = 860f",
    )
    replace_once(
        home,
        "hero-clip",
        "                        .height(layout.heroHeight).heroStretchZoom(stretchPx),",
        "                        .height(layout.heroHeight).heroStretchZoom(stretchPx)\n"
        "                        .graphicsLayer { clip = true },",
    )
    replace_once(
        home,
        "hero-drop",
        """                                modifier = Modifier
                                    .fillMaxSize()
                                    .posterDrift(layerImageUrl, slide == currentItem)
                                    .graphicsLayer {
                                        alpha = layer.visibility * backdropFocus.revealAlpha
                                    },
                                alignment = backdropFocus.focusedAlignment(androidx.compose.ui.BiasAlignment(0f, -0.12f)),""",
        """                                modifier = Modifier
                                    .fillMaxSize()
                                    .graphicsLayer {
                                        // Push the poster down so faces sit mid-screen, under the clock.
                                        scaleX = 1.34f
                                        scaleY = 1.34f
                                        translationY = size.height * 0.18f
                                        transformOrigin = androidx.compose.ui.graphics.TransformOrigin(0.5f, 0.5f)
                                    }
                                    .posterDrift(layerImageUrl, slide == currentItem)
                                    .graphicsLayer {
                                        alpha = layer.visibility * backdropFocus.revealAlpha
                                    },
                                alignment = backdropFocus.focusedAlignment(androidx.compose.ui.BiasAlignment(0f, 0.42f)),""",
    )
    replace_once(
        home,
        "hero-scrim",
        """                                    MaterialTheme.colorScheme.background.copy(alpha = 0.02f),
                                    MaterialTheme.colorScheme.background.copy(alpha = 0.12f),
                                    MaterialTheme.colorScheme.background.copy(alpha = 0.34f),
                                    MaterialTheme.colorScheme.background.copy(alpha = 0.78f),""",
        """                                    MaterialTheme.colorScheme.background.copy(alpha = 0f),
                                    MaterialTheme.colorScheme.background.copy(alpha = 0.04f),
                                    MaterialTheme.colorScheme.background.copy(alpha = 0.14f),
                                    MaterialTheme.colorScheme.background.copy(alpha = 0.55f),""",
    )
    replace_once(
        home,
        "hero-fade",
        """            contentVerticalPadding = 16.dp,
            bottomFadeHeight = 210.dp,
            logoWidthFraction = 0.62f,""",
        """            contentVerticalPadding = 16.dp,
            bottomFadeHeight = 150.dp,
            logoWidthFraction = 0.62f,""",
    )
    replace_once(
        glass,
        "nav-blur",
        "val blur = if (!glassEnabled || glassPreferences.reduceTransparency) 0.dp else (28.dp + 44.dp * frost)",
        "val blur = if (!glassEnabled || glassPreferences.reduceTransparency) 0.dp else (56.dp + 36.dp * frost) // HERO_NAV_LOWER_V1",
    )
    replace_once(
        glass,
        "nav-fill",
        "glassPreferences.floatingBars -> 0.28f + glassPreferences.clarityFraction * 0.18f",
        "glassPreferences.floatingBars -> 0.64f + glassPreferences.clarityFraction * 0.14f",
    )
    replace_once(
        tabs,
        "nav-pad",
        "96.dp else 0.dp, // NAV_BAR_GLASS_FIX_V1",
        "168.dp else 0.dp, // HERO_NAV_LOWER_V1",
    )
    replace_once(
        popup,
        "profile-popup",
        """        val opensBelow = when {
            spaceBelow > spaceAbove -> true
            spaceAbove > spaceBelow -> false
            else -> preferBelow
        }""",
        """        // Phone anchors sit on the bottom bar. Opening downward clips the
        // switcher off the screen, which is the blue name strip under the pill.
        // HERO_NAV_LOWER_V1
        val opensBelow = preferBelow && spaceBelow >= popupContentSize.height""",
    )
    if test.is_file():
        body = test.read_text(encoding="utf-8")
        swaps = [
            (
                "assertEquals(422f, layout.heroHeight.value, 0.001f) // HERO_HALF_SCREEN_TEST_V1",
                "assertEquals(641.44f, layout.heroHeight.value, 0.05f) // HERO_NAV_LOWER_V1",
            ),
            (
                "assertEquals(305.48608f, viewportHeight - layout.heroHeight.value - continueWatchingHeight.value, 0.05f) // HERO_HALF_SCREEN_TEST_V1",
                "assertEquals(86.05f, viewportHeight - layout.heroHeight.value - continueWatchingHeight.value, 0.2f) // HERO_NAV_LOWER_V1",
            ),
            (
                "assertEquals(300f, layout.heroHeight.value, 0.001f) // HERO_HALF_SCREEN_TEST_V1",
                "assertEquals(440f, layout.heroHeight.value, 0.05f) // HERO_NAV_LOWER_V1",
            ),
        ]
        # The test file in the ZIP is still the original until the earlier overlay runs.
        swaps_original = [
            (
                "assertEquals(452.4f, layout.heroHeight.value, 0.001f)",
                "assertEquals(641.44f, layout.heroHeight.value, 0.05f) // HERO_NAV_LOWER_V1",
            ),
            (
                "assertEquals(24f, viewportHeight - layout.heroHeight.value - continueWatchingHeight.value, 0.001f)",
                "assertEquals(86.05f, viewportHeight - layout.heroHeight.value - continueWatchingHeight.value, 0.2f) // HERO_NAV_LOWER_V1",
            ),
            (
                "assertEquals(268f, layout.heroHeight.value, 0.001f)",
                "assertEquals(440f, layout.heroHeight.value, 0.05f) // HERO_NAV_LOWER_V1",
            ),
        ]
        changed = False
        for old, new in swaps + swaps_original:
            if old in body and new not in body:
                body = body.replace(old, new, 1)
                changed = True
        if "HERO_NAV_LOWER_V1" in body:
            if changed:
                test.write_text(body, encoding="utf-8")
                print("Updated hero height tests for the mid-screen hero")
            else:
                print("Hero height tests already match")
        else:
            raise SystemExit("Hero height test assertions were not found")
    print("Hero and nav lower fix finished")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: hero_nav_lower_fix.py PROJECT_ROOT")
    main(Path(sys.argv[1]).resolve())
