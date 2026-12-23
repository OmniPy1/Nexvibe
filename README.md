# Nexvibe

**Current Android baseline: 4.0.6**  
The primary source archive is `NexVibe-Android-4.0.6-source.zip`. The previous `Nexvibe-Android.zip` beta archive is retained for history and is not selected by the Android build workflow.

- Application ID: `com.nexvibe.app`
- Debug application ID: `com.nexvibe.debug`
- Release version: `4.0.6`
- Android ABI: `arm64-v8a`

The `nexvibe-deps/arm64-1.zip` and `nexvibe-deps/arm64-2.zip` archives contain the pinned binary dependencies required by the 4.0.6 source verifier and build.

## Native media servers

Nexvibe includes native in-app providers for **Jellyfin, Emby, Plex, and Silo**. Connect a server you own or are authorized to use, choose its libraries, and Nexvibe can surface supported titles in its native Home and Search experiences and play supported streams through its built-in player.

There is no MovieBoxPro WebView, WKWebView, browser handoff, private API scraping, or access-control bypass in this configuration. Nexvibe is a media client, not a supplied catalogue: you need access to a compatible server and its media library.

For setup and network recommendations, see [Native media servers](docs/integrations/native-media-servers.md).

## Build and release

The `.github/workflows/build-apk.yml` workflow builds from the pinned 4.0.6 archive, overlays reviewed repository source changes, runs the project checks, and validates APK package/version/signature metadata. Ordinary pushes build and test but do not publish. A release is published only from a version tag or an explicit workflow run with publishing enabled.
