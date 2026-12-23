# Nexvibe

**Current Android baseline: 4.0.6**  
The primary source archive is `NexVibe-Android-4.0.6-source.zip`. The previous `Nexvibe-Android.zip` beta archive is retained for history and is not selected by the Android build workflow.

- Application ID: `com.nexvibe.app`
- Debug application ID: `com.nexvibe.debug`
- Release version: `4.0.6`
- Android ABI: `arm64-v8a`
- Release signing: the existing permanent Nexvibe signing key

The `nexvibe-deps/arm64-1.zip` and `nexvibe-deps/arm64-2.zip` archives contain the pinned binary dependencies required by the 4.0.6 source verifier and build.

## Build and release

The `.github/workflows/build-apk.yml` workflow builds from the pinned 4.0.6 archive, overlays reviewed repository source changes, runs the project checks, and validates APK package/version/signature metadata. Ordinary pushes build and test but do not publish. A release is published only from a version tag or an explicit workflow run with publishing enabled.

## MovieBoxPro

MovieBoxPro is integrated as a website-backed viewer and official-site handoff. MovieBoxPro itself retains control of account sign-in, VIP entitlement, catalog access, and playback. Nexvibe does not scrape private APIs, extract browser tokens, or bypass subscription or DRM controls. See `docs/integrations/movieboxpro.md`.
