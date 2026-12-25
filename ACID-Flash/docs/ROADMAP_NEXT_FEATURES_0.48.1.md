# Roadmap follow-up — status after ACID FLASH 0.49.0

Date: 25 December 2026

The feature candidates proposed after 0.48.1 have now been implemented locally in the 0.49.0 development line. This document is retained as historical decision context; it is no longer a list of unimplemented work.

| Feature candidate | 0.49.0 implementation | Current limitation |
|---|---|---|
| Live Device Watch | `src/core/adb_device_watch.py`; GUI tab in ADB server workspace | Requires a running local ADB server and a working `track-devices` stream. |
| Perfetto Recorder | `src/core/perfetto_recorder.py`; `.pftrace` local export | Device/kernel/permission support varies; physical hardware testing is still needed. |
| Batterystats History | `src/core/battery_stats.py`; `--checkin` and `--charged` capture/export | Raw records are platform-specific estimates; no destructive `--reset` control. |
| QR Wireless Pairing | `ADBConnectionManager.start_qr_pairing()` | Windows-only interactive console; requires Platform-Tools 37.0.3+. |
| Advanced Bugreport Analyzer | Extended `BugreportInspector` findings with capped evidence | Heuristic findings, not confirmed causes; OEM formats vary. |

See [Android diagnostics integration notes for 0.49.0](ANDROID_DIAGNOSTICS_0.49.0.md) for behavior, limits, verification boundaries and official sources.

## Next research candidates, not yet implemented

1. Battery report trend charts based on multiple checkin captures and timestamp-aware comparison.
2. An opt-in Perfetto profile library for repeatable `UI lag`, `CPU scheduler` and `graphics` sessions, after verifying supported categories against target Android versions.
3. Structured ANR timeline extraction and per-process stack association in Bugreport Inspector.
4. ADB mDNS health and reconnect status panel with explicit user-controlled actions.
5. Optional Android CLI detection and capability comparison, without duplicating existing ADB, APK Manager or scrcpy functions.

## Official references

- Android Debug Bridge: <https://developer.android.com/tools/adb>
- SDK Platform-Tools release notes: <https://developer.android.com/tools/releases/platform-tools>
- Android `dumpsys`: <https://developer.android.com/tools/dumpsys>
- Batterystats / Battery Historian: <https://developer.android.com/topic/performance/power/setup-battery-historian>
- Perfetto for Android: <https://developer.android.com/tools/perfetto>
- AOSP reading bug reports: <https://source.android.com/docs/core/tests/debug/read-bug-reports>
