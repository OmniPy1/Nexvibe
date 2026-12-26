package com.nexvibe.app

import android.content.Context
import android.os.Build
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import com.nexvibe.app.core.storage.ProfileScopedKey
import com.nexvibe.app.features.home.HomeRepository
import com.nexvibe.app.features.notifications.EpisodeReleaseNotificationsRepository
import com.nexvibe.app.features.player.PictureStore
import com.nexvibe.app.features.profiles.NuvioProfile
import com.nexvibe.app.features.profiles.PinEntryDialog
import com.nexvibe.app.features.profiles.ProfileRepository
import com.nexvibe.app.features.settings.*
import kotlinx.coroutines.*

internal actual object HealthStorage {
    private fun prefs() = SetupPreferences.localToolsContext()?.getSharedPreferences("nexvibe_setup",Context.MODE_PRIVATE)
    private fun key(profile: Int) = ProfileScopedKey.of("host_history",profile)
    actual fun read(profile: Int) = prefs()?.getString(key(profile),null)
    actual fun write(profile: Int, value: String?) {
        prefs()?.edit()?.putString(key(profile),value)?.apply()
    }
}

private fun snapshot(context: Context, id: Int): SettingsCopy {
    check(ProfileRepository.activeProfileId == id)
    EpisodeReleaseNotificationsRepository.ensureLoaded()
    val alerts = EpisodeReleaseNotificationsRepository.uiState.value
    return SettingsCopy(ThemeSettingsStorage.exportToSyncPayload(),ThemeSettingsStorage.loadThemeGlassProfiles(id),
        PictureStore.load(context,PictureStore.key()).takeIf { it.remember },
        SetupPreferences.option(id,"rank",true),SetupPreferences.option(id,"meter",false),
        SetupPreferences.option(id,"daily_checks",true),alerts.notificationHour,alerts.quietHoursEnabled,
        alerts.quietHoursStart,alerts.quietHoursEnd)
}

private fun restoreSelected(context: Context, id: Int, data: SettingsCopy, appearance: Boolean, picture: Boolean,
                            sources: Boolean, alerts: Boolean) {
    check(ProfileRepository.activeProfileId == id)
    if (appearance) {
        ThemeSettingsStorage.replaceFromSyncPayload(data.theme)
        ThemeSettingsStorage.saveThemeGlassProfiles(data.glass.orEmpty())
        ThemeSettingsRepository.onProfileChanged()
    }
    if (picture && data.picture != null) PictureStore.save(context,PictureStore.key(),data.picture)
    if (sources) {
        SetupPreferences.setOption(id,"rank",data.rank)
        SetupPreferences.setOption(id,"meter",data.meter)
        SetupPreferences.setOption(id,"daily_checks",data.daily)
    }
    if (alerts) {
        val repo = EpisodeReleaseNotificationsRepository
        repo.applyFromSyncEnabled(repo.uiState.value.isEnabled,data.hour,data.quiet,data.start,data.end)
    }
}

private fun diagnosticText(context: Context,id: Int): String {
    val health = ViewingStats.sourceHealth(id)
    val picture = PictureStore.load(context,PictureStore.key())
    val version = context.packageManager.getPackageInfo(context.packageName,0).versionName
    return buildString {
        appendLine("NexVibe diagnostics")
        appendLine("App version $version")
        appendLine("Android API ${Build.VERSION.SDK_INT}")
        appendLine("Playback starts ${health.sumOf { it.successes }}")
        appendLine("Playback failures ${health.sumOf { it.failures }}")
        appendLine("AI picture preset ${picture.mode.title}")
        appendLine("Animation ${if (picture.sparkle) picture.opening.title else "Off"}")
        appendLine("Automatic GPU limits ${picture.adaptive}")
        appendLine("Source ranking ${SetupPreferences.option(id,"rank",true)}")
        appendLine("Daily checks ${SetupPreferences.option(id,"daily_checks",true)}")
    }
}

@Composable
internal actual fun DeviceToolsSection(isTablet: Boolean) {
    val state by ProfileRepository.state.collectAsState()
    val profile = state.activeProfile ?: return
    key(profile.userId,profile.id,profile.profileIndex) {
        SettingsSection(title="PROFILE TOOLS",isTablet=isTablet) {
            SettingsGroup(isTablet=isTablet) {
                ToolsContent(profile,isTablet)
            }
        }
    }
}

@Composable
private fun ToolsContent(profile: NuvioProfile, tablet: Boolean) {
    val context = LocalContext.current
    val id = profile.profileIndex
    val scope = rememberCoroutineScope()
    var info by remember { mutableStateOf("") }
    var filter by remember { mutableStateOf(ratingFilterEnabled()) }
    var younger by remember { mutableStateOf(SetupPreferences.option(id,"rating_pg_only",true)) }
    var pending by remember { mutableStateOf<Pair<Boolean,Boolean>?>(null) }
    var writing by remember { mutableStateOf<Boolean?>(null) }
    var uri by remember { mutableStateOf<Uri?>(null) }
    var staged by remember { mutableStateOf<Pair<SettingsCopy,SettingsCopy>?>(null) }
    var backupBytes by remember { mutableStateOf<ByteArray?>(null) }
    var busy by remember { mutableStateOf(false) }
    fun current(): Boolean {
        val active = ProfileRepository.state.value.activeProfile
        return active != null && active.profileIndex == id && active.id == profile.id && active.userId == profile.userId
    }
    fun runTask(block: suspend () -> Unit) {
        if (busy || !current()) return
        busy = true
        info = ""
        scope.launch {
            try { block() }
            catch (e: CancellationException) { throw e }
            catch (_: Exception) { info = "Could not finish. Check the file, password and available storage." }
            finally { busy = false }
        }
    }
    suspend fun writeFile(destination: Uri, bytes: ByteArray) {
        withContext(Dispatchers.IO) {
            requireNotNull(context.contentResolver.openOutputStream(destination,"wt")).use { it.write(bytes) }
        }
    }
    val diagnostic = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("text/plain")) { target ->
        if (target != null) runTask {
            writeFile(target,diagnosticText(context,id).toByteArray())
            info = "Diagnostics saved."
        }
    }
    val export = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/octet-stream")) { target ->
        val file = backupBytes
        backupBytes = null
        if (target != null && file != null) runTask {
            writeFile(target,file)
            info = "Encrypted profile settings saved."
        }
    }
    val open = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { source ->
        if (source != null && current()) { uri = source; writing = false }
    }
    SettingsSwitchRow(title="Profile rating filter",checked=filter,isTablet=tablet,enabled=profile.pinEnabled,
        description=if (profile.pinEnabled)
            "Filters home, catalogs, search, title details and playback. Blocks missing ratings, external playback and Live TV. Other lists and previews may still show artwork."
            else "Set a profile PIN to manage rating limits.",
        onCheckedChange={ pending=it to younger })
    if (filter) SettingsSwitchRow(title="Limit movies to PG or lower",checked=younger,isTablet=tablet,
        enabled=profile.pinEnabled,description="Off allows PG-13 too. TV is limited to TV-PG and below.",
        onCheckedChange={ pending=true to it })
    val request = pending
    if (request != null) PinEntryDialog(profile.name,{ ProfileRepository.verifyPin(id,it) },{ pending=null },
        onVerified={
            if (current()) {
                SetupPreferences.setOption(id,"rating_pg_only",request.second)
                SetupPreferences.setOption(id,"filter_by_rating",request.first)
                filter=request.first
                younger=request.second
                HomeRepository.applyCurrentSettings()
            }
            pending=null
        })
    SettingsNavigationRow(title="Save diagnostics",description="Save a text report with playback counts and device settings. No titles, hosts, URLs, tokens or account data.",
        isTablet=tablet,onClick={ if (!busy) diagnostic.launch("NexVibe-diagnostics.txt") })
    if (Build.VERSION.SDK_INT >= 26) {
        SettingsNavigationRow(title="Back up profile settings",description="Encrypt theme, picture, source preferences and alert times. Excludes accounts, passwords, PINs and history.",
            isTablet=tablet,onClick={ if (!busy) writing=true })
        SettingsNavigationRow(title="Restore profile settings",description="Preview and select changes for this profile.",
            isTablet=tablet,onClick={ if (!busy) open.launch(arrayOf("*/*")) })
    }
    if (busy || info.isNotBlank()) Text(if (busy) "Working…" else info,Modifier.padding(16.dp))
    writing?.let { save ->
        PasswordDialog(save, { writing=null; uri=null }) { password ->
            val target = uri
            writing=null
            uri=null
            runTask {
                try {
                    val before=snapshot(context,id)
                    if (save) {
                        backupBytes=withContext(Dispatchers.Default) { SettingsArchive.write(before,password) }
                        if (current()) export.launch("NexVibe-settings.nvx")
                    } else {
                        val copy=withContext(Dispatchers.IO) {
                            val bytes=requireNotNull(context.contentResolver.openInputStream(requireNotNull(target))).use { SettingsArchive.read(it) }
                            SettingsArchive.preview(bytes,password)
                        }
                        if (current()) staged=before to copy
                    }
                } finally { password.fill(0.toChar()) }
            }
        }
    }
    staged?.let { (before,copy) ->
        RestoreDialog(copy,profile.name,{ staged=null }) { appearance,picture,sources,alerts ->
            staged=null
            if (!current() || snapshot(context,id)!=before) {
                info="The profile changed. Reopen the file to review the new values."
            } else {
                info=try {
                    restoreSelected(context,id,copy,appearance,picture,sources,alerts)
                    "Selected settings restored."
                } catch (_: Exception) {
                    val rolledBack=runCatching { restoreSelected(context,id,before,appearance,picture,sources,alerts) }
                    if (rolledBack.isSuccess) "Restore failed. Previous settings reapplied." else "Restore interrupted. Check the selected settings."
                }
            }
        }
    }
}

@Composable
private fun PasswordDialog(save: Boolean, cancel: () -> Unit, proceed: (CharArray) -> Unit) {
    var password by remember { mutableStateOf("") }
    var again by remember { mutableStateOf("") }
    val keyboard=KeyboardOptions(keyboardType=KeyboardType.Password)
    AlertDialog(onDismissRequest=cancel,title={ Text(if (save) "Encrypt settings" else "Open backup") },
        text={ Column(Modifier.verticalScroll(rememberScrollState())) {
            Text(if (save) "Use at least 12 characters. You’ll need this password to restore." else "Enter your backup password.")
            OutlinedTextField(password,{ password=it },label={ Text("Password") },singleLine=true,
                keyboardOptions=keyboard,visualTransformation=PasswordVisualTransformation())
            if (save) OutlinedTextField(again,{ again=it },label={ Text("Confirm password") },singleLine=true,
                keyboardOptions=keyboard,visualTransformation=PasswordVisualTransformation())
        } },
        confirmButton={ TextButton(onClick={ proceed(password.toCharArray()) },
            enabled=password.length>=12 && (!save || password==again)) { Text(if (save) "Choose file" else "Preview") } },
        dismissButton={ TextButton(onClick=cancel) { Text("Cancel") } })
}

@Composable
private fun RestoreDialog(data: SettingsCopy, name: String, cancel: () -> Unit,
                          apply: (Boolean,Boolean,Boolean,Boolean) -> Unit) {
    var appearance by remember { mutableStateOf(false) }
    var picture by remember { mutableStateOf(false) }
    var sources by remember { mutableStateOf(false) }
    var alerts by remember { mutableStateOf(false) }
    AlertDialog(onDismissRequest=cancel,title={ Text("Restore to $name") },
        text={ Column(Modifier.verticalScroll(rememberScrollState())) {
            Text("Only selected groups will replace current values.")
            Row { Checkbox(appearance,{ appearance=it }); Text("Theme, glass and navigation",Modifier.padding(top=12.dp)) }
            data.picture?.let { p ->
                Row { Checkbox(picture,{ picture=it }); Text("AI picture · ${p.mode.title} · ${p.opening.title}",Modifier.padding(top=12.dp)) }
            }
            Row { Checkbox(sources,{ sources=it }); Text("Ranking ${data.rank} · Meter ${data.meter} · Daily checks ${data.daily}",Modifier.padding(top=12.dp)) }
            Row { Checkbox(alerts,{ alerts=it }); Text("Alerts at ${data.hour}:00 · Quiet hours " +
                if (data.quiet) "${data.start}:00–${data.end}:00" else "off",Modifier.padding(top=12.dp)) }
        } },
        confirmButton={ TextButton(onClick={apply(appearance,picture,sources,alerts)},
            enabled=appearance || picture || sources || alerts) { Text("Restore selected") } },
        dismissButton={ TextButton(onClick=cancel) { Text("Cancel") } })
}
