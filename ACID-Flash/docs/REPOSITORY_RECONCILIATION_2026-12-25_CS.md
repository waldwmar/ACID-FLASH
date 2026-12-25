# ACID FLASH: repository reconciliation and latest-source recovery audit

**Audit date:** 2026-12-25  
**Repository:** [waldwmar/ACID-FLASH](https://github.com/waldwmar/ACID-FLASH)  
**Main branch reviewed:** current `main`

## Executive result

The GitHub repository is not synchronized with the newest source archive recorded in project storage. The newest available archive is **0.46.0**, not 0.26.0. The 0.46.0 ZIP is listed in the project Library with a size of 575,583 bytes. Its adjacent checksum file records SHA-256 `6eb51eb43daa27c7e0be3ed6a8989ab95e15353c1ed3b1e53ef1889b0b42ea68`.

The file service did not authorize raw-byte materialization of the 0.46.0 ZIP into the active workspace. Therefore the sidecar hash has not been independently recomputed and the ZIP has not been extracted or tested. **The project must recover 0.46.0, not roll back to 0.26.0.** The 0.26.0 archive is retained only as historical comparison evidence.

The earlier 0.47.0 claim is unverified because its matching ZIP was not found. The 0.48.0 upload branch contains no source chunks and no published release.

## 1. Evidence reviewed

- Current GitHub `main` tree, repository files, recent commit history, delivery branch, workflow and Actions records.
- Project Library inventory of ACID FLASH source archives and sidecar checksum files.
- 0.46.0 archive metadata and its adjacent SHA-256 sidecar.
- 0.26.0 source ZIP, which was previously extracted and tested.
- Prior ACID FLASH project overview and attached tool research.

## 2. Source archive status

### 0.46.0: newest available source

- File: `ACID-Flash-v0.46.0-source.zip`
- Library path: `/ACID FLASH/ACID-Flash-v0.46.0-source.zip`
- Size: 575,583 bytes
- Sidecar SHA-256: `6eb51eb43daa27c7e0be3ed6a8989ab95e15353c1ed3b1e53ef1889b0b42ea68`
- Raw-byte access: denied by the current file service
- ZIP integrity and actual hash: pending
- Source inspection and unit tests: pending

This is the only correct source-recovery target. Re-upload this exact ZIP into the active conversation or make its raw bytes available, then verify the SHA-256 before extraction.

### 0.47.0: unverified

Earlier project notes report a 0.47.0 source archive with SHA-256 `08e13d0f7879a57f9117678dd3ebb7e2b015b80324df0b566ad0aeb1af8fd397`, 199 files and 2,048,000 uncompressed bytes. No matching 0.47.0 ZIP was found in the accessible project Library inventory or GitHub tree. Do not assume the previous checksum or file count is valid.

### 0.48.0: incomplete

The `upload/0.48.0` branch exists, but its tree has no `chunks/0.48.0/part-*.b64` payload. GitHub Releases has no published release. The version is not available as a complete source release.

### 0.26.0: historical only

The 0.26.0 archive was previously verified: 265,538 bytes, 106 ZIP entries, SHA-256 `76c04fe618228e547749f138630efeb4337387bbce84a59f8d3b4f5eafa4225f`, successful Python compilation and 332 passing unit tests. It is a historical comparison baseline only, not the current development target.

## 3. Current GitHub source defects

The current `main` branch contains documentation and a partial application scaffold:

1. `ACID-Flash/main.py` imports `src.ui.app`, but `ACID-Flash/src/ui/app.py` is absent.
2. The current `src/core` folder has only a small subset of the modules imported by committed tests.
3. `ACID-Flash/src/__init__.py` declares `0.36.0`.
4. `ACID-Flash/installer/ACIDFlash.iss` declares `0.36.0`.
5. Earlier README and workflow metadata used inconsistent release numbers.
6. No verified Windows installer or GitHub source release is published.

The previous reconciliation changed documentation, Windows CI and source-publishing checks. Those changes do not restore the missing 0.46.0 application source.

## 4. Preservation requirements

The 0.46.0 source must be restored without deleting later project work. In particular preserve:

- Root Platform Manager design and implementation if present in 0.46.0 or later work.
- Magisk, KernelSU and APatch integration.
- ADB/Fastboot, firmware, OTA, APK, backup and diagnostics modules.
- TWRP/device-tree and Fastbootd/dynamic-partition work.
- Windows build and installer configuration.
- Existing documentation, research, changelog and Git history.

Do not overwrite the application folder until the archive has been extracted to a staging directory and compared file-by-file against the current GitHub tree.

## 5. Required next steps

1. Obtain raw bytes of the exact 0.46.0 ZIP.
2. Recompute SHA-256 and compare it to the sidecar value above.
3. Validate ZIP integrity and reject unsafe archive paths.
4. Inventory files and inspect the source tree, version metadata and changelog.
5. Run compilation and all tests from the 0.46.0 archive.
6. Compare the archive with current GitHub and merge the source while preserving later documentation and features.
7. Align application, installer, README, changelog and release metadata to the actual verified version.
8. Run Windows x64 CI, PyInstaller and Inno Setup; verify EXE, installer and SHA-256 manifest.
9. Publish only after all checks pass.

No older source snapshot was relabelled as 0.46.0. No Android device was modified and no firmware was flashed during this audit.
