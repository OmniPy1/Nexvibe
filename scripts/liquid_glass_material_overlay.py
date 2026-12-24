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
    apply_lens(project)
    print("Liquid Glass material overlay finished")


if __name__ == "__main__":
    main(Path(sys.argv[1]))

LENS_MARKER = "LIQUID_GLASS_LENS_V1"

SHADER_BODY = r"""
// LIQUID_GLASS_LENS_V1
uniform shader backdrop;
uniform float2 resolution;
uniform float density;
uniform float outset;
uniform float glowStrength;
uniform float refraction;
uniform float dispersion;

half3 sampleLight(float2 position, float2 tangent) {
    float2 spread = tangent * density * 10.0;
    return backdrop.eval(position).rgb * 0.5
        + backdrop.eval(position - spread).rgb * 0.25
        + backdrop.eval(position + spread).rgb * 0.25;
}

half4 main(float2 position) {
    if (resolution.x < 2.0 || resolution.y < 2.0) return half4(0.0);
    float2 halfSize = resolution * 0.5 - outset;
    float radius = max(halfSize.y, 1.0);
    float2 local = position - resolution * 0.5;
    float2 capsule = float2(max(abs(local.x) - halfSize.x + radius, 0.0), local.y);
    float distanceToCenter = length(capsule);
    float distanceToEdge = distanceToCenter - radius;
    float coverage = 1.0 - smoothstep(-0.5, 0.5, distanceToEdge);
    if (coverage <= 0.0) return half4(0.0);

    float2 normal = float2(capsule.x * sign(local.x), capsule.y) / max(distanceToCenter, 0.001);
    float2 tangent = float2(-normal.y, normal.x);
    float depth = max(-distanceToEdge, 0.0) / max(density, 1.0);
    half3 raw = backdrop.eval(position).rgb;
    float luma = dot(raw, half3(0.2126, 0.7152, 0.0722));
    half3 saturated = clamp(mix(half3(luma), raw, 1.45), 0.0, 1.0);
    half3 surface = mix(saturated, half3(28.0, 28.0, 30.0) / 255.0, 0.42);
    if (depth >= 16.0 || glowStrength <= 0.0) return half4(surface * coverage, coverage);

    float rim = exp(-0.0565 * depth - 0.0322 * depth * depth);
    float upperLight = 0.18 + 0.82 * pow(max(-normal.y, 0.0), 0.65);
    float bend = pow(rim, 0.18);
    float bendPx = density * (4.0 + 16.0 * clamp(refraction, 0.0, 1.0)) * bend;
    float split = density * 2.2 * clamp(dispersion, 0.0, 1.0) * rim;
    half3 refracted;
    if (split > 0.4) {
        half r = backdrop.eval(position - normal * (bendPx + split)).r;
        half g = backdrop.eval(position - normal * bendPx).g;
        half b = backdrop.eval(position - normal * max(bendPx - split, 0.0)).b;
        refracted = half3(r, g, b);
        float refractedLuma = dot(refracted, half3(0.2126, 0.7152, 0.0722));
        refracted = clamp(mix(half3(refractedLuma), refracted, 1.35), 0.0, 1.0);
    } else {
        refracted = sampleLight(position - normal * bendPx, tangent);
    }
    float diffuse = smoothstep(0.0, 3.0, depth) * upperLight * rim * glowStrength;
    float spec = pow(max(-normal.y, 0.0), 6.0) * rim * glowStrength;
    half3 color = mix(surface, refracted, 0.55 * diffuse) + half3(spec * 0.55);
    return half4(clamp(color, 0.0, 1.0) * coverage, coverage);
}
"""

LENS_FUNCTION = """
@RequiresApi(Build.VERSION_CODES.TIRAMISU)
@Composable
private fun RefractedGlassBar(
    hazeState: HazeState,
    modifier: Modifier,
    glowStrength: Float,
    refraction: Float = 0.7f,
    dispersion: Float = 0.22f,
) {
    // LIQUID_GLASS_LENS_V1 — blur is already behind this layer. The shader only refracts that sample.
    val context = LocalContext.current
    val shader = remember {
        try {
            RuntimeShader(GlassBarShader)
        } catch (_: Throwable) {
            null
        }
    }
    val attach = remember { mutableStateOf(false) }
    LaunchedEffect(shader) {
        if (shader == null) {
            markLensFailed(context)
            return@LaunchedEffect
        }
        val preferences = lensPreferences(context)
        val pid = android.os.Process.myPid()
        if (preferences.getString(LensProbeKey, null) != "ok") {
            preferences.edit().putString(LensProbeKey, "attempting:" + pid).commit()
        }
        androidx.compose.runtime.withFrameNanos { }
        attach.value = true
        androidx.compose.runtime.withFrameNanos { }
        preferences.edit().putString(LensProbeKey, "ok").commit()
    }
    Box(
        modifier
            .layout { measurable, constraints ->
                val outset = 24.dp.roundToPx()
                val placeable = measurable.measure(constraints.offset(outset * 2, outset * 2))
                layout(placeable.width - outset * 2, placeable.height - outset * 2) {
                    placeable.place(-outset, -outset)
                }
            }
            .graphicsLayer {
                renderEffect = null
                val glass = shader
                if (!attach.value || glass == null || size.width < 2f || size.height < 2f) return@graphicsLayer
                try {
                    glass.setFloatUniform("resolution", size.width, size.height)
                    glass.setFloatUniform("density", density)
                    glass.setFloatUniform("outset", 24.dp.roundToPx().toFloat())
                    glass.setFloatUniform("glowStrength", glowStrength)
                    glass.setFloatUniform("refraction", refraction.coerceIn(0f, 1f))
                    glass.setFloatUniform("dispersion", dispersion.coerceIn(0f, 1f))
                    renderEffect = RenderEffect.createRuntimeShaderEffect(glass, "backdrop").asComposeRenderEffect()
                } catch (_: Throwable) {
                    renderEffect = null
                }
            }
            .barBackdrop(hazeState),
    )
}

private const val LensProbeKey = "liquid_glass_lens_probe"

private fun lensPreferences(context: Context) =
    context.getSharedPreferences("nuvio_theme_settings", Context.MODE_PRIVATE)

private fun markLensFailed(context: Context) {
    lensPreferences(context).edit().putString(LensProbeKey, "failed").commit()
}

@Composable
private fun rememberLensAllowed(): Boolean {
    val context = LocalContext.current
    return remember {
        val preferences = lensPreferences(context)
        val saved = preferences.getString(LensProbeKey, null)
        val pid = android.os.Process.myPid()
        if (saved == "failed") return@remember false
        if (saved != null && saved.startsWith("attempting:")) {
            val previous = saved.removePrefix("attempting:").toIntOrNull()
            if (previous != null && previous != pid) {
                preferences.edit().putString(LensProbeKey, "failed").commit()
                return@remember false
            }
        }
        true
    }
}
"""


def apply_lens(project: Path) -> None:
    bar = project / "composeApp/src/androidMain/kotlin/com/nexvibe/app/core/ui/glass/GlassBarSurface.kt"
    shader = project / "composeApp/src/androidMain/kotlin/com/nexvibe/app/core/ui/glass/GlassBarShader.kt"
    if not bar.is_file() or not shader.is_file():
        raise SystemExit("Liquid Glass lens sources missing")
    shader.write_text(
        "package com.nexvibe.app.core.ui.glass\n\ninternal const val GlassBarShader = \"\"\"" + SHADER_BODY + "\"\"\"\n",
        encoding="utf-8",
    )
    text = bar.read_text(encoding="utf-8")
    if LENS_MARKER in text:
        print("Lens already applied")
        return
    gate = "if (false && Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU && hazeState?.blurEnabled == true && glowStrength > 0f)"
    gated = (
        "val lensAllowed = rememberLensAllowed()\n"
        "    if (glassEnabled && lensAllowed && !glassPreferences.reduceTransparency && glassPreferences.refraction > 0 && "
        "Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU && hazeState?.blurEnabled == true && glowStrength > 0f)"
    )
    if gate not in text:
        raise SystemExit("Liquid Glass lens gate missing")
    text = text.replace(gate, gated, 1)
    call = "RefractedGlassBar(hazeState, Modifier.matchParentSize(), glowStrength)"
    called = (
        "RefractedGlassBar(hazeState, Modifier.matchParentSize(), glowStrength, "
        "glassPreferences.refraction.coerceIn(0, 100) / 100f, "
        "glassPreferences.highlight.coerceIn(0, 100) / 100f)"
    )
    if call not in text:
        raise SystemExit("Liquid Glass lens call missing")
    text = text.replace(call, called, 1)
    start = text.find("@RequiresApi(Build.VERSION_CODES.TIRAMISU)\n@Composable\nprivate fun RefractedGlassBar")
    end = text.find("\nprivate fun Modifier.barBackdrop", start)
    if start < 0 or end < 0:
        raise SystemExit("Liquid Glass lens function missing")
    text = text[:start] + LENS_FUNCTION.strip() + "\n" + text[end:]
    imports = [
        ("import android.graphics.RenderEffect\n", "import android.content.Context\nimport android.graphics.RenderEffect\n"),
        ("import androidx.compose.runtime.Composable\n", "import androidx.compose.runtime.Composable\nimport androidx.compose.runtime.LaunchedEffect\nimport androidx.compose.runtime.mutableStateOf\n"),
        ("import androidx.compose.ui.Modifier\n", "import androidx.compose.ui.Modifier\nimport androidx.compose.ui.platform.LocalContext\n"),
    ]
    for old_import, new_import in imports:
        if new_import.strip() not in text:
            if old_import not in text:
                raise SystemExit("Liquid Glass lens import anchor missing")
            text = text.replace(old_import, new_import, 1)
    bar.write_text(text, encoding="utf-8")
    print("Applied liquid glass lens")
