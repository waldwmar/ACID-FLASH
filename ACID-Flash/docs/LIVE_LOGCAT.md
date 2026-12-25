# Live Android Logcat

ACID FLASH 0.48.0 adds a live Logcat monitor to **Logcat & Bugreport**. It is designed for support and troubleshooting sessions where a short `logcat -d` snapshot is not enough.

## Start a session

1. Connect the phone and authorize this computer in the Android USB debugging prompt.
2. Open **Logcat & Bugreport** and select the target ADB device.
3. Set the minimum priority (Verbose, Debug, Info, Warning, Error or Fatal).
4. Optionally enter a tag substring and/or message substring. Both are case-insensitive local filters.
5. Choose **Spustit živý Logcat**. Use **Zastavit sledování** to end the session.

Only the selected serial is passed to ADB. The monitor invokes ADB without `shell=True`; user filter text is never included in the process command. The priority is validated against the six supported Android Logcat levels.

## Buffer and lifecycle

The UI polls a bounded queue with a maximum of 5,000 lines. If the device emits output faster than the UI can render it, the oldest queued lines are discarded and the UI displays how many were skipped. The visible text widget is also capped at approximately 5,000 lines. This prevents a long-running session from growing memory without limit.

The ADB process is terminated when the operator presses Stop, leaves the Logcat page or closes ACID FLASH. A normal one-time Logcat snapshot now runs in the background task worker as well, so a slow device response does not freeze the application window.

## Offline crash analysis

Choose **Analyzovat chyby v Logcat** to review the current visible buffer or one-time snapshot. The analyzer recognizes common Java `FATAL EXCEPTION`, ANR, native crash / fatal signal, system watchdog, `OutOfMemoryError` and permission-denial patterns. For Java crashes it attempts to associate the process name and a small set of following AndroidRuntime stack-evidence lines. The report includes timestamps, PID, tag and the matched evidence.

This is heuristic pattern matching, not a complete Android crash parser or a diagnosis engine. A log without recognized patterns may still contain a fault. The analyzer refuses input above 2 MB or 20,000 lines. The raw log remains available in the main window and can be saved separately.

## Privacy

Logcat can include phone numbers, account identifiers, package names, notification content, network details and application debug messages. Treat logs as potentially sensitive. Inspect and redact them before sending them to another person. This monitor does not upload logs or persist them automatically; use **Uložit výstup jako TXT** only when a local copy is required.

## Limitations

- ADB authorization is still required; this feature does not bypass the Android debugging prompt.
- Some production builds suppress or redact log messages.
- Vendor tags and application logs may not follow a consistent format, so tag/message filters use case-insensitive substring matching.
- The monitor was validated with automated process/UI tests. A physical-device and native Windows check remains pending.


Součástí diagnostického panelu je také offline **porovnání dvou Bugreport ZIPů před / po**. Podrobnosti jsou v `BUGREPORT_INSPECTOR.md`.
