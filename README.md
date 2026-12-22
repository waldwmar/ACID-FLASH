# ACID FLASH

**ACID FLASH** is a Windows-based Android/iOS service, firmware and device-management toolkit.

## Current source snapshot

- **Version:** 0.36.0
- **Source archive:** [ACID-Flash-v0.36.0-source.tar.xz](ACID-Flash-v0.36.0-source.tar.xz)
- **SHA-256:** see [ACID-Flash-v0.36.0-source.tar.xz.sha256](ACID-Flash-v0.36.0-source.tar.xz.sha256)
- **Project documentation:** included in `ACID-Flash/docs/` inside the source archive.
- **Build:** Windows x64 packaging workflow is included under `.github/workflows/` inside the archive.

## Included capabilities

- ADB / Fastboot device management, wireless ADB, package and permission management.
- APK, split APK, XAPK and APKS installation workflows.
- Firmware inspection, payload extraction, dynamic partition tools, boot image and AVB inspection.
- Bootloader and Magisk workflows for supported devices.
- iOS device diagnostics and service helpers using optional libimobiledevice tools.
- Encrypted archive utilities and optional integrations with external service-provider applications.
- Google Android Enterprise remote operations for devices already enrolled and managed by the configured enterprise.

## Build from source

1. Extract the source archive.
2. Install Python 3.11 or newer.
3. Run `pip install -r requirements.txt`.
4. Run `python main.py`.
5. On Windows, use `build_windows.bat` or follow `docs/WINDOWS_BUILD.md`.

## Validation status for 0.36.0

- 473 automated tests passed.
- 46 subtests passed.
- Source archive contains 137 files; its contents were compared byte-for-byte with the working source tree.
- The Windows executable has **not** yet been built or validated on a physical Windows machine.
- Physical-device service workflows still require testing with supported hardware and vendor tools.

## Important integration notes

- The project does not include copied proprietary source code or assets from Leaf Flasher or third-party service products.
- Octoplus, Chimera and UnlockTool are represented as external provider launchers / catalogue entries; no undocumented vendor API is claimed.
- FRP / account / activation protections are handled only through owner-authorized or official manufacturer / enterprise processes. The app does not claim to bypass protected account locks.
- Optional external tools must be installed and configured separately where their licences require it.

## Repository layout

The full source tree, tests, documentation, build scripts and CI workflow are included in the source archive. Extract it to browse the complete project.
