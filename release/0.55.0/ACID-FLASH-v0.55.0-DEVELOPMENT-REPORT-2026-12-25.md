# ACID FLASH 0.55.0 – Development Report

## Base
- Audited exact 0.54.0 source archive and retained its existing feature set.

## Changes
- Added explicit Fastboot partition erase for a constrained allowlist, with exact confirmation and FRP/ownership partition blocking.
- Added ADB restart actions for system, recovery, and bootloader.
- Added a launcher for Android's native account/sync settings. Credentials and account changes remain user-operated in Android UI.
- Extended Advanced Service Erase UI and documentation.
- Existing Fastboot flash, Fastboot `-w`, app-data clearing, and iOS erase/restore paths retained.

## Verification
- Pytest: 864 passed, 96 subtests passed.
- Unittest: 864 passed.
- Compileall: passed.
- Xvfb GUI smoke: Pokročilé mazání, Lock Service Center, Flash Engine, Flash ROM opened successfully.
- Source archive CRC and SHA-256 verified after packaging.

## Not performed
- No physical Android/iOS device was connected; no actual flash, erase, wipe, reset, restore, or account change was executed on a device.
- No Windows EXE/installer build was performed.
- No GitHub commit, push, tag, or release was performed.
