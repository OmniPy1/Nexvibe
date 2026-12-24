#!/usr/bin/env python3
"""Preflight checks for the assembled Nexvibe project after repository overlays."""
from pathlib import Path
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: nexvibe_source_preflight.py PROJECT_ROOT")
root = Path(sys.argv[1]).resolve()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise SystemExit("::error::Nexvibe source preflight: " + message)
    print("PASS " + message)


require((root / "gradlew").is_file(), "Gradle wrapper script exists")
require((root / "gradle/wrapper/gradle-wrapper.jar").is_file(), "Gradle wrapper JAR exists")
require((root / "gradle/wrapper/gradle-wrapper.properties").is_file(), "Gradle wrapper properties exist")
require((root / "composeApp/build.gradle.kts").is_file(), "Compose Android project module exists")
require((root / "composeApp/src/commonMain").is_dir(), "commonMain source set exists")
require((root / "composeApp/src/androidMain").is_dir(), "androidMain source set exists")
require((root / "composeApp/src/androidFull").is_dir(), "full Android source set exists")
require((root / "composeApp/src/fullCommonMain").is_dir(), "full common source set exists")
require(not (root / "local.properties").exists(), "no machine-specific local.properties is embedded")

manifest = root / "composeApp/src/androidMain/AndroidManifest.xml"
require(manifest.is_file(), "Android manifest exists")
manifest_text = manifest.read_text(encoding="utf-8")
require('android:name="com.nexvibe.app.NexvibeApplication"' in manifest_text,
        "application registers the shared Coil image loader")
require('android.permission.INTERNET' in manifest_text,
        "Android manifest declares internet permission")

def source(path: str) -> str:
    file = root / path
    require(file.is_file(), "required source exists: " + path)
    return file.read_text(encoding="utf-8")

infuse = source("composeApp/src/commonMain/kotlin/com/nexvibe/app/features/player/InfusePlayback.kt")
require("nexvibe" in infuse and "nuvio" in infuse and "supportedScheme" in infuse,
        "Infuse callback accepts current and legacy app schemes")

person = source("composeApp/src/commonMain/kotlin/com/nexvibe/app/features/details/PersonDetailScreen.kt")
require("SingletonImageLoader.get(platformContext)" in person and
        "profileImageCandidates" in person and "rememberSaveable(personKey)" in person and
        "selectPersonArtworkCandidate" in person,
        "actor artwork uses shared caching and person-scoped fallback state")

hero = source("composeApp/src/commonMain/kotlin/com/nexvibe/app/features/home/components/HomeHeroMetaRows.kt")
require("HeroMetaText(text = detail)" in hero and
        "imdbRating?.takeIf { !isSeries && badges.isEmpty() }" in hero,
        "home hero metadata has independent labels and mobile rating placement")

navigation = source("composeApp/src/commonMain/kotlin/com/nexvibe/app/navigation/PosterNavigationTransition.kt")
require("fadeOut(" in navigation and "PosterOpenMotion.DurationMillis" in navigation and
        "PosterNavigationArtwork(request)" in navigation and "KeepUntilTransitionsFinished" not in navigation,
        "poster navigation uses a finite destination-driven exit and captured artwork without retaining the source entry indefinitely")

settings = source("composeApp/src/commonMain/kotlin/com/nexvibe/app/features/player/PlayerSettingsRepository.kt")
require("streamAutoPlayMode: StreamAutoPlayMode = StreamAutoPlayMode.MANUAL" in settings and
        "?: StreamAutoPlayMode.MANUAL" in settings,
        "new installs use manual-first stream selection")

external = source("composeApp/src/androidMain/kotlin/com/nexvibe/app/features/player/ExternalPlayerPlatform.android.kt")
require("choices.isEmpty() && (needsConsent" in external and
        'playerId != AndroidSystemPlayerId' in external,
        "external player chooser preserves sensitive-header safeguards")

print("Nexvibe source preflight passed. Gradle unit/host tests and APK assembly are the next verification gates.")
