#!/usr/bin/env python3
"""Add Android startup crash-loop recovery to the pinned Nexvibe 4.0.6 source. Safe to re-run."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: safe_mode_overlay.py PROJECT_ROOT")
root = Path(sys.argv[1]).resolve()

main = root / "composeApp/src/androidMain/kotlin/com/nexvibe/app/MainActivity.kt"
home = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/HomeScreen.kt"
addons = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/addons/AddonRepository.kt"
models = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/addons/AddonModels.kt"
mode = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/CrashRecoveryMode.kt"

if mode.is_file() and main.is_file() and home.is_file() and addons.is_file():
    if "initializeStartupRecovery()" in main.read_text() and "SafeModeRecoveryCard" in home.read_text() and "CrashRecoveryMode.isEnabled" in addons.read_text():
        print("Safe Mode overlay already applied.")
        raise SystemExit(0)

def patch(path: Path, old: str, new: str, label: str) -> None:
    if not path.is_file():
        raise SystemExit(f"Safe Mode overlay: missing {path.relative_to(root)}")
    source = path.read_text()
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"Safe Mode overlay: expected one {label} anchor, found {count}; refusing a partial patch.")
    path.write_text(source.replace(old, new, 1))

mode_source = """package com.nexvibe.app

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue

/** Temporary recovery mode entered after repeated incomplete app startups. */
internal object CrashRecoveryMode {
    var isEnabled by mutableStateOf(false)
        private set
    private var disableAction: (() -> Unit)? = null

    fun enter(onDisable: () -> Unit) {
        disableAction = onDisable
        isEnabled = true
    }

    fun disable() {
        isEnabled = false
        val action = disableAction
        disableAction = null
        action?.invoke()
    }
}
"""
if mode.exists():
    if mode.read_text() != mode_source:
        raise SystemExit("Safe Mode overlay: CrashRecoveryMode.kt already exists with different contents.")
else:
    mode.parent.mkdir(parents=True, exist_ok=True)
    mode.write_text(mode_source)

patch(main,
    "import android.content.Intent\n",
    "import android.content.Intent\nimport android.content.Context\nimport android.content.SharedPreferences\nimport android.os.Handler\nimport android.os.Looper\n",
    "MainActivity recovery imports")

patch(main,
    "    private var pendingLaunch: Intent? = null\n",
    """    private var pendingLaunch: Intent? = null
    private val recoveryHandler = Handler(Looper.getMainLooper())
    private var recoveryPreferences: SharedPreferences? = null
    private var recoveryHealthyRunnable: Runnable? = null

    private fun initializeStartupRecovery() {
        val preferences = getSharedPreferences("nexvibe_startup_recovery", Context.MODE_PRIVATE)
        recoveryPreferences = preferences
        val previousStartupIncomplete = preferences.getBoolean("launch_in_progress", false)
        val failureStreak = if (previousStartupIncomplete) {
            preferences.getInt("failure_streak", 0) + 1
        } else {
            0
        }
        val safeMode = preferences.getBoolean("safe_mode", false) || failureStreak >= 2
        preferences.edit()
            .putBoolean("launch_in_progress", true)
            .putInt("failure_streak", failureStreak)
            .putBoolean("safe_mode", safeMode)
            .apply()

        if (safeMode) {
            CrashRecoveryMode.enter {
                preferences.edit()
                    .putBoolean("safe_mode", false)
                    .putBoolean("launch_in_progress", false)
                    .putInt("failure_streak", 0)
                    .apply()
                recreate()
            }
        }

        recoveryHealthyRunnable = Runnable {
            if (!isFinishing) {
                preferences.edit()
                    .putBoolean("launch_in_progress", false)
                    .putInt("failure_streak", 0)
                    .apply()
            }
        }.also { recoveryHandler.postDelayed(it, 90_000L) }
    }
""",
    "MainActivity recovery state")

patch(main,
    "        super.onCreate(savedInstanceState)\n        appLock = AppLock(this) {\n",
    "        super.onCreate(savedInstanceState)\n        initializeStartupRecovery()\n        appLock = AppLock(this) {\n",
    "MainActivity recovery startup call")

patch(main,
    "    override fun onDestroy() {\n        EpisodeReleaseNotificationPlatform.unbindActivity(this)\n",
    """    override fun onDestroy() {
        recoveryHealthyRunnable?.let(recoveryHandler::removeCallbacks)
        // Fatal process crashes do not reach onDestroy; normal closes and configuration
        // changes clear the incomplete-start marker.
        recoveryPreferences?.edit()
            ?.putBoolean("launch_in_progress", false)
            ?.putInt("failure_streak", 0)
            ?.apply()
        EpisodeReleaseNotificationPlatform.unbindActivity(this)
""",
    "MainActivity recovery cleanup")

patch(addons,
    "package com.nexvibe.app.features.addons\n\n",
    "package com.nexvibe.app.features.addons\n\nimport com.nexvibe.app.CrashRecoveryMode\n",
    "AddonRepository recovery import")

patch(addons,
    "    fun initialize() {\n        val effectiveProfileId = resolveEffectiveProfileId(ProfileRepository.activeProfileId)\n",
    """    fun initialize() {
        if (CrashRecoveryMode.isEnabled) {
            log.w { "Safe Mode active; third-party add-on catalogs are paused." }
            return
        }
        val effectiveProfileId = resolveEffectiveProfileId(ProfileRepository.activeProfileId)
""",
    "AddonRepository initialization guard")

patch(addons,
    "    suspend fun pullFromServer(profileId: Int) {\n",
    "    suspend fun pullFromServer(profileId: Int) {\n        if (CrashRecoveryMode.isEnabled) return\n",
    "AddonRepository cloud-sync guard")

patch(addons,
    "    suspend fun installWithTrackingConsent(manifest: AddonManifest): AddAddonResult {\n        _pendingTrackingConsent.value = null\n",
    """    suspend fun installWithTrackingConsent(manifest: AddonManifest): AddAddonResult {
        _pendingTrackingConsent.value = null
        if (CrashRecoveryMode.isEnabled) {
            return AddAddonResult.Error("Safe Mode temporarily pauses third-party add-ons. Exit Safe Mode and restart to manage sources.")
        }
""",
    "AddonRepository tracking add-on guard")

patch(addons,
    "    suspend fun addAddon(rawUrl: String): AddAddonResult {\n        if (isUsingPrimaryAddonsFromSecondaryProfile()) {\n",
    """    suspend fun addAddon(rawUrl: String): AddAddonResult {
        if (CrashRecoveryMode.isEnabled) {
            return AddAddonResult.Error("Safe Mode temporarily pauses third-party add-ons. Exit Safe Mode and restart to manage sources.")
        }
        if (isUsingPrimaryAddonsFromSecondaryProfile()) {
""",
    "AddonRepository add-on install guard")

patch(addons,
    "    fun refreshAddon(\n        manifestUrl: String,\n        forceRefresh: Boolean = false,\n    ) {\n",
    "    fun refreshAddon(\n        manifestUrl: String,\n        forceRefresh: Boolean = false,\n    ) {\n        if (CrashRecoveryMode.isEnabled) return\n",
    "AddonRepository refresh guard")

patch(models,
    "package com.nexvibe.app.features.addons\n\n",
    "package com.nexvibe.app.features.addons\n\nimport com.nexvibe.app.CrashRecoveryMode\n",
    "AddonModels recovery import")

patch(models,
    "internal fun List<ManagedAddon>.enabledAddons(): List<ManagedAddon> =\n    filter { it.enabled }\n",
    "internal fun List<ManagedAddon>.enabledAddons(): List<ManagedAddon> =\n    if (CrashRecoveryMode.isEnabled) emptyList() else filter { it.enabled }\n",
    "enabled add-on recovery gate")

patch(home,
    "import androidx.compose.foundation.layout.BoxWithConstraints\n",
    "import androidx.compose.foundation.layout.Arrangement\nimport androidx.compose.foundation.layout.BoxWithConstraints\nimport androidx.compose.foundation.layout.Column\nimport androidx.compose.foundation.layout.fillMaxWidth\n",
    "HomeScreen recovery layout imports")

patch(home,
    "import androidx.compose.runtime.Composable\n",
    "import androidx.compose.material3.Button\nimport androidx.compose.material3.Card\nimport androidx.compose.material3.MaterialTheme\nimport androidx.compose.material3.Text\nimport androidx.compose.runtime.Composable\n",
    "HomeScreen recovery Material imports")

patch(home,
    "import com.nexvibe.app.core.auth.AuthRepository\n",
    "import com.nexvibe.app.CrashRecoveryMode\nimport com.nexvibe.app.core.auth.AuthRepository\n",
    "HomeScreen recovery state import")

patch(home,
    "        ) {\n            if (showHeroSlot) {\n                item(key = \"home_hero\", contentType = \"hero\") {\n",
    """        ) {
            if (CrashRecoveryMode.isEnabled) {
                item(key = "startup-safe-mode", contentType = "recovery") {
                    SafeModeRecoveryCard(
                        modifier = Modifier.padding(horizontal = 16.dp, vertical = 12.dp),
                        onExit = CrashRecoveryMode::disable,
                    )
                }
            }
            if (showHeroSlot) {
                item(key = "home_hero", contentType = "hero") {
""",
    "HomeScreen recovery card")

if "private fun SafeModeRecoveryCard(" not in home.read_text():
    with home.open("a") as handle:
        handle.write("""
 
@Composable
private fun SafeModeRecoveryCard(
    modifier: Modifier = Modifier,
    onExit: () -> Unit,
) {
    Card(modifier = modifier.fillMaxWidth()) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Text(
                text = "Nexvibe Safe Mode",
                style = MaterialTheme.typography.titleMedium,
                color = MaterialTheme.colorScheme.onSurface,
            )
            Text(
                text = "Nexvibe detected repeated incomplete startups. Third-party add-on catalogs are paused for recovery. Your profiles, local library, watch progress, and downloads are kept.",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Button(onClick = onExit) {
                Text("Exit Safe Mode and restart")
            }
        }
    }
}
""")

print("Safe Mode overlay applied: repeated incomplete startups pause third-party add-ons and provide a recovery exit.")
