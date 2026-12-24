#!/usr/bin/env python3
"""Apply Apple's Liquid Glass material recipe on the safe blur path.

The RuntimeShader lens stays disabled. It crashed on some devices the first
time the theme was enabled. This pass uses Haze blur plus the documented
regular/clear material: luminosity, frost, specular rim, depth, and a slow sheen.
"""
import sys
from pathlib import Path

MARKER = "LIQUID_GLASS_MATERIAL_V1"


def replace_once(path: Path, old: str, new: str, label: str) -> None:
    text = path.read_text(encoding="utf-8")
    if MARKER in text and label != "surface":
        print("Already applied", path.name)
        return
    if old not in text:
        raise SystemExit(f"Target missing for {label} in {path}")
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    print("Applied", label)


SURFACE = r'''package com.nexvibe.app.core.ui

import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.unit.dp

/** Functional Liquid Glass. Posters stay solid. Bars, sheets, and dialogs float. */
@Composable
internal fun Modifier.liquidGlassSurface(
    shape: Shape = RoundedCornerShape(30.dp),
    elevated: Boolean = false,
    clear: Boolean = false,
): Modifier {
    val preferences = MaterialTheme.liquidGlassPreferences
    if (!preferences.enabled) return this

    val tint = if (preferences.tint == LiquidGlassTint.MATCH_CURRENT) {
        MaterialTheme.themePalette.secondary
    } else {
        preferences.tint.color
    }
    val dark = MaterialTheme.colorScheme.background.luminance() < 0.5f
    val base = MaterialTheme.colorScheme.surface
    val clarity = preferences.clarityFraction
    val frost = preferences.frostFraction
    val edge = preferences.edgeFraction
    val highlight = preferences.highlightFraction
    val refraction = preferences.refractionFraction
    val depth = preferences.depthFraction
    val strength = preferences.tintFraction
    // LIQUID_GLASS_MATERIAL_V1
    val sheenShift = if (preferences.fluidMotion && !preferences.reduceTransparency) {
        val transition = rememberInfiniteTransition(label = "liquid_glass_sheen")
        val animated by transition.animateFloat(
            initialValue = 0.18f,
            targetValue = 0.82f,
            animationSpec = infiniteRepeatable(
                animation = tween(durationMillis = 11000, easing = LinearEasing),
                repeatMode = RepeatMode.Reverse,
            ),
            label = "liquid_glass_sheen_shift",
        )
        animated
    } else {
        0.35f + refraction * 0.2f
    }
    val surfaceAlpha = when {
        preferences.reduceTransparency -> 0.96f
        clear -> (0.08f + frost * 0.10f).coerceIn(0.06f, 0.28f)
        else -> (0.22f + clarity * 0.34f + frost * 0.18f + if (elevated) 0.06f else 0f).coerceIn(0.20f, 0.82f)
    }
    val luminosity = if (preferences.reduceTransparency) {
        0f
    } else if (dark) {
        0.05f + highlight * 0.06f
    } else {
        0.10f + highlight * 0.16f
    }
    val tintAlpha = if (clear) 0.02f + strength * 0.06f else 0.04f + strength * 0.14f
    val rim = ((if (dark) 0.42f else 0.72f) * (0.45f + highlight * 0.7f)).coerceIn(0.16f, 0.92f)
    val edgeAlpha = (0.18f + edge * 0.42f + if (preferences.increaseContrast) 0.18f else 0f).coerceIn(0.12f, 0.86f)
    val elevation = if (preferences.floatingBars || elevated) (4f + depth * 18f).dp else 0.dp
    val borderWidth = if (preferences.increaseContrast) 1.5.dp else 1.dp

    return this
        .shadow(
            elevation = elevation,
            shape = shape,
            ambientColor = Color.Black.copy(alpha = 0.18f + depth * 0.20f),
            spotColor = Color.Black.copy(alpha = 0.28f + depth * 0.24f),
        )
        .clip(shape)
        .background(if (dark) Color.Black.copy(alpha = if (clear) 0.12f else 0.28f) else Color.White.copy(alpha = if (clear) 0.08f else 0.22f), shape)
        .background(base.copy(alpha = surfaceAlpha), shape)
        .background(Color.White.copy(alpha = luminosity), shape)
        .background(tint.copy(alpha = tintAlpha), shape)
        .drawWithCache {
            val sheen = Brush.linearGradient(
                colors = listOf(
                    Color.Transparent,
                    Color.White.copy(alpha = rim * 0.55f),
                    Color.Transparent,
                ),
                start = Offset(size.width * (sheenShift - 0.35f), 0f),
                end = Offset(size.width * (sheenShift + 0.15f), size.height * (0.55f + refraction * 0.2f)),
            )
            onDrawBehind {
                drawRect(sheen)
                drawRect(Color.White.copy(alpha = rim), size = Size(size.width, 1.25.dp.toPx()))
            }
        }
        .border(
            width = borderWidth,
            brush = Brush.verticalGradient(
                colors = listOf(
                    Color.White.copy(alpha = rim),
                    tint.copy(alpha = 0.10f + strength * 0.12f),
                    Color.Black.copy(alpha = edgeAlpha),
                ),
            ),
            shape = shape,
        )
}
'''


def main(project: Path) -> None:
    surface = project / "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/LiquidGlassSurface.kt"
    bar = project / "composeApp/src/androidMain/kotlin/com/nexvibe/app/core/ui/glass/GlassBarSurface.kt"
    if not surface.is_file() or not bar.is_file():
        raise SystemExit("Liquid Glass sources missing")
    if MARKER not in surface.read_text(encoding="utf-8"):
        surface.write_text(SURFACE, encoding="utf-8")
        print("Rewrote LiquidGlassSurface")
    else:
        print("Surface already rewritten")

    old_else = '''    } else {
        Box(
            modifier
                .then(if (hazeState != null) Modifier.barBackdrop(hazeState) else Modifier)
                .drawWithCache {
                    val fill = if (glassEnabled) {
                        glassSurface.copy(alpha = 0.18f + glassPreferences.clarityFraction * 0.38f)
                    } else {
                        GlassSurfaceColor.copy(alpha = if (hazeState != null) 0.55f else 0.82f)
                    }
                    onDrawBehind {
                        drawRect(fill)
                        if (glassEnabled) drawRect(tint.copy(alpha = tintAlpha))
                        if (glassEnabled) drawRect(Color.White.copy(alpha = 0.18f), size = androidx.compose.ui.geometry.Size(size.width, 1.dp.toPx()))
                    }
                },
        )
    }'''
    new_else = '''    } else {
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
    }'''
    replace_once(bar, old_else, new_else, "bar-fill")

    old_backdrop = '''private fun Modifier.barBackdrop(hazeState: HazeState): Modifier = hazeEffect(state = hazeState) {
    blurRadius = 24.dp
    backgroundColor = GlassSurfaceColor
    tints = listOf(HazeTint(Color.Transparent))
    noiseFactor = 0f
}'''
    new_backdrop = '''private fun Modifier.barBackdrop(hazeState: HazeState): Modifier =
    barBackdrop(hazeState, 24.dp, GlassSurfaceColor, Color.Transparent, 0f)

private fun Modifier.barBackdrop(
    hazeState: HazeState,
    blur: androidx.compose.ui.unit.Dp,
    surface: Color,
    glassTint: Color,
    noise: Float,
): Modifier = hazeEffect(state = hazeState) {
    blurRadius = blur
    backgroundColor = surface
    tints = listOf(HazeTint(glassTint))
    noiseFactor = noise
}'''
    text = bar.read_text(encoding="utf-8")
    if "fun Modifier.barBackdrop(\n    hazeState: HazeState," not in text:
        if old_backdrop not in text:
            raise SystemExit("barBackdrop target missing")
        text = text.replace(old_backdrop, new_backdrop, 1)
        if "import androidx.compose.ui.graphics.luminance" not in text:
            text = text.replace(
                "import androidx.compose.ui.graphics.Color\n",
                "import androidx.compose.ui.graphics.Color\nimport androidx.compose.ui.graphics.luminance\n",
                1,
            )
        bar.write_text(text, encoding="utf-8")
        print("Applied bar backdrop")
    else:
        print("Backdrop already applied")
    print("Liquid Glass material overlay finished")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
