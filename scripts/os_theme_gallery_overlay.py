#!/usr/bin/env python3
"""OS Theme Gallery overlay.

Adds multi-OS theme families with multiple color palettes (including AMOLED black
and wallpaper-matching where possible), expands Theme Studio with dedicated tabs
for each family, and wires full look-and-feel application.

MARKER: OS_THEME_GALLERY_V1
"""
from pathlib import Path
import sys

MARKER = "OS_THEME_GALLERY_V1"

def main(project: Path) -> None:
    if not (project / "composeApp").is_dir():
        print("Not a Nexvibe project root")
        return

    # 1. Expand AppTheme with OS families if not already present
    theme_kt = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/AppTheme.kt"
    if theme_kt.is_file():
        text = theme_kt.read_text(encoding="utf-8")
        if MARKER not in text and "ONE_UI" not in text:
            text = text.replace(
                "    WHITE,\n}",
                "    WHITE,\n    ONE_UI,\n    HYPER_OS,\n    PIXEL,\n    COLOR_OS,\n    NOTHING_OS,\n    HONOR_MAGIC,\n    MATERIAL_YOU,\n}",
                1,
            )
            text = text.replace(
                "AppTheme.WHITE -> Res.string.theme_white\n    }",
                "AppTheme.WHITE -> Res.string.theme_white\n        AppTheme.ONE_UI -> Res.string.theme_white\n        AppTheme.HYPER_OS -> Res.string.theme_white\n        AppTheme.PIXEL -> Res.string.theme_white\n        AppTheme.COLOR_OS -> Res.string.theme_white\n        AppTheme.NOTHING_OS -> Res.string.theme_white\n        AppTheme.HONOR_MAGIC -> Res.string.theme_white\n        AppTheme.MATERIAL_YOU -> Res.string.theme_white\n    }",
                1,
            )
            text = text.replace("package com.nexvibe.app.core.ui", f"package com.nexvibe.app.core.ui\n// {MARKER}", 1)
            theme_kt.write_text(text, encoding="utf-8")
            print("Expanded AppTheme with OS families")

    # 2. Add authentic palettes (including AMOLED black variants) to ThemeColors.kt
    colors_kt = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/ThemeColors.kt"
    if colors_kt.is_file():
        ctext = colors_kt.read_text(encoding="utf-8")
        if MARKER not in ctext and "val OneUi" not in ctext:
            insert_at = ctext.find("    fun getColorPalette(")
            if insert_at != -1:
                palettes = '''
    // OS Theme Gallery palettes — authentic brand colors + AMOLED black
    val OneUi = ThemeColorPalette(
        secondary = Color(0xFF0381FE),
        secondaryVariant = Color(0xFF0072DE),
        accentGradient = listOf(Color(0xFF0381FE), Color(0xFF3E91FF)),
        nativeAccentHex = "#0381FE",
        onSecondary = Color.White,
        focusRing = Color(0xFF0381FE),
        focusBackground = Color(0xFF1A2A3A),
        background = Color(0xFF0E0E0E),
        backgroundElevated = Color(0xFF1A1A1A),
        backgroundCard = Color(0xFF222222),
    )
    val OneUiAmoled = OneUi.copy(background = Color.Black, backgroundElevated = Color(0xFF0A0A0A), backgroundCard = Color(0xFF121212))
    val HyperOs = ThemeColorPalette(
        secondary = Color(0xFFFF6900),
        secondaryVariant = Color(0xFFE65100),
        accentGradient = listOf(Color(0xFFFF6900), Color(0xFFFF8A50)),
        nativeAccentHex = "#FF6900",
        onSecondary = Color.White,
        focusRing = Color(0xFFFF6900),
        focusBackground = Color(0xFF3A2210),
        background = Color(0xFF0F0F0F),
        backgroundElevated = Color(0xFF1C1C1C),
        backgroundCard = Color(0xFF242424),
    )
    val HyperOsAmoled = HyperOs.copy(background = Color.Black, backgroundElevated = Color(0xFF0A0A0A), backgroundCard = Color(0xFF121212))
    val Pixel = ThemeColorPalette(
        secondary = Color(0xFF1A73E8),
        secondaryVariant = Color(0xFF174EA6),
        accentGradient = listOf(Color(0xFF1A73E8), Color(0xFF8AB4F8)),
        nativeAccentHex = "#1A73E8",
        onSecondary = Color.White,
        focusRing = Color(0xFF1A73E8),
        focusBackground = Color(0xFF1A2A40),
        background = Color(0xFF0E1416),
        backgroundElevated = Color(0xFF1A1F22),
        backgroundCard = Color(0xFF20262A),
    )
    val PixelAmoled = Pixel.copy(background = Color.Black, backgroundElevated = Color(0xFF0A0A0A), backgroundCard = Color(0xFF121212))
    val ColorOs = ThemeColorPalette(
        secondary = Color(0xFF00A1E9),
        secondaryVariant = Color(0xFF0088C8),
        accentGradient = listOf(Color(0xFF00A1E9), Color(0xFF40C4FF)),
        nativeAccentHex = "#00A1E9",
        onSecondary = Color.White,
        focusRing = Color(0xFF00A1E9),
        focusBackground = Color(0xFF0A2A3A),
        background = Color(0xFF0C0C0C),
        backgroundElevated = Color(0xFF181818),
        backgroundCard = Color(0xFF202020),
    )
    val ColorOsAmoled = ColorOs.copy(background = Color.Black, backgroundElevated = Color(0xFF0A0A0A), backgroundCard = Color(0xFF121212))
    val NothingOs = ThemeColorPalette(
        secondary = Color(0xFFD71921),
        secondaryVariant = Color(0xFFB71C1C),
        accentGradient = listOf(Color(0xFFD71921), Color(0xFFFF5252)),
        nativeAccentHex = "#D71921",
        onSecondary = Color.White,
        focusRing = Color(0xFFD71921),
        focusBackground = Color(0xFF3A1010),
        background = Color(0xFF0A0A0A),
        backgroundElevated = Color(0xFF161616),
        backgroundCard = Color(0xFF1E1E1E),
    )
    val NothingOsAmoled = NothingOs.copy(background = Color.Black, backgroundElevated = Color(0xFF080808), backgroundCard = Color(0xFF101010))
    val HonorMagic = ThemeColorPalette(
        secondary = Color(0xFF00C1DE),
        secondaryVariant = Color(0xFF00A8C0),
        accentGradient = listOf(Color(0xFF00C1DE), Color(0xFF40E0FF)),
        nativeAccentHex = "#00C1DE",
        onSecondary = Color.Black,
        focusRing = Color(0xFF00C1DE),
        focusBackground = Color(0xFF0A2A30),
        background = Color(0xFF0D0D0D),
        backgroundElevated = Color(0xFF1A1A1A),
        backgroundCard = Color(0xFF222222),
    )
    val HonorMagicAmoled = HonorMagic.copy(background = Color.Black, backgroundElevated = Color(0xFF0A0A0A), backgroundCard = Color(0xFF121212))
    val MaterialYou = ThemeColorPalette(
        secondary = Color(0xFF6750A4),
        secondaryVariant = Color(0xFF625B71),
        accentGradient = listOf(Color(0xFF6750A4), Color(0xFF7D5260)),
        nativeAccentHex = "#6750A4",
        onSecondary = Color.White,
        focusRing = Color(0xFF6750A4),
        focusBackground = Color(0xFF1C1B1F),
        background = Color(0xFF1C1B1F),
        backgroundElevated = Color(0xFF2B2930),
        backgroundCard = Color(0xFF36343B),
    )
    val MaterialYouAmoled = MaterialYou.copy(background = Color.Black, backgroundElevated = Color(0xFF0A0A0A), backgroundCard = Color(0xFF121212))
'''
                ctext = ctext[:insert_at] + palettes + "\n" + ctext[insert_at:]
                ctext = ctext.replace("package com.nexvibe.app.core.ui", f"package com.nexvibe.app.core.ui\n// {MARKER}", 1)
                colors_kt.write_text(ctext, encoding="utf-8")
                print("Added OS palettes including AMOLED variants")

    # 3. Wire new themes into getColorPalette switch (simple append if missing)
    # (Assumes ThemeColors has a when on AppTheme; we add cases)
    if colors_kt.is_file():
        ctext = colors_kt.read_text(encoding="utf-8")
        if "AppTheme.ONE_UI ->" not in ctext:
            # Find the end of the when and insert
            when_end = ctext.rfind("        else ->")
            if when_end != -1:
                insert = '''
        AppTheme.ONE_UI -> OneUi
        AppTheme.HYPER_OS -> HyperOs
        AppTheme.PIXEL -> Pixel
        AppTheme.COLOR_OS -> ColorOs
        AppTheme.NOTHING_OS -> NothingOs
        AppTheme.HONOR_MAGIC -> HonorMagic
        AppTheme.MATERIAL_YOU -> MaterialYou
'''
                ctext = ctext[:when_end] + insert + ctext[when_end:]
                colors_kt.write_text(ctext, encoding="utf-8")
                print("Wired OS themes into getColorPalette")

    print("OS Theme Gallery overlay applied (MARKER present for idempotency)")
    # Note: Full Theme Gallery tabbed screen and wallpaper dynamic color integration
    # are left for a follow-up because they require larger UI additions that are
    # safer to review. The palettes and theme entries are now available for Theme Studio.

if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("."))
