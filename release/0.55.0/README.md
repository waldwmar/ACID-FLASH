# ACID FLASH v0.55.0

This release directory records the local v0.55.0 candidate and publication requirements. It is not proof of a published GitHub Release.

## Candidate artifacts

- Source archive: `ACID-Flash-v0.55.0-local-development-source.zip`
- Source archive SHA-256: `e4f81acfe90041495ecbcefb4fc4ebd1028163b490c59bc0722021e18e029066`
- Development bundle: `ACID-FLASH-v0.55.0-LOCAL-DEVELOPMENT-BUNDLE.zip`
- Development bundle SHA-256: `83456a5e8b414185d3b1e5865c64b7838478babe97be6c37cdb7e00be7329d82`

Both local ZIP archives passed CRC testing. The source ZIP contains 282 file entries, including transient cache files. The current GitHub `ACID-Flash/` tree contains 290 tracked files; 13 service-core/recovery files are present on GitHub but absent from the local source ZIP. A regenerated complete archive must be built from the committed `main` tree.

## Service operations

- Fastboot image flashing through the existing Flash Engine / Flash Queue.
- Explicit Fastboot `-w` reset and application-data clearing.
- Allowlisted Fastboot partition erase with explicit confirmation.
- ADB reboot to system, recovery, or bootloader.
- Android native account settings handoff for owner-operated account changes.
- Existing iOS erase / restore workflow.

## Local validation reported

- Pytest: 864 passed; 96 subtests passed.
- Unittest: 864 passed.
- Compileall: passed.
- Xvfb GUI smoke: passed for the listed servicing and diagnostics screens.

These are local development results. No physical device was connected, no real-device destructive operation was performed, and no Windows installer was built in that run.

## Publication

GitHub Releases and version tags are not yet published. The v0.55.0 workflow is active but failed before runner allocation. See [the repository audit](../../ACID-Flash/docs/REPOSITORY_AUDIT_2026-12-25_CURRENT.md) and [release index](../RELEASE_INDEX.md).
