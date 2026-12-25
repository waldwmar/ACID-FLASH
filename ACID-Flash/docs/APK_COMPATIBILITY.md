# APK compatibility and signing preflight

The Android SDK & Emulator workspace includes a read-only preflight for a selected APK and a selected, authorized ADB device. It uses Android SDK Build-Tools `aapt dump badging` to read package metadata and `apksigner verify --verbose --print-certs` to check the APK signature and expose signer certificate SHA-256 digests.

The device profile is collected from Android system properties and `pm list features`. The preflight compares:

- APK `minSdkVersion` against the device API level;
- APK `maxSdkVersion`, when declared;
- packaged native ABIs against the device ABI list;
- required `uses-feature` declarations against features reported by Package Manager;
- old target SDK levels as a compatibility warning;
- APK signing verification and signer fingerprints.

A missing `aapt` or `apksigner` is reported with guidance to install Android SDK Build-Tools. If signature verification cannot be run, the app clearly states that it was not verified.

## Limits

- Manifest output and device feature exposure vary by Android / OEM version.
- Some uses-feature declarations, dynamic requirements, Play services, licensing, account state, server-side checks, split dependencies and OEM frameworks cannot be fully validated offline.
- A valid signature does not establish developer trust or safety. It establishes that the APK passes Android's signing verification.
- A green preflight is not a guarantee of successful installation or correct runtime behaviour. Test on a real device or emulator.
