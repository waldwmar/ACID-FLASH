# Local CLI Capability Audit (v0.52.0)

## Scope

The audit checks locally configured or discoverable executables for:

- ADB;
- Fastboot;
- Android CLI;
- `sdkmanager`;
- Android Emulator;
- scrcpy;
- `idevicerestore`;
- `payload-dumper-go`.

For each found executable, ACID FLASH invokes only the configured version and help argument arrays. Each probe has an eight-second timeout, output is capped at 64 KiB, and no shell is used except the Windows command processor needed to invoke a configured `.bat` or `.cmd` wrapper. Missing optional tools are listed without error.

Recognized capabilities are only labels found in the tool's help output. This is a conservative documentation probe, not proof that a command works on a connected device, that the tool supports a particular model, or that a feature is licensed.

## Safety and limits

The audit does not install/update software, access devices, unlock bootloaders, flash firmware, erase data, or invoke a listed service command. It does not download tools or alter PATH/settings. A version/help probe can still vary by tool release; an unsupported help flag is reported as a partial probe failure.

## Use

Open **Android SDK & Emulátor → Audit verzí a schopností CLI nástrojů**. Configure tool paths in the existing settings when automatic discovery cannot find an executable.
