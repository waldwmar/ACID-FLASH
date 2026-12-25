# Android screen mirroring and control

ACID FLASH integrates the official **scrcpy** desktop process. It mirrors and controls an Android device over USB or TCP/IP, using the existing ADB device list. The scrcpy tool supports display, computer keyboard/mouse control, optional audio forwarding, recording, virtual displays and other advanced modes.

## Install scrcpy

1. Open the official repository: <https://github.com/Genymobile/scrcpy>.
2. Download a Windows release from that repository only.
3. Extract the archive and select `scrcpy.exe` in ACID FLASH.
4. Use **Ověřit verzi** to confirm that the executable can run.

Never download a same-named executable from third-party download sites. ACID FLASH does not silently download or bundle scrcpy.

## Connect a device

- USB: enable USB debugging, connect the phone and approve the computer's RSA authorization prompt.
- Wi-Fi: pair and connect through **Správa zařízení → Bezdrátové ADB** first. Both devices must be on the same local network; the ADB serial will normally be an IP address with a port.
- In **Zrcadlení a ovládání**, select the exact ADB serial before launching.

## Options

- Maximum size: 320–8192 pixels (longest side).
- Maximum frame rate: 5–240 FPS.
- Video bitrate: e.g. 4M, 8M, 16M.
- Codec: H.264, H.265 or AV1. Actual codec support depends on the device and scrcpy build.
- Audio: audio forwarding is supported by scrcpy on Android 11+.
- Turn display off: turns off the physical phone display while the scrcpy session runs.
- Recording: saves the session as MP4, MKV or M4A.

Higher resolution, bitrate and FPS require more bandwidth, GPU and CPU capacity. Start with 1280 px, 30 FPS and 4M for slower hardware or wireless connections.

## Process handling

ACID FLASH starts scrcpy with an argument list (no shell interpolation) and passes the selected serial explicitly. It records the child process handle and the **Ukončit vlastní relaci** button only terminates that child. It does not kill other scrcpy processes, disconnect ADB, or change Android settings.

The selected executable path is stored in the user's ACID FLASH settings. The screen-off and recording choices apply only to the launched session.

## Troubleshooting

- If the phone is not listed, refresh ADB devices, approve USB debugging, and check the ADB state is `device`.
- If a wireless phone is not listed, reconnect it through Wireless ADB.
- On some Xiaomi builds, keyboard/mouse input may require the separate **USB debugging (Security settings)** developer option.
- If video is slow, lower max size, FPS and bitrate, or switch between H.264/H.265 depending on device support.
- Audio forwarding requires Android 11 or later and suitable device/build support.
- No root access is required by scrcpy, but Android USB debugging authorization is required for normal ADB operation.

## References

- Official project and releases: <https://github.com/Genymobile/scrcpy>
- The project's documentation and supported command options are maintained in that repository.
