# Service Operations 0.55.0

## Supported operations

- Fastboot image flash through Flash Engine and Flash Queue, with image hash, target, slot and device checks.
- Fastboot `-w` for userdata/cache reset, after connected-device and unlocked-bootloader checks and exact confirmation.
- `adb shell pm clear` for one explicitly named package on an authorized ADB device.
- Fastboot erase for the allowlisted partitions `cache`, `userdata`, `metadata`, `misc`, `vendor_boot`, `boot`, and `recovery`; FRP-related and other protected targets are blocked.
- ADB reboot to system, recovery, or bootloader.
- Opening Android's native account/sync settings. The owner performs sign-in, removal, and verification in Android; ACID FLASH does not extract or manipulate account credentials.
- Existing iOS erase/restore through the supported idevicerestore workflow.

## Operational constraints

Flash, erase, wipe, reset and restore are real device operations and can permanently remove data or make a device unbootable. Verify model, variant, region, current mode, partition map, image provenance and backup before execution. The UI requires explicit confirmation. No FRP, Activation Lock, MDM/Knox, finance-lock or account-verification bypass is provided.

Fastboot erase availability varies by bootloader and device. A command accepted by Fastboot is not proof that the partition choice is appropriate for the device.
