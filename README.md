# ACID FLASH

**ACID FLASH 0.47.0** is a Windows Android device-service, firmware and app-deployment toolkit.

## Downloads

- [GitHub Releases](https://github.com/waldwmar/ACID-FLASH/releases)
- [Windows build workflow](https://github.com/waldwmar/ACID-FLASH/actions/workflows/windows-build.yml)
- [Browse committed source](https://github.com/waldwmar/ACID-FLASH/tree/main/ACID-Flash)

**Synchronization status:** The complete 0.47.0 source archive is validated locally (199 files, 2,048,000 uncompressed bytes; SHA-256 `08e13d0f7879a57f9117678dd3ebb7e2b015b80324df0b566ad0aeb1af8fd397`). The full archive and complete source tree have not yet been uploaded to this repository. The files currently on `main` are not the complete 0.47.0 application.

## Android platform research (Czech)

- [Magisk, KernelSU, APatch, TWRP, Termux, Fastbootd and dynamic partitions – research and implementation roadmap](ACID-Flash/docs/ANDROID_ROOT_RECOVERY_TERMUX_RESEARCH_CS.md)

## Version 0.47.0 – Root Platform Manager

Adds a unified module workspace for Magisk, KernelSU and APatch. It detects root provider CLIs, reads module metadata from `/data/adb/modules`, and offers provider-specific module installation, enable/disable, uninstall and undo operations. ZIP installs require explicit confirmation and a static module archive inspection. No reboot is triggered automatically.

See [`docs/ROOT_PROVIDER_MANAGER.md`](ACID-Flash/docs/ROOT_PROVIDER_MANAGER.md) in the source package for the Czech/English technical guide and provider command differences.

## Publish the complete source

Place `ACID-Flash-v0.47.0-source.zip` beside `PUBLISH-ACID-FLASH.ps1` on a Windows computer with Git for Windows and GitHub CLI installed. Authenticate with `gh auth login`, then run:

```powershell
powershell -ExecutionPolicy Bypass -File .\PUBLISH-ACID-FLASH.ps1
```

The script validates the ZIP, replaces `ACID-Flash/` with the full source tree, copies the archive and SHA-256 file into `downloads/`, commits and pushes to `main`, and creates the `v0.47.0` source release. It does not force-push. The push triggers the Windows build workflow.

## Windows installer

No verified Windows installer is currently published. It will be produced only after the full source is pushed and the Windows Actions workflow successfully tests and packages the application.

Use device-changing operations only on devices you own or are authorized to service. Root modules run with high privileges on the Android device and can make it unbootable. Android's account protection and OEM security controls are not bypassed.