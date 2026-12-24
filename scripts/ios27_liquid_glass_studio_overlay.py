#!/usr/bin/env python3
"""Give every Nexvibe theme its own iOS 27 Liquid Glass profile.

iOS 27 replaced the Clear/Tinted toggle with a slider from ultraclear to fully
tinted. The material diffuses busy backgrounds more, keeps a darker edge, and
uses brighter specular highlights. Theme Studio currently stores one glass
setting for the whole app. This overlay stores a profile per AppTheme and
renders the functional layer with that recipe.
"""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: ios27_liquid_glass_studio_overlay.py PROJECT_ROOT")
ROOT = Path(sys.argv[1]).resolve()


def patch(rel: str, old: str, new: str, label: str) -> None:
    path = ROOT / rel
    if not path.is_file():
        raise SystemExit(f"iOS 27 glass missing {rel} ({label})")
    source = path.read_text(encoding="utf-8")
    if new in source and old not in source:
        return
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"iOS 27 glass expected one {label} anchor in {rel}, found {count}")
    path.write_text(source.replace(old, new, 1), encoding="utf-8")


PREFS = "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/LiquidGlassPreferences.kt"
SURFACE = "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/ui/LiquidGlassSurface.kt"
REPO = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/ThemeSettingsRepository.kt"
STORAGE = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/ThemeSettingsStorage.kt"
ANDROID = "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/settings/ThemeSettingsStorage.android.kt"
PAGE = "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/AppearanceSettingsPage.kt"

# --- preferences: v2 fields, v1 still decodes ---
patch(
    PREFS,
    """    val fluidMotion: Boolean = true,
) {""",
    """    val fluidMotion: Boolean = true,
    /** iOS 27 darkened edge. 0 soft, 100 hard separation. */
    val edgeDarkness: Int = 62,
    /** Specular highlight strength. iOS 27 is brighter than iOS 26. */
    val highlight: Int = 74,
    /** Refraction, Apple Figma kit uses 0.7. Stored 0-100. */
    val refraction: Int = 70,
    /** Diffusion of busy backgrounds. Higher frosts more. */
    val frost: Int = 42,
    /** Depth of the glass layer. Apple kit uses 30. */
    val depth: Int = 30,
    val reduceTransparency: Boolean = false,
    val increaseContrast: Boolean = false,
    val floatingBars: Boolean = true,
    val scrollEdge: Boolean = true,
) {""",
    "glass preference fields",
)
prefs_now = (ROOT / PREFS).read_text(encoding="utf-8")
if "val edgeFraction" not in prefs_now:
    patch(
        PREFS,
        """    val tintFraction: Float get() = tintStrength.coerceIn(0, 100) / 100f""",
        """    val tintFraction: Float get() = tintStrength.coerceIn(0, 100) / 100f
        val edgeFraction: Float get() = edgeDarkness.coerceIn(0, 100) / 100f
        val highlightFraction: Float get() = highlight.coerceIn(0, 100) / 100f
        val refractionFraction: Float get() = refraction.coerceIn(0, 100) / 100f
        val frostFraction: Float get() = frost.coerceIn(0, 100) / 100f
        val depthFraction: Float get() = depth.coerceIn(0, 100) / 100f""",
        "glass preference fractions",
    )
patch(
    PREFS,
    """        fluidMotion.toString(),
    ).joinToString("|")""",
    """        fluidMotion.toString(),
        edgeDarkness.coerceIn(0, 100).toString(),
        highlight.coerceIn(0, 100).toString(),
        refraction.coerceIn(0, 100).toString(),
        frost.coerceIn(0, 100).toString(),
        depth.coerceIn(0, 100).toString(),
        reduceTransparency.toString(),
        increaseContrast.toString(),
        floatingBars.toString(),
        scrollEdge.toString(),
    ).joinToString("|")""",
    "glass encode fields",
)
# v1 decode stays valid. A longer blob is v2.
old_decode = '''            if (parts.size != 7 || parts[0] != "v1") return Default
            return LiquidGlassPreferences('''
new_decode = '''            if (parts[0] != "v1" || parts.size < 7) return Default
            return LiquidGlassPreferences('''
patch(PREFS, old_decode, new_decode, "glass decode accepts v2")
patch(
    PREFS,
    """                fluidMotion = parts[6].toBooleanStrictOrNull() ?: true,
            )""",
    """                fluidMotion = parts[6].toBooleanStrictOrNull() ?: true,
                edgeDarkness = parts.getOrNull(7)?.toIntOrNull()?.coerceIn(0, 100) ?: Default.edgeDarkness,
                highlight = parts.getOrNull(8)?.toIntOrNull()?.coerceIn(0, 100) ?: Default.highlight,
                refraction = parts.getOrNull(9)?.toIntOrNull()?.coerceIn(0, 100) ?: Default.refraction,
                frost = parts.getOrNull(10)?.toIntOrNull()?.coerceIn(0, 100) ?: Default.frost,
                depth = parts.getOrNull(11)?.toIntOrNull()?.coerceIn(0, 100) ?: Default.depth,
                reduceTransparency = parts.getOrNull(12)?.toBooleanStrictOrNull() ?: Default.reduceTransparency,
                increaseContrast = parts.getOrNull(13)?.toBooleanStrictOrNull() ?: Default.increaseContrast,
                floatingBars = parts.getOrNull(14)?.toBooleanStrictOrNull() ?: Default.floatingBars,
                scrollEdge = parts.getOrNull(15)?.toBooleanStrictOrNull() ?: Default.scrollEdge,
            )""",
    "glass decode extra fields",
)

# --- storage ---
patch(
    STORAGE,
    """    fun saveLiquidGlassPreferences(value: String)""",
    """    fun saveLiquidGlassPreferences(value: String)
    fun loadThemeGlassProfiles(profileId: Int = ProfileRepository.activeProfileId): String?
    fun saveThemeGlassProfiles(value: String)""",
    "storage expect profiles",
)
patch(
    ANDROID,
    """    private const val liquidGlassPreferencesKey = "liquid_glass_theme_preferences\"""",
    """    private const val liquidGlassPreferencesKey = "liquid_glass_theme_preferences"
    private const val themeGlassProfilesKey = "theme_glass_profiles\"""",
    "android profile key",
)
patch(
    ANDROID,
    """        liquidGlassPreferencesKey,""",
    """        liquidGlassPreferencesKey,
        themeGlassProfilesKey,""",
    "android sync keys",
)
# Insert the actual functions after saveLiquidGlassPreferences. Find a unique nearby function.
android = (ROOT / ANDROID).read_text(encoding="utf-8")
marker = "    actual fun loadSelectedAppLanguage(): String?"
insert = '''    actual fun loadThemeGlassProfiles(profileId: Int): String? =
        preferences?.getString(ProfileScopedKey.of(themeGlassProfilesKey, profileId), null)

    actual fun saveThemeGlassProfiles(value: String) {
        preferences
            ?.edit()
            ?.putString(ProfileScopedKey.of(themeGlassProfilesKey), value)
            ?.apply()
    }

'''
if "fun loadThemeGlassProfiles" not in android:
    if marker not in android:
        raise SystemExit("iOS 27 glass missing android storage anchor")
    (ROOT / ANDROID).write_text(android.replace(marker, insert + marker, 1), encoding="utf-8")

# --- repository: per-theme profiles ---
patch(
    REPO,
    """import com.nexvibe.app.core.ui.LiquidGlassPreferences""",
    """import com.nexvibe.app.core.ui.LiquidGlassPreferences
import com.nexvibe.app.core.ui.LiquidGlassTint""",
    "repo tint import",
)
patch(
    REPO,
    """    private val _liquidGlassPreferences = MutableStateFlow(LiquidGlassPreferences.Default)
    val liquidGlassPreferences: StateFlow<LiquidGlassPreferences> = _liquidGlassPreferences.asStateFlow()""",
    """    private val _liquidGlassPreferences = MutableStateFlow(LiquidGlassPreferences.Default)
    val liquidGlassPreferences: StateFlow<LiquidGlassPreferences> = _liquidGlassPreferences.asStateFlow()
    private val _themeGlassProfiles = MutableStateFlow<Map<AppTheme, LiquidGlassPreferences>>(emptyMap())
    val themeGlassProfiles: StateFlow<Map<AppTheme, LiquidGlassPreferences>> = _themeGlassProfiles.asStateFlow()""",
    "repo profile flow",
)
# Apply the selected theme's glass when the theme changes.
patch(
    REPO,
    """    fun setTheme(theme: AppTheme) {""",
    """    fun glassFor(theme: AppTheme): LiquidGlassPreferences =
        _themeGlassProfiles.value[theme] ?: defaultGlassFor(theme)

    fun setThemeGlass(theme: AppTheme, preferences: LiquidGlassPreferences) {
        ensureLoaded()
        val normalized = preferences.copy(
            clarity = preferences.clarity.coerceIn(0, 100),
            tintStrength = preferences.tintStrength.coerceIn(0, 100),
            edgeDarkness = preferences.edgeDarkness.coerceIn(0, 100),
            highlight = preferences.highlight.coerceIn(0, 100),
            refraction = preferences.refraction.coerceIn(0, 100),
            frost = preferences.frost.coerceIn(0, 100),
            depth = preferences.depth.coerceIn(0, 100),
        )
        val next = _themeGlassProfiles.value.toMutableMap()
        next[theme] = normalized
        _themeGlassProfiles.value = next
        ThemeSettingsStorage.saveThemeGlassProfiles(encodeThemeGlass(next))
        if (_selectedTheme.value == theme) setLiquidGlassPreferences(normalized)
    }

    fun setTheme(theme: AppTheme) {""",
    "repo per-theme glass api",
)
# Load profiles in loadFromDisk.
patch(
    REPO,
    """        _liquidGlassPreferences.value = LiquidGlassPreferences.decode(ThemeSettingsStorage.loadLiquidGlassPreferences(profileId))""",
    """        _liquidGlassPreferences.value = LiquidGlassPreferences.decode(ThemeSettingsStorage.loadLiquidGlassPreferences(profileId))
        _themeGlassProfiles.value = decodeThemeGlass(ThemeSettingsStorage.loadThemeGlassProfiles(profileId))""",
    "repo load profiles",
)

# Append helpers at the end of the repository file.
repo = (ROOT / REPO).read_text(encoding="utf-8")
helpers = '''

private fun defaultGlassFor(theme: AppTheme): LiquidGlassPreferences {
    val tint = when (theme) {
        AppTheme.GOLD, AppTheme.AMBER -> LiquidGlassTint.CHAMPAGNE
        AppTheme.JADE, AppTheme.EMERALD -> LiquidGlassTint.JADE
        AppTheme.ROSE_GOLD, AppTheme.ROSE, AppTheme.CRIMSON -> LiquidGlassTint.ROSE
        AppTheme.ARCTIC_BLUE, AppTheme.OCEAN -> LiquidGlassTint.BLUE
        AppTheme.VIOLET -> LiquidGlassTint.VIOLET
        AppTheme.GRAPHITE -> LiquidGlassTint.SILVER
        AppTheme.WHITE, AppTheme.CUSTOM -> LiquidGlassTint.MATCH_CURRENT
    }
    val clarity = when (theme) {
        AppTheme.GRAPHITE -> 62
        AppTheme.WHITE -> 36
        AppTheme.ARCTIC_BLUE, AppTheme.OCEAN -> 40
        else -> 50
    }
    return LiquidGlassPreferences(
        enabled = true,
        tint = tint,
        clarity = clarity,
        tintStrength = 28,
        edgeDarkness = 62,
        highlight = 74,
        refraction = 70,
        frost = 42,
        depth = 30,
        floatingBars = true,
        scrollEdge = true,
    )
}

private fun encodeThemeGlass(profiles: Map<AppTheme, LiquidGlassPreferences>): String =
    profiles.entries.joinToString("\\n") { (theme, prefs) -> theme.name + "=" + prefs.encode() }

private fun decodeThemeGlass(raw: String?): Map<AppTheme, LiquidGlassPreferences> {
    if (raw.isNullOrBlank()) return emptyMap()
    val out = linkedMapOf<AppTheme, LiquidGlassPreferences>()
    raw.lineSequence().forEach { line ->
        val cut = line.indexOf('=')
        if (cut <= 0) return@forEach
        val theme = runCatching { AppTheme.valueOf(line.substring(0, cut)) }.getOrNull() ?: return@forEach
        out[theme] = LiquidGlassPreferences.decode(line.substring(cut + 1))
    }
    return out
}
'''
if "fun defaultGlassFor" not in repo:
    (ROOT / REPO).write_text(repo.rstrip() + "\n" + helpers, encoding="utf-8")

# --- theme studio UI ---
patch(
    PAGE,
    """    var draftPreferences by remember(savedPreferences) {
        mutableStateOf(savedPreferences.copy(enabled = true))
    }""",
    """    var editingTheme by remember(selectedTheme) { mutableStateOf(selectedTheme) }
    var draftPreferences by remember(selectedTheme) {
        mutableStateOf(ThemeSettingsRepository.glassFor(selectedTheme).copy(enabled = true))
    }""",
    "studio loads the selected theme profile",
)
patch(
    PAGE,
    """                    Text("GLASS CLARITY · ${draftPreferences.clarity}%", style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium)""",
    """                    Text("THEME OPTIONS · ${editingTheme.name}", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary, fontWeight = FontWeight.SemiBold)
                    Text("Each theme keeps its own glass. Pick a theme, set its options, then apply.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Row(
                        modifier = Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()),
                        horizontalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        AppTheme.entries.forEach { theme ->
                            val selected = theme == editingTheme
                            Surface(
                                onClick = {
                                    editingTheme = theme
                                    draftPreferences = ThemeSettingsRepository.glassFor(theme).copy(enabled = true)
                                },
                                shape = RoundedCornerShape(999.dp),
                                color = if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surfaceVariant,
                                contentColor = if (selected) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurface,
                            ) {
                                Text(theme.name.replace('_', ' '), modifier = Modifier.padding(horizontal = 12.dp, vertical = 7.dp), style = MaterialTheme.typography.labelMedium)
                            }
                        }
                    }
                    Text("GLASS CLARITY · ${draftPreferences.clarity}%  ·  ultraclear to tinted", style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium)""",
    "studio theme chips and clarity label",
)
patch(
    PAGE,
    """                    Text("TINT STRENGTH · ${draftPreferences.tintStrength}%", style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium)""",
    """                    Text("EDGE · ${draftPreferences.edgeDarkness}%", style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium)
                    Slider(value = draftPreferences.edgeDarkness.toFloat(), onValueChange = { draftPreferences = draftPreferences.copy(edgeDarkness = it.roundToInt().coerceIn(0, 100)) }, valueRange = 0f..100f)
                    Text("HIGHLIGHT · ${draftPreferences.highlight}%", style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium)
                    Slider(value = draftPreferences.highlight.toFloat(), onValueChange = { draftPreferences = draftPreferences.copy(highlight = it.roundToInt().coerceIn(0, 100)) }, valueRange = 0f..100f)
                    Text("REFRACTION · ${draftPreferences.refraction}%", style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium)
                    Slider(value = draftPreferences.refraction.toFloat(), onValueChange = { draftPreferences = draftPreferences.copy(refraction = it.roundToInt().coerceIn(0, 100)) }, valueRange = 0f..100f)
                    Text("FROST · ${draftPreferences.frost}%", style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium)
                    Slider(value = draftPreferences.frost.toFloat(), onValueChange = { draftPreferences = draftPreferences.copy(frost = it.roundToInt().coerceIn(0, 100)) }, valueRange = 0f..100f)
                    Text("DEPTH · ${draftPreferences.depth}%", style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium)
                    Slider(value = draftPreferences.depth.toFloat(), onValueChange = { draftPreferences = draftPreferences.copy(depth = it.roundToInt().coerceIn(0, 100)) }, valueRange = 0f..100f)
                    Text("TINT STRENGTH · ${draftPreferences.tintStrength}%", style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium)""",
    "studio iOS 27 sliders",
)
patch(
    PAGE,
    """                            Text("Fluid highlights", style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Medium)""",
    """                            Text("Reduce transparency", style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Medium)
                            Text("Solid glass, the iOS accessibility setting.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        Switch(checked = draftPreferences.reduceTransparency, onCheckedChange = { draftPreferences = draftPreferences.copy(reduceTransparency = it) })
                    }
                    Row(modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text("Increase contrast", style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Medium)
                            Text("Darker edge and stronger separation.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        Switch(checked = draftPreferences.increaseContrast, onCheckedChange = { draftPreferences = draftPreferences.copy(increaseContrast = it) })
                    }
                    Row(modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text("Floating bars", style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Medium)
                            Text("Tab bar and controls float over the content.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        Switch(checked = draftPreferences.floatingBars, onCheckedChange = { draftPreferences = draftPreferences.copy(floatingBars = it) })
                    }
                    Row(modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text("Scroll edge", style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Medium)
                            Text("A band appears when content scrolls under a bar.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        }
                        Switch(checked = draftPreferences.scrollEdge, onCheckedChange = { draftPreferences = draftPreferences.copy(scrollEdge = it) })
                    }
                    Row(modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp), horizontalArrangement = Arrangement.SpaceBetween, verticalAlignment = Alignment.CenterVertically) {
                        Column(Modifier.weight(1f)) {
                            Text("Fluid highlights", style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.Medium)""",
    "studio iOS 27 toggles",
)
patch(
    PAGE,
    """                    Button(onClick = { onApplyLiquidGlass(draftPreferences.copy(enabled = true)); onDismiss() }) {""",
    """                    Button(onClick = {
                        val applied = draftPreferences.copy(enabled = true)
                        ThemeSettingsRepository.setThemeGlass(editingTheme, applied)
                        onApplyLiquidGlass(applied)
                        onDismiss()
                    }) {""",
    "studio apply saves the theme profile",
)

# --- surface: iOS 27 material ---
patch(
    SURFACE,
    """    val surfaceAlpha = (0.12f + clarity * 0.40f + if (elevated) 0.08f else 0f).coerceIn(0.12f, 0.68f)
    val tintAlpha = 0.025f + strength * 0.13f
    val topSheen = if (dark) 0.26f else 0.56f
    val borderSheen = if (dark) 0.42f else 0.62f""",
    """    val frost = preferences.frostFraction
    val edge = preferences.edgeFraction
    val highlight = preferences.highlightFraction
    val surfaceAlpha = if (preferences.reduceTransparency) {
        0.94f
    } else {
        (0.10f + clarity * 0.52f + frost * 0.16f + if (elevated) 0.06f else 0f).coerceIn(0.10f, 0.78f)
    }
    val tintAlpha = 0.02f + strength * 0.16f
    val topSheen = ((if (dark) 0.38f else 0.64f) * (0.55f + highlight * 0.7f) * (1f - clarity * 0.18f)).coerceIn(0.12f, 0.82f)
    val borderSheen = ((if (dark) 0.50f else 0.70f) * (0.6f + highlight * 0.5f)).coerceIn(0.2f, 0.9f)
    val edgeAlpha = (0.16f + edge * 0.46f + if (preferences.increaseContrast) 0.16f else 0f).coerceIn(0.12f, 0.78f)""",
    "surface iOS 27 alphas",
)
patch(
    SURFACE,
    """                    Color.White.copy(alpha = borderSheen),
                    tint.copy(alpha = 0.18f + strength * 0.12f),
                    Color.White.copy(alpha = if (dark) 0.08f else 0.20f),""",
    """                    Color.White.copy(alpha = borderSheen),
                    tint.copy(alpha = 0.16f + strength * 0.14f),
                    Color.Black.copy(alpha = edgeAlpha),""",
    "surface darker bottom edge",
)

print("iOS 27 Liquid Glass studio: each theme has its own profile, material matches the 27 recipe.")
