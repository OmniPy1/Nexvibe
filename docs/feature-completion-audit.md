# Nexvibe 4.0.6 feature completion audit

Baseline: the tracked Nexvibe 4.0.6 source ZIP plus the repository overlays applied by `.github/workflows/build-apk.yml`. This audit records what is present in that assembled source, not planned work.

## Implemented in the assembled source

- Downloads queue and per-source download entry points, subject to source eligibility.
- Multiple profiles, profile PIN support, profile settings synchronization and legacy migration.
- Initial Android startup crash-loop Safe Mode, including third-party add-on catalog isolation and recovery entry point.
- Session-only Source Health aggregates: hostname, coarse outcome, startup time and error label, with a clear-session action. This is not persistent provider history.
- Episode-release notification enablement and configurable delivery hour (6 AM–11 PM), with profile settings synchronization. Quiet hours are not implemented.
- Optional Android TV Leanback launcher eligibility. This does not certify D-pad focus order, remote behavior or accessibility on a physical TV.
- Android home-screen widget with playback state/progress and download status counts. Continue Watching episode shortcuts and richer controls are not implemented.
- Sentry consent controls and network breadcrumb URL scrubbing. A separate user-triggered diagnostics export is not implemented.
- Person/cast artwork improvements, including portrait sizing, TMDB candidate fallbacks, stable person identity and image caching.
- Material Expressive theming and the Liquid Glass theme work in the source/overlay set.
- Recent stability repairs for focused-episode positioning, Trakt movie/show playback deletion, poster transition lifecycle, external-player callbacks and chooser behavior.

## Not implemented in this source build

- Encrypted user-selected backup/export and restore with encryption, integrity validation, restore preview, schema compatibility and conflict-safe merge. The existing migration path is not a substitute for a user backup.
- Kids Mode: PIN-gated child profile, configurable age limits, fail-closed unknown ratings and consistent enforcement across Home, Search, Details and direct playback. Existing parental-guide warnings are not Kids Mode.
- Notification quiet hours, broader per-profile notification preferences, deduplication and permission-recovery flows. Only the delivery-hour setting is present.
- Persistent provider-health history, last-known-good selection, ranking explanations and a user-facing health dashboard. Current Source Health is session-only.
- Continue Watching widget content, episode shortcuts and download shortcuts beyond the existing status/count presentation.
- Privacy-filtered, user-triggered diagnostics export. Existing Sentry redaction is separate and does not provide a diagnostics bundle.
- Full Android TV D-pad/remote/accessibility validation on physical TV hardware.
- Authenticated phone-as-remote pairing. This requires expiring/revocable pairing credentials, replay protection, local-network authentication and explicit user approval; no unauthenticated LAN control should be added.
- Transactional Safe Mode rollback and preview-mode isolation.
- WebAssembly support in the JavaScript add-on runtime. The current `WasmBridge` and `WebAssembly.instantiate` bindings are placeholders; add-ons that require WASM extraction or execution are not supported.
- Full-device migration. This is separate from a profile backup and would require explicit credential re-authentication and download-library reconciliation.

## Validation boundary

The workflow runs source preflight, the Compose/Android host test suite, debug and release APK builds, package/version checks and APK signature verification. A successful CI run is not a substitute for installing and exercising the app on the target OnePlus device or a physical Android TV.

Do not mark the outstanding items complete until each has source implementation, appropriate tests and the required device/server validation.