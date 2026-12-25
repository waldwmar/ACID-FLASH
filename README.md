# ACID FLASH

ACID FLASH is a Windows Android device-service toolkit for ADB/Fastboot, firmware workflows, diagnostics, driver management, backup, app deployment and Android root-platform administration.

## Current repository state — 2026-12-25

The current development source is **0.55.0**.

- Default branch: `main`
- Audited HEAD before this documentation reconciliation: `1a0bd40793d8a681c399e42523c560ef18926ac4`
- Current application tree: 290 tracked files under `ACID-Flash/`
- The source includes `src/ui/app.py`, service-operation modules, service-core foundation, tests and documentation.
- Existing branches and commit history are preserved.

### Complete source package

A reconciled complete source archive was rebuilt from the 0.55.0 source plus the 13 additional files already present in GitHub `main` but missing from the first local 0.55.0 ZIP.

- File: `ACID-Flash-v0.55.0-main-complete-source.zip`
- Size: 767,242 bytes
- Files: 290
- SHA-256: `69501e3bcd0c63e249df8d55011ee1148e06c5a4a637723f919accc9503f9841`
- ZIP CRC: passed
- Clean extraction: 876 tests passed, 96 subtests passed; compileall passed.
- Complete development bundle SHA-256: `24099c5fc3a6f78e35cd4a12d954d13ab5c71e743a2e8dfdcc98676bada88706`

The 13 restored files were verified against their GitHub blob SHA-1 values. Transient cache and compiled files are excluded. The complete ZIP and bundle are prepared locally, but are not yet published as GitHub Release assets.

### GitHub Release status

**No GitHub Releases and no version tags are currently published.** The branch `ACID-FLASH-v0.55.0` is a branch, not a release tag.

The v0.55.0 publication workflow is active, but the latest run failed before a runner started (no runner name and no job steps). No ZIP release assets or Windows installer are claimed as published.

## Historical source archive inventory

The workspace contains source archives for these versions:

`0.32.0, 0.40.0, 0.41.0, 0.45.0, 0.46.0, 0.47.1, 0.47.2, 0.48.0, 0.48.1, 0.49.0, 0.50.0, 0.51.0, 0.52.0, 0.53.0, 0.54.0, 0.55.0`

No verified 0.47.0 source ZIP was found. Reconstructed versions 0.47.1 and 0.47.2 must be labelled as reconstructed, not as original releases.

The [release index](release/RELEASE_INDEX.md) and [archive catalog](ACID-FLASH-RELEASE-ARCHIVE-CATALOG.csv) list available archives, sizes, ZIP integrity results and SHA-256 values. Duplicate copies are identified by matching hashes.

## Validation and limitations

The complete reconciled 0.55.0 source package passed 876 tests and 96 subtests on clean extraction, plus compileall. These are local validation results, not a new successful GitHub Actions run.

- No physical Android/iOS device was connected.
- No real-device flash, erase, wipe, reset, restore or account change was executed.
- No Windows EXE or Inno Setup installer was built.
- Do not infer release publication from a committed workflow or release metadata file.

## Links

- [GitHub Releases](https://github.com/waldwmar/ACID-FLASH/releases)
- [GitHub Actions](https://github.com/waldwmar/ACID-FLASH/actions)
- [Browse committed application source](https://github.com/waldwmar/ACID-FLASH/tree/main/ACID-Flash)
- [Current repository audit](docs/REPOSITORY_AUDIT_2026-12-25_CURRENT.md)
- [Chronological release index](release/RELEASE_INDEX.md)
- [Sequential publication checklist](docs/RELEASE_PUBLICATION_PLAN.md)

## Operational notes

Use device-changing operations only on devices you own or are authorized to service. Root modules run with high privileges on Android and can make a device unbootable. Account-protection and enterprise-management controls are not bypassed.
