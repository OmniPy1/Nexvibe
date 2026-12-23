#!/usr/bin/env python3
"""Add PIN-protected, fail-closed Kids Mode to Nexvibe 4.0.6. Validated in GitHub Actions."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: kids_mode_overlay.py PROJECT_ROOT")
root = Path(sys.argv[1]).resolve()

def patch(path: Path, old: str, new: str, label: str) -> None:
    if not path.is_file():
        raise SystemExit(f"Kids Mode overlay: missing {path.relative_to(root)}")
    source = path.read_text()
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"Kids Mode overlay: expected one {label} anchor, found {count}; refusing a partial patch.")
    path.write_text(source.replace(old, new, 1))

policy = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/profiles/KidsModePolicy.kt"
policy_source = """package com.nexvibe.app.features.profiles

import com.nexvibe.app.SetupPreferences

internal object KidsModePolicy {
    private const val ENABLED_KEY = "kids_mode_enabled"
    private const val ALLOW_PG_KEY = "kids_mode_allow_pg"

    fun isEnabled(profileId: Int = ProfileRepository.activeProfileId): Boolean =
        SetupPreferences.option(profileId, ENABLED_KEY, false)

    fun allowsPg(profileId: Int = ProfileRepository.activeProfileId): Boolean =
        SetupPreferences.option(profileId, ALLOW_PG_KEY, false)

    fun isAllowed(
        ageRating: String?,
        profileId: Int = ProfileRepository.activeProfileId,
    ): Boolean {
        if (!isEnabled(profileId)) return true
        return isKidsRatingAllowed(ageRating, allowsPg(profileId))
    }
}

/** Unknown, missing, adult, and teen-rated labels fail closed while Kids Mode is enabled. */
internal fun isKidsRatingAllowed(ageRating: String?, allowPg: Boolean): Boolean {
    val rating = ageRating
        ?.trim()
        ?.uppercase()
        ?.replace(" ", "")
        ?.replace("_", "-")
        ?.takeIf { it.isNotBlank() }
        ?: return false

    val allAges = setOf(
        "G", "TV-G", "TV-Y", "TV-Y7", "TV-Y7-FV",
        "U", "0", "0+", "ALL", "ALLAGES", "K",
    )
    if (rating in allAges) return true

    val pgFamily = setOf("PG", "TV-PG", "PG-6", "PG6")
    return allowPg && rating in pgFamily
}
"""
if not policy.exists():
    policy.parent.mkdir(parents=True, exist_ok=True)
    policy.write_text(policy_source)
elif policy.read_text() != policy_source:
    raise SystemExit("Kids Mode overlay: KidsModePolicy.kt already exists with different contents.")

blocked_screen = """package com.nexvibe.app.features.profiles

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
internal fun KidsModeBlockedScreen(onBack: () -> Unit) {
    Box(
        modifier = Modifier.fillMaxSize().padding(24.dp),
        contentAlignment = Alignment.Center,
    ) {
        Column(
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text("Blocked by Kids Mode", style = MaterialTheme.typography.headlineSmall)
            Text(
                "This title is above this profile's rating limit, or its age rating could not be verified. Ask a parent to change the Kids Mode settings.",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Button(onClick = onBack) { Text("Go back") }
        }
    }
}
"""
blocked = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/profiles/KidsModeBlockedScreen.kt"
if not blocked.exists():
    blocked.write_text(blocked_screen)
elif blocked.read_text() != blocked_screen:
    raise SystemExit("Kids Mode overlay: KidsModeBlockedScreen.kt already exists with different contents.")

# The existing profile PIN is required to enable/disable Kids Mode or change its rating ceiling.
settings = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/settings/PlaybackInterfaceSettings.kt"
source = settings.read_text()
if "Kids Mode" not in source:
    source = source.replace(
        "import androidx.compose.runtime.Composable\n",
        "import androidx.compose.runtime.Composable\nimport androidx.compose.runtime.collectAsState\n",
        1,
    )
    source = source.replace(
        "import com.nexvibe.app.features.player.PlayerSettingsRepository\n",
        """import com.nexvibe.app.SetupPreferences
import com.nexvibe.app.features.addons.AddonRepository
import com.nexvibe.app.features.home.HomeRepository
import com.nexvibe.app.features.profiles.PinEntryDialog
import com.nexvibe.app.features.profiles.ProfileRepository
import com.nexvibe.app.features.player.PlayerSettingsRepository
""",
        1,
    )
    source = source.replace(
        "    var showHoldToSpeedValueDialog by remember { mutableStateOf(false) }\n",
        """    var showHoldToSpeedValueDialog by remember { mutableStateOf(false) }
    val profileState by ProfileRepository.state.collectAsState()
    val profileId = ProfileRepository.activeProfileId
    val activeProfile = profileState.profiles.firstOrNull { it.profileIndex == profileId }
        ?: profileState.activeProfile
    val hasParentPin = activeProfile?.pinEnabled == true
    var kidsModeEnabled by remember(profileId) {
        mutableStateOf(SetupPreferences.option(profileId, "kids_mode_enabled", false))
    }
    var kidsModeAllowPg by remember(profileId) {
        mutableStateOf(SetupPreferences.option(profileId, "kids_mode_allow_pg", false))
    }
    var showKidsModePin by remember { mutableStateOf(false) }
    var pendingKidsModeSetting by remember { mutableStateOf<Pair<String, Boolean>?>(null) }

    fun requestKidsModeChange(key: String, value: Boolean) {
        if (!hasParentPin) return
        pendingKidsModeSetting = key to value
        showKidsModePin = true
    }
""",
        1,
    )
    group_anchor = """                SettingsSwitchRow(
                    title = stringResource(Res.string.settings_playback_parental_guide),
                    description = stringResource(Res.string.settings_playback_parental_guide_description),
                    checked = settings.showParentalGuide,
                    isTablet = isTablet,
                    onCheckedChange = PlayerSettingsRepository::setShowParentalGuide,
                )
"""
    kids_rows = group_anchor + """                SettingsGroupDivider(isTablet)
                SettingsSwitchRow(
                    title = "Kids Mode",
                    description = if (hasParentPin) {
                        "Hide adult and unrated titles. Changes require this profile's PIN."
                    } else {
                        "Set a profile PIN first. Kids Mode cannot be changed without one."
                    },
                    checked = kidsModeEnabled,
                    enabled = hasParentPin,
                    isTablet = isTablet,
                    onCheckedChange = { requestKidsModeChange("kids_mode_enabled", it) },
                )
                if (kidsModeEnabled) {
                    SettingsGroupDivider(isTablet)
                    SettingsSwitchRow(
                        title = "Allow PG / TV-PG",
                        description = "When off, only all-ages and children's ratings are allowed. Unknown ratings stay blocked.",
                        checked = kidsModeAllowPg,
                        enabled = hasParentPin,
                        isTablet = isTablet,
                        onCheckedChange = { requestKidsModeChange("kids_mode_allow_pg", it) },
                    )
                }
"""
    if source.count(group_anchor) != 1:
        raise SystemExit("Kids Mode overlay: playback parental-guide row anchor changed.")
    source = source.replace(group_anchor, kids_rows, 1)
    source = source.replace(
        "    if (showHoldToSpeedValueDialog) {\n",
        """    if (showKidsModePin) {
        PinEntryDialog(
            profileName = activeProfile?.name ?: "Profile",
            onVerify = { pin -> ProfileRepository.verifyPin(profileId, pin) },
            onDismiss = {
                showKidsModePin = false
                pendingKidsModeSetting = null
            },
            onVerified = {
                val pending = pendingKidsModeSetting
                if (pending != null) {
                    SetupPreferences.setOption(profileId, pending.first, pending.second)
                    if (pending.first == "kids_mode_enabled") kidsModeEnabled = pending.second
                    if (pending.first == "kids_mode_allow_pg") kidsModeAllowPg = pending.second
                    HomeRepository.refresh(
                        addons = AddonRepository.uiState.value.addons,
                        force = true,
                    )
                }
                pendingKidsModeSetting = null
                showKidsModePin = false
            },
        )
    }

    if (showHoldToSpeedValueDialog) {
""",
        1,
    )
    settings.write_text(source)

# Remove add-ons explicitly marked adult and filter home/hero titles by rating.
home_repo = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/HomeRepository.kt"
source = home_repo.read_text()
source = source.replace(
    "import com.nexvibe.app.features.watchprogress.CurrentDateProvider\n",
    "import com.nexvibe.app.features.watchprogress.CurrentDateProvider\nimport com.nexvibe.app.features.profiles.KidsModePolicy\n",
    1,
)
source = source.replace(
    "        val activeAddons = addons.enabledAddons()\n",
    """        val activeAddons = addons.enabledAddons().filterNot { addon ->
            KidsModePolicy.isEnabled() && addon.manifest?.behaviorHints?.adult == true
        }
""",
    1,
)
source = source.replace(
    "        fun HomeCatalogSection.withPosterOverlay(): HomeCatalogSection =\n            copy(items = items.reapplyCustomPosterUrls(posterPattern))\n",
    """        fun HomeCatalogSection.withPosterOverlay(): HomeCatalogSection =
            copy(items = items.reapplyCustomPosterUrls(posterPattern))
        fun HomeCatalogSection.withKidsModeFilter(): HomeCatalogSection =
            if (!KidsModePolicy.isEnabled()) this
            else copy(items = items.filter { KidsModePolicy.isAllowed(it.ageRating) })
""",
    1,
)
source = source.replace(
    "                    ?.withReleaseFilter()\n                    ?: return@mapNotNull null\n",
    "                    ?.withReleaseFilter()\n                    ?.withKidsModeFilter()\n                    ?: return@mapNotNull null\n",
    1,
)
source = source.replace(
    ".map { section -> section.withPosterOverlay().withReleaseFilter() }\n",
    ".map { section -> section.withPosterOverlay().withReleaseFilter().withKidsModeFilter() }\n",
    1,
)
source = source.replace(
    "            catalogHeroItems.ifEmpty { cachedCollectionHeroItems }\n",
    "            catalogHeroItems.ifEmpty { cachedCollectionHeroItems.filter { KidsModePolicy.isAllowed(it.ageRating) } }\n",
    1,
)
home_repo.write_text(source)

# Details gate: no-rating and above-limit titles never show playable controls in Kids Mode.
details = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/MetaDetailsScreen.kt"
source = details.read_text()
source = source.replace(
    "import com.nexvibe.app.features.profiles.ProfileRepository\n",
    "import com.nexvibe.app.features.profiles.ProfileRepository\nimport com.nexvibe.app.features.profiles.KidsModePolicy\nimport com.nexvibe.app.features.profiles.KidsModeBlockedScreen\n",
    1,
)
anchor = """    val displayedMeta = uiState.meta?.takeIf { it.type == type && it.id == id }
        ?: MetaDetailsRepository.peek(type, id)
"""
replacement = anchor + """    if (
        displayedMeta != null &&
        KidsModePolicy.isEnabled(ProfileRepository.activeProfileId) &&
        !KidsModePolicy.isAllowed(displayedMeta.ageRating, ProfileRepository.activeProfileId)
    ) {
        KidsModeBlockedScreen(onBack)
        return
    }
"""
if source.count(anchor) != 1:
    raise SystemExit("Kids Mode overlay: detail screen metadata anchor changed.")
source = source.replace(anchor, replacement, 1)
details.write_text(source)

# Final player gate covers direct/deep-link/continue-watching entries that bypass the detail screen.
player = root / "composeApp/src/commonMain/kotlin/com/nexvibe/app/features/player/PlayerScreenContent.kt"
source = player.read_text()
source = source.replace(
    "import com.nexvibe.app.features.details.MetaDetailsRepository\n",
    "import com.nexvibe.app.features.details.MetaDetailsRepository\nimport com.nexvibe.app.features.profiles.KidsModePolicy\nimport com.nexvibe.app.features.profiles.KidsModeBlockedScreen\n",
    1,
)
anchor = """    val isLoadingAddonSubtitles by SubtitleRepository.isLoading.collectAsStateWithLifecycle()

    val runtime = remember { PlayerScreenRuntime(args) }
"""
replacement = """    val isLoadingAddonSubtitles by SubtitleRepository.isLoading.collectAsStateWithLifecycle()

    val safetyMeta = MetaDetailsRepository.peek(args.parentMetaType, args.parentMetaId)
        ?: metaUiState.meta?.takeIf {
            it.type == args.parentMetaType && it.id == args.parentMetaId
        }
    if (
        KidsModePolicy.isEnabled(args.profileId) &&
        !KidsModePolicy.isAllowed(safetyMeta?.ageRating, args.profileId)
    ) {
        KidsModeBlockedScreen(args.onBack)
        return
    }

    val runtime = remember { PlayerScreenRuntime(args) }
"""
if source.count(anchor) != 1:
    raise SystemExit("Kids Mode overlay: player entry-point anchor changed.")
source = source.replace(anchor, replacement, 1)
player.write_text(source)

print("Kids Mode overlay applied: profile-PIN-gated settings, adult-source suppression, home filtering, detail blocking, and final player-entry enforcement.")
