package com.nexvibe.app

import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.*
import com.nexvibe.app.core.ui.NuvioToastController
import com.nexvibe.app.features.details.MetaDetailsRepository
import com.nexvibe.app.features.home.MetaPreview
import com.nexvibe.app.features.notifications.EpisodeReleaseNotificationsRepository
import com.nexvibe.app.features.notifications.EpisodeReleaseNotificationsUiState
import com.nexvibe.app.features.profiles.ProfileRepository
import com.nexvibe.app.features.settings.*
import kotlinx.coroutines.CancellationException

internal expect object HealthStorage {
    fun read(profile: Int): String?
    fun write(profile: Int, value: String?)
}

@Composable
internal expect fun DeviceToolsSection(isTablet: Boolean)

internal fun quietDelay(hour: Int, enabled: Boolean, start: Int, end: Int): Int {
    if (!enabled || start == end || hour !in 0..23 || start !in 0..23 || end !in 0..23) return 0
    val inside = if (start < end) hour in start until end else hour >= start || hour < end
    return if (inside) (end + 24 - hour) % 24 else 0
}

@Composable
internal fun QuietHoursRow(s: EpisodeReleaseNotificationsUiState, isTablet: Boolean) {
    val id = ProfileRepository.activeProfileId
    var enabled by remember(id,s.quietHoursEnabled) { mutableStateOf(s.quietHoursEnabled) }
    var start by remember(id,s.quietHoursStart) { mutableIntStateOf(s.quietHoursStart) }
    var end by remember(id,s.quietHoursEnd) { mutableIntStateOf(s.quietHoursEnd) }
    fun label(h: Int) = "${(h+11)%12+1}:00 " + if (h < 12) "AM" else "PM"
    SettingsGroup(isTablet=isTablet) {
        SettingsSwitchRow(title="Quiet hours",description="Delay episode alerts until quiet hours end, using local time.",
            checked=enabled,enabled=!s.isLoading,isTablet=isTablet,onCheckedChange={ enabled=it })
        if (enabled) {
            SettingsSliderRow("Start",start,{ label(it) },0..23,1,isTablet) { start=it }
            SettingsSliderRow("End",end,{ label(it) },0..23,1,isTablet) { end=it }
            if (start==end) Text("Choose different start and end hours.")
        }
        TextButton(enabled=!s.isLoading && (!enabled || start != end) &&
            (enabled != s.quietHoursEnabled || start != s.quietHoursStart || end != s.quietHoursEnd),
            onClick={
                if (id==ProfileRepository.activeProfileId) EpisodeReleaseNotificationsRepository.applyFromSyncEnabled(
                    s.isEnabled,s.notificationHour,enabled,start,end)
            }) { Text("Save quiet hours") }
    }
}

internal fun ratingFilterEnabled() =
    SetupPreferences.option(ProfileRepository.activeProfileId,"filter_by_rating",false)

internal fun allowedRating(raw: String?, younger: Boolean): Boolean = when (raw?.trim()?.uppercase()) {
    "G","PG","TV-Y","TV-Y7","TV-Y7-FV","TV-G","TV-PG" -> true
    "PG-13" -> !younger
    else -> false
}

internal fun ratedItems(items: List<MetaPreview>): List<MetaPreview> {
    if (!ratingFilterEnabled()) return items
    val younger = SetupPreferences.option(ProfileRepository.activeProfileId,"rating_pg_only",true)
    return items.filter { allowedRating(it.ageRating,younger) }
}

@Composable
internal fun RatedDestination(type: String, id: String, back: () -> Unit): Boolean {
    if (!ratingFilterEnabled()) return true
    val profile = ProfileRepository.activeProfileId
    val younger = SetupPreferences.option(profile,"rating_pg_only",true)
    val allowed by produceState(false,profile,type,id,younger) {
        value = false
        val meta = try {
            MetaDetailsRepository.peek(type,id) ?: MetaDetailsRepository.fetch(type,id)
        } catch (e: CancellationException) { throw e } catch (_: Exception) { null }
        if (profile == ProfileRepository.activeProfileId && allowedRating(meta?.ageRating,younger)) {
            value = true
        } else {
            NuvioToastController.show("Rating unavailable or above this profile’s limit")
            back()
        }
    }
    return allowed
}
