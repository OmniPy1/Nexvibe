"""Static checks on assembled sources. Run against a built source tree, not the overlay tree."""
from pathlib import Path
import argparse
import re
from collections import Counter

def audit(project):
    src = Path(project) / "composeApp/src"
    files = {p: p.read_text(encoding="utf-8") for p in src.rglob("*.kt")
             if not any("test" in part.lower() for part in p.relative_to(src).parts[:1])}
    if not files:
        raise SystemExit("No production Kotlin sources in the assembled project")
    checks = {
        "PlayerControlActions.kt": ("AiEnhancementButton",),
        "FoldControls.kt": ("AiEnhancementButton",),
        "PlayerControls.kt": ("AiEnhancementButton",),
        "PlayerScreenContent.kt": ("EnhancementScope",),
        "PlayerEngine.android.kt": ("BindPicture(", "setVideoEffects(", "PictureSparkle("),
        "PicturePipeline.kt": ("player.setVideoEffects(", "session.sparkleId++", "session.active === effect"),
        "PictureShader.kt": ("glDrawArrays", "residual(k,grad)", "onFrame("),
        "PictureSparkle.kt": ("session.comparison(true)", "session.tap(context)", "SmartEnhanceArt("),
        "SmartEnhanceArt.kt": ("SMART ENHANCE", "IMMERSIVE VISUAL EXPERIENCE", "lightBeams(c", "iris(c"),
        "PlaybackSettingsPage.kt": ("EnhancementSettings(",),
        "AdvancedSettingsPage.kt": ("DeviceToolsSection(", "ViewingStats.rememberHealth("),
        "DeviceTools.android.kt": ("SettingsArchive.write(", "SettingsArchive.preview(", "diagnosticText(context,id)", "ProfileRepository.verifyPin("),
        "EpisodeReleaseNotificationsRepository.kt": ("quietHoursStart = stored?", "quietHoursEnabled = _uiState.value."),
        "EpisodeReleaseNotificationPlatform.android.kt": ("quietDelay(", "plusHours(", "workerRequestIdKey"),
        "EpisodeReleaseNotificationWorker.android.kt": ("quietDelay(", "Result.retry()"),
        "NotificationsSettingsPage.kt": ("QuietHoursRow(",),
        "ProfileSettingsSync.kt": ("quiet_start", "quiet_end", "quiet_enabled"),
        "ViewingStats.kt": ("HealthStorage.read(", "HealthStorage.write(", "persistSourceHealth(profile)"),
        "NexvibeHomeWidgetProvider.kt": ("nexvibe://continue", "widget_downloads", "widget_badge"),
        "MainAppContent.kt": ("AppDeepLink.ContinueWatching", "state.continueWatchingEntries", "DetailEpisodeFocus("),
        "DetailsDestinations.kt": ("RatedDestination(",),
        "PlayerDestination.kt": ("RatedDestination(",),
        "SearchRepository.kt": ("ratedItems(",),
        "HomeRepository.kt": ("ratedItems(",),
        "CatalogRepository.kt": ("ratedItems(",),
        "LiveTvTab.android.kt": ("ratingFilterEnabled()",),
        "HomeHeroSection.kt": ("TrailerPlaybackResolver.resolveFromYouTubeUrl", "CrashRecoveryMode.isEnabled"),
        "MetaDetailsScreen.kt": ("CrashRecoveryMode.isEnabled", "advancePreview()"),
    }
    errors = []
    by_name = {path.name: text for path,text in files.items()}
    for name,anchors in checks.items():
        for anchor in anchors:
            if anchor not in by_name.get(name,""):
                errors.append(f"{name} missing {anchor}")
    if "NotImplementedError" in by_name.get("EncryptedBackup.kt",""):
        errors.append("Obsolete backup placeholder is still included")
    issues = Counter()
    for path,body in files.items():
        for n,line in enumerate(body.splitlines(),1):
            if re.search(r'NotImplementedError|TODO[:(]|placeholder for|implementation pending',line,re.I):
                issues["implementation notes"] += 1
                print("Review implementation:",path.name,n)
            if re.search(r'\bon[A-Z]\w+\s*=\s*\{\s*\}',line):
                issues["empty callbacks"] += 1
                print("Review callback:",path.name,n)
    print("Scanned",len(files),"production Kotlin files and",sum(map(len,checks.values())),"integration points.")
    print("Manual review candidates, including disabled and parent-handled controls:",dict(issues))
    if errors:
        raise SystemExit("\n".join(errors))

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('project')
    audit(parser.parse_args().project)
