# Bootloader & Root workflow

## Bootloader unlock

The wizard reads manufacturer, model, build, OEM-unlock capability, Verified Boot state and slot data. For supported generic Fastboot devices it can move the selected authorized ADB serial into Fastboot, wait for that same serial, inspect `get_unlock_ability` and send the documented standard / legacy unlock request. The device must accept the request on its own screen. Unlocking normally erases user data.

Samsung Download Mode, Xiaomi / Redmi / POCO Mi Unlock, Huawei / Honor and any other OEM-specific process are not treated as generic Fastboot devices. The app directs the operator to the vendor procedure instead of sending a command that the device does not support. No FRP or activation protection is bypassed.

## Magisk root workflow

1. Inspect the connected Android build and exact build fingerprint.
2. Select the stock `boot.img` or `init_boot.img` from the exact same firmware build.
3. Install and launch the selected Magisk APK on the device. Package ID is checked, but the APK signature is not cryptographically verified by this module; obtain Magisk from its official release source.
4. Copy the stock image to the device and patch it inside Magisk.
5. Pull the patched image back to the PC and verify its SHA-256.
6. Reboot to Fastboot and discover the available `boot`, `init_boot`, `vendor_boot` and `recovery` partitions for the selected serial.
7. Before flashing, ACID FLASH confirms the bootloader reports unlocked, the selected partition exists with a non-zero reported capacity, and the patched image does not exceed that capacity. The exact serial, partition and image digest are included in the operation result.

Android versions >= 13 are not enough to determine the correct target by themselves. OEM partition layout, Magisk Ramdisk status and the exact firmware image remain authoritative. `init_boot` is a candidate, not an automatic universal target.

## Limitations

- A bootloader locked by the OEM or account policy cannot be unlocked by software that ignores the OEM's eligibility process.
- Some manufacturers require account binding, waiting periods, online unlock approval or a vendor-specific computer tool.
- Rooting can trip device integrity checks, disable OTA updates, reduce security and brick a device when the wrong image is used.
- A successful Fastboot flash is not proof that Android boots successfully or that Magisk root is active. Verify root after reboot using the Magisk app and a local `su` check.
