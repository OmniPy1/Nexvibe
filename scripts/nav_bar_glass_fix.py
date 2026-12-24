#!/usr/bin/env python3
"""Fix the floating nav bar under Liquid Glass.

The bar was a flat gray pill. Content labels bled through it without blur,
and the last card sat under the bar. This pass:
- lowers the floating-bar fill so the haze shows through
- raises the blur radius so text under the bar is obscured
- clips the bar to its capsule
- pads content so the last item clears the bar
"""
from pathlib import Path
import sys

MARKER = "NAV_BAR_GLASS_FIX_V1"

def replace_once(path: Path, old: str, new: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    if MARKER in text and label != "padding":
        print("Already applied", path.name)
        return
    if old not in text:
        raise SystemExit(f"Target missing for {label} in {path}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    print("Applied", label)

def main(project: Path) -> None:
    bar = project / "composeApp/src/androidMain/kotlin/com/nexvibe/app/core/ui/glass/GlassBarSurface.kt"
    tabs = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/MainTabsDestination.kt"
    if not bar.is_file():
        raise SystemExit("GlassBarSurface missing")

    # Stronger blur, lower fill, clip to capsule. Marker keeps it idempotent.
    old_else = """    } else {
        // LIQUID_GLASS_MATERIAL_V1 regular variant: blur, lift luminosity, keep a specular rim.
        val dark = MaterialTheme.colorScheme.background.luminance() < 0.5f
        val frost = glassPreferences.frostFraction
        val highlight = glassPreferences.highlightFraction
        val blur = if (!glassEnabled || glassPreferences.reduceTransparency) 0.dp else (12.dp + 26.dp * frost)
        val lift = if (glassPreferences.reduceTransparency) 0f else if (dark) 0.06f + highlight * 0.05f else 0.16f + highlight * 0.12f
        val fillAlpha = when {
            !glassEnabled -> if (hazeState != null) 0.55f else 0.82f
            glassPreferences.reduceTransparency -> 0.94f
            glassPreferences.floatingBars -> 0.10f + glassPreferences.clarityFraction * 0.22f
            else -> 0.28f + glassPreferences.clarityFraction * 0.30f
        }
        Box(
            modifier
                .then(
                    if (hazeState != null && blur > 0.dp) {
                        Modifier.barBackdrop(
                            hazeState,
                            blur,
                            glassSurface,
                            tint.copy(alpha = tintAlpha + lift),
                            if (glassEnabled) 0.06f else 0f,
                        )
                    } else {
                        Modifier
                    },
                )
                .drawWithCache {
                    onDrawBehind {
                        drawRect((if (glassEnabled) glassSurface else GlassSurfaceColor).copy(alpha = fillAlpha))
                        if (glassEnabled) drawRect(Color.White.copy(alpha = lift))
                        if (glassEnabled) drawRect(tint.copy(alpha = tintAlpha))
                        if (glassEnabled) {
                            drawRect(
                                Color.White.copy(alpha = 0.22f + highlight * 0.35f),
                                size = androidx.compose.ui.geometry.Size(size.width, 1.25.dp.toPx()),
                            )
                        }
                    }
                },
        )
    }"""
    new_else = """    } else {
        // NAV_BAR_GLASS_FIX_V1: floating bar stays clear, blur is strong enough to hide text.
        val dark = MaterialTheme.colorScheme.background.luminance() < 0.5f
        val frost = glassPreferences.frostFraction
        val highlight = glassPreferences.highlightFraction
        val blur = if (!glassEnabled || glassPreferences.reduceTransparency) 0.dp else (20.dp + 34.dp * frost)
        val lift = if (glassPreferences.reduceTransparency) 0f else if (dark) 0.04f + highlight * 0.04f else 0.12f + highlight * 0.10f
        val fillAlpha = when {
            !glassEnabled -> if (hazeState != null) 0.42f else 0.78f
            glassPreferences.reduceTransparency -> 0.94f
            glassPreferences.floatingBars -> 0.04f + glassPreferences.clarityFraction * 0.12f
            else -> 0.18f + glassPreferences.clarityFraction * 0.22f
        }
        val capsule = androidx.compose.foundation.shape.RoundedCornerShape(50)
        Box(
            modifier
                .clip(capsule)
                .then(
                    if (hazeState != null && blur > 0.dp) {
                        Modifier.barBackdrop(
                            hazeState,
                            blur,
                            glassSurface,
                            tint.copy(alpha = tintAlpha + lift),
                            if (glassEnabled) 0.04f else 0f,
                        )
                    } else {
                        Modifier
                    },
                )
                .drawWithCache {
                    onDrawBehind {
                        drawRect((if (glassEnabled) glassSurface else GlassSurfaceColor).copy(alpha = fillAlpha))
                        if (glassEnabled) drawRect(Color.White.copy(alpha = lift))
                        if (glassEnabled) drawRect(tint.copy(alpha = tintAlpha))
                        if (glassEnabled) {
                            drawRect(
                                Color.White.copy(alpha = 0.28f + highlight * 0.30f),
                                size = androidx.compose.ui.geometry.Size(size.width, 1.25.dp.toPx()),
                            )
                        }
                    }
                }
                .border(1.dp, Color.White.copy(alpha = if (glassEnabled) 0.22f else 0.08f), capsule),
        )
    }"""
    replace_once(bar, old_else, new_else, "bar-fill")

    # Content needs more room under a floating bar so the last card is not cut.
    if tabs.is_file():
        old_pad = "LocalNuvioBottomNavigationOverlayPadding provides if (useNativeBottomTabs) 49.dp else if (!isTabletLayout && navBarStyleSetting != NavBarStyle.CLASSIC) 72.dp else 0.dp"
        new_pad = "LocalNuvioBottomNavigationOverlayPadding provides if (useNativeBottomTabs) 49.dp else if (!isTabletLayout && navBarStyleSetting != NavBarStyle.CLASSIC) 96.dp else 0.dp // NAV_BAR_GLASS_FIX_V1"
        text = tabs.read_text(encoding="utf-8")
        if "NAV_BAR_GLASS_FIX_V1" not in text:
            if old_pad not in text:
                print("Padding anchor missing, skipping")
            else:
                tabs.write_text(text.replace(old_pad, new_pad, 1), encoding="utf-8")
                print("Applied content padding")
        else:
            print("Padding already applied")

    print("Nav bar glass fix finished")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: nav_bar_glass_fix.py PROJECT_ROOT")
    main(Path(sys.argv[1]).resolve())
