# ACID FLASH

ACID FLASH is a Windows Android device-service toolkit for ADB/Fastboot, firmware workflows, diagnostics, driver management, backup, app deployment and Android root-platform administration.

## Current repository state — 2026-12-25

The current development source is **0.55.0**.

- Default branch: `main`
- Audited HEAD: `1a0bd40793d8a681c399e42523c560ef18926ac4`
- Repository tree: 312 tracked file entries
- Application tree under `ACID-Flash/`: 290 tracked files
- Current source includes `src/ui/app.py`, service-operation modules, service-core foundation, tests and documentation.
- Existing branches and commit history are preserved.

### Source archive reconciliation

The available local source archive `ACID-Flash-v0.55.0-local-development-source.zip` is 788,454 bytes and has SHA-256:

`e4f81acfe90041495ecbcefb4fc4ebd1028163b490c59bc0722021e18e029066`

ZIP CRC testing passed. The archive has 282 file entries, including cache files. The GitHub `ACID-Flash/` tree has 290 files. Thirteen service-core and recovery/reconciliation files present on GitHub are not included in that local ZIP. They are documented in [the current repository audit](ACID-Flash/docs/REPOSITORY_AUDIT_2026-12-25_CURRENT.md) and must be retained when regenerating a complete archive from `main`.

### GitHub Release status

**No GitHub Releases and no version tags are currently published.** The branch `ACID-FLASH-v0.55.0` is a branch, not a release tag.

The v0.55.0 publication workflow is active, but the latest run failed before a runner started (no runner name and no job steps). No ZIP release assets or Windows installer are claimed as published.

## Historical source archive inventory

The workspace contains source archives for these versions:

`0.32.0, 0.40.0, 0.41.0, 0.45.0, 0.46.0, 0.47.1, 0.47.2, 0.48.0, 0.48.1, 0.49.0, 0.50.0, 0.51.0, 0.52.0, 0.53.0, 0.54.0, 0.55.0`

No verified 0.47.0 source ZIP was found. Reconstructed versions 0.47.1 and 0.47.2 must be labelled as reconstructed, not as original releases.

The [release index](release/RELEASE_INDEX.md) and [archive catalog](ACID-FLASH-RELEASE-ARCHIVE-CATALOG.csv) list available archives, sizes, ZIP integrity results and SHA-256 values. Duplicate copies are identified by matching hashes.

## Validation and limitations

The local 0.55.0 development report records 864 passing tests, 96 passing subtests, compileall and GUI smoke checks. These are historical local validation results, not a new test run on GitHub Actions.

- No physical Android/iOS device was connected for the 0.55.0 development run.
- No real-device flash, erase, wipe, reset, restore or account change was executed during that run.
- No Windows EXE or Inno Setup installer was built.
- Do not infer release publication from a committed workflow or release metadata file.

## Links

- [GitHub Releases](https://github.com/waldwmar/ACID-FLASH/releases)
- [GitHub Actions](https://github.com/waldwmar/ACID-FLASH/actions)
- [Browse committed application source](https://github.com/waldwmar/ACID-FLASH/tree/main/ACID-Flash)
- [Current repository audit](ACID-Flash/docs/REPOSITORY_AUDIT_2026-12-25_CURRENT.md)
- [Chronological release index](release/RELEASE_INDEX.md)
- [Sequential publication checklist](docs/RELEASE_PUBLICATION_PLAN.md)

## Operational notes

Use device-changing operations only on devices you own or are authorized to service. Root modules run with high privileges on Android and can make a device unbootable. Account-protection and enterprise-management controls are not bypassed.
