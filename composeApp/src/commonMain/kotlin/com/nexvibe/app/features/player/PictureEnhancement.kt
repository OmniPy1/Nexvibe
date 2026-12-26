package com.nexvibe.app.features.player

import androidx.compose.runtime.Composable
import androidx.compose.runtime.compositionLocalOf
import kotlinx.serialization.Serializable
import kotlin.math.min
import kotlin.math.roundToInt

internal val LocalPictureComparison = compositionLocalOf { false }

@Composable
internal expect fun EnhancementScope(source: Any, hideControls: () -> Unit, content: @Composable () -> Unit)

@Composable
internal expect fun AiEnhancementButton(interact: () -> Unit)

@Composable
internal expect fun EnhancementSettings(isTablet: Boolean)

internal enum class PictureMode(val title: String) {
    Off("Off"), Auto("Auto"), Balanced("Balanced"), Maximum("Maximum"), Custom("Custom")
}

internal enum class PictureOpening(val title: String) {
    Alternate("Alternate"), Iris("Iris"), Beams("Light beams");

    fun forActivation(count: Int): PictureOpening = when {
        this != Alternate -> this
        count % 2 == 1 -> Iris
        else -> Beams
    }

    fun durationMs(speed: Int) = ((if (this == Beams) 2000 else 2600) * 100f /
        speed.coerceIn(50, 200)).roundToInt()
}

@Serializable
internal data class PictureOptions(
    val mode: PictureMode = PictureMode.Auto,
    val target: Int = 0,
    val strength: Int = 60,
    val detail: Int = 35,
    val denoise: Int = 18,
    val color: Int = 10,
    val contrast: Int = 8,
    val shadows: Int = 12,
    val automatic: Boolean = false,
    val protect: Boolean = true,
    val sparkle: Boolean = true,
    val opening: PictureOpening = PictureOpening.Alternate,
    val animationSpeed: Int = 100,
    val remember: Boolean = true,
    val adaptive: Boolean = true,
) {
    fun normalized() = copy(
        target = target.takeIf { it in listOf(0, 1080, 1440, 2160) } ?: 0,
        strength = strength.coerceIn(1, 100), detail = detail.coerceIn(0, 100),
        denoise = denoise.coerceIn(0, 100), color = color.coerceIn(-50, 50),
        contrast = contrast.coerceIn(-50, 50), shadows = shadows.coerceIn(0, 100),
        animationSpeed = animationSpeed.coerceIn(50, 200),
    )

    fun tuned(shortSide: Int): PictureOptions = when (mode) {
        PictureMode.Custom, PictureMode.Off -> this
        PictureMode.Maximum -> copy(strength = 88, detail = 52, denoise = 26, color = 14, contrast = 11, shadows = 18)
        PictureMode.Balanced -> copy(strength = 60, detail = 35, denoise = 18, color = 10, contrast = 8, shadows = 12)
        PictureMode.Auto -> when {
            shortSide < 720 -> copy(strength = 78, detail = 43, denoise = 36, color = 9, contrast = 7, shadows = 14)
            shortSide < 1080 -> copy(strength = 66, detail = 34, denoise = 22, color = 8, contrast = 6, shadows = 10)
            else -> copy(strength = 44, detail = 22, denoise = 10, color = 5, contrast = 4, shadows = 7)
        }
    }
}

internal data class FrameSize(val width: Int, val height: Int)

// These are intermediate rendering targets. Preserve source detail, aspect and
// orientation. Bound texture use by both the device and the 16:9 target area.
internal fun pictureSize(width: Int, height: Int, lines: Int, textureLimit: Int): FrameSize {
    val area = lines.toDouble() * lines * 16 / 9
    val factor = min(min(lines.toDouble() / min(width, height), kotlin.math.sqrt(area / width / height)),
        textureLimit.toDouble() / maxOf(width, height)).coerceIn(1.0, 3.0)
    return FrameSize((width * factor).roundToInt(), (height * factor).roundToInt())
}

internal data class PictureBudget(
    val screen: Int, val lowRam: Boolean, val memoryClass: Int, val warm: Boolean,
    val throttled: Boolean, val lowBattery: Boolean, val powerSaver: Boolean,
    val slow: Boolean,
) {
    fun restriction(options: PictureOptions): String? = when {
        throttled -> "Cooling down"
        options.protect && powerSaver -> "Battery Saver"
        options.protect && lowBattery -> "Low battery"
        else -> null
    }

    fun target(options: PictureOptions): Int {
        val requested = options.target.takeIf { it > 0 } ?: when {
            screen >= 2000 -> 2160
            screen >= 1200 -> 1440
            else -> 1080
        }
        val limit = when {
            lowRam || memoryClass < 128 -> 720
            warm || (options.adaptive && slow) -> 1080
            memoryClass < 256 -> 1440
            else -> 2160
        }
        return min(requested, limit)
    }
}
