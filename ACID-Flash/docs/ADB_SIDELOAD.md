# ADB Sideload

ACID FLASH 0.7.0 adds a guarded Recovery ADB Sideload workflow.

## Workflow

1. Boot the target phone into its recovery environment.
2. Select **Apply update from ADB** (wording depends on the recovery).
3. Connect USB and refresh the device list. The app only offers devices identified as `Recovery ADB` with state `device` or `sideload`.
4. Select a ZIP and run the local archive inspection.
5. Confirm the target serial, package name and size in the warning dialog.
6. ACID FLASH invokes the fixed command `adb -s SERIAL sideload PACKAGE.zip` without a shell.
7. Check the recovery screen for the final installation result. A successful ADB process exit is not proof that the recovery accepted and installed the package.

## What the ZIP inspection does

- Checks ZIP central directory readability, extension and non-empty size.
- Rejects encrypted entries, excessive entry counts and ambiguous multiple `payload.bin` members.
- Requires a known OTA/Recovery marker: `payload.bin`, Android OTA metadata, or a recovery installer script/binary.
- Reads only small, known Android metadata entries for basic OTA hints.
- Does not extract arbitrary archive paths or unpack the package to disk.

## Limitations

- It does not cryptographically verify the package signature.
- It does not prove model, region, build, bootloader, firmware-base or anti-rollback compatibility.
- It does not parse the full installer logic.
- It cannot guarantee the result reported by the recovery UI.
- The user must verify the exact device variant and package requirements before confirming the transfer.
- The operation can modify the device system. Never disconnect USB or power off during an active transfer/install.
