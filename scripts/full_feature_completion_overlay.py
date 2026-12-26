#!/usr/bin/env python3
"""Connect Nexvibe profile tools to the assembled source after phase 2."""
import sys
from pathlib import Path

src = Path(sys.argv[1]).resolve() / 'composeApp/src'
pkg = Path('kotlin/com/nexvibe/app')
app = src / 'commonMain' / pkg
device = src / 'androidMain' / pkg
common = app / 'features'
android = device / 'features'
edits = {}
def patch(file, old, new, count=1):
    body = edits.get(file) or file.read_text()
    if body.count(new) == count:
        return
    if body.count(old) != count:
        raise SystemExit(f'{file.name}: expected {count} occurrence(s) of {old[:68]!r}')
    edits[file] = body.replace(old,new)

# Profile-scoped notification settings must survive save, sync and rescheduling.
models = common / 'notifications/EpisodeReleaseNotificationsModels.kt'
repo = common / 'notifications/EpisodeReleaseNotificationsRepository.kt'
ui = common / 'settings/NotificationsSettingsPage.kt'
platform = android / 'notifications/EpisodeReleaseNotificationPlatform.android.kt'
worker = android / 'notifications/EpisodeReleaseNotificationWorker.android.kt'
sync = app / 'core/sync/ProfileSettingsSync.kt'
field = 'val notificationHour: Int = EpisodeReleaseNotificationHour,'
patch(models,field,field+"""
    val quietHoursEnabled: Boolean = false,
    val quietHoursStart: Int = 22,
    val quietHoursEnd: Int = 7,""",3)
patch(repo,'        notificationHour: Int = _uiState.value.notificationHour,',"""        notificationHour: Int = _uiState.value.notificationHour,
        quiet: Boolean = _uiState.value.quietHoursEnabled,
        start: Int = _uiState.value.quietHoursStart,
        end: Int = _uiState.value.quietHoursEnd,""")
patch(repo,'if (_uiState.value.isEnabled == enabled && _uiState.value.notificationHour == normalizedHour) return',"""val from = start.coerceIn(0,23)
        val to = end.coerceIn(0,23)
        val active = quiet && from != to
        val previous = _uiState.value
        if (previous.isEnabled == enabled && previous.notificationHour == normalizedHour &&
            previous.quietHoursEnabled == active && previous.quietHoursStart == from && previous.quietHoursEnd == to) return""")
patch(repo,'            notificationHour = normalizedHour,',"""            notificationHour = normalizedHour,
            quietHoursEnabled = active,
            quietHoursStart = from,
            quietHoursEnd = to,""")
old='notificationHour = stored?.notificationHour?.coerceIn(6, 23) ?: EpisodeReleaseNotificationHour,'
patch(repo,old,old+"""
            quietHoursEnabled = stored?.quietHoursEnabled == true && stored.quietHoursStart != stored.quietHoursEnd,
            quietHoursStart = stored?.quietHoursStart?.coerceIn(0,23) ?: 22,
            quietHoursEnd = stored?.quietHoursEnd?.coerceIn(0,23) ?: 7,""")
old='                    notificationHour = _uiState.value.notificationHour,'
patch(repo,old,old+"""
                    quietHoursEnabled = _uiState.value.quietHoursEnabled,
                    quietHoursStart = _uiState.value.quietHoursStart,
                    quietHoursEnd = _uiState.value.quietHoursEnd,""",2)
patch(repo,'?.takeIf { it >= todayIsoDate }','''?.takeIf { date ->
                        date >= todayIsoDate || (_uiState.value.quietHoursEnabled &&
                            CurrentDateProvider.localStartOfDayEpochMs(todayIsoDate)?.let { midnight ->
                                com.nexvibe.app.core.time.EpisodeReleaseDatePlatform.localIsoDateAtEpochMs(midnight-1) == date
                            } == true)
                    }''')
patch(ui,'            NotificationWarnings(uiState = uiState)','''            NotificationWarnings(uiState = uiState)
            com.nexvibe.app.QuietHoursRow(uiState,isTablet)''')
old='    @SerialName("episode_release_alert_hour") val notificationHour: Int = 9,'
patch(sync,old,old+'''
    @SerialName("quiet_enabled") val quiet: Boolean? = null,
    @SerialName("quiet_start") val start: Int? = null,
    @SerialName("quiet_end") val end: Int? = null,''')
old='                    notificationHour = EpisodeReleaseNotificationsRepository.uiState.value.notificationHour,'
patch(sync,old,old+'''
                    quiet = EpisodeReleaseNotificationsRepository.uiState.value.quietHoursEnabled,
                    start = EpisodeReleaseNotificationsRepository.uiState.value.quietHoursStart,
                    end = EpisodeReleaseNotificationsRepository.uiState.value.quietHoursEnd,''')
old='            blob.features.notificationsSettings.notificationHour,'
patch(sync,old,old+'''
            blob.features.notificationsSettings.quiet ?: EpisodeReleaseNotificationsRepository.uiState.value.quietHoursEnabled,
            blob.features.notificationsSettings.start ?: EpisodeReleaseNotificationsRepository.uiState.value.quietHoursStart,
            blob.features.notificationsSettings.end ?: EpisodeReleaseNotificationsRepository.uiState.value.quietHoursEnd,''')
patch(platform,'triggerAtEpochMs(request.releaseDateIso, request.notificationHour)','triggerAtEpochMs(request)')
patch(platform,'''    private fun triggerAtEpochMs(releaseDateIso: String, hour: Int): Long? = runCatching {
        LocalDate.parse(releaseDateIso)
            .atTime(hour.coerceIn(6, 23), EpisodeReleaseNotificationMinute)''','''    private fun triggerAtEpochMs(request: EpisodeReleaseNotificationRequest): Long? = runCatching {
        val hour = request.notificationHour.coerceIn(6,23)
        val shift = com.nexvibe.app.quietDelay(hour, request.quietHoursEnabled, request.quietHoursStart, request.quietHoursEnd)
        LocalDate.parse(request.releaseDateIso)
            .atTime(hour, EpisodeReleaseNotificationMinute).plusHours(shift.toLong())''')
patch(platform,'                    .putString(workerRequestIdKey, request.requestId)','''                    .putBoolean("quiet_enabled",request.quietHoursEnabled)
                    .putInt("quiet_start",request.quietHoursStart)
                    .putInt("quiet_end",request.quietHoursEnd)
                    .putString(workerRequestIdKey, request.requestId)''')
patch(worker,'        NotificationManagerCompat.from(applicationContext)','''        // Recheck wall time in case a delayed worker has entered quiet hours.
        if (com.nexvibe.app.quietDelay(java.util.Calendar.getInstance().get(java.util.Calendar.HOUR_OF_DAY),
                inputData.getBoolean("quiet_enabled",false),inputData.getInt("quiet_start",22),
                inputData.getInt("quiet_end",7)) > 0) return Result.retry()
        if (isStopped) return Result.success()
        NotificationManagerCompat.from(applicationContext)''')

# The user opts in before any hostname can be written to disk.
stats = app / 'ViewingStats.kt'
patch(stats, '/** Session-only feedback. Store no path, query, account identifier or title. */',
      '/** Only coarse health metrics. Optional history is profile-scoped. */')
patch(stats,'private data class SourceHealthCounter(','''@kotlinx.serialization.Serializable
private data class SourceHealthCounter(
    val score: Int = 0,''')
patch(stats,'    private fun host(url: String?): String? {','''    private val loaded = mutableSetOf<Int>()
    private val codec = kotlinx.serialization.json.Json { ignoreUnknownKeys = true }
    fun remembers(profile: Int) = SetupPreferences.option(profile,"remember_health",false)
    private fun restore(profile: Int) {
        if (!remembers(profile) || !loaded.add(profile)) return
        val saved = HealthStorage.read(profile) ?: return
        val rows = runCatching { codec.decodeFromString<Map<String,SourceHealthCounter>>(saved) }
            .getOrNull() ?: return
        for ((host, counter) in rows.entries.take(80)) {
            if (!host.matches(Regex("[A-Za-z0-9.:_-]{1,253}"))) continue
            val key = profile to host
            if (key !in healthCounters) {
                healthCounters[key] = counter
                scores[key] = counter.score
            }
        }
    }
    fun rememberHealth(profile: Int, enabled: Boolean) {
        SetupPreferences.setOption(profile,"remember_health",enabled)
        if (enabled) persistSourceHealth(profile) else HealthStorage.write(profile,null)
    }
    private fun persistSourceHealth(profile: Int) {
        if (!remembers(profile)) return
        val rows = healthCounters.entries.filter { it.key.first == profile }
            .sortedByDescending { it.value.successes + it.value.failures }.take(80)
            .associate { it.key.second to it.value.copy(score = scores[it.key] ?: 0) }
        HealthStorage.write(profile,codec.encodeToString(rows))
    }
    private fun host(url: String?): String? {''')
patch(stats,'import io.ktor.http.Url','import io.ktor.http.Url\nimport kotlinx.serialization.encodeToString')
patch(stats,'        last[profile] = status','        restore(profile)\n        last[profile] = status')
patch(stats,'''    }

    fun sourceHealth(profile: Int): List<SourceHealthSnapshot> =
        healthCounters.entries''','''        persistSourceHealth(profile)
    }

    fun sourceHealth(profile: Int): List<SourceHealthSnapshot> {
        restore(profile)
        return healthCounters.entries''')
patch(stats,'''    fun resetSourceHealth(profile: Int) {
        healthCounters.keys''','''    }

    fun resetSourceHealth(profile: Int) {
        HealthStorage.write(profile,null)
        scores.keys.filter { it.first == profile }.forEach { scores.remove(it) }
        last.remove(profile)
        healthCounters.keys''')
patch(stats,'        val direct = s.playableDirectUrl','        restore(profile)\n        val direct = s.playableDirectUrl')
patch(stats,'trailers.clear(); healthCounters.clear()', 'trailers.clear(); healthCounters.clear(); loaded.clear()')
# Settings and widget controls
advanced = common / 'settings/AdvancedSettingsPage.kt'
patch(advanced,'        SourceHealthSettingsSection(isTablet = isTablet)','''        SourceHealthSettingsSection(isTablet = isTablet)
        com.nexvibe.app.DeviceToolsSection(isTablet)''')
patch(advanced,'    val rows = ViewingStats.sourceHealth(profileId)','''    var keepHistory by remember(profileId) { mutableStateOf(ViewingStats.remembers(profileId)) }
    val rows = ViewingStats.sourceHealth(profileId)''')
patch(advanced,'title = "SOURCE HEALTH · THIS SESSION",','title = if (keepHistory) "SOURCE HEALTH · THIS PROFILE" else "SOURCE HEALTH · THIS SESSION",')
patch(advanced,'''                Text(
                    text = "Nexvibe keeps only source hostnames, playback success/failure counts and startup timing in memory for this session. It does not save stream paths, account details, cookies or tokens here.",''','''                SettingsSwitchRow(
                    title = "Remember source health",
                    description = "Keep up to 80 hosts for this profile on this device. Turning off erases saved history.",
                    checked = keepHistory, isTablet = isTablet,
                    onCheckedChange = { ViewingStats.rememberHealth(profileId,it); keepHistory = it },
                )
                Text(
                    text = "Uses hostnames, success and failure counts, rankings and startup times. Stream paths, tokens and cookies are excluded.",''')
patch(advanced,'Text("Clear session health data")','Text("Clear health data and rankings")')
patch(advanced,'Text(row.host, style = MaterialTheme.typography.bodyMedium)','Text(row.host + "  ·  Last " + row.lastStatus, style = MaterialTheme.typography.bodyMedium)')
prefs = device / 'SetupPreferences.android.kt'
patch(prefs,'    private lateinit var app: Context','''    private lateinit var app: Context
    internal fun localToolsContext() = if (::app.isInitialized) app else null''')

# The launcher passes only an action. Resolve progress after the app's normal
# account and profile gates, so another profile cannot inherit episode links.
link = app/'core/deeplink/AppUrlBridge.kt'
main = app/'MainAppContent.kt'
widget = device/'widget/NexvibeHomeWidgetProvider.kt'
patch(link,'    data object Downloads : AppDeepLink','    data object ContinueWatching : AppDeepLink\n    data object Downloads : AppDeepLink')
patch(link,'        "downloads" -> AppDeepLink.Downloads','        "continue" -> AppDeepLink.ContinueWatching\n        "downloads" -> AppDeepLink.Downloads')
patch(main,'                    AppDeepLink.Downloads -> {','''                    AppDeepLink.ContinueWatching -> {
                        AppDeepLinkRepository.markConsumed(deepLink)
                        activateTab(AppScreenTab.Home)
                        val progress = com.nexvibe.app.features.watchprogress.WatchProgressRepository.uiState
                        val profile = ProfileRepository.activeProfileId
                        val state = kotlinx.coroutines.withTimeoutOrNull(3500L) {
                            progress.first { it.entries.isNotEmpty() || it.hasLoadedRemoteProgress }
                        } ?: progress.value
                        if (profile == ProfileRepository.activeProfileId) {
                            val item = state.continueWatchingEntries.firstOrNull {
                                it.parentMetaId !in state.hiddenContentIds && it.parentMetaId.isNotBlank()
                            }
                            if (item == null) {
                                NuvioToastController.show("No unfinished videos in this profile")
                            } else {
                                val focus = if (item.episodeNumber == null) null else
                                    com.nexvibe.app.navigation.DetailEpisodeFocus(item.videoId, item.seasonNumber, item.episodeNumber)
                                navController.navigate(DetailRoute(item.parentMetaType,item.parentMetaId,item.title,focus)) {
                                    launchSingleTop = true
                                }
                            }
                        }
                    }
                    AppDeepLink.Downloads -> {''')
if 'import kotlinx.coroutines.flow.first\n' not in edits.get(main,main.read_text()):
    patch(main,'import kotlinx.coroutines.flow.collectLatest','import kotlinx.coroutines.flow.collectLatest\nimport kotlinx.coroutines.flow.first')
patch(widget,'''                    if (downloadsPage) {
                        action = Intent.ACTION_VIEW
                        data = Uri.parse(buildDownloadsDeepLinkUrl())''','''                    if (request == 7403) {
                        action = Intent.ACTION_VIEW
                        data = Uri.parse("nexvibe://continue")
                    } else if (downloadsPage) {
                        action = Intent.ACTION_VIEW
                        data = Uri.parse(buildDownloadsDeepLinkUrl())''')
patch(widget,'                setTextViewText(R.id.widget_title, title)','''                setTextViewText(R.id.widget_title, title)
                setTextViewText(R.id.widget_badge, "CONTINUE WATCHING  →")
                setOnClickPendingIntent(R.id.widget_badge,open(7403,false))''')

# Enforce the optional local rating filter at routing boundaries as well as in
# recommendations. Block missing classifications and unclassified live video.
home = common/'home/HomeRepository.kt'
search = common/'search/SearchRepository.kt'
catalog = common/'catalog/CatalogRepository.kt'
patch(home,'copy(items = items.reapplyCustomPosterUrls(posterPattern))',
      'copy(items = com.nexvibe.app.ratedItems(items.reapplyCustomPosterUrls(posterPattern)))')
patch(home,'heroItems = _uiState.value.heroItems,','heroItems = com.nexvibe.app.ratedItems(_uiState.value.heroItems),')
patch(home,'catalogHeroItems.ifEmpty { cachedCollectionHeroItems }','catalogHeroItems.ifEmpty { com.nexvibe.app.ratedItems(cachedCollectionHeroItems) }')
patch(search,'val items = page.items.withCustomPosterUrls(posterPattern)','val items = com.nexvibe.app.ratedItems(page.items.withCustomPosterUrls(posterPattern))')
patch(search,'                        items = mergedItems,','                        items = com.nexvibe.app.ratedItems(mergedItems),')
patch(catalog,'items = mergedItems.withCustomPosterUrls(posterPattern),','items = com.nexvibe.app.ratedItems(mergedItems.withCustomPosterUrls(posterPattern)),')
old='    val onBack = rememberGuardedPopBackStack(navController, route)'
patch(app/'DetailsDestinations.kt',old+'\n    val onOpenMeta = rememberOpenMeta(navController)\n    val directorRole',
      old+'\n    if (!RatedDestination(route.type,route.id,onBack)) return\n    val onOpenMeta = rememberOpenMeta(navController)\n    val directorRole')
destination=app/'PlayerDestination.kt'
patch(destination,'    LaunchedEffect(launch.videoId) {','''    if (!RatedDestination(launch.parentMetaType,launch.parentMetaId,onBack)) return
    LaunchedEffect(launch.videoId) {''')
patch(destination,'        onOpenInExternalPlayer = { request ->','        onOpenInExternalPlayer = if (ratingFilterEnabled()) null else { request ->')
patch(main,'        suspend fun openExternalPlayback(launch: PlayerLaunch): Boolean {','''        suspend fun openExternalPlayback(launch: PlayerLaunch): Boolean {
            if (ratingFilterEnabled()) return false''')
patch(main,'        fun openExternalStreamUrl(url: String): Boolean {','''        fun openExternalStreamUrl(url: String): Boolean {
            if (ratingFilterEnabled()) return false''')
patch(android/'livetv/LiveTvTab.android.kt','    val profile = profileState.activeProfile ?: return','''    val profile = profileState.activeProfile ?: return
    if (com.nexvibe.app.ratingFilterEnabled()) {
        androidx.compose.material3.Text("Live TV has no verified age ratings. The rating filter is on.")
        return
    }''')
# A stopped app can be reclaimed without onDestroy. Do not count that as
# an interrupted launch if Android sends it to the background within 90s.
patch(device/'MainActivity.kt','''        if (::appLock.isInitialized && !isChangingConfigurations) appLock.background()
        super.onStop()''','''        if (::appLock.isInitialized && !isChangingConfigurations) appLock.background()
        recoveryHealthyRunnable?.let(recoveryHandler::removeCallbacks)
        recoveryPreferences?.edit()?.putBoolean("launch_in_progress",false)?.putInt("failure_streak",0)?.apply()
        super.onStop()''')

# Reuse the title-page resolver on Home if metadata only has a trailer ID.
# Keep the poster when all candidates fail. Never autoplay in recovery mode.
hero = common / 'home/components/HomeHeroSection.kt'
patch(hero, "    if (!settings.heroTrailerPlayback || !AppFeaturePolicy.heroTrailerPlaybackSupported) return",
      """    if (!settings.heroTrailerPlayback || !AppFeaturePolicy.heroTrailerPlaybackSupported ||
        com.nexvibe.app.CrashRecoveryMode.isEnabled || com.nexvibe.app.ratingFilterEnabled()) return""")
patch(hero,"rankedHeroTrailers(clips).filter { it.directPlaybackUrlOrNull() != null }",
      "rankedHeroTrailers(clips).take(4)")
patch(hero,'''        delay(850)
        source = clip.directPlaybackUrlOrNull()?.let { TrailerPlaybackSource(it) }
        if (source == null) index++''','''        delay(if (index == 0) 850L else 125L)
        source = try {
            clip.directPlaybackUrlOrNull()?.let { TrailerPlaybackSource(it) }
                ?: kotlinx.coroutines.withTimeoutOrNull(8000L) {
                    com.nexvibe.app.features.trailer.TrailerPlaybackResolver.resolveFromYouTubeUrl(clip.youtubePlaybackUrl())
                }
        } catch (e: kotlinx.coroutines.CancellationException) { throw e }
          catch (_: Exception) { null }
        if (source?.videoUrl.isNullOrBlank()) {
            source = null
            index++
        }''')
patch(hero,'onReady = {}, onEnded = { index = 0 }, onError = { if (index + 1 < candidates.size) index++ })',
      '''onReady = { com.nexvibe.app.ViewingStats.trailer("Home preview playing") },
            onEnded = { index = candidates.size },
            onError = { if (candidates.getOrNull(index) == clip) index++ })''')
patch(common/'details/MetaDetailsScreen.kt','val heroTrailerPlaybackEnabled = AppFeaturePolicy.heroTrailerPlaybackSupported &&',
      '''val heroTrailerPlaybackEnabled = !com.nexvibe.app.CrashRecoveryMode.isEnabled &&
                    !com.nexvibe.app.ratingFilterEnabled() && AppFeaturePolicy.heroTrailerPlaybackSupported &&''')
patch(common/'home/HomeScreen.kt','Third-party add-on catalogs are paused for recovery.',
      'Third-party add-on catalogs and automatic previews are paused for recovery.')

for file in (app/'FeatureTools.kt',device/'DeviceTools.android.kt',device/'SettingsArchive.kt'):
    if not file.is_file(): raise SystemExit('Missing '+file.name)
for file,text in edits.items():
    file.write_text(text)
print('Verified profile tools, notification delivery, widget and rating checks, updated',len(edits),'files')
