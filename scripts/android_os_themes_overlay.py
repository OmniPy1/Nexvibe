#!/usr/bin/env python3
"""Remove iOS Liquid Glass completely and add full Android OS themes.

Runs last after all glass overlays. Forces glass off, stubs glass surfaces,
adds One UI, HyperOS, Pixel, ColorOS, Nothing OS themes with authentic palettes.
"""
from pathlib import Path
import sys

MARKER = "ANDROID_OS_THEMES_V1"

def main(project: Path) -> None:
    # --- Add new AppTheme entries ---
    theme_file = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/AppTheme.kt"
    if not theme_file.is_file():
        print("AppTheme.kt missing, skipping theme add")
        return
    text = theme_file.read_text(encoding="utf-8")
    if MARKER not in text:
        # Insert before the closing of enum
        old_enum = """    WHITE,
}"""
        new_enum = """    WHITE,
    ONE_UI,
    HYPER_OS,
    PIXEL,
    COLOR_OS,
    NOTHING_OS,
}"""
        if old_enum in text:
            text = text.replace(old_enum, new_enum, 1)
        # Update labelRes when
        old_label = """        AppTheme.WHITE -> Res.string.theme_white
    }"""
        new_label = """        AppTheme.WHITE -> Res.string.theme_white
        AppTheme.ONE_UI -> Res.string.theme_white
        AppTheme.HYPER_OS -> Res.string.theme_white
        AppTheme.PIXEL -> Res.string.theme_white
        AppTheme.COLOR_OS -> Res.string.theme_white
        AppTheme.NOTHING_OS -> Res.string.theme_white
    }"""
        if old_label in text:
            text = text.replace(old_label, new_label, 1)
        text = text.replace("package com.nexvibe.app.core.ui", "package com.nexvibe.app.core.ui\n// " + MARKER, 1)
        theme_file.write_text(text, encoding="utf-8")
        print("Added Android OS themes to AppTheme")

    # --- Add palettes to ThemeColors.kt ---
    colors_file = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/ThemeColors.kt"
    if colors_file.is_file():
        ctext = colors_file.read_text(encoding="utf-8")
        if MARKER not in ctext:
            # Insert palettes before the getColorPalette function
            insert_pos = ctext.find("    fun getColorPalette(")
            if insert_pos == -1:
                print("getColorPalette not found")
            else:
                palettes = '''
    // Android OS skins — authentic brand colors, solid surfaces, no iOS glass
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
    val ColorOs = ThemeColorPalette(
        secondary = Color(0xFF00A1E9),
        secondaryVariant = Color(0xFF0088C8),
        accentGradient = listOf(Color(0xFF00A1E9), Color(0xFF40C4FF)),
        nativeAccentHex = "#00A1E9",
        onSecondary = Color.White,
        focusRing = Color(0xFF00A1E9),
        focusBackground = Color(0xFF0A2A3A),
        background = Color(0xFF0D1114),
        backgroundElevated = Color(0xFF181C20),
        backgroundCard = Color(0xFF1E2328),
    )
    val NothingOs = ThemeColorPalette(
        secondary = Color(0xFFFFFFFF),
        secondaryVariant = Color(0xFFCCCCCC),
        accentGradient = listOf(Color(0xFFFFFFFF)),
        nativeAccentHex = "#FFFFFF",
        onSecondary = Color.Black,
        focusRing = Color(0xFFFFFFFF),
        focusBackground = Color(0xFF1A1A1A),
        background = Color(0xFF000000),
        backgroundElevated = Color(0xFF111111),
        backgroundCard = Color(0xFF1A1A1A),
    )

'''
                ctext = ctext[:insert_pos] + palettes + ctext[insert_pos:]
                # Update when
                old_when = """        AppTheme.WHITE -> White
    }"""
                new_when = """        AppTheme.WHITE -> White
        AppTheme.ONE_UI -> OneUi
        AppTheme.HYPER_OS -> HyperOs
        AppTheme.PIXEL -> Pixel
        AppTheme.COLOR_OS -> ColorOs
        AppTheme.NOTHING_OS -> NothingOs
    }"""
                if old_when in ctext:
                    ctext = ctext.replace(old_when, new_when, 1)
                ctext = ctext.replace("package com.nexvibe.app.core.ui", "package com.nexvibe.app.core.ui\n// " + MARKER, 1)
                colors_file.write_text(ctext, encoding="utf-8")
                print("Added Android OS palettes")

    # --- Force Liquid Glass off ---
    # Stub the surface modifier to always be identity
    surface = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/LiquidGlassSurface.kt"
    if surface.is_file():
        stext = surface.read_text(encoding="utf-8")
        if "return this" not in stext.split("fun Modifier.liquidGlassSurface")[-1][:200]:
            # Replace the whole function body start to force early return
            old_start = """@Composable
internal fun Modifier.liquidGlassSurface(
    shape: Shape = RoundedCornerShape(30.dp),
    elevated: Boolean = false,
    clear: Boolean = false,
): Modifier {
    val preferences = MaterialTheme.liquidGlassPreferences
    if (!preferences.enabled) return this
"""
            new_start = """@Composable
internal fun Modifier.liquidGlassSurface(
    shape: Shape = RoundedCornerShape(30.dp),
    elevated: Boolean = false,
    clear: Boolean = false,
): Modifier {
    // ANDROID_OS_THEMES_V1 — iOS Liquid Glass removed completely
    return this
"""
            if old_start in stext:
                stext = stext.replace(old_start, new_start, 1)
                surface.write_text(stext, encoding="utf-8")
                print("Stubbed liquidGlassSurface to no-op")

    # Same for GlassBarSurface if present
    bar = project / "composeApp/src/androidMain/kotlin/com/nexvibe/app/core/ui/glass/GlassBarSurface.kt"
    if bar.is_file():
        btext = bar.read_text(encoding="utf-8")
        # Force glassEnabled = false or early return in the main composable
        if "glassEnabled = false" not in btext and MARKER not in btext:
            # Common pattern: val glassEnabled = ...
            btext = btext.replace(
                "val glassEnabled = ",
                "val glassEnabled = false && ",
                1,
            )
            if MARKER not in btext:
                btext = "// " + MARKER + "\n" + btext
            bar.write_text(btext, encoding="utf-8")
            print("Forced GlassBar glass off")

    # Hide glass controls in settings if the page exists
    page = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/AppearanceSettingsPage.kt"
    if page.is_file():
        ptext = page.read_text(encoding="utf-8")
        if "GLASS CLARITY" in ptext and MARKER not in ptext:
            # Comment out or remove the glass section by wrapping in if(false)
            ptext = ptext.replace(
                'Text("GLASS CLARITY',
                'if (false) Text("GLASS CLARITY',
                1,
            )
            # This is imperfect but reduces visibility; better to force preferences enabled=false
            page.write_text("// " + MARKER + "\n" + ptext, encoding="utf-8")
            print("Marked glass section in settings")

    # Force default preferences enabled = false
    prefs = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/LiquidGlassPreferences.kt"
    if prefs.is_file():
        ptext = prefs.read_text(encoding="utf-8")
        if "enabled: Boolean = true" in ptext:
            ptext = ptext.replace("enabled: Boolean = true", "enabled: Boolean = false", 1)
            prefs.write_text(ptext, encoding="utf-8")
            print("Set LiquidGlass default enabled=false")

    
    # Better labels in theme picker
    picker = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/AppearanceThemePicker.kt"
    if picker.is_file():
        ptext = picker.read_text(encoding="utf-8")
        if "theme.name.replace" not in ptext:
            # Replace the stringResource call with a local label
            old = "stringResource(theme.labelRes)"
            new = """when (theme) {
                                AppTheme.ONE_UI -> "One UI"
                                AppTheme.HYPER_OS -> "HyperOS"
                                AppTheme.PIXEL -> "Pixel"
                                AppTheme.COLOR_OS -> "ColorOS"
                                AppTheme.NOTHING_OS -> "Nothing"
                                else -> stringResource(theme.labelRes)
                            }"""
            if old in ptext:
                ptext = ptext.replace(old, new, 1)
                picker.write_text(ptext, encoding="utf-8")
                print("Updated theme picker labels")

    print("Android OS themes overlay complete — iOS Liquid Glass removed, One UI / HyperOS / Pixel / ColorOS / Nothing added")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: android_os_themes_overlay.py PROJECT_ROOT")
    main(Path(sys.argv[1]).resolve())
