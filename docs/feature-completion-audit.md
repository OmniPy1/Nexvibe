# NexVibe 4.0.6 feature review

The Android workflow starts with the 4.0.6 archive, copies the tracked source directories and runs the repository overlays. Review the **assembled** project when checking a release. Changes in a source ZIP can be superseded by a later overlay.

## How to check this build

Run `python3 scripts/check_feature_wiring.py PROJECT_ROOT` against the assembled project. The review covers 1,238 production Kotlin files in the Compose module and checks 57 specific connections. It lists empty callbacks for manual review. A text match cannot establish runtime behavior.

Run `python3 scripts/test_picture_gles.py` with Mesa EGL, GLES and NumPy. The test compiles the actual shaders, checks original-frame bypass and flat colors, exercises 2× reconstruction, and verifies that each of the six picture adjustments changes output. `scripts/train_picture_model.py` regenerates the model constants from synthetic samples. Synthetic results do not predict every film or device.

The repository's Android build runs `:composeApp:allTests` and builds both APKs. Tests include settings serialization, rendering sizes and limits, activation modes, the 24-hour scheduling matrix, ratings, widget routing and encrypted settings round trips. Check the workflow conclusion and signing job for the specific commit.

## Changes and device checks

| Area | Connected behavior | Check on a real installation |
| --- | --- | --- |
| Smart Enhance | Tap the three sparkles in ExoPlayer. The icon turns gold after the first successful processed frame. Hold to compare and release to restore. Holding while off opens settings. | Play an SDR clip and toggle twice, then pause, seek, change audio, try ASS subtitles and enter picture-in-picture. A first activation can briefly reprepare the stream at its current position. |
| Visual feedback | A seven-sided iris and two light beams alternate. Select one effect or disable animation without disabling picture processing. The default durations are 2.6 and 2.0 seconds. | Compare the fade, lettering, blade rotation, beam motion and timing on both a phone and tablet. Physical frame pacing depends on the device. |
| Picture settings | Playback offers Off, Auto, Balanced, Maximum and Custom, automatic start, profile persistence, 1080p, 1440p and 4K targets, six adjustments, performance limits and heat protection. | Observe actual video detail, dropped frames and battery use on supported hardware. The targets limit intermediate scaling. A GPU runs the model. No dedicated NPU path is included. Protected, HDR and tunneled video stay on their original playback path. |
| Episode alerts | Quiet hours are carried through profile storage, sync, scheduling, and a second check at delivery. Overnight intervals roll forward to the next allowed hour. | Try a late alert across midnight, denied notification permission, a profile switch and a time zone change. Android may deliver background work late. |
| Health and ranking | Optional, profile-scoped startup timing, host scores and outcome counts are capped at 80 stored hosts. Clearing resets rankings too. Saving is off by default. | Record a success and a failure, restart, clear and restart again. |
| Diagnostics | Advanced settings opens the system file picker for a text export containing app and device versions, aggregate counts and a few settings. | Inspect the saved text. It excludes titles, source URLs, hostnames, tokens and account identifiers. |
| Backup | On Android 8 and newer, save a password-protected settings file. Review groups and select theme, picture, source options and alert times to restore. The app checks for concurrent changes before applying. | Restore into a test profile, cancel a preview, and verify other settings are unchanged. This feature excludes accounts, credentials, PINs, library, downloads and watch history. Keep the password. |
| Rating filter | The optional local profile filter uses the existing profile PIN. It checks home items, catalog and search results, detail and player destinations. Unknown classifications, Live TV, automatic previews and external playback are blocked while enabled. | Try rated and unrated sources, profile switching, downloaded media, deep links, parties and alternate player engines. This is a playback and browsing aid. Other lists can show artwork. It is not a certified child-safety boundary. |
| Launcher widget | The Continue Watching action looks up the active profile’s latest visible unfinished item and focuses the episode in details. The launcher receives no media URL or title. Playback status, progress and download totals remain available. | Open from a cold launch and after switching profiles. Verify the separate downloads action. |
| Home previews and recovery | Home can resolve trailer IDs using the existing details resolver. It can try another clip after failure and return to the poster at the end. Recovery pauses automatic previews as well as third-party add-on catalogs. A normal background stop clears the incomplete-launch marker. | Swipe through the hero, scroll it away, try missing trailers, change orientation, background during startup and verify recovery after repeated actual startup failures. |

## Remaining validation

The scan also covers profiles, add-ons, streaming sources, tracking, metadata, downloads, Live TV, themes and device performance. Several empty callbacks belong to disabled sliders, drag handles, touch interception and optional callbacks already handled in child controls. Selecting a season, for example, changes the panel's own selected season before calling the parent.

Login, email, provider credentials, sync, external playback, Cast, actual notifications, TV remote navigation, hardware decoding and screen refresh rates still need end-to-end checks on connected devices or authorized services. A successful build does not certify them. The JavaScript plugin runtime's WebAssembly bridge is a placeholder. Authenticated phone-as-remote control, transactional rollback and full-device migration are outside the implemented feature set.
