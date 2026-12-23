# Nexvibe feature completion audit

Baseline: **Nexvibe Android 4.0.6**. This audit is intended to prevent duplicating working subsystems and to distinguish an existing feature from a proposed enhancement.

## Already present in 4.0.6

- A downloads screen and queue with progress, pause/resume, retry, background transfer recovery, completed-file playback, subtitles, and episode-level metadata.
- Android home-screen widget.
- Episode-release notifications.
- Multiple profiles, profile PIN support, local/cloud state synchronization, and a legacy migration flow.
- Parental-guide warnings during playback, but not full age-rating enforcement.
- Source ranking and stream-history scoring, but not a user-facing provider reliability dashboard.
- Crash-report settings and Sentry integration, plus focused Usenet diagnostics, but not a recoverable startup Safe Mode or a single exportable diagnostic bundle.
- Watch parties, player recovery behavior, playback telemetry, and a full native media-server subsystem.

## Kids Mode implementation in this branch

- Kids Mode can only be changed after the active profile PIN is verified. Profiles without a PIN cannot enable or disable it.
- A strict allow-list permits all-ages and children's ratings; an optional switch allows PG/TV-PG. Unknown or missing ratings fail closed.
- Adult add-ons are excluded from Home definitions while Kids Mode is active; Home/hero results are filtered; detail pages and the final player entry point independently enforce the same policy.
- Search/catalog rows may still display metadata supplied by providers, but opening an over-limit or unrated title is blocked at Details and again at playback. Device-level testing is still required before general release.

## Download-selector enhancement in this change

A visible download icon is added directly to eligible stream cards in the mobile and tablet source selector. It invokes the same queue path as the existing long-press action, including server preparation and supported debrid resolution. Existing pause/resume/retry and download-library behavior remain intact.

The selector only shows the download affordance for sources with a known supported route: direct HTTP(S) file URLs that are not HLS/DASH/torrent manifests, server sources that can be prepared, supported debrid candidates, or P2P sources where the feature is enabled. ClearKey-protected items are excluded.

## Important download limits

A source provider controls what it exposes. Nexvibe cannot truthfully promise that every title or every source can be downloaded. The current downloader supports direct file downloads and its existing supported P2P path. It does not save HLS (.m3u8) or MPEG-DASH (.mpd) manifests, and it rejects ClearKey-protected streams. It does not defeat DRM, subscriptions, provider restrictions, or geo-blocks.

## Remaining completion work

1. **Crash Safe Mode (initial recovery added in this branch):** detects repeated incomplete Android startups, pauses third-party add-on catalogs and presents a recovery exit on Home. A broader settings rollback and preview isolation remain follow-on work.
2. **Full backup and restore:** user-controlled encrypted export/import with preview, integrity checking, and clear handling of credentials and downloads. Existing account sync and legacy migration are not substitutes for a full local backup.
3. **Kids Mode:** content-rating limits and lockable settings. Existing profile PINs and parental-guide warnings do not currently constitute content blocking.
4. **TV and remote improvements:** audit Android TV launchability and D-pad focus, then add an authenticated phone-as-remote pairing flow only where a receiver/player transport can be secured.
5. **Notification controls:** quiet hours, per-profile preferences, and finer-grained episode/season alerts. Existing episode-release alerts remain the base.
6. **Provider Health Center:** provider success/failure history, last-known-good playback, and transparent health-based source recommendations. Existing stream ranking is retained.
7. **Widget expansion:** use the existing widget as the base for Continue Watching, episode progress, and download shortcuts.
8. **Diagnostics export:** one privacy-filtered support bundle with version/device context, redacted error traces, and source/provider diagnostics. Keep Sentry's existing consent controls.

These items require separate implementation and validation passes. They are deliberately not represented as completed merely because an audit or UI entry exists.
