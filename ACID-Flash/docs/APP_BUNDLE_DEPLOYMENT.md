# Android App Bundle deployment

ACID FLASH can build and install a device-targeted APK set from a standard `.aab` file by using Google's `bundletool` command-line tool.

## Requirements

- An online, authorized Android device or emulator in ADB.
- A compatible Java runtime.
- The official `bundletool-all.jar` release selected in the UI.
- A valid AAB containing `BundleConfig.pb` and `base/manifest/AndroidManifest.xml`.

## Workflow

1. Select the target ADB device.
2. Select the `.aab` file and `bundletool-all.jar`.
3. Choose an output `.apks` destination. Existing output files are not overwritten without confirmation.
4. Review the signing notice and confirm the operation.
5. ACID FLASH invokes `bundletool build-apks --connected-device --device-id=SERIAL --adb=...`, validates the resulting APK set and installs it using `bundletool install-apks` for the same serial.

When no signing keystore is supplied, bundletool uses a debug key for the APK set. This is suitable for testing; an APK set signed with a different key generally cannot update an app already installed with another signing key. Production release updates must use the original app signing key. ACID FLASH does not request, store or place passwords directly in command arguments.

## Limits

- This workflow is for local testing / deployment. It does not publish to Google Play.
- Bundletool decides which split APKs match the connected device. The device's Package Manager remains responsible for installation acceptance.
- The workflow does not uninstall an existing app or erase its data to work around a signature conflict.
