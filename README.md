# ACID FLASH

ACID FLASH is a Windows Android device-service, firmware, diagnostics, backup and app-deployment toolkit, with a separately scoped iOS service workspace.

> **Repository status, 2026-12-25:** the newest source archive currently recorded in the project Library is **0.46.0**. Its ZIP is 575,583 bytes and its adjacent SHA-256 sidecar records `6eb51eb43daa27c7e0be3ed6a8989ab95e15353c1ed3b1e53ef1889b0b42ea68`. The archive bytes could not be materialized into the current build workspace, so the hash has not yet been independently checked against the ZIP. The previously claimed 0.47.0 archive is not available in the accessible project files, and 0.48.0 has no uploaded source chunks or release. Do not downgrade the project to 0.26.0.

## Source version status

| Version | Evidence | Status |
|---|---|---|
| **0.46.0** | Source ZIP in project Library, 575,583 bytes; sidecar SHA-256 `6eb51eb43daa27c7e0be3ed6a8989ab95e15353c1ed3b1e53ef1889b0b42ea68` | **Newest available source archive.** Awaiting raw-byte recovery and independent ZIP/hash/test verification. |
| 0.47.0 | Earlier workspace note reported a 199-file archive and SHA-256 `08e13d0f7879a57f9117678dd3ebb7e2b015b80324df0b566ad0aeb1af8fd397` | Not found in accessible project files or GitHub tree. Treat as unverified, not as the current source. |
| 0.48.0 | Delivery branch and checksum-based publisher workflow exist | No source chunk payload in the branch and no published release. Not a complete release. |
| 0.26.0 | Earlier source ZIP, 106 files, SHA-256 `76c04fe618228e547749f138630efeb4337387bbce84a59f8d3b4f5eafa4225f`; 332 tests passed | Historical baseline only. **Not the development target.** |

See [source archive inventory](SOURCE_ARCHIVES.md) and [repository reconciliation audit](ACID-Flash/docs/REPOSITORY_RECONCILIATION_2026-12-25_CS.md).

## Current GitHub tree

The current `main` branch is still not a complete application snapshot:

- `ACID-Flash/main.py` imports `src.ui.app`, but `ACID-Flash/src/ui/app.py` is absent.
- The current `src/core` folder has only a small subset of modules imported by the committed tests.
- `ACID-Flash/src/__init__.py` and the installer metadata still declare `0.36.0`.
- Root Platform Manager and Android root/recovery documents describe later design and research; their presence does not prove that the matching application code is implemented.

This is a repository/source synchronization problem, not a reason to roll back to 0.26.0. Restore the newest source archive (0.46.0) first, inspect it, and reconcile it with the newer documentation and project history without deleting later work.

## Downloads and build

- [GitHub Releases](https://github.com/waldwmar/ACID-FLASH/releases)
- [Windows build workflow](https://github.com/waldwmar/ACID-FLASH/actions/workflows/windows-build.yml)
- [Browse committed source](https://github.com/waldwmar/ACID-FLASH/tree/main/ACID-Flash)
- [Download current repository snapshot](https://github.com/waldwmar/ACID-FLASH/archive/refs/heads/main.zip). This is only the committed snapshot, not the complete 0.46.0 source archive.

No verified Windows installer or source release is currently published. The Windows workflow checks for a complete application entry point before attempting a build.

## Next required recovery action

The 0.46.0 ZIP is present in project Library metadata, but the file service did not authorize a raw-byte materialization during this pass. The archive must be re-uploaded into the active conversation or otherwise made available as raw bytes before it can be extracted, compared, tested and safely synchronized to GitHub. Do not substitute 0.26.0.

## Roadmap

Preserve and verify the latest implementation of ADB/Fastboot, firmware and OTA tools, APK and backup management, diagnostics, Root Platform Manager, Magisk/KernelSU/APatch integration, TWRP/device-tree workflows, and Windows packaging. Keep Android account protection and enterprise management controls intact; use device-changing functions only on devices you own or are authorized to service.
