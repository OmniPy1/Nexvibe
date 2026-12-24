#!/usr/bin/env python3
"""Add phase-two Nexvibe settings improvements: source health, alert time, TV launcher. Validated on the main baseline."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: phase2_overlay.py PROJECT_ROOT")
root = Path(sys.argv[1]).resolve()

def patch(path: Path, old: str, new: str, label: str) -> None:
    if not path.is_file():
        raise SystemExit(f"Phase 2 overlay: missing {path.relative_to(root)}")
    source = path.read_text()
    if new in source and (old not in source or (old in new and old not in source.replace(new, ""))):
        return
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"Phase 2 overlay: expected one {label} anchor, found {count}; refusing a partial patch.")
    path.write_text(source.replace(old, new, 1))

# 1. Session-only source health. Retain only the hostname, coarse outcome, latency and error label.
stats = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/ViewingStats.kt"
stats_source = stats.read_text()
if "data class SourceHealthSnapshot" not in stats_source:
    stats_source = stats_source.replace(
        "internal object ViewingStats {\n",
        """internal data class SourceHealthSnapshot(
    val host: String,
    val successes: Int,
    val failures: Int,
    val averageStartMs: Long?,
    val lastStatus: String,
)

private data class SourceHealthCounter(
    val successes: Int = 0,
    val failures: Int = 0,
    val totalStartMs: Long = 0L,
    val lastStatus: String = "",
)

internal object ViewingStats {
""",
        1,
    )
    stats_source = stats_source.replace(
        "    private val last = mutableStateMapOf<Int, String>()\n",
        "    private val last = mutableStateMapOf<Int, String>()\n    private val healthCounters = mutableStateMapOf<Pair<Int, String>, SourceHealthCounter>()\n",
        1,
    )
    old = """    fun result(profile: Int, url: String, elapsed: Long?, status: String) {
        last[profile] = status
        val key = profile to (host(url) ?: return)
        scores[key] = StreamMerit.update(scores[key] ?: 0, elapsed)
    }
"""
    new = """    fun result(profile: Int, url: String, elapsed: Long?, status: String) {
        last[profile] = status
        val safeHost = host(url) ?: return
        val key = profile to safeHost
        scores[key] = StreamMerit.update(scores[key] ?: 0, elapsed)

        val previous = healthCounters[key] ?: SourceHealthCounter()
        healthCounters[key] = if (elapsed != null) {
            previous.copy(
                successes = previous.successes + 1,
                totalStartMs = previous.totalStartMs + elapsed.coerceAtLeast(0L),
                lastStatus = "success",
            )
        } else {
            previous.copy(
                failures = previous.failures + 1,
                lastStatus = "failure",
            )
        }
    }

    fun sourceHealth(profile: Int): List<SourceHealthSnapshot> =
        healthCounters.entries
            .filter { it.key.first == profile }
            .map { entry ->
                val counter = entry.value
                SourceHealthSnapshot(
                    host = entry.key.second,
                    successes = counter.successes,
                    failures = counter.failures,
                    averageStartMs = counter.takeIf { it.successes > 0 }
                        ?.let { it.totalStartMs / it.successes },
                    lastStatus = counter.lastStatus,
                )
            }
            .sortedWith(
                compareByDescending<SourceHealthSnapshot> { it.successes + it.failures }
                    .thenBy { it.host },
            )

    fun resetSourceHealth(profile: Int) {
        healthCounters.keys.filter { it.first == profile }.forEach { healthCounters.remove(it) }
    }
"""
    if stats_source.count(old) != 1:
        raise SystemExit("Phase 2 overlay: source-health result anchor changed.")
    stats_source = stats_source.replace(old, new, 1)
    stats_source = stats_source.replace(
        "    fun reset() { scores.clear(); last.clear(); trailers.clear() }\n",
        "    fun reset() { scores.clear(); last.clear(); trailers.clear(); healthCounters.clear() }\n",
        1,
    )
    stats.write_text(stats_source)

# Add a compact health panel to Advanced settings. It is explicitly session-only.
advanced = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/AdvancedSettingsPage.kt"
advanced_source = advanced.read_text()
if "SourceHealthSettingsSection" not in advanced_source:
    advanced_source = advanced_source.replace(
        "import androidx.compose.foundation.layout.Column\n",
        "import androidx.compose.foundation.layout.Column\nimport androidx.compose.foundation.layout.padding\n",
        1,
    )
    advanced_source = advanced_source.replace(
        "import androidx.compose.material3.Text\n",
        "import androidx.compose.material3.Text\nimport androidx.compose.material3.TextButton\n",
        1,
    )
    advanced_source = advanced_source.replace(
        "import androidx.compose.ui.text.font.FontWeight\n",
        "import androidx.compose.ui.Modifier\nimport androidx.compose.ui.text.font.FontWeight\nimport androidx.compose.ui.unit.dp\n",
        1,
    )
    advanced_source = advanced_source.replace(
        "import com.nexvibe.app.features.profiles.ProfileRepository\n",
        "import com.nexvibe.app.ViewingStats\nimport com.nexvibe.app.features.profiles.ProfileRepository\n",
        1,
    )
    advanced_source = advanced_source.replace(
        "    if (SentrySettingsRepository.isSupported) {\n",
        """    item {
        SourceHealthSettingsSection(isTablet = isTablet)
    }
    if (SentrySettingsRepository.isSupported) {
""",
        1,
    )
    advanced_source += """

@Composable
private fun SourceHealthSettingsSection(isTablet: Boolean) {
    val profileId = ProfileRepository.activeProfileId
    val rows = ViewingStats.sourceHealth(profileId)
    SettingsSection(
        title = "SOURCE HEALTH · THIS SESSION",
        isTablet = isTablet,
    ) {
        SettingsGroup(isTablet = isTablet) {
            Column(
                modifier = Modifier.padding(horizontal = 16.dp, vertical = 12.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Text(
                    text = "Nexvibe keeps only source hostnames, playback success/failure counts and startup timing in memory for this session. It does not save stream paths, account details, cookies or tokens here.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
                if (rows.isEmpty()) {
                    Text(
                        text = "Play a video to start collecting source health.",
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                } else {
                    rows.take(12).forEach { row ->
                        Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                            Text(row.host, style = MaterialTheme.typography.bodyMedium)
                            Text(
                                text = "${row.successes} successful · ${row.failures} failed · ${row.averageStartMs?.let { "$it ms average start" } ?: "no successful start yet"}",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                    }
                    TextButton(onClick = { ViewingStats.resetSourceHealth(profileId) }) {
                        Text("Clear session health data")
                    }
                }
            }
        }
    }
}
"""
    advanced.write_text(advanced_source)

# 2. Configurable per-profile episode release alert time.
models = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/notifications/EpisodeReleaseNotificationsModels.kt"
model_source = models.read_text()
model_source = model_source.replace(
    "    val errorMessage: String? = null,\n",
    "    val errorMessage: String? = null,\n    val notificationHour: Int = EpisodeReleaseNotificationHour,\n",
    1,
)
model_source = model_source.replace(
    "internal data class StoredEpisodeReleaseNotificationsPayload(\n    val enabled: Boolean = false,\n)",
    "internal data class StoredEpisodeReleaseNotificationsPayload(\n    val enabled: Boolean = false,\n    val notificationHour: Int = EpisodeReleaseNotificationHour,\n)",
    1,
)
model_source = model_source.replace(
    "    val backdropUrl: String? = null,\n)",
    "    val backdropUrl: String? = null,\n    val notificationHour: Int = EpisodeReleaseNotificationHour,\n)",
    1,
)
models.write_text(model_source)

repository = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/notifications/EpisodeReleaseNotificationsRepository.kt"
repo_source = repository.read_text()
repo_source = repo_source.replace(
    "        _uiState.value = EpisodeReleaseNotificationsUiState(\n            isEnabled = stored?.enabled ?: false,\n            permissionGranted = false,\n            errorMessage = null,\n        )",
    """        _uiState.value = EpisodeReleaseNotificationsUiState(
            isEnabled = stored?.enabled ?: false,
            permissionGranted = false,
            errorMessage = null,
            notificationHour = stored?.notificationHour?.coerceIn(6, 23) ?: EpisodeReleaseNotificationHour,
        )""",
    1,
)
repo_source = repo_source.replace(
    "                StoredEpisodeReleaseNotificationsPayload(enabled = _uiState.value.isEnabled),",
    """                StoredEpisodeReleaseNotificationsPayload(
                    enabled = _uiState.value.isEnabled,
                    notificationHour = _uiState.value.notificationHour,
                ),""",
    1,
)
repo_source = repo_source.replace(
    "    fun setEnabled(enabled: Boolean) {\n",
    """    fun setNotificationHour(hour: Int) {
        ensureLoaded()
        val normalized = hour.coerceIn(6, 23)
        if (_uiState.value.notificationHour == normalized) return
        _uiState.value = _uiState.value.copy(notificationHour = normalized)
        persist()
        scope.launch { refreshScheduledNotifications() }
    }

    fun setEnabled(enabled: Boolean) {
""",
    1,
)
repo_source = repo_source.replace(
    "    internal fun applyFromSyncEnabled(enabled: Boolean) {\n        ensureLoaded()\n        if (_uiState.value.isEnabled == enabled) return\n\n        _uiState.value = _uiState.value.copy(\n            isEnabled = enabled,\n            isLoading = false,\n            errorMessage = null,\n        )",
    """    internal fun applyFromSyncEnabled(
        enabled: Boolean,
        notificationHour: Int = _uiState.value.notificationHour,
    ) {
        ensureLoaded()
        val normalizedHour = notificationHour.coerceIn(6, 23)
        if (_uiState.value.isEnabled == enabled && _uiState.value.notificationHour == normalizedHour) return

        _uiState.value = _uiState.value.copy(
            isEnabled = enabled,
            notificationHour = normalizedHour,
            isLoading = false,
            errorMessage = null,
        )""",
    1,
)
repo_source = repo_source.replace(
    "                    backdropUrl = show.background ?: episode.thumbnail ?: show.poster,\n",
    "                    backdropUrl = show.background ?: episode.thumbnail ?: show.poster,\n                    notificationHour = _uiState.value.notificationHour,\n",
    1,
)
repository.write_text(repo_source)

platform = root / "composeApp/src/androidMain/kotlin/com/nexvibe/app/features/notifications/EpisodeReleaseNotificationPlatform.android.kt"
platform_source = platform.read_text()
platform_source = platform_source.replace(
    "triggerAtEpochMs(request.releaseDateIso)",
    "triggerAtEpochMs(request.releaseDateIso, request.notificationHour)",
    1,
)
platform_source = platform_source.replace(
    "private fun triggerAtEpochMs(releaseDateIso: String): Long? = runCatching {\n        LocalDate.parse(releaseDateIso)\n            .atTime(EpisodeReleaseNotificationHour, EpisodeReleaseNotificationMinute)",
    "private fun triggerAtEpochMs(releaseDateIso: String, hour: Int): Long? = runCatching {\n        LocalDate.parse(releaseDateIso)\n            .atTime(hour.coerceIn(6, 23), EpisodeReleaseNotificationMinute)",
    1,
)
platform.write_text(platform_source)

# Add the delivery-time preference with a local draft and explicit save.
settings = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/NotificationsSettingsPage.kt"
settings_source = settings.read_text()
if "EPISODE RELEASE TIME" not in settings_source:
    settings_source = settings_source.replace(
        "import androidx.compose.runtime.Composable\n",
        "import androidx.compose.runtime.Composable\nimport androidx.compose.runtime.getValue\nimport androidx.compose.runtime.setValue\nimport androidx.compose.runtime.mutableIntStateOf\nimport androidx.compose.runtime.saveable.rememberSaveable\n",
        1,
    )
    settings_source = settings_source.replace(
        "import androidx.compose.material3.Text\n",
        "import androidx.compose.material3.Text\nimport androidx.compose.material3.TextButton\n",
        1,
    )
    anchor = """            NotificationWarnings(uiState = uiState)
        }
"""
    addition = """            NotificationWarnings(uiState = uiState)
        }

        SettingsSection(
            title = "EPISODE RELEASE TIME",
            isTablet = isTablet,
        ) {
            SettingsGroup(isTablet = isTablet) {
                var draftHour by rememberSaveable(uiState.notificationHour) {
                    mutableIntStateOf(uiState.notificationHour)
                }
                SettingsSliderRow(
                    title = "Notify me at",
                    value = draftHour,
                    valueText = { hour ->
                        val suffix = if (hour < 12) "AM" else "PM"
                        val displayHour = when (val normalized = hour % 12) {
                            0 -> 12
                            else -> normalized
                        }
                        "$displayHour:00 $suffix"
                    },
                    valueRange = 6..23,
                    step = 1,
                    isTablet = isTablet,
                    enabled = !uiState.isLoading,
                    onValueChange = { draftHour = it },
                )
                TextButton(
                    enabled = !uiState.isLoading && draftHour != uiState.notificationHour,
                    onClick = { EpisodeReleaseNotificationsRepository.setNotificationHour(draftHour) },
                    modifier = Modifier.padding(horizontal = 16.dp),
                ) {
                    Text("Save alert time")
                }
            }
        }
"""
    if settings_source.count(anchor) != 1:
        raise SystemExit("Phase 2 overlay: notification settings insertion anchor changed.")
    settings_source = settings_source.replace(anchor, addition, 1)
    if "import androidx.compose.ui.Modifier" not in settings_source:
        settings_source = settings_source.replace("import androidx.compose.ui.unit.dp\n", "import androidx.compose.ui.Modifier\nimport androidx.compose.ui.unit.dp\n", 1)
    settings.write_text(settings_source)

# Extend profile settings sync compatibly; older cloud blobs default to 9 AM.
sync = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/core/sync/ProfileSettingsSync.kt"
sync_source = sync.read_text()
sync_source = sync_source.replace(
    "                    episodeReleaseAlertsEnabled = EpisodeReleaseNotificationsRepository.uiState.value.isEnabled,\n",
    "                    episodeReleaseAlertsEnabled = EpisodeReleaseNotificationsRepository.uiState.value.isEnabled,\n                    notificationHour = EpisodeReleaseNotificationsRepository.uiState.value.notificationHour,\n",
    1,
)
sync_source = sync_source.replace(
    "        EpisodeReleaseNotificationsRepository.applyFromSyncEnabled(blob.features.notificationsSettings.episodeReleaseAlertsEnabled)",
    """        EpisodeReleaseNotificationsRepository.applyFromSyncEnabled(
            blob.features.notificationsSettings.episodeReleaseAlertsEnabled,
            blob.features.notificationsSettings.notificationHour,
        )""",
    1,
)
sync_source = sync_source.replace(
    "    @SerialName(\"episode_release_alerts_enabled\") val episodeReleaseAlertsEnabled: Boolean = false,\n)",
    """    @SerialName("episode_release_alerts_enabled") val episodeReleaseAlertsEnabled: Boolean = false,
    @SerialName("episode_release_alert_hour") val notificationHour: Int = 9,
)""",
    1,
)
sync.write_text(sync_source)

# 3. Android TV launcher eligibility while leaving touchscreen devices optional.
manifest = root / "app/src/main/AndroidManifest.xml"
manifest_source = manifest.read_text()
if "android.software.leanback" not in manifest_source:
    marker = """    <uses-feature
        android:name="android.hardware.wifi"
        android:required="false" />
"""
    if manifest_source.count(marker) != 1:
        raise SystemExit("Phase 2 overlay: Android manifest feature anchor changed.")
    manifest_source = manifest_source.replace(
        marker,
        marker + """    <uses-feature
        android:name="android.software.leanback"
        android:required="false" />
    <uses-feature
        android:name="android.hardware.touchscreen"
        android:required="false" />
""",
        1,
    )
launcher = '<category android:name="android.intent.category.LAUNCHER" />'
count = manifest_source.count(launcher)
if count == 0:
    raise SystemExit("Phase 2 overlay: no launcher category found in Android manifest.")
if "android.intent.category.LEANBACK_LAUNCHER" not in manifest_source:
    manifest_source = manifest_source.replace(
        launcher,
        launcher + '\n                <category android:name="android.intent.category.LEANBACK_LAUNCHER" />',
    )
manifest.write_text(manifest_source)

print("Phase 2 overlay applied: session-only source health, configurable per-profile episode notification time, and Android TV launcher eligibility.")
