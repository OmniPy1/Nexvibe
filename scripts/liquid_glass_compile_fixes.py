#!/usr/bin/env python3
"""Apply small Kotlin visibility/import fixes required by the Liquid Glass overlay."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: liquid_glass_compile_fixes.py PROJECT_ROOT")

root = Path(sys.argv[1]).resolve()

def replace_once(path: Path, old: str, new: str, label: str) -> None:
    if not path.is_file():
        raise SystemExit(f"Liquid Glass compile fixes: missing {path.relative_to(root)}")
    text = path.read_text()
    if new in text and old not in text:
        return
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"Liquid Glass compile fixes: expected one {label} anchor, found {count}")
    path.write_text(text.replace(old, new, 1))

prefs = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/LiquidGlassPreferences.kt"
replace_once(prefs, "internal enum class LiquidGlassAppearance", "enum class LiquidGlassAppearance", "appearance visibility")
replace_once(prefs, "internal enum class LiquidGlassTint", "enum class LiquidGlassTint", "tint visibility")
replace_once(prefs, "internal data class LiquidGlassPreferences", "data class LiquidGlassPreferences", "preferences visibility")

theme = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/Theme.kt"
replace_once(
    theme,
    "import androidx.compose.ui.platform.LocalDensity\n",
    "import androidx.compose.ui.platform.LocalDensity\nimport androidx.compose.ui.Modifier\n",
    "Compose Modifier import",
)

tokens = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/Tokens.kt"
replace_once(
    tokens,
    "import androidx.compose.ui.graphics.Color\n",
    "import androidx.compose.ui.graphics.Color\nimport androidx.compose.ui.graphics.luminance\n",
    "color luminance import",
)

bar = root / "composeApp/src/androidMain/kotlin/com/nexvibe/app/core/ui/glass/GlassBarSurface.kt"
replace_once(
    bar,
    "import androidx.compose.foundation.layout.matchParentSize\n",
    "",
    "BoxScope matchParentSize import cleanup",
)

print("Liquid Glass compile fixes applied: public preference model, Compose imports, and BoxScope extension resolution.")
