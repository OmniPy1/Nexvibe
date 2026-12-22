# Nexvibe

Nexvibe for Android — a Nuvio Mobile derivative (GPL-3.0, see `LICENSE`,
`UPSTREAM.md`, `MIGRATION_STATUS.md`).

## Repository layout

The Android project source is tracked as **individual files** at the root of
this repository (`settings.gradle.kts`, `app/`, `composeApp/`, `native/`,
`gradle/`, `scripts/`). The previous "Direct from ZIP" packaging (a root
`Nexvibe-Android.zip` that CI unpacked at build time) was migrated; the
recovery point is preserved on the `backup/main-623e775` branch.

- Target: 64-bit ARM phones/tablets (`arm64-v8a`), Android `minSdk`+.
- Debug application ID: `com.nexvibe.debug` (separate test install).
- Release application ID: `com.nexvibe.app` (permanent signing key; updates
  install over previous releases).

## Versioning

- `nexvibe.versionName` / `nexvibe.versionCodeBase` live in `gradle.properties`.
- CI appends the run number to prerelease version names, so every workflow
  run produces a unique, monotonically increasing Android `versionCode`
  (`versionCodeBase + GITHUB_RUN_NUMBER`). Never lower `versionCodeBase`.
- Releases are created **only** by pushing a `v*` tag or running the
  "Nexvibe Android - build and release" workflow with `publish=true`.
  Ordinary pushes build and test but never publish.

## Local build

1. JDK 17, Android SDK with `platforms;android-37.1` and `build-tools;36.0.0`.
2. `./gradlew :app:assembleDebug` — debug APK, installable alongside release.
3. Do not commit `local.properties`, keystores, or signing files.

## CI

- `.github/workflows/build-apk.yml` — migrate (one-time), build, unit test,
  sign with the permanent key, and (only when requested) publish a uniquely
  tagged release. Artifacts are retained for every run.
- `.github/workflows/auto-discover.yml` — scheduled add-on registry refresh.

See `DEVELOPMENT_STATUS.md` for current work and known limitations.
