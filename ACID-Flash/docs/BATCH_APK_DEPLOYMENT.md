# Batch APK deployment

ACID FLASH can deploy one APK file or one validated base-plus-split APK set to multiple selected Android devices in one operator action.

## Workflow

1. Connect the phones and authorize USB debugging on each phone. Recovery and Fastboot targets are not eligible.
2. In **APK Manager → Hromadná instalace na více telefonů**, refresh the device list and select the target serials. The UI accepts up to 16 devices.
3. Choose an APK or a split set (base APK and its split APK files).
4. Review the exact device serials and installation options in the confirmation dialog.
5. ACID FLASH validates the APK / split manifests and checks `adb -s SERIAL get-state` for every selected target before it starts any installation.
6. The app installs sequentially, explicitly targeting each serial with `adb -s SERIAL`. The result panel records success or failure for each device.

## Safety and compatibility

- The first preflight prevents the batch from starting when any selected device is already offline or unauthorized. A cable can still disconnect after preflight; that device is reported as failed while the rest continue.
- Android Package Manager validates the APK signature, package version, SDK requirements, split completeness and platform policy on each target. ACID FLASH does not bypass signing or device policy.
- The existing `-r`, `-d`, `-g`, and `-t` options are operator-controlled and shown before installation. `-d` allows an attempted downgrade, `-g` asks Package Manager to grant declared runtime permissions where Android allows it, and `-t` permits test-only APKs.
- Batch deployment is sequential rather than parallel to reduce shared USB bandwidth contention and produce a deterministic per-device report.
- A successful ADB installation result confirms Package Manager accepted the package; it does not prove that the app behaves correctly on that device. Use the APK smoke-test workflow for a separate launch check.
- Up to 16 devices is an application-level operational limit, not a limit imposed by ADB.

## Command model

Each target uses the documented ADB serial selector (`adb -s SERIAL ...`). Split sets use `adb install-multiple` through the same serial-scoped path. See the [official ADB documentation](https://developer.android.com/tools/adb) for target selection and package installation behavior.
