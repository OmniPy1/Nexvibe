package com.nexvibe.app.features.settings

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Check
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.nexvibe.app.SetupPreferences
import com.nexvibe.app.core.network.NetworkCondition
import com.nexvibe.app.core.network.NetworkStatusRepository
import com.nexvibe.app.core.ui.NuvioPrimaryButton
import com.nexvibe.app.core.ui.nuvio
import com.nexvibe.app.features.addons.AddonRepository
import com.nexvibe.app.features.player.PlayerSettingsRepository
import com.nexvibe.app.features.plugins.PluginRepository
import com.nexvibe.app.features.profiles.NuvioProfile
import kotlinx.coroutines.launch
import org.jetbrains.compose.resources.stringResource

@Composable
internal fun SetupQualityStep(profile: Int, open: (SettingsPage) -> Unit) {
    val player = PlayerSettingsRepository
    val playerSettings by remember { player.ensureLoaded(); player.uiState }.collectAsStateWithLifecycle()
    var hdArtwork by remember(profile) { mutableStateOf(SetupPreferences.option(profile, "artwork_hd", true)) }
    var posterPreload by remember(profile) { mutableStateOf(SetupPreferences.option(profile, "artwork_preload", true)) }
    var rankSources by remember(profile) { mutableStateOf(SetupPreferences.option(profile, "rank", true)) }
    var selectedPreset by remember(profile) {
        mutableStateOf(when {
            SetupPreferences.option(profile, "preset_custom", false) -> "Custom"
            SetupPreferences.option(profile, "preset_quality", false) -> "Quality First"
            SetupPreferences.option(profile, "preset_saver", false) -> "Data Saver"
            else -> "Recommended"
        })
    }

    fun markCustom() {
        selectedPreset = "Custom"
        SetupPreferences.setOption(profile, "preset_custom", true)
        SetupPreferences.setOption(profile, "preset_quality", false)
        SetupPreferences.setOption(profile, "preset_saver", false)
    }
    fun applyPreset(name: String) {
        val hd = name != "Data Saver"
        val preload = name != "Data Saver"
        val preloadEpisodes = name == "Quality First"
        val maxSources = when (name) {
            "Quality First" -> 5
            "Data Saver" -> 2
            else -> 3
        }
        hdArtwork = hd
        posterPreload = preload
        rankSources = true
        SetupPreferences.setOption(profile, "artwork_hd", hd)
        SetupPreferences.setOption(profile, "artwork_preload", preload)
        SetupPreferences.setOption(profile, "rank", true)
        SetupPreferences.setOption(profile, "preset_custom", false)
        SetupPreferences.setOption(profile, "preset_quality", name == "Quality First")
        SetupPreferences.setOption(profile, "preset_saver", name == "Data Saver")
        player.setPreloadNextEpisodeSources(preloadEpisodes)
        player.setStreamAutoPlayFallbackMaxSources(maxSources)
        selectedPreset = name
    }

    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        SettingsSection(title = "Quick presets", isTablet = false) {
            SettingsGroup(isTablet = false) {
                listOf(
                    "Recommended" to "Balanced picture quality, poster loading and source retries.",
                    "Quality First" to "Prefer original-resolution artwork and prepare next-episode sources.",
                    "Data Saver" to "Use source-sized artwork, stop poster preloading and limit fallback searches.",
                ).forEachIndexed { index, option ->
                    if (index > 0) SettingsGroupDivider(false)
                    SettingsNavigationRow(
                        title = option.first,
                        description = option.second + if (selectedPreset == option.first) " • Selected" else "",
                        isTablet = false,
                        trailingContent = {
                            if (selectedPreset == option.first) Icon(Icons.Rounded.Check, contentDescription = "Selected")
                        },
                        onClick = { applyPreset(option.first) },
                    )
                }
            }
        }
        SettingsSection(title = "Artwork and loading", isTablet = false) {
            SettingsGroup(isTablet = false) {
                SetupQualitySwitch("Original-resolution artwork",
                    "Prefer TMDB’s original artwork URLs instead of resized thumbnails. This can use more data.",
                    hdArtwork) {
                    hdArtwork = it
                    SetupPreferences.setOption(profile, "artwork_hd", it)
                    markCustom()
                }
                SettingsGroupDivider(false)
                SetupQualitySwitch("Preload upcoming posters",
                    "Warm a few off-screen posters into the disk cache. Disable to reduce background data.",
                    posterPreload) {
                    posterPreload = it
                    SetupPreferences.setOption(profile, "artwork_preload", it)
                    markCustom()
                }
                SettingsGroupDivider(false)
                SetupQualitySwitch("Preload next-episode sources",
                    "Resolve likely next-episode links before the current episode ends. Uses additional network activity.",
                    playerSettings.preloadNextEpisodeSources) {
                    player.setPreloadNextEpisodeSources(it)
                    markCustom()
                }
                SettingsGroupDivider(false)
                SetupQualitySwitch("Rank playback sources",
                    "Sort eligible links by quality, readiness, startup speed and recent failures.",
                    rankSources) {
                    rankSources = it
                    SetupPreferences.setOption(profile, "rank", it)
                    markCustom()
                }
            }
        }
        Text(
            "NexVibe keeps frequently used artwork in a bounded disk cache that manages its own space. The cache limit is a ceiling, not storage reserved from your device.",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.nuvio.colors.textMuted,
        )
        SetupQualityLinks(open, SettingsPage.PlaybackAudio, SettingsPage.PlaybackSubtitles,
            SettingsPage.PlaybackVideo, SettingsPage.PlaybackBuffer)
    }
}

@Composable
private fun SetupQualitySwitch(
    title: String,
    description: String,
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
) {
    SettingsSwitchRow(title = title, description = description, checked = checked,
        isTablet = false, onCheckedChange = onCheckedChange)
}

@Composable
internal fun SetupReadinessStep(viewer: NuvioProfile, open: (SettingsPage) -> Unit) {
    val profile = viewer.profileIndex
    val network by remember { NetworkStatusRepository.ensureStarted(); NetworkStatusRepository.uiState }
        .collectAsStateWithLifecycle()
    val sources by remember { AddonRepository.initialize(); AddonRepository.uiState }
        .collectAsStateWithLifecycle()
    val plugins by remember { PluginRepository.initialize(); PluginRepository.uiState }
        .collectAsStateWithLifecycle()
    val player by remember { PlayerSettingsRepository.ensureLoaded(); PlayerSettingsRepository.uiState }
        .collectAsStateWithLifecycle()
    val scope = rememberCoroutineScope()
    var checking by remember { mutableStateOf(false) }
    var tvReport by remember(profile) { mutableStateOf<String?>(null) }
    val activeSources = sources.addons.count { it.isActive }
    val failedSources = sources.addons.count { it.enabled && it.errorMessage != null && !it.isRefreshing }
    val enabledPlugins = plugins.scrapers.count { plugins.pluginsEnabled && it.enabled && it.manifestEnabled }
    val networkText = when (network.condition) {
        NetworkCondition.Unknown -> "Not checked yet"
        NetworkCondition.Checking -> "Checking connection…"
        NetworkCondition.Online -> "Internet connection reachable"
        NetworkCondition.NoInternet -> "No internet connection detected"
        NetworkCondition.ServersUnreachable -> "Internet works, but configured app services are unreachable"
    }
    val playerText = if (player.externalPlayerEnabled) "External player selected"
        else "Internal player • ${player.androidPlaybackEngine.label}"

    LaunchedEffect(Unit) { NetworkStatusRepository.requestRefresh(force = true) }

    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        SettingsSection(title = "System checks", isTablet = false) {
            SettingsGroup(isTablet = false) {
                SetupReadinessRow("Network", networkText,
                    if (network.condition == NetworkCondition.Online) "Ready"
                    else if (network.condition == NetworkCondition.Checking) "Checking" else "Review")
                SettingsGroupDivider(false)
                SetupReadinessRow("Content sources", "${activeSources} active • ${failedSources} need attention",
                    if (failedSources > 0) "Review" else if (activeSources > 0) "Ready" else "Not set up")
                SettingsGroupDivider(false)
                SetupReadinessRow("Scraper providers", "${enabledPlugins} enabled across ${plugins.repositories.size} repositories",
                    if (enabledPlugins > 0) "Ready" else "Optional")
                SettingsGroupDivider(false)
                SetupReadinessRow("Playback", playerText +
                    ". Preferences are loaded; playback itself is verified when you start a video.", "Configured")
                SettingsGroupDivider(false)
                SetupReadinessRow(
                    "Streaming",
                    "Up to ${player.streamAutoPlayFallbackMaxSources} fallback sources • next-episode preloading ${if (player.preloadNextEpisodeSources) "on" else "off"}.",
                    "Configured",
                )
                SettingsGroupDivider(false)
                SetupReadinessRow(
                    "Casting",
                    "Nearby receiver discovery happens when you open Cast from an eligible video. Setup does not scan your network.",
                    "On demand",
                )
                SettingsGroupDivider(false)
                SetupReadinessRow("Artwork",
                    "${if (SetupPreferences.option(profile, "artwork_hd", true)) "Original-resolution" else "Source-sized"} images • ${if (SetupPreferences.option(profile, "artwork_preload", true)) "poster preloading on" else "poster preloading off"}",
                    "Configured")
                SettingsGroupDivider(false)
                SetupReadinessRow(
                    "Motion and accessibility",
                    "Animations follow Android's system animator scale, including reduced-motion settings.",
                    "System",
                )
                SettingsGroupDivider(false)
                SetupReadinessRow("Family viewing",
                    if (player.showParentalGuide) "Parental guide labels are enabled." else "Parental guide labels are disabled.",
                    if (player.showParentalGuide) "Enabled" else "Optional")
            }
        }
        NuvioPrimaryButton(
            text = if (checking) "Running checks…" else "Run setup checks",
            enabled = !checking && !sources.checkingPack &&
                sources.addons.none { it.enabled && it.isRefreshing } &&
                plugins.repositories.none { it.isRefreshing },
            onClick = {
                checking = true
                NetworkStatusRepository.requestRefresh(force = true)
                scope.launch {
                    try {
                        AddonRepository.refreshAll()
                        PluginRepository.refreshAll()
                        tvReport = SetupPreferences.checkTv(profile)
                    } finally {
                        checking = false
                    }
                }
            },
        )
        tvReport?.let {
            Text("Live TV • $it", style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.nuvio.colors.textSecondary)
        }
        Text(
            "Checks report what NexVibe can verify now. A successful network check does not guarantee every provider or individual video is available.",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.nuvio.colors.textMuted,
        )
        SetupQualityLinks(open, SettingsPage.Addons, SettingsPage.Plugins, SettingsPage.PlaybackPlayer,
            SettingsPage.PlaybackInterface, SettingsPage.PlaybackAudio, SettingsPage.PlaybackSubtitles,
            SettingsPage.MediaServers)
    }
}

@Composable
private fun SetupReadinessRow(title: String, detail: String, status: String) {
    val colors = MaterialTheme.nuvio.colors
    Column(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Text(title, modifier = Modifier.weight(1f), style = MaterialTheme.typography.bodyLarge,
                fontWeight = FontWeight.SemiBold, color = colors.textPrimary)
            Text(status, style = MaterialTheme.typography.labelMedium, color = colors.accent)
        }
        Text(detail, style = MaterialTheme.typography.bodySmall, color = colors.textMuted)
    }
}

@Composable
private fun SetupQualityLinks(open: (SettingsPage) -> Unit, vararg pages: SettingsPage) {
    SettingsGroup(isTablet = false) {
        pages.forEachIndexed { index, page ->
            if (index > 0) SettingsGroupDivider(false)
            SettingsNavigationRow(title = stringResource(page.titleRes), description = null,
                isTablet = false, onClick = { open(page) })
        }
    }
}
