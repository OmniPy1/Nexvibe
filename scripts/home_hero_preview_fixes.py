#!/usr/bin/env python3
"""Keep phone hero artwork portrait-first and align Theme Studio Auto previews."""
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
source = hero.read_text()
if "import androidx.compose.ui.graphics.Color\n" not in source:
    patch(
        hero,
        "import androidx.compose.ui.graphics.Brush\n",
        "import androidx.compose.ui.graphics.Brush\nimport androidx.compose.ui.graphics.Color\n",
        "home hero Color import",
    )

# Do not override bannerFirst. The responsive source selection intentionally uses
# portrait posters on phones and landscape banners only on wider tablet layouts.
source = hero.read_text()
if "Home hero top poster fade" not in source and "Home hero top edge fade" not in source:
    bottom = """                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(layout.bottomFadeHeight)
                        .align(Alignment.BottomCenter)
"""
    top = """                // Home hero top poster fade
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

print("Phone hero retains portrait poster artwork, its 2:3 crop, and a single top fade; Theme Studio previews honor Auto/Light/Dark.")
