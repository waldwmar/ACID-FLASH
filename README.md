# ACID FLASH

ACID FLASH is a Windows Android device-service, firmware, diagnostics, backup and app-deployment toolkit, with a separately scoped iOS service workspace.

> **Repository status, 2026-12-25:** the current `main` branch is not a complete, buildable release. Version `0.47.0` is the latest version claimed by the previous workspace notes, but its complete source archive is not present in this repository. Do not treat the current GitHub snapshot as the 0.47.0 application.

## Verified source history

| Snapshot | Evidence | Status |
|---|---|---|
| 0.26.0 | Source ZIP, 106 files, SHA-256 `76c04fe618228e547749f138630efeb4337387bbce84a59f8d3b4f5eafa4225f`; Python compilation succeeded and all 332 unit tests passed in the recovered archive | Latest complete source archive currently accessible in project storage. Not yet committed to this repository. |
| 0.47.0 | Earlier workspace README reports 199 files, 2,048,000 uncompressed bytes and SHA-256 `08e13d0f7879a57f9117678dd3ebb7e2b015b80324df0b566ad0aeb1af8fd397` | Archive is not present in the current GitHub tree or accessible project file inventory, so the hash and package cannot be re-verified here. |
| 0.48.0 | A delivery branch and a checksum-based publish workflow exist | The branch currently has no `chunks/0.48.0/part-*.b64` payload and GitHub Releases contains no published release. No 0.48.0 release is available. |

See [the repository reconciliation audit](ACID-Flash/docs/REPOSITORY_RECONCILIATION_2026-12-25_CS.md) and [the source archive inventory](SOURCE_ARCHIVES.md).

## Current source state

The current `main` tree contains documentation and a partial application scaffold. In particular:

- `ACID-Flash/main.py` imports `src.ui.app`, but `ACID-Flash/src/ui/app.py` is absent.
- The current `src/core` folder has only the logging and device-control modules; several modules imported by the committed tests are absent.
- The installer metadata still says `0.36.0`, while the README has been referring to `0.47.0`.
- The Root Platform Manager and Android root/recovery documents describe later design and research. Their presence does not prove that the corresponding application code is implemented.

The recovered 0.26.0 archive contains a substantially fuller application: 35 core Python modules, a Tkinter UI, 35 test files and 332 passing tests. It covers Android ADB/Fastboot workflows, APK and file management, diagnostics, backup/encryption, firmware/ROM/IMG/payload tools, Windows USB/driver operations, and iOS diagnostics/service workflows. This is a verified historical source baseline, not evidence that the later 0.47.0 roadmap is implemented.

## Downloads and build

- [GitHub Releases](https://github.com/waldwmar/ACID-FLASH/releases)
- [Windows build workflow](https://github.com/waldwmar/ACID-FLASH/actions/workflows/windows-build.yml)
- [Browse committed source](https://github.com/waldwmar/ACID-FLASH/tree/main/ACID-Flash)
- [Download current repository snapshot](https://github.com/waldwmar/ACID-FLASH/archive/refs/heads/main.zip). This is only the committed snapshot, not a complete app release.

No verified Windows installer is currently published. The Windows workflow now checks for the missing application entry point explicitly and is limited to code/build changes, so documentation-only commits will not generate misleading build failures. A successful Windows CI run is still required before publishing an installer.

## Roadmap and safety

The Root Platform Manager, extended root-provider support (Magisk/KernelSU/APatch), TWRP device-tree validation and additional Fastbootd/dynamic-partition work remain subject to source recovery and implementation verification. Keep Android account protection and enterprise management controls intact; use device-changing functions only on devices you own or are authorized to service. Root modules and firmware writes can make a device unbootable.
