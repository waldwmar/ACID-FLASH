# ACID FLASH v0.55.0

Complete source synchronization and servicing update.

## Included

- Complete source tree from `ACID-Flash-v0.55.0-local-development-source.zip`.
- Local development bundle.
- Source manifest and development report.
- SHA-256 checksums for both ZIP archives.

## Service operations

- Fastboot image flashing through the existing Flash Engine / Flash Queue.
- Explicit Fastboot `-w` reset and application-data clearing.
- Allowlisted Fastboot partition erase with explicit confirmation.
- ADB reboot to system, recovery, or bootloader.
- Android native account settings handoff for owner-operated account changes.
- Existing iOS erase / restore workflow.

## Verification reported by the local development run

- Pytest: 864 passed; 96 subtests passed.
- Unittest: 864 passed.
- Compileall: passed.
- Xvfb GUI smoke: passed for the listed servicing and diagnostics screens.
- ZIP CRC and SHA-256: verified.

## Limitations

- No physical Android or iOS device was connected during this development run.
- No real-device flash, erase, wipe, reset, restore, or account change was executed.
- Windows EXE / installer was not built in this development run.
