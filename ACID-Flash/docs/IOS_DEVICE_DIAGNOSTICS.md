# iPhone / iPad USB diagnostics

This optional workspace uses the external command-line utilities from
libimobiledevice and libirecovery. The app does not bundle these tools. Set the
folder containing `idevice_id`, `ideviceinfo` and `irecovery` in Settings → iOS
Tools, or make the executables available on PATH.

## Normal iOS / iPadOS mode

`idevice_id -l` lists USB-connected device UDIDs. For a selected valid UDID,
ACID FLASH requests only a fixed set of `ideviceinfo -u UDID -k KEY` values: name,
class, product type, OS version, build, model identifiers and ActivationState.
If the device asks whether to trust the computer, approve it on the device.
Some values may be unavailable on certain iOS versions or when the device is
locked / not paired. The displayed UDID is shortened.

## Recovery / DFU

`irecovery -q` queries the connected iBoot / Recovery interface. The report
keeps only MODE, PRODUCT, MODEL, NAME and SRTG fields. ECID, IMEI, nonce values
and other unique identifiers are deliberately filtered out. The module does
not use `irecovery` shell mode, does not send iBoot commands or payloads and
does not enter or leave Recovery / DFU.

The workspace does not bypass Activation Lock, Apple Account, passcode, MDM or
other device protections. ActivationState, when exposed, is informational only.

The commands used are documented by the upstream projects:
- `idevice_id` lists connected devices and supports `-l` for USB UDIDs.
- `ideviceinfo` supports a device selector (`-u`) and one-key query (`-k`).
- `irecovery` supports `-q` to query device information and mode.
