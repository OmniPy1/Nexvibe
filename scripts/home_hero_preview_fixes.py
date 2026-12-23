#!/usr/bin/env python3
"""Keep the phone hero portrait-led, avoid duplicate edge fades, and align Theme Studio preview modes."""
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
    "val bannerFirst = true // Landscape artwork first on phones; portrait poster is only a fallback.",
    "val bannerFirst = layout.isTablet || maxWidth > layout.heroHeight",
    "responsive poster/banner selection",
)

# The shared Liquid Glass patch already adds the status-bar fade. Remove the second,
# identical fade inserted by an earlier iteration so the poster is not over-darkened.
source = hero.read_text()
duplicate = """                // Home hero top edge fade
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
if duplicate in source:
    if source.count(duplicate) != 1:
        raise SystemExit("Home hero / preview fixes: duplicate top fade block is ambiguous")
    hero.write_text(source.replace(duplicate, "", 1))

appearance = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/AppearanceSettingsPage.kt"
patch(
    appearance,
    """    val glassDark = draftPreferences.appearance != LiquidGlassAppearance.LIGHT
""",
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
    """                        dark = true,
                        clarity = 100,
""",
    """                        dark = classicPalette.background.luminance() < 0.5f,
                        clarity = 100,
""",
    "Classic preview appearance",
)
print("Home hero restored to responsive portrait posters on phones, duplicate fade removed, and both previews honor Auto/Light/Dark.")
# Rebuild trigger: verify portrait hero selection and capture the native trailer player implementation.
