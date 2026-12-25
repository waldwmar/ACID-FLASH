# ACID FLASH downloads

## Current release status

There is currently **no verified public Windows installer or source release** in GitHub Releases.

The current [main-branch ZIP](https://github.com/waldwmar/ACID-FLASH/archive/refs/heads/main.zip) is only a snapshot of the committed repository. It is not a complete, buildable application because the current tree is missing `ACID-Flash/src/ui/app.py` and several core modules.

## Latest complete source archive currently recovered

The latest complete source ZIP presently accessible in project storage is:

- `ACID-Flash-v0.26.0-source.zip`
- Size: 265,538 bytes
- SHA-256: `76c04fe618228e547749f138630efeb4337387bbce84a59f8d3b4f5eafa4225f`
- Contents: 106 files, including 35 core modules, a Tkinter UI and 35 test files
- Verification: Python compilation succeeded; all 332 unit tests passed

This archive is a verified historical baseline, not the latest planned version. It has not yet been published as a GitHub download.

## 0.47.0 and 0.48.0

Earlier workspace notes report a 0.47.0 archive and checksum, but the archive itself is not present in the current repository or accessible project file inventory. Its previous checksum cannot be independently checked from the available files.

The 0.48.0 publishing workflow expects Base64 chunks under `upload/0.48.0/chunks/0.48.0/`. That directory is currently absent, and no 0.48.0 release exists.

## Windows installer

Not published. The [Windows build workflow](https://github.com/waldwmar/ACID-FLASH/actions/workflows/windows-build.yml) will build only after a complete source tree is restored and its preflight, compile, tests, PyInstaller and Inno Setup steps pass.
