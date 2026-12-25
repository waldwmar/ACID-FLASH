# Android SDK, Android Emulator and APK installation

ACID FLASH 0.37.0 adds a Windows-facing workspace for the official Android SDK and Android Emulator. The default SDK platform is Android 17 (API 37), the current stable major Android release, but the API level remains editable for compatibility testing. It runs APK files inside an Android virtual device (AVD); it does not convert an APK into a native Windows `.exe` or promise that every Android app can run on every Windows PC.

## SDK setup

1. Install Android Studio, or install Google's Android SDK Command-line Tools / Android CLI separately.
2. In **Android SDK & Emulátor**, select the SDK root (normally `%LOCALAPPDATA%\Android\Sdk`).
3. Check that the selected SDK contains the expected tools. ACID FLASH discovers `platform-tools/adb`, `platform-tools/fastboot`, `emulator/emulator`, `avdmanager` and either the modern `android` CLI or legacy `sdkmanager`.
4. The default API 37 selects Android 17. Use **Instalovat doporučenou sadu** to install `platform-tools`, `emulator`, the selected `platforms;android-N` package and `system-images;android-N;google_apis;x86_64` (or the selected Play Store/default image).
5. The app asks before package download and accepts SDK licence prompts only after the operator confirms the licence terms. Downloads may consume several gigabytes.

The modern Android CLI (`android sdk`) is preferred when installed. `sdkmanager` remains a compatibility fallback for existing Command-line Tools installations. The current Android CLI documentation marks its `android emulator` command as disabled on Windows, so ACID FLASH invokes Google's SDK `emulator.exe` directly on Windows instead of calling that disabled subcommand.

## Create and run an AVD

1. Make sure the selected Android API platform and matching system image are installed.
2. Enter an AVD name, select a hardware profile and choose **Vytvořit AVD**.
3. Select the new AVD and click **Spustit Android Emulator**.
4. ACID FLASH launches the emulator as a detached process and waits for ADB to report `sys.boot_completed=1` before reporting it ready.
5. **Cold boot** bypasses snapshot loading. **Vymazat data AVD** passes the emulator's wipe-data option and resets that virtual device's user data; it is opt-in and separately confirmed.
6. Select a running `emulator-NNNN` serial and use **Vypnout vybraný emulátor** to send `adb emu kill`. That control rejects physical-device serials.

The acceleration check runs the emulator's `-accel-check`. A successful check is not a guarantee of good performance. BIOS/UEFI virtualization, Windows Hypervisor Platform / WHPX or another supported hypervisor, a compatible graphics driver, free disk space and sufficient RAM are required for an acceptable experience. Google's published baseline for a good emulator experience is 16 GB RAM and 16 GB free disk space; devices with lower resources may run slowly or not run at all.

## Install and launch APKs

1. Connect the physical phone and enable USB debugging, then accept the on-device RSA trust prompt, or start an AVD.
2. Refresh ADB devices and select the target in the APK panel. The selected target must be in ADB state `device`; offline and unauthorized devices are rejected.
3. Select an `.apk` file and inspect it. The module checks ZIP integrity, the manifest and SHA-256 and shows the package ID.
4. Confirm **Instalovat / aktualizovat APK**. When **Použít Android CLI (delta instalace)** is selected and the official Android CLI is available, ACID FLASH invokes `android install` with the exact selected `--device` serial and the APK path. The Android CLI can use incremental delta deployment. If Android CLI is not installed, ACID FLASH reports the fallback and uses serial-scoped `adb install`. Test-only APKs use ADB so the `-t` flag is preserved.
5. Use **Spustit aplikaci** to launch the inspected / installed package through Android's launcher category using ADB.

The existing APK Manager continues to support split APK sets, XAPK and bundletool `.apks` archives. Use those workflows when the application is distributed as split packages rather than one standalone base APK.

## Compatibility limits

- APK is an Android application package, not a Windows program. The Android Emulator runs an Android OS image inside a virtual device.
- An APK can still fail because its `minSdk`, ABI/native libraries, Play Services dependencies, DRM, hardware features, region, account state or device-integrity checks do not match the selected AVD.
- Google Play services are not included in every system image. Choose a Google Play system image when the app specifically needs Play Store / Play Services, and verify that the selected image is available for the API / host architecture.
- ARM-only apps may not run on an x86_64 image unless the emulator image/runtime can translate their native code. A matching ARM64 system image may be required, and is slower on many x86 Windows hosts.
- Emulator behaviour is not identical to a physical device. USB, NFC, telephony, biometrics, camera, sensor and hardware-backed security capabilities may be missing or simulated.
- Installation on a real phone still depends on Android's package/signature/version/ABI policy and on the phone's USB debugging authorization.
- Android Emulator compatibility cannot be guaranteed without testing the user's actual Windows PC, CPU virtualization setting, GPU driver, SDK image, APK and phone.

## Official references

- [Android Studio and SDK downloads](https://developer.android.com/studio)
- [Android command-line tools](https://developer.android.com/tools)
- [Android CLI overview](https://developer.android.com/tools/agents/android-cli)
- [Android CLI SDK command](https://developer.android.com/tools/agents/android-cli/commands/sdk)
- [Android CLI `install`](https://developer.android.com/tools/agents/android-cli/commands/install)
- [Android CLI `run`](https://developer.android.com/tools/agents/android-cli/commands/run)
- [Android Emulator](https://developer.android.com/studio/run/emulator)
- [Start the emulator from the command line](https://developer.android.com/studio/run/emulator-commandline)
- [Emulator hardware acceleration](https://developer.android.com/studio/run/emulator-acceleration)
- [Android 17 API level 37](https://developer.android.com/about/versions/17/behavior-changes-all)
