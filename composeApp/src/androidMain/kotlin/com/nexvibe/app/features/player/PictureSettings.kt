package com.nexvibe.app.features.player

import android.content.Context
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.nexvibe.app.core.storage.ProfileScopedKey
import com.nexvibe.app.features.settings.SettingsNavigationRow
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import kotlin.math.roundToInt

// Non-persistent preferences live only until this process exits.
internal object PictureStore {
    private val transient = mutableMapOf<String, PictureOptions>()
    private val codec = Json { ignoreUnknownKeys = true }
    private fun prefs(context: Context) = context.getSharedPreferences("nuvio_player_settings", Context.MODE_PRIVATE)
    fun key() = ProfileScopedKey.of("ai_picture_v1")
    fun load(context: Context, key: String): PictureOptions {
        transient[key]?.let { return it }
        return runCatching {
            val saved = prefs(context).getString(key, null) ?: return PictureOptions()
            codec.decodeFromString<PictureOptions>(saved).normalized()
        }.getOrDefault(PictureOptions())
    }

    fun save(context: Context, key: String, options: PictureOptions) {
        val clean = options.normalized()
        val editor = prefs(context).edit()
        if (clean.remember) {
            transient.remove(key)
            editor.putString(key, codec.encodeToString(clean))
        } else {
            transient[key] = clean
            editor.remove(key)
        }
        editor.apply()
    }
}

@Composable
internal actual fun EnhancementSettings(isTablet: Boolean) {
    val context = LocalContext.current
    val key = PictureStore.key()
    var options by remember(key) { mutableStateOf(PictureStore.load(context, key)) }
    var show by remember { mutableStateOf(false) }
    SettingsNavigationRow(
        title = "AI video enhancement", isTablet = isTablet,
        description = options.mode.title + "  ·  " + (if (options.automatic && options.mode != PictureMode.Off) "Starts automatically" else "Tap the sparkles in the player"),
        onClick = { show = true }
    )
    if (show) PictureDialog(options, { show = false }) {
        PictureStore.save(context,key,it)
        options = it
        show = false
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Choices(name: String, labels: List<String>, selected: Int, choose: (Int) -> Unit) {
    Text(name, style = MaterialTheme.typography.titleSmall)
    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        labels.forEachIndexed { i, label ->
            FilterChip(i == selected, { choose(i) }, label = { Text(label) })
        }
    }
}

@Composable
private fun CheckOption(name: String, enabled: Boolean, change: (Boolean) -> Unit) {
    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.fillMaxWidth()) {
        Text(name, Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium)
        Switch(checked = enabled, onCheckedChange = change)
    }
}

@Composable
private fun Adjustment(name: String, value: Int, range: ClosedFloatingPointRange<Float> = 0f..100f,
    unit: String = "%", change: (Int) -> Unit) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(name, Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium)
        Text("$value$unit", color = MaterialTheme.colorScheme.primary, style = MaterialTheme.typography.labelLarge)
    }
    Slider(value.toFloat(), { change(it.roundToInt()) }, valueRange = range)
}

@Composable
internal fun PictureDialog(initial: PictureOptions, dismiss: () -> Unit, applyOptions: (PictureOptions) -> Unit) {
    var p by remember { mutableStateOf(initial) }
    Dialog(onDismissRequest = dismiss, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Surface(modifier = Modifier.windowInsetsPadding(WindowInsets.safeDrawing).padding(12.dp)
            .widthIn(max = 560.dp).fillMaxWidth().fillMaxHeight(.94f), shape = RoundedCornerShape(26.dp),
            color = MaterialTheme.colorScheme.surface) {
            Column(Modifier.padding(horizontal = 20.dp, vertical = 12.dp)) {
                Text("AI video enhancement", style = MaterialTheme.typography.titleLarge)
                Spacer(Modifier.height(8.dp))
                Column(Modifier.weight(1f).verticalScroll(rememberScrollState())) {
                    Text("Tap the sparkles to toggle. Gold means enhancement is active. Hold while on to compare with the original, or hold while off to open these controls.",
                        style = MaterialTheme.typography.bodySmall)
                    Spacer(Modifier.height(14.dp))
                    Choices("Picture mode", PictureMode.entries.map { it.title }, p.mode.ordinal) {
                        p = p.copy(mode = PictureMode.entries[it])
                    }
                    val targets = listOf(0,1080,1440,2160)
                    Choices("Upscaling target", listOf("Auto","1080p","1440p","4K"), targets.indexOf(p.target)) {
                        p = p.copy(target = targets[it])
                    }
                    Text("Auto fits your display. The renderer preserves the source shape and limits scaling to 3× and available memory.",
                        style = MaterialTheme.typography.bodySmall)
                    Spacer(Modifier.height(14.dp))
                    if (p.mode == PictureMode.Custom) {
                        Adjustment("Enhancement strength",p.strength,1f..100f) { p = p.copy(strength=it) }
                        Adjustment("Sharpness",p.detail) { p = p.copy(detail=it) }
                        Adjustment("Noise reduction",p.denoise) { p = p.copy(denoise=it) }
                        Adjustment("Color",p.color,-50f..50f) { p = p.copy(color=it) }
                        Adjustment("Contrast",p.contrast,-50f..50f) { p = p.copy(contrast=it) }
                        Adjustment("Dark scene lift",p.shadows) { p = p.copy(shadows=it) }
                    } else {
                        Text(when(p.mode) {
                            PictureMode.Auto -> "Adjusts detail and noise reduction to the video resolution."
                            PictureMode.Off -> "Processing is disabled. Tap the sparkles to choose a mode."
                            PictureMode.Balanced -> "Moderate detail, color and shadow adjustments."
                            else -> "Stronger restoration and higher contrast."
                        }, style = MaterialTheme.typography.bodyMedium)
                        TextButton(onClick = { p = p.tuned(720).copy(mode = PictureMode.Custom) }) {
                            Text("Customize picture")
                        }
                    }
                    HorizontalDivider()
                    CheckOption("Start automatically",p.automatic) { p = p.copy(automatic=it) }
                    CheckOption("Smart Enhance animation",p.sparkle) { p = p.copy(sparkle=it) }
                    if (p.sparkle) {
                        Choices("Opening style",PictureOpening.entries.map { it.title },p.opening.ordinal) {
                            p = p.copy(opening=PictureOpening.entries[it])
                        }
                        Adjustment("Animation speed",p.animationSpeed,50f..200f) { p = p.copy(animationSpeed=it) }
                    }
                    Choices("Hardware acceleration", listOf("Auto","GPU"), if (p.adaptive) 0 else 1) {
                        p = p.copy(adaptive = it == 0)
                    }
                    Text("Auto reduces GPU work if frames drop. Both modes run locally in the built-in ExoPlayer. Protected, HDR and tunneled videos keep their original picture.",
                        style = MaterialTheme.typography.bodySmall)
                    CheckOption("Battery and heat protection",p.protect) { p = p.copy(protect=it) }
                    Text("Pause enhancement on low battery or Battery Saver. Severe heat always pauses processing.",
                        style = MaterialTheme.typography.bodySmall)
                    CheckOption("Remember preferences",p.remember) { p = p.copy(remember=it) }
                    Text("Turn off to clear saved choices and use these settings until the app restarts.",
                        style = MaterialTheme.typography.bodySmall)
                    TextButton(onClick = { p = PictureOptions() }) { Text("Restore defaults") }
                }
                HorizontalDivider()
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp,Alignment.End),
                    verticalAlignment = Alignment.CenterVertically) {
                    TextButton(onClick = dismiss) { Text("Cancel") }
                    Button(onClick = { applyOptions(p.normalized()) }) { Text("Save") }
                }
            }
        }
    }
}
