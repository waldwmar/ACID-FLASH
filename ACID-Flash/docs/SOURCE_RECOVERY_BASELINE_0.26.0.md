# ACID FLASH source recovery: verified 0.26.0 baseline

**Recovery date:** 2026-12-25  
**Repository:** `waldwmar/ACID-FLASH`  
**Target branch for future source restoration:** `main`

## Result

The latest complete source archive available for direct inspection during this recovery pass is `ACID-Flash-v0.26.0-source.zip`. Its integrity and test suite were re-verified.

- Archive size: **265,538 bytes**
- ZIP entries: **106**
- SHA-256: `76c04fe618228e547749f138630efeb4337387bbce84a59f8d3b4f5eafa4225f`
- Python source files: 72
- Core source files: 35 under `src/core`
- UI source files: 2 under `src/ui`
- Test files: 35
- `python -m compileall -q ACID-Flash`: passed
- `python -m unittest discover -s ACID-Flash/tests -v`: **332 passed, 0 failed**

The tests were executed in a Linux Python 3.13 environment. They do not prove Windows packaging or physical-device compatibility.

## Source coverage in the recovered baseline

The archive contains a complete Tkinter UI and working source modules for:

- ADB file management, wireless ADB, device access and diagnostics
- APK, XAPK and APKS installation and package inspection
- Device backup, encrypted data and restore workflows
- Fastboot access and diagnostics
- Firmware library, flash planning, ROM/IMG inspection, sparse conversion and OTA payload extraction
- Windows driver management and USB diagnostics
- iOS/iPadOS backup inspection, diagnostics and service tools
- Settings, process monitoring, network diagnostics and device compatibility

## What remains newer on GitHub

The current repository includes later documentation and research that are not in the 0.26.0 archive, including:

- `docs/ROOT_PROVIDER_MANAGER.md`
- `docs/ANDROID_ROOT_RECOVERY_TERMUX_RESEARCH_CS.md`
- The newer repository reconciliation report
- Later design notes and the repaired Windows build workflow

These files must remain intact during source restoration. The 0.26.0 source is a known-good historical baseline, not a replacement for the later project roadmap.

## Important limitation

The complete 0.47.0 source archive is still unavailable in the accessible project files and current GitHub tree. The 0.48.0 upload branch still has no source chunks. Therefore this report does not claim that 0.47.0 or 0.48.0 has been recovered.

The 0.26.0 ZIP has been packaged separately as a recovery bundle for download, but its binary archive has **not** been committed to GitHub by this change. The connected GitHub file-writing interface can create text files and Git blobs, but does not expose a binary release-asset upload operation. Do not mark the archive as published on GitHub until it is actually uploaded and its checksum is verified there.

## Next implementation steps

1. Recover the exact 0.47.0 ZIP or another complete later source snapshot.
2. Compare its file manifest and SHA-256 with this 0.26.0 baseline.
3. Preserve later GitHub documentation and the repaired CI workflow.
4. Restore the complete application tree on a dedicated branch, without relabelling 0.26.0 as a later version.
5. Align package version, installer metadata, README and release notes.
6. Run the full tests and a Windows x64 PyInstaller/Inno Setup build.
7. Publish only after CI and release asset checks pass.
