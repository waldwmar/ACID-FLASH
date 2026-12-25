# ACID FLASH

ACID FLASH is a Windows Android device-service toolkit for ADB/Fastboot, firmware workflows, diagnostics, driver management, backup, app deployment and Android root-platform administration.

## Current development state — 2026-12-25

The newest **locally validated development candidate is 0.47.2 reconstructed**. It contains 205 source files and is based on the verified 0.46.0 source plus the documented Root Platform Manager reconstruction in 0.47.1 and the USB diagnostics responsiveness fix in 0.47.2.

This is a reconstructed development candidate, **not** a byte-for-byte recovery of the unavailable original 0.47.0 archive and not yet a GitHub release.

| Candidate | Evidence | Status |
|---|---|---|
| **0.47.2 reconstructed** | 205 files; SHA-256 `3bc8c9aedcfd8d652986e6c579a22178ce075af92be1fd5b919cb88f0d3760a1`; 689 tests and 76 subtests passed | Locally validated; awaiting restoration to this repository |
| 0.47.1 reconstructed | Verified 0.46.0 base plus the documented Root Platform Manager implementation | Previous reconstruction stage |
| 0.46.0 | Verified complete source archive | Source baseline |
| 0.47.0 original | Historical metadata exists, but the original ZIP is unavailable | Not represented as recovered |
| 0.48.0 | Incomplete upload branch; no verified complete source archive | Not a complete release |

### 0.47.2 changes

- Moves the Windows Plug-and-Play USB query off the Tkinter UI thread into the existing background worker.
- Shows a loading state, renders results after completion and reports query errors without changing driver or device state.
- Adds six GUI regression tests for asynchronous scheduling, busy-worker handling, successful result rendering and scan failure handling.

## GitHub synchronization status

The current `main` branch is still an incomplete application snapshot. In particular, `ACID-Flash/src/ui/app.py` is missing, and some committed application metadata still reflects an older version. The complete 0.47.2 source tree has **not** yet been uploaded here.

The Windows workflow validates the required source paths before building. No Windows EXE or Inno Setup installer is claimed until the full source is restored and the Windows Actions run succeeds.

## Verified local artifacts

- Source archive: `ACID-Flash-v0.47.2-reconstructed-source.zip`
- Source archive SHA-256: `3bc8c9aedcfd8d652986e6c579a22178ce075af92be1fd5b919cb88f0d3760a1`
- Windows restore kit: `ACID-FLASH-WINDOWS-RESTORE-KIT-v0.47.2.zip`
- Restore kit SHA-256: `14fe6c2d222f1494a44dccd6e7923f6ad042cceb9c62470dba0e2c05fe58b84a`
- Validation: `compileall`, `unittest` (689 tests), `pytest` (689 passed, 76 subtests passed) and an Xvfb UI smoke test.

The restore kit verifies the source hash and exact file set, creates a remote backup branch, runs tests in an isolated Python 3.12 environment, then pushes to `main` or opens a recovery pull request if direct push is blocked. It must be run on an authenticated Windows computer with Git, GitHub CLI and Python 3.12.

## Links

- [GitHub Releases](https://github.com/waldwmar/ACID-FLASH/releases)
- [Windows build workflow](https://github.com/waldwmar/ACID-FLASH/actions/workflows/windows-build.yml)
- [Browse committed source](https://github.com/waldwmar/ACID-FLASH/tree/main/ACID-Flash)
- [Repository reconciliation audit](ACID-Flash/docs/REPOSITORY_RECONCILIATION_2026-12-25_CS.md)

## Operational notes

Use device-changing operations only on devices you own or are authorized to service. Root modules run with high privileges on Android and can make a device unbootable. Android account protection and enterprise management controls are not bypassed.


## ACID FLASH 0.55.0 — local candidate and partial GitHub sync

The latest locally validated development candidate is **0.55.0**. Its local source archive SHA-256 is:

`e4f81acfe90041495ecbcefb4fc4ebd1028163b490c59bc0722021e18e029066`

The 0.55.0 service-operation documentation, source manifest, development report, checksum sidecar, `src/core/destructive_actions.py`, and `tests/test_destructive_actions.py` have been committed to this repository's `main` branch.

**Important:** this is a partial synchronization, not a complete source-tree upload. The complete 0.55.0 ZIP archive, full set of inherited source files, and full UI integration file have not been uploaded in this commit sequence. Do not treat this repository snapshot as a complete 0.55.0 build until the entire source archive is synchronized and CI passes. No physical device operation or Windows installer build is claimed here.
