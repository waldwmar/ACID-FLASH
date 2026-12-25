# Android diagnostics and live-device monitoring — ACID FLASH 0.49.0

Date: 25 December 2026  
Scope: local ADB workflows in ACID FLASH; no GitHub publication is implied.

## Live Device Watch

`ADBDeviceWatch` owns one `adb track-devices -l` process. It parses each complete snapshot into the device serial, connection state and `-l` metadata. The reader thread never updates Tk widgets directly: it places snapshots/errors into a queue and the Tk thread renders them through `after()`.

Supported states include `device`, `offline`, `unauthorized`, `bootloader`, `recovery`, `sideload`, `connecting`, `authorizing` and `no permissions`. Unknown simple state identifiers remain visible for forward compatibility. The monitor is explicitly started by the operator and stopped when requested or when ACID FLASH closes.

The watcher is a state monitor, not a reconnect loop. It does not start another ADB server or alter device authorization.

## Perfetto System Trace Recorder

`PerfettoRecorder` requires one explicitly selected authorized ADB serial. It validates:

- Duration: 1–300 seconds.
- Event categories: `sched`, `freq`, `gfx`, `view`, `am`, `wm`, `input`, `binder_driver`, `dalvik`, `power`, `camera`, `audio`, `memory`, `disk`, `idle`.
- Output suffix: `.pftrace`; target must not already exist.

The recorder checks whether `perfetto` is available on the device, starts a time-bounded trace, pulls it into a local temporary file, verifies non-empty output, creates the destination exclusively, computes SHA-256 and attempts to remove the remote temporary trace in a `finally` block. It does not upload traces to a web service. A trace can still contain sensitive process or activity metadata; review it before sharing.

The device's Android release, kernel and permissions determine which Perfetto data sources are available. An unavailable or denied source is reported by the device tool; ACID FLASH does not claim that every device supports every category.

## Batterystats History

`BatteryStatsManager` offers two read-only capture modes:

- `checkin`: `adb -s SERIAL shell dumpsys batterystats --checkin`, saved as CSV-like raw checkin output.
- `charged`: `adb -s SERIAL shell dumpsys batterystats --charged PACKAGE`, saved as a text report for one validated Android package name.

The parser counts known checkin record types but preserves the entire original output. These statistics are estimates and platform-specific records, not a laboratory measurement of physical current draw. The export path is exclusive and is never overwritten.

**Important:** Batterystats reset is intentionally not exposed. The official Android guide states that `dumpsys batterystats --reset` erases previously collected battery data. ACID FLASH must not destroy that history as part of routine diagnostics.

## QR Wireless Pairing

QR pairing is exposed only when the installed `adb version` is at least 37.0.3 and the application runs on Windows. The operation launches `adb pair --qr` in a separate console window. ACID FLASH does not read the QR content, capture pairing codes or store pairing secrets. The user scans the QR directly from Android's Wireless Debugging settings.

If the installed Platform-Tools are older or do not run on Windows, the application reports the requirement and leaves the existing manual pairing workflow available. Platform-Tools 37.0.4 was identified as Canary in the December 2026 release notes; the QR feature gate is 37.0.3, which introduced the command in November 2026.

## Advanced Bugreport Analyzer

The existing offline ZIP inspector now adds bounded heuristic findings for:

- ANR and unresponsive application markers.
- Deadlock and lock-wait markers.
- Low-memory and process-kill markers.
- Process lifecycle events.
- Power and wakelock markers.
- Thermal-state markers.
- Network connectivity service markers.
- Broadcast queue/history markers.

Each finding reports a count and at most three short evidence lines. The archive is inspected without extracting its members, and existing archive path, member-count and expanded-size restrictions remain in force.

These are **heuristics**, not root-cause diagnosis. Repeated log lines can inflate counts, OEM formats vary, and a missing pattern is not proof that the device is healthy. Evidence snippets are provided so an engineer can verify each observation against the original report.

## Test and verification boundaries

Automated tests cover command construction, serial/package/category validation, bounded parsing, subprocess lifecycle, remote cleanup attempts, local exclusive export and UI callback behavior. A Tkinter/Xvfb smoke test checks that the new tabs render in the test environment.

Automated test success does not prove that a particular Android device includes Perfetto, supports every trace category, reports every Batterystats record type, or permits QR pairing. A physical-device pass and a Windows packaging run remain separate release checks.

## Official references

- Android Debug Bridge: <https://developer.android.com/tools/adb>
- SDK Platform-Tools release notes: <https://developer.android.com/tools/releases/platform-tools>
- Android `dumpsys`: <https://developer.android.com/tools/dumpsys>
- Batterystats / Battery Historian: <https://developer.android.com/topic/performance/power/setup-battery-historian>
- Perfetto for Android: <https://developer.android.com/tools/perfetto>
- Perfetto command-line reference: <https://perfetto.dev/docs/reference/perfetto-cli>
- AOSP reading bug reports: <https://source.android.com/docs/core/tests/debug/read-bug-reports>
