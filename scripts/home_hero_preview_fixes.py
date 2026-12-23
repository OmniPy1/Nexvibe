#!/usr/bin/env python3
"""Fix Nexvibe's phone hero artwork selection and theme preview appearance modes."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: home_hero_preview_fixes.py PROJECT_ROOT")
root = Path(sys.argv[1]).resolve()

def patch(path: Path, old: str, new: str, label: str) -> None:
    if not path.is_file():
        raise SystemExit(f"Home hero / preview fixes: missing {path.relative_to(root)}")
    source = path.read_text()
    if new in source and old not in source:
        return
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"Home hero / preview fixes: expected one {label} anchor, found {count}")
    path.write_text(source.replace(old, new, 1))

hero = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/components/HomeHeroSection.kt"
patch(
    hero,
    "import androidx.compose.ui.graphics.Brush\n",
    "import androidx.compose.ui.graphics.Brush\nimport androidx.compose.ui.graphics.Color\n",
    "home hero Color import",
)
patch(
    hero,
    "        val bannerFirst = layout.isTablet || maxWidth > layout.heroHeight\n",
    "        val bannerFirst = true // Landscape artwork first on phones; portrait poster is only a fallback.\n",
    "mobile hero artwork selection",
)
source = hero.read_text()
top_marker = "                // Home hero top edge fade\n"
if top_marker not in source:
    bottom = """                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(layout.bottomFadeHeight)
                        .align(Alignment.BottomCenter)
"""
    top = """                // Home hero top edge fade
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(144.dp)
                        .align(Alignment.TopCenter)
                        .background(
                            Brush.verticalGradient(
                                colors = listOf(
                                    MaterialTheme.colorScheme.background.copy(alpha = 0.80f),
                                    MaterialTheme.colorScheme.background.copy(alpha = 0.28f),
                                    Color.Transparent,
                                ),
                            ),
                        ),
                )

"""
    if source.count(bottom) != 1:
        raise SystemExit("Home hero / preview fixes: expected one bottom fade insertion point")
    hero.write_text(source.replace(bottom, top + bottom, 1))

appearance = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/AppearanceSettingsPage.kt"
patch(
    appearance,
    "    val glassDark = draftPreferences.appearance != LiquidGlassAppearance.LIGHT\n",
    """    val glassDark = when (draftPreferences.appearance) {
        LiquidGlassAppearance.SYSTEM -> classicPalette.background.luminance() < 0.5f
        LiquidGlassAppearance.LIGHT -> false
        LiquidGlassAppearance.DARK -> true
    }
""",
    "Liquid Glass Auto preview appearance",
)
patch(
    appearance,
    "                        dark = true,\n                        clarity = 100,\n",
    "                        dark = classicPalette.background.luminance() < 0.5f,\n                        clarity = 100,\n",
    "Classic preview appearance",
)
print("Home hero now prefers landscape banners, blends its top edge, and both Theme Studio previews honor Auto/Light/Dark.")
# Rebuild trigger: validate the portrait poster and mobile hero rendering changes.
