# ACID FLASH: repository reconciliation audit

**Audit date:** 2026-12-25  
**Repository:** [waldwmar/ACID-FLASH](https://github.com/waldwmar/ACID-FLASH)  
**Branch reviewed:** `main`  
**Reviewed main commit:** `c57fe778dd5f52bd492a85ba3a5678730ebccbf3`

## Executive result

The project history and the GitHub repository are not synchronized. GitHub's README advertises 0.47.0, while the actual checked-in application tree is incomplete. A later source-publishing workflow targets 0.48.0, but its delivery branch has no source chunks and no release has been published.

The most recent complete ACID FLASH source archive that could be recovered from the project file storage in this audit is 0.26.0. It is a real application snapshot and passed its local verification here. It must not be relabelled as 0.47.0 or used to erase later work. The later 0.47.0 archive and the 0.27.0–0.36.0 archive files named in the historical inventory were not available to inspect.

## 1. Evidence reviewed

- The latest GitHub `main` tree, repository files, recent commit history, delivery branch, workflows and Actions run list.
- The 0.26.0 source ZIP recovered from project storage.
- The source checksum stored beside that ZIP.
- The prior project conversation and the attached research document, *Hloubkový průzkum přiložených nástrojů pro ACID FLASH*.
- Current official GitHub Actions documentation and current action releases.

## 2. Source archive verification

Recovered archive:

- File: `ACID-Flash-v0.26.0-source.zip`
- Size: 265,538 bytes
- SHA-256: `76c04fe618228e547749f138630efeb4337387bbce84a59f8d3b4f5eafa4225f`
- ZIP check: passed
- Entries: 106 files
- Application code: 35 files under `src/core`, plus `src/ui/app.py`
- Tests: 35 test files
- Python compilation: passed
- Unit tests: **332 passed, 0 failed**

The tests were executed against the extracted archive in the analysis environment. They were not run on Windows hardware and do not prove physical-device compatibility or a successful Windows installer build.

## 3. Comparison with GitHub `main`

The checked-in tree contained 46 paths in total and 35 paths under `ACID-Flash/`. The application source is substantially incomplete:

| Area | GitHub main | Recovered 0.26.0 archive |
|---|---|---|
| UI | `main.py` imports `src.ui.app`, but that module is missing | Tkinter UI present |
| Core | `app_logging.py` and `device_control.py` plus package markers | 35 core modules |
| Tests | Six small test files; several import absent modules | 35 test files, 332 passing tests |
| ADB/Fastboot | Documents and partial device-control code | ADB file management, wireless ADB, diagnostics, Fastboot diagnostics and confirmed service operations |
| APK/data | Design documents | APK Manager, split/XAPK/APKS workflows, backup, encrypted vault and restore |
| Firmware | Documentation and partial scaffold | Firmware/ROM inspection, IMG analysis, sparse conversion and payload extraction |
| USB/Windows | USB diagnostic documentation | PnP and driver-management implementation |
| iOS | Diagnostic/service documents | libimobiledevice-based diagnostic and service modules |

Specific current-main defects:

1. `ACID-Flash/main.py` imports `src.ui.app`, which is absent from the GitHub tree.
2. `tests/test_command_reference.py`, `test_device_health.py` and `test_dial_codes.py` import core modules not present in the current source tree.
3. `ACID-Flash/src/__init__.py` declares version `0.36.0`, while the README advertises `0.47.0`.
4. `ACID-Flash/installer/ACIDFlash.iss` also declares `0.36.0`.
5. The Windows workflow's artifact name still says `0.41.0`.
6. The current Windows workflow uses `actions/checkout@v4`, `setup-python@v5` and `upload-artifact@v4`, whereas the current release-metadata test expects v7 action references.
7. The Windows workflow uses `hashFiles(...)` in the job-level `if`. GitHub's official context-availability table lists `hashFiles` for step-level contexts, not `jobs.<job_id>.if`. The job-level check must be removed or moved to a step after checkout.
8. Recent Actions run records show repeated failures; the latest observed run is `51692882851` on 2026-12-25. This audit did not establish a successful Windows build or installer artifact.

## 4. 0.47.0 and 0.48.0 status

### 0.47.0

The current README reports a complete 0.47.0 source archive with 199 files, 2,048,000 uncompressed bytes and SHA-256 `08e13d0f7879a57f9117678dd3ebb7e2b015b80324df0b566ad0aeb1af8fd397`. That archive was not available in the accessible project file inventory or the repository tree during this audit, so the claimed hash could not be independently checked.

The Root Platform Manager documentation and Android root/recovery research are present in GitHub, but the implementation source for that later module is not present in the checked-in application tree. Treat it as design/research until the matching code and tests are recovered.

### 0.48.0

The branch `upload/0.48.0` exists. Its recursive tree has no `chunks/0.48.0/` directory and no `part-*.b64` files, although `.github/workflows/publish-source-0.48.0.yml` requires them. The repository has no published GitHub Releases. Therefore the 0.48.0 publisher currently has no input archive to process.

## 5. Reconciled feature map

The prior 0.9.x project plan and the attached tool research proposed APK management, ADB sideload, firmware/ROM analysis, backups, diagnostics, USB drivers, BusyBox/root-provider information, iOS backup inspection and Windows packaging.

The recovered 0.26.0 code shows that many of those concepts became real implementation by 0.26.0: APK installation and package inspection, file manager, shared-data backup and encrypted vault, device diagnostics, OTA payload extraction, firmware/ROM/IMG tools, Windows USB/driver management, and iOS diagnostic/service modules.

The newer Root Platform Manager (Magisk/KernelSU/APatch), Termux signature checking, TWRP device-tree validation and Fastbootd/dynamic-partition work appear in later repository documentation/research, not in the recovered 0.26.0 source. Their implementation status remains unverified.

## 6. Corrections made in this reconciliation branch

- README and download instructions now separate verified source from version claims that cannot be checked.
- The archive inventory now distinguishes available ZIPs from filenames remembered in the older inventory.
- A permanent audit record was added.
- The Windows build workflow no longer evaluates `hashFiles` at job level, uses current v7 actions, has explicit source preflight, and runs on application/build file changes rather than documentation-only changes.
- The workflow's artifact name no longer embeds the obsolete 0.41.0 label.

No firmware was flashed, no Android device was modified, no user data was changed, and no old source snapshot was relabelled or substituted for a newer release.

## 7. Required next source-recovery step

Recover the complete 0.47.0 source archive (or the previously referenced complete 0.36.0 package) and validate its SHA-256 before replacing any application files. Keep 0.26.0 as a known-good historical baseline. Reconcile the newer source against that baseline, then:

1. Restore the complete source tree without deleting newer documentation or version history.
2. Reconcile `src/__version__`, README, installer metadata, changelog, workflow names and release archive version.
3. Run compilation and the full unit suite.
4. Run Windows x64 PyInstaller and Inno Setup builds.
5. Verify the generated EXE/installer, SHA-256 manifest and a fresh GitHub Actions run.
6. Only then publish the next version as a complete release.

Until that source archive is recovered, the repository must not claim that 0.47.0 or 0.48.0 is a published, buildable release.
