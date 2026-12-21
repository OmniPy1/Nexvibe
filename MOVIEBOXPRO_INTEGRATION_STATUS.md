# MovieBoxPro integration status

## Completed

- Audited the latest `main` branch source archive, existing provider/plugin and add-on architecture, Compose settings, Media3 playback dependencies, profile startup gate, CI workflow, and available tests.
- Added an honest MovieBoxPro status panel to the existing Plugins settings UI with links to the official website and the supplied integration reference. It does not collect credentials or claim connectivity.
- Documented the integration boundary in the packaged Android README.
- Confirmed this source archive already has durable profile storage and remembered-profile startup behavior; there is no separate onboarding-completion flag or setup wizard in the current Android app.

## Blocked capabilities

The MovieBoxPro website and `https://www.movieboxpro.app/index/article?id=31` could not be resolved from this environment. The public GitHub repository found for MovieBoxPro guides is empty. No official, verifiable contract was available for authentication, VIP status, catalog/search, playback, or library synchronization. Therefore this branch intentionally does not invent endpoints, submit credentials, scrape private APIs, or bypass account/subscription restrictions.

To proceed with native connectivity, obtain provider-published developer documentation and permission covering the desired authentication/session, catalog, playback, and synchronization features. Then implement only the documented capabilities using the existing add-on, settings, and Media3 pathways.

## Onboarding audit

There is no standalone onboarding/setup completion state in the current source. Startup routes through persistent account/profile state in `AppGate`; profile selection and remembered startup are covered by `ProfileSelectionRoutingTest`. A user with no usable local profile may still see the authentication/profile gate by design. No onboarding persistence bug was identified, so no unrelated routing behavior was changed.

## Validation and continuation

- `scripts/verify_project.py`: passed after the UI and documentation changes (source policy, XML/resource references, manifests, packaged archives, and wrapper integrity).
- `:composeApp:allTests`: not run to completion. The first attempt's 6 GB Gradle daemon was killed; a bounded-heap retry could not resolve the Android Gradle Plugin from the configured repositories. This runner also has no Android SDK and only JDK 27, not the project's documented JDK 17.
- GitHub Actions run [50887680586](https://github.com/OmniPy1/Nexvibe/actions/runs/50887680586) succeeded for source commit `0cf444f`, building and verifying debug and release APKs. The artifacts are `Nexvibe-v4.0.0-beta.1.254-debug.apk` and `Nexvibe-v4.0.0-beta.1.254-release.apk`; the workflow verified the release signature and used the configured permanent signing key. Artifacts are available from the Actions run for 30 days.
- The first remote build caught missing generated string imports; those were fixed in `0cf444f` before the successful build.
- The APK workflow does not run the project's unit test tasks; no automated unit test suite completed in this session.
- Account-backed VIP connectivity, provider API behavior, playback, and device lifecycle behavior cannot be validated without official provider access and an Android SDK/device.
- Exact next step: acquire the provider's authorized interface, implement one supported capability at a time behind an independent provider adapter, and add contract tests before enabling it in discovery.
- Rollback: revert the feature branch commit(s) or restore the previous `Nexvibe-Android.zip`; no existing provider data or auth state is migrated or modified by this change.
