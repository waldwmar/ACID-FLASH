# ACID FLASH repository audit — 2026-12-25

## Verified GitHub state

- Repository: `waldwmar/ACID-FLASH`
- Default branch: `main`
- Main HEAD verified immediately before this audit refresh: `8eb55d3d8acddb9e1a21144668162f3e2ef3db39`
- GitHub repository tree: 319 file entries (blobs).
- `ACID-Flash/` application tree: 290 tracked files.
- Published GitHub Releases: 0.
- Git tag refs: 0.
- A branch named `ACID-FLASH-v0.55.0` exists; it is a branch, not a release tag.

## Current source state

The main branch contains the 0.55.0 application source, including:

- `src/ui/app.py`
- `src/core/destructive_actions.py`
- `src/core/lock_evidence_collector.py`
- `tests/test_destructive_actions.py`
- `tests/test_lock_evidence_collector.py`
- `docs/SERVICE_OPERATIONS_0.55.0.md`

The 0.55.0 source archive in project storage is 788,454 bytes, has 295 ZIP entries and 282 file entries, passes ZIP CRC testing, and has SHA-256:

`e4f81acfe90041495ecbcefb4fc4ebd1028163b490c59bc0722021e18e029066`

The original archive contains 277 non-cache files. The current GitHub application tree has 290 files. Thirteen additional tracked files were present on GitHub but absent from the original 0.55.0 source ZIP. A reconciled complete archive was then rebuilt from the 0.55.0 source plus those 13 exact GitHub files. The new archive contains all 290 application files, excludes transient caches, and passed clean-extraction validation. A fresh independent rerun on 2026-12-25 confirmed `python -m pytest -q`: **876 passed, 96 subtests passed**; `python -m unittest discover -s tests -q`: **876 passed**; and `python -m compileall -q src tests`: passed. Its SHA-256 is `69501e3bcd0c63e249df8d55011ee1148e06c5a4a637723f919accc9503f9841`. The 13 files are the preserved service-core foundation and related recovery/reconciliation records:

- `docs/REPOSITORY_RECONCILIATION_2026-12-25_CS.md`
- `docs/SOURCE_RECOVERY_BASELINE_0.26.0.md`
- `src/service_core/README.md`
- `src/service_core/__init__.py`
- `src/service_core/detector.py`
- `src/service_core/firmware_inspector.py`
- `src/service_core/models.py`
- `src/service_core/planner.py`
- `src/service_core/profiles.py`
- `src/service_core/protection_status.py`
- `src/service_core/usb_inventory.py`
- `tests/test_service_core.py`
- `tests/test_service_core_diagnostics.py`

These files are already in the GitHub repository and must be retained in any complete source archive. The older reconciliation report contains historical statements that are superseded by this current audit; it has not been deleted.

## Historical archives found in project storage

Unique source versions available:

`0.32.0, 0.40.0, 0.41.0, 0.45.0, 0.46.0, 0.47.1, 0.47.2, 0.48.0, 0.48.1, 0.49.0, 0.50.0, 0.51.0, 0.52.0, 0.53.0, 0.54.0, 0.55.0`

Additional recovery bundles, development bundles, restore kits and duplicate archive copies are recorded in `RELEASE_ARCHIVE_CATALOG.csv`. All 38 ACID FLASH ZIP artifacts found in the workspace passed ZIP CRC testing. Duplicate copies are identified by matching SHA-256.

No 0.47.0 source ZIP was found. Do not invent a 0.47.0 release from a 0.47.1 reconstructed archive.

## Release publication status

No GitHub Releases or tags currently exist. A fresh GitHub API check on 2026-12-25 confirmed the Releases list and tag refs are both empty. The 0.55.0 publication workflow is committed and active, but its latest run failed before a runner started (job had no runner name and no steps). Therefore no release assets have been published. The reconciled complete source ZIP and complete development bundle are prepared locally, with verified SHA-256 sidecars; they still need to be attached to a GitHub Release.

The GitHub connector can write repository text files and Git objects, but does not expose a binary Release asset upload or Release creation operation. GitHub Actions runner allocation is currently failing. Do not describe a release as published until the release page lists its tag and assets.

## Required publication order

Publish only versions with an actual archive, in ascending order:

0.32.0 → 0.40.0 → 0.41.0 → 0.45.0 → 0.46.0 → 0.47.1 → 0.47.2 → 0.48.0 → 0.48.1 → 0.49.0 → 0.50.0 → 0.51.0 → 0.52.0 → 0.53.0 → 0.54.0 → 0.55.0.

For each version, upload the source ZIP first, then its development/recovery bundle if one exists, then its SHA-256 sidecars and report/manifest. Do not attach duplicate files under multiple names. Do not mark the version complete until the release page and every asset have been checked.

## Preservation rules

- Keep the full existing Git history and all existing branches.
- Do not replace the 0.55.0 application tree with an older source archive.
- Preserve the 13 GitHub-only service-core/recovery files listed above.
- Do not relabel reconstructed archives as original releases.
- Keep source ZIP, development bundle and restore kit as distinct artifact types.
- Do not claim Windows installer or physical-device validation without actual successful build/device evidence.


## Fresh validation rerun (2026-12-25)

The complete source ZIP was extracted into a new temporary directory and the checks were rerun from that clean extraction:

- `unzip -t`: passed; no compressed-data errors.
- `sha256sum`: source ZIP matched `69501e3bcd0c63e249df8d55011ee1148e06c5a4a637723f919accc9503f9841` and bundle matched `24099c5fc3a6f78e35cd4a12d954d13ab5c71e743a2e8dfdcc98676bada88706`.
- `python -m compileall -q src tests`: passed.
- `python -m pytest -q`: **876 passed, 96 subtests passed**.
- `python -m unittest discover -s tests -q`: **876 passed**.

This fresh result supersedes earlier report text that stated 864 tests. No physical device or Windows installer validation was performed.
