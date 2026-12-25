# Perfetto Capture Profiles (v0.52.0)

## Available profiles

- **UI Lag / odezva rozhraní**: scheduler, CPU frequency, graphics, view, input, WindowManager and ActivityManager categories.
- **CPU Scheduler / vytížení procesoru**: scheduler, frequency, idle, power and binder-driver categories.
- **Graphics / vykreslování**: graphics, view, WindowManager, input, scheduler and frequency categories.

Profiles are opt-in. The operator chooses the profile and capture duration. Before capture, ACID FLASH runs `adb -s SERIAL shell atrace --list_categories`, intersects the reported categories with the application allowlist, and then filters the selected profile to those categories. Unsupported profile categories are shown as skipped. If no profile category is available, the built-in profile is not started.

The existing recorder keeps its time limit (1–300 seconds), target serial, local `.pftrace` output, SHA-256 and remote temporary-file cleanup. It does not upload traces.

## Limits

Available atrace categories vary by Android version and device. A recognized category does not guarantee every event source is populated. The profiles are presets for investigation, not a diagnosis or performance guarantee. A custom manual category selection remains available through the existing workflow.

## Technical basis

Android's Perfetto guide describes the command-line modes and supported data sources. The Perfetto CLI reference explains simple mode and the fact that available atrace categories depend on the Android version/device. See [Android Perfetto](https://developer.android.com/tools/perfetto) and [Perfetto CLI](https://perfetto.dev/docs/reference/perfetto-cli).
