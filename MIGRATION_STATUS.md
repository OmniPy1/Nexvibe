# Nexvibe Migration Status

Nexvibe for Android is a derivative work of the official **Nuvio Mobile**
repository (`NuvioMedia/NuvioMobile`, branch `cmp-rewrite`), licensed under
**GNU GPL v3.0** (see `LICENSE`). Upstream copyright and license notices are
retained. Nexvibe changes are marked as modified and distributed in compliance
with GPL-3.0; this repository constitutes the corresponding source release.

## Migrated (December 2026)

- Single-module Android build (`app` + `composeApp`) targeting arm64-v8a.
- Guest startup and "Continue Without Account" local profiles.
- Opt-in legacy data migration (profiles, watchlists, resume positions,
  playback preferences; skips locked/restricted profiles and credentials).
- Selected credential protection and plugin crypto runtime.
- In-app updater with GitHub Releases integration and update channels.
- Live TV navigation and playback with user-supplied M3U playlists (HTTPS).
- Widget events, CI checks, partial localization updates.
- Repository modernization: source tracked as individual files (was a root
  ZIP), migration recovery point at `backup/main-623e775`.

## Known limitations (beta)

- Release minification is disabled for this integration build.
- Usenet engine and speech runtime require network access at build/first use.
- iOS targets and the separate legacy project are out of scope for this package.
- Some upstream service endpoints and integration identifiers are preserved
  intentionally for compatibility and have no Nexvibe-specific branding yet.
- Application repair items are tracked in `DEVELOPMENT_STATUS.md`.

No upstream endorsement is implied.
