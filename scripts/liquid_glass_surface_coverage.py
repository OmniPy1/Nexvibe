#!/usr/bin/env python3
"""Extend Liquid Glass material treatment to shared app cards/dialogs and animate theme transitions."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: liquid_glass_surface_coverage.py PROJECT_ROOT")
root = Path(sys.argv[1]).resolve()

def patch(path: Path, old: str, new: str, label: str) -> None:
    if not path.is_file():
        raise SystemExit(f"Liquid Glass surface coverage: missing {path.relative_to(root)}")
    source = path.read_text()
    if old not in source and new in source:
        return
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"Liquid Glass surface coverage: expected one {label} anchor, found {count}")
    path.write_text(source.replace(old, new, 1))

# Shared card primitive used by common content screens.
components = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/Components.kt"
patch(
    components,
    """    val tokens = MaterialTheme.nuvio
    Surface(
        modifier = modifier.fillMaxWidth(),
        color = tokens.colors.surface,
""",
    """    val tokens = MaterialTheme.nuvio
    val glassEnabled = MaterialTheme.liquidGlassPreferences.enabled
    Surface(
        modifier = modifier.fillMaxWidth()
            .then(if (glassEnabled) Modifier.liquidGlassSurface(tokens.shapes.card) else Modifier),
        color = if (glassEnabled) Color.Transparent else tokens.colors.surface,
""",
    "shared NuvioSurfaceCard",
)

# All shared modal/dialog surfaces now use the same material while classic mode remains unchanged.
dialog = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/Dialog.kt"
patch(
    dialog,
    "import androidx.compose.ui.draw.clip\n",
    "import androidx.compose.ui.draw.clip\nimport androidx.compose.ui.graphics.Color\n",
    "dialog Color import",
)
patch(
    dialog,
    """    val tokens = MaterialTheme.nuvio
    BasicAlertDialog(onDismissRequest = onDismissRequest, properties = properties) {
        Surface(
            modifier = modifier
                .fillMaxWidth()
                .widthIn(max = tokens.components.dialogMaxWidth),
            shape = tokens.shapes.dialog,
            color = tokens.colors.surfaceDialog,
            contentColor = tokens.colors.textPrimary,
            border = BorderStroke(tokens.borders.thin, SurfaceEdge),
""",
    """    val tokens = MaterialTheme.nuvio
    val glassEnabled = MaterialTheme.liquidGlassPreferences.enabled
    BasicAlertDialog(onDismissRequest = onDismissRequest, properties = properties) {
        Surface(
            modifier = modifier
                .fillMaxWidth()
                .widthIn(max = tokens.components.dialogMaxWidth)
                .then(if (glassEnabled) Modifier.liquidGlassSurface(tokens.shapes.dialog, elevated = true) else Modifier),
            shape = tokens.shapes.dialog,
            color = if (glassEnabled) Color.Transparent else tokens.colors.surfaceDialog,
            contentColor = tokens.colors.textPrimary,
            border = if (glassEnabled) null else BorderStroke(tokens.borders.thin, SurfaceEdge),
""",
    "shared dialog glass material",
)

# Composable palette helpers must run in the composable body, not inside remember's non-composable calculation.
# Rebuild trigger: validate the actual Android source after this Compose correction.
theme = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/Theme.kt"
patch(
    theme,
    """    val palette = remember(basePalette, liquidGlassPreferences, resolvedDark) {
        if (useGlass) liquidGlassPalette(basePalette, liquidGlassPreferences, resolvedDark) else basePalette
    }
""",
    """    val palette = if (useGlass) {
        liquidGlassPalette(basePalette, liquidGlassPreferences, resolvedDark)
    } else {
        basePalette
    }
""",
    "composable Liquid Glass palette calculation",
)

# Animate palette transitions so selecting a tint or appearance eases across the whole Material theme.
if "import androidx.compose.animation.animateColorAsState\n" not in theme.read_text():
    patch(
        theme,
        "import androidx.compose.animation.core.LinearEasing\n",
        "import androidx.compose.animation.animateColorAsState\nimport androidx.compose.animation.core.LinearEasing\n",
        "theme color animation import",
    )
patch(
    theme,
    """    val colorScheme = if (useGlass) {
        buildLiquidGlassColorScheme(palette, dark = resolvedDark, amoled = amoled)
    } else {
        buildColorScheme(palette, amoled = amoled)
    }
""",
    """    val targetColorScheme = if (useGlass) {
        buildLiquidGlassColorScheme(palette, dark = resolvedDark, amoled = amoled)
    } else {
        buildColorScheme(palette, amoled = amoled)
    }
    val colorScheme = if (useGlass) {
        targetColorScheme.copy(
            primary = animateColorAsState(targetColorScheme.primary, animationSpec = tween(380), label = "glass_primary").value,
            onPrimary = animateColorAsState(targetColorScheme.onPrimary, animationSpec = tween(380), label = "glass_on_primary").value,
            primaryContainer = animateColorAsState(targetColorScheme.primaryContainer, animationSpec = tween(380), label = "glass_primary_container").value,
            secondary = animateColorAsState(targetColorScheme.secondary, animationSpec = tween(380), label = "glass_secondary").value,
            onSecondary = animateColorAsState(targetColorScheme.onSecondary, animationSpec = tween(380), label = "glass_on_secondary").value,
            background = animateColorAsState(targetColorScheme.background, animationSpec = tween(420), label = "glass_background").value,
            onBackground = animateColorAsState(targetColorScheme.onBackground, animationSpec = tween(380), label = "glass_on_background").value,
            surface = animateColorAsState(targetColorScheme.surface, animationSpec = tween(420), label = "glass_surface").value,
            onSurface = animateColorAsState(targetColorScheme.onSurface, animationSpec = tween(380), label = "glass_on_surface").value,
            surfaceVariant = animateColorAsState(targetColorScheme.surfaceVariant, animationSpec = tween(420), label = "glass_surface_variant").value,
            onSurfaceVariant = animateColorAsState(targetColorScheme.onSurfaceVariant, animationSpec = tween(380), label = "glass_on_surface_variant").value,
            outline = animateColorAsState(targetColorScheme.outline, animationSpec = tween(380), label = "glass_outline").value,
        )
    } else {
        targetColorScheme
    }
""",
    "Liquid Glass animated color scheme",
)

print("Liquid Glass surface coverage applied to shared cards and dialogs; appearance and tint transitions now animate.")
