# Batterystats Battery Trends (v0.52.0)

## Purpose

Battery Trends stores multiple read-only Android Batterystats checkin captures and compares the reported battery percentage over time. It does not estimate battery health, physical capacity, charge current, power draw in mAh, or remaining runtime.

## Capture and storage

1. Select one authorized ADB device.
2. Open **Správa zařízení → Perfetto & baterie → Batterystats** and capture the `checkin` report.
3. Choose **Uložit časovaný snímek JSON**. Each snapshot stores the device serial, UTC capture timestamp, the reported level, raw checkin text and SHA-256 of that raw text.
4. Snapshot creation uses exclusive file creation. Existing files are not overwritten.

The analyzer reads the `lv` Battery Level checkin row. In the current format the row uses the `lv` record and contains start/current battery levels; the final numeric value is used as the current percentage. Older exporter layouts with a direct `lv` key are also tolerated. Unrelated records are ignored.

## Trend and export

Choose **Vyhodnotit trend ze snímků…** and select at least two JSON snapshots from the same serial. The analyzer verifies the schema, internal SHA-256 and consistency between the stored level and the raw checkin row. It sorts captures by timestamp and calculates:

- net change in percentage points;
- percentage-point change between adjacent captures;
- elapsed hours and average percentage points per hour.

The graph and CSV contain recorded battery levels and timestamps. Charging can produce a positive change. System-clock changes, sampling gaps, rounding and OEM reporting differences can distort the trend. The result is not a controlled battery test.

## Privacy

Raw checkin output may include app package names, UID records and other diagnostic information. Store and share snapshot files accordingly. No data is sent automatically.

## Technical basis

Android documents `adb shell dumpsys batterystats --checkin` as a machine-friendly output and describes the `lv` Battery Level record fields. See [Android dumpsys](https://developer.android.com/tools/dumpsys).
