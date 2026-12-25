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



GALLERY_KT = r"""package com.nexvibe.app.features.settings

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.nexvibe.app.core.ui.AppTheme
import com.nexvibe.app.core.ui.CustomThemeColors

// OS_THEME_GALLERY_SCREEN_V1

internal enum class OsThemeFamily(
    val title: String,
    val detail: String,
    val theme: AppTheme?,
) {
    ONE_UI(
        "One UI",
        "Samsung. Soft black surfaces. Blue is the default, with teal, purple, and gold.",
        AppTheme.ONE_UI,
    ),
    HYPER_OS(
        "HyperOS",
        "Xiaomi. Warm orange by default, plus gold, blue, and pink.",
        AppTheme.HYPER_OS,
    ),
    PIXEL(
        "Pixel",
        "Google. Blue, green, red, and yellow. Wallpaper match uses the colors on your phone.",
        AppTheme.PIXEL,
    ),
    COLOR_OS(
        "ColorOS",
        "OPPO. Aqua by default, plus green, orange, and purple.",
        AppTheme.COLOR_OS,
    ),
    NOTHING(
        "Nothing",
        "Black first. Red glyph accent, plus white, yellow, and blue.",
        AppTheme.NOTHING_OS,
    ),
    HONOR(
        "MagicOS",
        "Honor. Cyan by default, plus purple, gold, and blue.",
        null,
    ),
    MATERIAL_YOU(
        "Material You",
        "Android system colors. Violet, blue, green, orange, or your wallpaper.",
        null,
    ),
}

internal data class OsSwatch(
    val name: String,
    val first: Int,
    val second: Int,
    val third: Int,
    val amoled: Boolean = false,
    val wallpaper: Boolean = false,
    val useOsTheme: Boolean = false,
)

private fun OsThemeFamily.swatches(): List<OsSwatch> = when (this) {
    OsThemeFamily.ONE_UI -> listOf(
        OsSwatch("Blue", 0x0072DE, 0x0381FE, 0x3E91FF, useOsTheme = true),
        OsSwatch("Teal", 0x008E76, 0x00C3A0, 0x5CE0C4),
        OsSwatch("Purple", 0x5E35B1, 0x7C4DFF, 0xB388FF),
        OsSwatch("Gold", 0x8A7020, 0xC9A227, 0xE6C86A),
        OsSwatch("AMOLED", 0x0072DE, 0x0381FE, 0x3E91FF, amoled = true, useOsTheme = true),
    )
    OsThemeFamily.HYPER_OS -> listOf(
        OsSwatch("Orange", 0xE65100, 0xFF6900, 0xFF8A50, useOsTheme = true),
        OsSwatch("Gold", 0xC48A00, 0xE8A317, 0xFFD56A),
        OsSwatch("Blue", 0x1E4FD8, 0x2F6BFF, 0x8AA6FF),
        OsSwatch("Pink", 0xE03570, 0xFF4F8B, 0xFF9BB8),
        OsSwatch("AMOLED", 0xE65100, 0xFF6900, 0xFF8A50, amoled = true, useOsTheme = true),
    )
    OsThemeFamily.PIXEL -> listOf(
        OsSwatch("Blue", 0x174EA6, 0x1A73E8, 0x8AB4F8, useOsTheme = true),
        OsSwatch("Green", 0x0D652D, 0x1E8E3E, 0x81C995),
        OsSwatch("Red", 0xA50E0E, 0xD93025, 0xF28B82),
        OsSwatch("Yellow", 0xE37400, 0xF9AB00, 0xFDE293),
        OsSwatch("Wallpaper", 0x174EA6, 0x1A73E8, 0x8AB4F8, wallpaper = true),
        OsSwatch("AMOLED", 0x174EA6, 0x1A73E8, 0x8AB4F8, amoled = true, useOsTheme = true),
    )
    OsThemeFamily.COLOR_OS -> listOf(
        OsSwatch("Aqua", 0x0088C8, 0x00A1E9, 0x40C4FF, useOsTheme = true),
        OsSwatch("Green", 0x00A844, 0x00C853, 0x69F0AE),
        OsSwatch("Orange", 0xE65100, 0xFF6D00, 0xFFAB40),
        OsSwatch("Purple", 0x5E35B1, 0x7C4DFF, 0xB388FF),
        OsSwatch("AMOLED", 0x0088C8, 0x00A1E9, 0x40C4FF, amoled = true, useOsTheme = true),
    )
    OsThemeFamily.NOTHING -> listOf(
        OsSwatch("Red", 0xB71C1C, 0xD71921, 0xFF5252, amoled = true, useOsTheme = true),
        OsSwatch("White", 0xD0D0D0, 0xF5F5F5, 0xFFFFFF, amoled = true),
        OsSwatch("Yellow", 0xC9A000, 0xF5C518, 0xFFE082, amoled = true),
        OsSwatch("Blue", 0x2E4FD0, 0x4C6FFF, 0x9AADFF, amoled = true),
    )
    OsThemeFamily.HONOR -> listOf(
        OsSwatch("Cyan", 0x0097AD, 0x00C1DE, 0x40E0FF),
        OsSwatch("Purple", 0x5B3FE0, 0x7A5CFF, 0xC3B6FF),
        OsSwatch("Gold", 0xA8882A, 0xD4AF37, 0xF3DE8A),
        OsSwatch("Blue", 0x174EA6, 0x1A73E8, 0x8AB4F8),
        OsSwatch("AMOLED", 0x0097AD, 0x00C1DE, 0x40E0FF, amoled = true),
    )
    OsThemeFamily.MATERIAL_YOU -> listOf(
        OsSwatch("Violet", 0x4F378B, 0x6750A4, 0xD0BCFF),
        OsSwatch("Blue", 0x00497D, 0x0061A4, 0x9ECAFF),
        OsSwatch("Green", 0x00530F, 0x006E1C, 0x9EF0A6),
        OsSwatch("Orange", 0x6D3A00, 0x8C5000, 0xFFB86A),
        OsSwatch("Wallpaper", 0x4F378B, 0x6750A4, 0xD0BCFF, wallpaper = true),
        OsSwatch("AMOLED", 0x4F378B, 0x6750A4, 0xD0BCFF, amoled = true),
    )
}

@Composable
internal expect fun rememberWallpaperAccent(): Int?

@Composable
internal fun OsThemeGalleryDialog(onDismiss: () -> Unit) {
    val wallpaper = rememberWallpaperAccent()
    var index by remember { mutableIntStateOf(0) }
    val family = OsThemeFamily.entries[index]
    Dialog(
        onDismissRequest = onDismiss,
        properties = DialogProperties(usePlatformDefaultWidth = false),
    ) {
        Surface(modifier = Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
            Column(
                Modifier
                    .fillMaxSize()
                    .verticalScroll(rememberScrollState())
                    .padding(20.dp),
            ) {
                Row(
                    Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text("OS themes", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.SemiBold)
                    TextButton(onClick = onDismiss) { Text("Close") }
                }
                Text(
                    "Pick a phone style. The color you tap recolors buttons, cards, focus, and the nav accent across the whole app.",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                Spacer(Modifier.height(16.dp))
                Row(
                    Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                    horizontalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    OsThemeFamily.entries.forEachIndexed { i, item ->
                        val selected = i == index
                        Text(
                            text = item.title,
                            modifier = Modifier
                                .clip(RoundedCornerShape(20.dp))
                                .background(if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surfaceVariant)
                                .clickable { index = i }
                                .padding(horizontal = 14.dp, vertical = 8.dp),
                            color = if (selected) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurface,
                            fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Medium,
                        )
                    }
                }
                Spacer(Modifier.height(14.dp))
                Text(family.detail, style = MaterialTheme.typography.bodyMedium)
                Spacer(Modifier.height(14.dp))
                OsThemePreview(family.swatches().first())
                Spacer(Modifier.height(16.dp))
                family.swatches().forEach { swatch ->
                    val accent = if (swatch.wallpaper) wallpaper ?: swatch.second else swatch.second
                    OsSwatchRow(
                        swatch = swatch,
                        accent = accent,
                        enabled = !swatch.wallpaper || wallpaper != null,
                        onApply = { applyOsSwatch(family, swatch, wallpaper) },
                    )
                    Spacer(Modifier.height(10.dp))
                }
            }
        }
    }
}

@Composable
private fun OsThemePreview(swatch: OsSwatch) {
    val accent = Color(swatch.second or 0xFF000000.toInt())
    val background = if (swatch.amoled) Color.Black else Color(0xFF121212)
    val card = if (swatch.amoled) Color(0xFF101010) else Color(0xFF1E1E1E)
    Column(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(24.dp))
            .background(background)
            .padding(16.dp),
    ) {
        Box(
            Modifier
                .fillMaxWidth()
                .height(72.dp)
                .clip(RoundedCornerShape(16.dp))
                .background(card),
        )
        Spacer(Modifier.height(12.dp))
        Row(verticalAlignment = Alignment.CenterVertically) {
            Box(Modifier.size(36.dp).clip(CircleShape).background(accent))
            Spacer(Modifier.width(10.dp))
            Column {
                Text(swatch.name, color = Color.White, fontWeight = FontWeight.SemiBold)
                Text("Preview", color = Color(0xFFB0B0B0), style = MaterialTheme.typography.bodySmall)
            }
        }
        Spacer(Modifier.height(12.dp))
        Box(
            Modifier
                .fillMaxWidth()
                .height(36.dp)
                .clip(RoundedCornerShape(18.dp))
                .background(accent),
            contentAlignment = Alignment.Center,
        ) {
            Text("Buttons and nav use this color", color = Color.Black, fontWeight = FontWeight.Medium)
        }
    }
}

@Composable
private fun OsSwatchRow(
    swatch: OsSwatch,
    accent: Int,
    enabled: Boolean,
    onApply: () -> Unit,
) {
    val color = Color(accent or 0xFF000000.toInt())
    Row(
        Modifier
            .fillMaxWidth()
            .clip(RoundedCornerShape(18.dp))
            .background(MaterialTheme.colorScheme.surface)
            .clickable(enabled = enabled, onClick = onApply)
            .padding(14.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(
            Modifier
                .size(42.dp)
                .clip(CircleShape)
                .background(if (swatch.amoled) Color.Black else Color(0xFF121212))
                .border(3.dp, color, CircleShape),
        )
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f)) {
            Text(swatch.name, fontWeight = FontWeight.SemiBold)
            Text(
                text = when {
                    swatch.wallpaper && !enabled -> "Wallpaper colors need Android 12 or newer"
                    swatch.wallpaper -> "Matches your wallpaper"
                    swatch.amoled -> "Black background and black panels"
                    else -> "Recolors the whole app"
                },
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
            )
        }
    }
}

private fun applyOsSwatch(family: OsThemeFamily, swatch: OsSwatch, wallpaper: Int?) {
    if (swatch.wallpaper && wallpaper == null) return
    if (swatch.useOsTheme && family.theme != null && !swatch.wallpaper) {
        ThemeSettingsRepository.setTheme(family.theme)
    } else {
        val accent = if (swatch.wallpaper) wallpaper ?: return else swatch.second
        val colors = if (swatch.wallpaper) {
            CustomThemeColors(shiftChannel(accent, -32), accent, shiftChannel(accent, 40))
        } else {
            CustomThemeColors(swatch.first, swatch.second, swatch.third)
        }
        ThemeSettingsRepository.setCustomTheme(colors)
    }
    ThemeSettingsRepository.setAmoled(swatch.amoled)
}

private fun shiftChannel(color: Int, delta: Int): Int {
    fun channel(value: Int) = (value + delta).coerceIn(0, 255)
    val red = (color shr 16) and 0xFF
    val green = (color shr 8) and 0xFF
    val blue = color and 0xFF
    return (channel(red) shl 16) or (channel(green) shl 8) or channel(blue)
}
"""

WALLPAPER_KT = r"""package com.nexvibe.app.features.settings

import android.os.Build
import androidx.compose.material3.dynamicDarkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalContext

@Composable
internal actual fun rememberWallpaperAccent(): Int? {
    if (Build.VERSION.SDK_INT < 31) return null
    val context = LocalContext.current
    return dynamicDarkColorScheme(context).primary.toArgb() and 0xFFFFFF
}
"""


def add_os_gallery(project: Path) -> None:
    gallery = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/OsThemeGallery.kt"
    if not gallery.is_file() or "OS_THEME_GALLERY_SCREEN_V1" not in gallery.read_text(encoding="utf-8"):
        gallery.write_text(GALLERY_KT, encoding="utf-8")
        print("Wrote OS theme gallery screen")
    wallpaper = project / "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/settings/WallpaperAccent.android.kt"
    if not wallpaper.is_file():
        wallpaper.parent.mkdir(parents=True, exist_ok=True)
        wallpaper.write_text(WALLPAPER_KT, encoding="utf-8")
        print("Wrote wallpaper accent reader")

    page = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/AppearanceSettingsPage.kt"
    ptext = read(page)
    if ptext is None:
        return
    if "OS_THEME_GALLERY_SCREEN_V1" in ptext:
        print("OS theme row already added")
    else:
        old = """                )
            }
        }
    }
    item {
        val liquidGlassPreferences by ThemeSettingsRepository.liquidGlassPreferences.collectAsStateWithLifecycle()"""
        new = """                )
            }
        }
    }
    item { // OS_THEME_GALLERY_SCREEN_V1
        var showOsGallery by remember { mutableStateOf(false) }
        SettingsSection(
            title = "OS THEMES",
            isTablet = isTablet,
        ) {
            SettingsGroup(isTablet = isTablet) {
                SettingsNavigationRow(
                    title = "OS themes",
                    description = "One UI, HyperOS, Pixel, ColorOS, Nothing, MagicOS, and Material You. Each has its own colors, AMOLED black, and wallpaper match.",
                    isTablet = isTablet,
                    onClick = { showOsGallery = true },
                )
            }
        }
        if (showOsGallery) {
            OsThemeGalleryDialog(onDismiss = { showOsGallery = false })
        }
    }
    item {
        val liquidGlassPreferences by ThemeSettingsRepository.liquidGlassPreferences.collectAsStateWithLifecycle()"""
        if old not in ptext:
            print("WARN OS theme row anchor not found")
        else:
            ptext = ptext.replace(old, new, 1)
            write(page, ptext)
            print("Added OS themes screen to Appearance")

    theme = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/Theme.kt"
    ttext = read(theme)
    if ttext is None:
        return
    amoled_old = """    background = if (amoled) Color.Black else palette.background,
    onBackground = Color(0xFFF5F7F8),
    surface = palette.backgroundElevated,
    onSurface = Color(0xFFF5F7F8),
    surfaceVariant = palette.backgroundCard,"""
    amoled_new = """    background = if (amoled) Color.Black else palette.background,
    onBackground = Color(0xFFF5F7F8),
    surface = if (amoled) Color(0xFF050505) else palette.backgroundElevated,
    onSurface = Color(0xFFF5F7F8),
    surfaceVariant = if (amoled) Color(0xFF101010) else palette.backgroundCard,"""
    if amoled_old in ttext:
        ttext = ttext.replace(amoled_old, amoled_new, 1)
        print("AMOLED now blacks panels too")
    anim_old = """    } else {
        targetColorScheme
    }"""
    anim_new = """    } else {
        targetColorScheme.copy(
            primary = animateColorAsState(targetColorScheme.primary, animationSpec = tween(380), label = "theme_primary").value,
            secondary = animateColorAsState(targetColorScheme.secondary, animationSpec = tween(380), label = "theme_secondary").value,
            background = animateColorAsState(targetColorScheme.background, animationSpec = tween(420), label = "theme_background").value,
            surface = animateColorAsState(targetColorScheme.surface, animationSpec = tween(420), label = "theme_surface").value,
            surfaceVariant = animateColorAsState(targetColorScheme.surfaceVariant, animationSpec = tween(420), label = "theme_surface_variant").value,
        )
    }"""
    if anim_old in ttext and "theme_primary" not in ttext:
        ttext = ttext.replace(anim_old, anim_new, 1)
        print("Theme switches animate")
    write(theme, ttext)


def main(project: Path) -> None:
    if not (project / "composeApp").is_dir():
        print("Not a Nexvibe project, skipping")
        return
    add_os_themes(project)
    add_os_gallery(project)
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
