# ACID FLASH v0.55.0

This directory records the reconciled v0.55.0 source candidate. GitHub Release assets are not yet published.

## Complete source archive

- File: `ACID-Flash-v0.55.0-main-complete-source.zip`
- Size: 767,242 bytes
- Files: 290
- SHA-256: `69501e3bcd0c63e249df8d55011ee1148e06c5a4a637723f919accc9503f9841`
- ZIP CRC: passed
- The archive includes the 13 service-core/recovery files previously missing from the first 0.55.0 ZIP.
- Transient cache and compiled files are excluded.

## Complete bundle

- File: `ACID-FLASH-v0.55.0-MAIN-COMPLETE-BUNDLE.zip`
- Size: 764,663 bytes
- SHA-256: `24099c5fc3a6f78e35cd4a12d954d13ab5c71e743a2e8dfdcc98676bada88706`

## Validation on clean extraction

- Pytest: **876 passed, 96 subtests passed**
- Unittest: **876 passed**
- Compileall: passed
- ZIP CRC and SHA-256: passed

## Service operations

- Fastboot image flashing through the existing Flash Engine / Flash Queue.
- Explicit Fastboot `-w` reset and application-data clearing.
- Allowlisted Fastboot partition erase with explicit confirmation.
- ADB reboot to system, recovery, or bootloader.
- Android native account settings handoff for owner-operated account changes.
- Existing iOS erase / restore workflow.

## Limitations

- No physical Android/iOS device was connected.
- No real-device flash, erase, wipe, reset, restore, or account operation was performed.
- No Windows EXE or Inno Setup installer was built.
- The complete archives are prepared locally but are not yet attached to a GitHub Release.

See [the repository audit](../../docs/REPOSITORY_AUDIT_2026-12-25_CURRENT.md) and [release index](../RELEASE_INDEX.md).
