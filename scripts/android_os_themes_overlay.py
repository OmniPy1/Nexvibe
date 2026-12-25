#!/usr/bin/env python3
"""Completely disable iOS Liquid Glass and keep Android OS color themes compiling.

Runs last. Glass overlays earlier in the build may reintroduce surfaces, backdrops,
and enabled=true defaults. This script forces every one of those paths off and
adds the OS themes with exhaustive when-branches so the project still builds.
"""
from pathlib import Path
import re
import sys
from typing import Optional

MARKER = "LIQUID_GLASS_REMOVED_V2"


def read(path: Path) -> Optional[str]:
    if not path.is_file():
        return None
    return path.read_text(encoding="utf-8")


def write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def stub_liquid_glass_surface(project: Path) -> None:
    path = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/LiquidGlassSurface.kt"
    text = read(path)
    if text is None:
        print("LiquidGlassSurface.kt missing")
        return
    if "return this // LIQUID_GLASS_REMOVED" in text and "val preferences = MaterialTheme.liquidGlassPreferences" not in text.split("fun Modifier.liquidGlassSurface", 1)[-1][:500]:
        print("liquidGlassSurface already stubbed")
        return
    match = re.search(r"@Composable\s+internal fun Modifier\.liquidGlassSurface\(", text)
    if not match:
        print("WARN liquidGlassSurface signature not found")
        return
    paren = text.find("(", match.end() - 1)
    depth = 0
    i = paren
    while i < len(text):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                break
        i += 1
    brace = text.find("{", i)
    if brace == -1:
        print("WARN liquidGlassSurface body not found")
        return
    depth = 0
    j = brace
    while j < len(text):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                break
        j += 1
    signature = text[match.start():brace + 1]
    replacement = signature + "\n    return this // LIQUID_GLASS_REMOVED\n}\n"
    text = text[:match.start()] + replacement + text[j + 1:]
    write(path, text)
    print("Stubbed liquidGlassSurface")


def force_theme_root(project: Path) -> None:
    path = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/Theme.kt"
    text = read(path)
    if text is None:
        print("Theme.kt missing")
        return
    old = "val useGlass = liquidGlassPreferences.enabled"
    new = "val useGlass = false // LIQUID_GLASS_REMOVED"
    if old in text:
        text = text.replace(old, new, 1)
        print("Forced NuvioTheme useGlass = false")
    elif new in text:
        print("NuvioTheme already ignores glass")
    else:
        print("WARN useGlass assignment not found")
    write(path, text)


def force_preferences(project: Path) -> None:
    path = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/LiquidGlassPreferences.kt"
    text = read(path)
    if text is None:
        return
    old = "enabled = parts[1].toBooleanStrictOrNull() ?: false,"
    new = "enabled = false, // LIQUID_GLASS_REMOVED"
    if old in text:
        text = text.replace(old, new, 1)
        print("Saved glass preference can no longer turn glass on")
    elif new in text:
        print("decode already forces glass off")
    if "val enabled: Boolean = true" in text:
        text = text.replace("val enabled: Boolean = true", "val enabled: Boolean = false", 1)
    write(path, text)


def force_repository(project: Path) -> None:
    path = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/ThemeSettingsRepository.kt"
    text = read(path)
    if text is None:
        return
    old = """        val normalized = preferences.copy(
            clarity = preferences.clarity.coerceIn(0, 100),
            tintStrength = preferences.tintStrength.coerceIn(0, 100),
        )"""
    new = """        val normalized = preferences.copy(
            enabled = false, // LIQUID_GLASS_REMOVED
            clarity = preferences.clarity.coerceIn(0, 100),
            tintStrength = preferences.tintStrength.coerceIn(0, 100),
        )"""
    if old in text and "enabled = false, // LIQUID_GLASS_REMOVED" not in text:
        text = text.replace(old, new, 1)
        print("setLiquidGlassPreferences ignores enabled=true")
    tint_old = """        AppTheme.WHITE, AppTheme.CUSTOM -> LiquidGlassTint.MATCH_CURRENT
    }"""
    tint_new = """        AppTheme.WHITE, AppTheme.CUSTOM -> LiquidGlassTint.MATCH_CURRENT
        else -> LiquidGlassTint.MATCH_CURRENT
    }"""
    if tint_old in text and "else -> LiquidGlassTint.MATCH_CURRENT" not in text:
        text = text.replace(tint_old, tint_new, 1)
        print("defaultGlassFor stays exhaustive for OS themes")
    text = text.replace(
        """    return LiquidGlassPreferences(
        enabled = true,""",
        """    return LiquidGlassPreferences(
        enabled = false, // LIQUID_GLASS_REMOVED""",
        1,
    )
    write(path, text)


def force_call_sites(project: Path) -> None:
    roots = [
        project / "composeApp/src/commonMain",
        project / "composeApp/src/androidMain",
        project / "composeApp/src/fullCommonMain",
        project / "composeApp/src/androidFull",
    ]
    old = "val glassEnabled = MaterialTheme.liquidGlassPreferences.enabled"
    new = "val glassEnabled = false // LIQUID_GLASS_REMOVED"
    bar_old = "val glassEnabled = glassPreferences.enabled"
    bar_new = "val glassEnabled = false // LIQUID_GLASS_REMOVED"
    changed = 0
    for root in roots:
        if not root.is_dir():
            continue
        for path in root.rglob("*.kt"):
            text = path.read_text(encoding="utf-8")
            updated = text.replace(old, new).replace(bar_old, bar_new)
            if updated != text:
                path.write_text(updated, encoding="utf-8")
                changed += 1
    print(f"Forced glassEnabled=false in {changed} files")


def hide_glass_studio(project: Path) -> None:
    path = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/AppearanceSettingsPage.kt"
    text = read(path)
    if text is None:
        return
    old = """    item {
        val liquidGlassPreferences by ThemeSettingsRepository.liquidGlassPreferences.collectAsStateWithLifecycle()"""
    new = """    if (false) item { // LIQUID_GLASS_REMOVED
        val liquidGlassPreferences by ThemeSettingsRepository.liquidGlassPreferences.collectAsStateWithLifecycle()"""
    if old in text:
        text = text.replace(old, new, 1)
        print("Hid Theme Studio / Liquid Glass settings")
    elif "if (false) item { // LIQUID_GLASS_REMOVED" in text:
        print("Theme Studio already hidden")
    else:
        print("WARN Theme Studio item not found")
    write(path, text)


def add_os_themes(project: Path) -> None:
    theme = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/AppTheme.kt"
    text = read(theme)
    if text is None:
        return
    if "ONE_UI" not in text:
        old_enum = "    WHITE,\n}"
        new_enum = """    WHITE,
    ONE_UI,
    HYPER_OS,
    PIXEL,
    COLOR_OS,
    NOTHING_OS,
}"""
        if old_enum not in text:
            print("WARN AppTheme enum ending not found")
        else:
            text = text.replace(old_enum, new_enum, 1)
        old_label = "        AppTheme.WHITE -> Res.string.theme_white\n    }"
        new_label = """        AppTheme.WHITE -> Res.string.theme_white
        AppTheme.ONE_UI -> Res.string.theme_white
        AppTheme.HYPER_OS -> Res.string.theme_white
        AppTheme.PIXEL -> Res.string.theme_white
        AppTheme.COLOR_OS -> Res.string.theme_white
        AppTheme.NOTHING_OS -> Res.string.theme_white
    }"""
        if old_label in text:
            text = text.replace(old_label, new_label, 1)
        if MARKER not in text:
            text = text.replace(
                "package com.nexvibe.app.core.ui",
                "package com.nexvibe.app.core.ui\n// " + MARKER,
                1,
            )
        write(theme, text)
        print("Added Android OS themes")
    else:
        print("OS themes already on AppTheme")

    colors = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/ThemeColors.kt"
    ctext = read(colors)
    if ctext is None:
        return
    if "val OneUi" not in ctext:
        insert_at = ctext.find("    fun getColorPalette(")
        if insert_at == -1:
            print("WARN getColorPalette not found")
        else:
            palettes = '''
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
        secondary = Color(0xFFD71921),
        secondaryVariant = Color(0xFFB71C1C),
        accentGradient = listOf(Color(0xFFD71921), Color(0xFFFF5252)),
        nativeAccentHex = "#D71921",
        onSecondary = Color.White,
        focusRing = Color(0xFFD71921),
        focusBackground = Color(0xFF3A1010),
        background = Color.Black,
        backgroundElevated = Color(0xFF111111),
        backgroundCard = Color(0xFF1A1A1A),
    )

'''
            ctext = ctext[:insert_at] + palettes + ctext[insert_at:]
    old_when = "        AppTheme.WHITE -> White\n    }"
    new_when = """        AppTheme.WHITE -> White
        AppTheme.ONE_UI -> OneUi
        AppTheme.HYPER_OS -> HyperOs
        AppTheme.PIXEL -> Pixel
        AppTheme.COLOR_OS -> ColorOs
        AppTheme.NOTHING_OS -> NothingOs
    }"""
    if "AppTheme.ONE_UI ->" not in ctext and old_when in ctext:
        ctext = ctext.replace(old_when, new_when, 1)
        print("Wired OS palettes")
    if MARKER not in ctext:
        ctext = ctext.replace(
            "package com.nexvibe.app.core.ui",
            "package com.nexvibe.app.core.ui\n// " + MARKER,
            1,
        )
    write(colors, ctext)

    picker = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/AppearanceThemePicker.kt"
    ptext = read(picker)
    if ptext and "theme.name.replace" not in ptext and "AppTheme.ONE_UI -> \"One UI\"" not in ptext:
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
            write(picker, ptext)
            print("OS theme names show in the picker")


def main(project: Path) -> None:
    if not (project / "composeApp").is_dir():
        print("Not a Nexvibe project, skipping")
        return
    add_os_themes(project)
    stub_liquid_glass_surface(project)
    force_theme_root(project)
    force_preferences(project)
    force_repository(project)
    force_call_sites(project)
    hide_glass_studio(project)
    print("Liquid Glass removed. OS color themes remain.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: strip_liquid_glass_overlay.py PROJECT_ROOT")
    main(Path(sys.argv[1]).resolve())
