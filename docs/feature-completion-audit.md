# Nexvibe feature completion audit

Baseline: **Nexvibe Android 4.0.6**. This audit distinguishes existing functionality, newly integrated improvements, and items that still require device/server validation.

## Existing foundation

- Downloads queue with progress, pause/resume, retry, background transfer recovery, completed-file playback, subtitles and episode metadata.
- Multiple profiles, profile PIN support, local/cloud state synchronization and legacy migration.
- Watch parties, playback telemetry, player recovery, a native media-server subsystem, and Android home-screen widget.
- Episode-release notifications and configurable delivery hour (6 AM–11 PM local time).
- Session-only Source Health metrics and stream-history/source ranking.
- Initial startup Crash Safe Mode that pauses third-party add-on catalogs after repeated incomplete starts.
- Leanback launch category for Android TV. Full D-pad navigation and phone remote pairing are not yet certified.

## Phase-two and phase-three integration

- **Source Health:** session-level host success/failure and average startup metrics, with profile-level clearing. It avoids recording raw stream paths, query strings, credentials, cookies or tokens.
- **Episode notifications:** configurable local delivery hour, per-profile settings sync, and quiet hours with daytime and midnight-crossing windows. Alerts due during quiet hours are moved to the configured end time.
- **Actor images:** full-width 2:3 person portraits; original TMDB profile artwork first with h632 and w185 fallbacks; shared Coil memory/disk cache, bounded disk preloading, stable numeric person identity, and failure fallback.
- **Encrypted backup/restore:** passphrase-protected AES-GCM export/import with PBKDF2-HMAC-SHA256 key derivation, restore preview, size/integrity checks, and document-picker storage. It includes profile settings (with Kids Mode policy), collections, watched entries and playback progress.
- **Backup exclusions:** account/provider credentials, PINs, raw stream URLs and downloaded media are intentionally not included. A restore applies the portable data to the active profile while preserving local credentials and PINs. This is a privacy-preserving profile backup, not a byte-for-byte app/device clone.
- **Diagnostics export:** privacy-filtered JSON with app/device versions, Safe Mode state and aggregate source-health metrics. It excludes watched titles, full stream URLs, query parameters, tokens and credentials.
- **Kids Mode:** profile-PIN-gated enable/disable and age-limit changes, age-rating filtering on home rows, detail entry and direct stream selection. Unknown or missing ratings fail closed while Kids Mode is enabled.
- **Home-screen widget:** Continue Watching percentage/episode progress, with media-title display explicitly off by default and opt-in per profile. Existing downloads shortcut remains.

## Still requiring dedicated validation or a separate backend

1. **Safe Mode rollback:** initial crash-loop recovery and third-party add-on isolation are present. A broad transactional rollback of all recently changed settings and preview-mode isolation remains follow-on work.
2. **Provider Health Center:** current host health is session-only. Persistent per-provider reliability history, last-known-good selection and a user-facing history dashboard remain incomplete.
3. **Android TV navigation:** Leanback launchability is wired, but D-pad focus order, remote key behavior and accessibility must be tested on a real Android TV device.
4. **Phone-as-remote pairing:** do not add an unauthenticated LAN remote. This needs a receiver-side authenticated transport, pairing secret/expiry, replay protection, and explicit user approval before it is safe.
5. **Kids Mode coverage:** ratings vary by region and provider. The current common mappings fail closed for unknown labels; real catalogs and direct playback paths must be tested with regional ratings before describing this as comprehensive parental control.
6. **Backup scope:** credentials and downloaded files are intentionally excluded. A future encrypted full-device migration would need explicit credential re-authentication and download-library reconciliation.
7. **Diagnostics:** the export is opt-in and privacy-filtered; review the generated JSON before sharing it. Sentry's separate consent controls remain unchanged.
8. **Visual/runtime certification:** player cropping, Liquid Glass switching, theme persistence, trailer transitions and UI state preservation still require physical-device validation on the target OnePlus device.

## Build and test policy

The Android workflow applies reviewed overlays to the pinned source archive, runs project/source checks, executes the Compose Multiplatform test suite, builds debug and release APKs, validates package/version metadata, and verifies permanent release signing. A successful CI build does not replace device-level UX and playback verification.
