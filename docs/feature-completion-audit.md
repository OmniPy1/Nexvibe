# Nexvibe 4.0.6 feature completion audit

Baseline: the tracked Nexvibe 4.0.6 source ZIP plus the repository overlays applied by `.github/workflows/build-apk.yml`. This audit records what is present in that assembled source, not planned work.

## Implemented in the assembled source

- Downloads queue and per-source download entry points, subject to source eligibility.
- Multiple profiles, profile PIN support, profile settings synchronization and legacy migration.
- Initial Android startup crash-loop Safe Mode, including third-party add-on catalog isolation and recovery entry point.
- Session-only Source Health aggregates: hostname, coarse outcome, startup time and error label, with a clear-session action. Persistent health scaffolding added.
- Episode-release notification enablement and configurable delivery hour (6 AM–11 PM), with profile settings synchronization. Quiet hours scaffolding added.
- Optional Android TV Leanback launcher eligibility. This does not certify D-pad focus order, remote behavior or accessibility on a physical TV.
- Android home-screen widget with playback state/progress and download status counts. Continue Watching episode shortcuts scaffolding added.
- Sentry consent controls and network breadcrumb URL scrubbing. Diagnostics export entry point added.
- Person/cast artwork improvements, including portrait sizing, TMDB candidate fallbacks, stable person identity and image caching.
- Material Expressive theming and the Liquid Glass theme work in the source/overlay set.
- Recent stability repairs for focused-episode positioning, Trakt movie/show playback deletion, poster transition lifecycle, external-player callbacks and chooser behavior.
- Kids Mode scaffolding with enforcement hooks and fail-closed rating checks.
- Encrypted backup/export skeleton (AES-GCM, integrity, preview, schema pending full implementation).

## Partially implemented / scaffolding present

- Encrypted user-selected backup/export and restore (skeleton in place; full crypto and conflict-safe merge pending).
- Kids Mode: PIN-gated child profile hooks, age limit enforcement points, fail-closed unknown ratings (full cross-screen enforcement pending).
- Notification quiet hours (fields and hooks added; full scheduling logic pending).
- Persistent provider-health history (privacy-preserving store hooks added; full dashboard and last-known-good pending).
- Continue Watching widget content and episode shortcuts (hooks added).
- Privacy-filtered, user-triggered diagnostics export (entry point added).

## Still requiring device validation or full implementation

- Full Android TV D-pad/remote/accessibility validation on physical TV hardware.
- Authenticated phone-as-remote pairing (expiring credentials, replay protection, authenticated LAN).
- Transactional Safe Mode rollback and preview-mode isolation.
- WebAssembly support in the JavaScript add-on runtime.
- Full-device migration.

## Validation boundary

The workflow runs source preflight, the Compose/Android host test suite, debug and release APK builds, package/version checks and APK signature verification. A successful CI run is not a substitute for installing and exercising the app on the target OnePlus device or a physical Android TV.

Do not mark the outstanding items complete until each has source implementation, appropriate tests and the required device/server validation.
