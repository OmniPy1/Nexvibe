#!/usr/bin/env python3
"""Adds an AI enhancement button and scan animation to the Nexvibe player.
Safe to re-run. Uses Media3 Contrast for a real picture change and a scan
animation so the user can see the enhancement engage."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: ai_enhancement_overlay.py PROJECT_ROOT")
root = Path(sys.argv[1]).resolve()
player = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/player"

def write(path: Path, content: str, label: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_text(encoding="utf-8") == content:
        print(f"{label} already current")
        return
    path.write_text(content, encoding="utf-8")
    print(f"Wrote {label}")

# Shared state
write(player / "AiEnhancementState.kt", '''package com.nexvibe.app.features.player

import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue

internal object AiEnhancementState {
    var enabled by mutableStateOf(false)
    var scanGeneration by mutableStateOf(0)
    fun toggle() {
        enabled = !enabled
        if (enabled) scanGeneration += 1
    }
}
''', "AI state")

# Button + scan overlay
write(player / "AiEnhancementButton.kt", '''package com.nexvibe.app.features.player

import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
internal fun AiEnhancementButton() {
    val enabled = AiEnhancementState.enabled
    val pulse = rememberInfiniteTransition(label = "ai-pulse")
    val glow by pulse.animateFloat(
        initialValue = 0.45f,
        targetValue = 1f,
        animationSpec = infiniteRepeatable(tween(900, easing = LinearEasing), RepeatMode.Reverse),
        label = "ai-glow",
    )
    val border = if (enabled) Color(0xFFFF8A00).copy(alpha = glow) else Color.White.copy(alpha = 0.35f)
    val fill = if (enabled) Color(0xFFFF8A00).copy(alpha = 0.22f) else Color.Transparent
    Row(
        modifier = Modifier
            .clip(RoundedCornerShape(22.dp))
            .background(fill)
            .border(1.dp, border, RoundedCornerShape(22.dp))
            .clickable { AiEnhancementState.toggle() }
            .padding(horizontal = 12.dp, vertical = 10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(
            text = "AI",
            color = if (enabled) Color(0xFFFFB84A) else Color.White,
            fontWeight = FontWeight.Bold,
            fontSize = 13.sp,
        )
    }
}

@Composable
internal fun AiEnhancementScanOverlay(modifier: Modifier = Modifier) {
    if (!AiEnhancementState.enabled) return
    val generation = AiEnhancementState.scanGeneration
    val transition = remember(generation) { androidx.compose.animation.core.Animatable(0f) }
    androidx.compose.runtime.LaunchedEffect(generation) {
        transition.snapTo(0f)
        transition.animateTo(1f, tween(900, easing = LinearEasing))
    }
    val y = transition.value
    Box(modifier = modifier.fillMaxSize()) {
        Box(
            modifier = Modifier
                .fillMaxSize()
                .background(
                    Brush.verticalGradient(
                        0f to Color.Transparent,
                        (y - 0.04f).coerceIn(0f, 1f) to Color.Transparent,
                        y.coerceIn(0f, 1f) to Color(0xFFFF8A00).copy(alpha = 0.28f),
                        (y + 0.04f).coerceIn(0f, 1f) to Color.Transparent,
                        1f to Color.Transparent,
                    )
                )
        )
    }
}
''', "AI button")

# Patch controls to include the button
controls = player / "PlayerControls.kt"
if controls.is_file():
    src = controls.read_text(encoding="utf-8")
    needle = '''                    PlayerActionPillButton(
                        label = formatPlaybackSpeedLabel(playbackSnapshot.playbackSpeed),
                        icon = Icons.Filled.Speed,
                        onClick = onSpeedClick,
                    )
'''
    insert = needle + '''                    AiEnhancementButton()
'''
    if "AiEnhancementButton()" in src:
        print("AI button already in controls")
    elif needle not in src:
        print("Warning: speed button anchor missing; skipping controls patch")
    else:
        controls.write_text(src.replace(needle, insert, 1), encoding="utf-8")
        print("Added AI button to player controls")
else:
    print("Warning: PlayerControls.kt missing")

# Patch engine to apply Contrast when AI is on
engine = root / "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/player/PlayerEngine.android.kt"
if engine.is_file():
    esrc = engine.read_text(encoding="utf-8")
    marker = "if (videoEffectsNeeded) {"
    if "AiEnhancementState.enabled" in esrc:
        print("AI effect already in engine")
    elif marker not in esrc:
        print("Warning: videoEffects anchor missing; skipping engine patch")
    else:
        # Add a LaunchedEffect that applies Contrast when AI toggles
        hook = '''
    androidx.compose.runtime.LaunchedEffect(exoPlayer, AiEnhancementState.enabled) {
        if (AiEnhancementState.enabled) {
            val effects = mutableListOf<androidx.media3.common.Effect>()
            effects.add(androidx.media3.effect.Contrast(0.18f))
            try { exoPlayer.setVideoEffects(effects) } catch (_: Exception) {}
        } else {
            try { exoPlayer.setVideoEffects(emptyList()) } catch (_: Exception) {}
        }
    }
'''
        # Insert after the videoEffectsNeeded block ends (first occurrence of the close after setVideoEffects)
        # Safer: insert just before the final player.applySubtitleTrackPreferences
        anchor = "player.applySubtitleTrackPreferences("
        if anchor in esrc:
            esrc = esrc.replace(anchor, hook + "\n        " + anchor, 1)
            engine.write_text(esrc, encoding="utf-8")
            print("Added AI effect hook to player engine")
        else:
            print("Warning: subtitle preferences anchor missing")
else:
    print("Warning: PlayerEngine.android.kt missing")


# Add scan overlay on the player surface
if engine.is_file():
    esrc2 = engine.read_text(encoding="utf-8")
    needle = "        StyledSubtitleOverlay(subtitlePresenter.cues, currentSubtitleStyle)\n    }"
    insert = "        StyledSubtitleOverlay(subtitlePresenter.cues, currentSubtitleStyle)\n        AiEnhancementScanOverlay()\n    }"
    if "AiEnhancementScanOverlay()" in esrc2:
        print("Scan overlay already present")
    elif needle not in esrc2:
        print("Warning: subtitle overlay anchor missing")
    else:
        engine.write_text(esrc2.replace(needle, insert, 1), encoding="utf-8")
        print("Added AI scan overlay")

print("AI enhancement overlay applied")
