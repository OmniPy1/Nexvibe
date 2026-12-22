# Development Status

## 2026-12-22 — Repository modernization & versioning (branch: `repair/nexvibe-stability`)

- Recovery backup branch `backup/main-623e775` created from main @ 623e775.
- `build-apk.yml` rewritten: builds tracked source directly; auto-migrates the
  root source ZIP on first run (one-time, pushes migration commit); runs JVM
  host unit tests; publishes **only** on pushed `v*` tags or explicit
  `workflow_dispatch` with `publish=true` (ordinary pushes never publish).
- `scripts/migrate_source.py` added (downloads recovery ZIP from backup branch,
  safety-checked extraction, removes root ZIP).
- `.gitignore` added: build dirs, `local.properties`, keystores/signing files.
- Versioning: `nexvibe.versionCodeBase` 40000 → 40300. Highest distributed
  versionCode verified as 40235 (release `v4.0.0-beta.1.235+build.235.1`).
  versionName `4.0.0-beta.1` → `4.0.0-beta.2` (CI appends run number).
  Application ID (`com.nexvibe.app` / `com.nexvibe.debug`) and permanent
  signing inputs are unchanged.
- `MIGRATION_STATUS.md` added (resolves dangling reference in `UPSTREAM.md`).
- Abandoned `feature/movieboxpro-integration` branch: removal requires a git
  ref delete; tracked as a manual follow-up (see PR description).
- MovieBoxPro integration: not started — deferred until app is stable, and
  only via verified authorized interfaces.

## Next

- Phase 3 application repairs (setup screen restore, trailers, previews,
  metadata fallback, add-on dedup, Live TV polish) — targeted fixes with
  regression tests on this branch.
- Phase 4 performance verification on OnePlus 15 / Galaxy Tab S7 (arm64-v8a
  ABI matches; no forced refresh rates; no new dependencies).
