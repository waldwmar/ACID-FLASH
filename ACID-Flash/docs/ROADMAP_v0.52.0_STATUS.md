# ACID FLASH v0.52.0 development status — 2026-12-25

## Baseline and preservation

Version 0.52.0 is a development continuation of the validated 0.51.0 source. The 0.51.0 baseline included 257 files and SHA-256 `c222e8de1d2a2a667f9c2038078232c1691145f1c1c63c88aa38cfed5ca83894`. The prior feature set remains in the source tree; no previous version or project is merged into another repository.

## Completed scope

| Feature | Implementation | Evidence / limits |
|---|---|---|
| Batterystats battery trends | JSON snapshots, raw-data SHA-256, same-serial/time validation, adjacent interval rates, chart and CSV export | Percentage points only; not mAh, capacity or physical power measurements |
| Perfetto profile library | UI Lag, CPU Scheduler and Graphics presets; live device category query and filtering | Device-specific atrace categories; unsupported categories skipped |
| Bugreport ANR timeline | `am_anr` and `ANR in` anchors, PID/reason/time extraction, duplicate merge, PID stack match | Heuristic evidence only; no root-cause inference |
| ADB mDNS health | server metadata, mDNS check, discovered service types/counts | Read-only; no automatic restart/pair/connect/reconnect |
| CLI capability audit | Bounded local version/help probes across eight tool families | No installation, update, connected-device action or service execution |

## Source snapshot and verification

- Source ZIP: `ACID-Flash-v0.52.0-local-development-source.zip`.
- Source tree: 270 files; 2,497,257 uncompressed bytes before ZIP compression. Cache directories and compiled Python files are excluded.
- SHA-256 is recorded in the adjacent `.sha256` sidecar and the external source manifest.
- ZIP integrity test: passed.
- `python -m compileall -q src tests` — passed.
- `python -m pytest -q` — 850 passed, 96 subtests passed.
- `python -m unittest discover -s tests -q` — 850 tests passed.
- The source ZIP was extracted into a clean directory and the complete pytest, unittest and compile checks passed again.
- Xvfb GUI smoke opened Device Intelligence, Firmware Lab, USB Lab, Service Token Center, Správa zařízení, Logcat & Bugreport, Android SDK & Emulátor, Bootloader & Root and Přehled. Perfetto, Battery Trends and CLI audit widgets were present in their lazy-created pages, including in the clean extraction.

## Remaining external verification

- No physical Android device is attached in this build environment. Verify category lists, bugreport shapes and mDNS service results against different Android/OEM releases.
- No Windows build was run here. The Windows GitHub Actions workflow must complete successfully before any EXE/installer is called a validated Windows build.
- No GitHub source push or release is included in this local development bundle.

## Official implementation references

- [Android Debug Bridge](https://developer.android.com/tools/adb)
- [Android dumpsys](https://developer.android.com/tools/dumpsys)
- [AOSP: Read bug reports](https://source.android.com/docs/core/tests/debug/read-bug-reports)
- [Android Perfetto](https://developer.android.com/tools/perfetto)
- [Perfetto CLI](https://perfetto.dev/docs/reference/perfetto-cli)
- [Perfetto external trace formats](https://perfetto.dev/docs/getting-started/other-formats)
