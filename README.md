# ACID FLASH

**ACID FLASH 0.46.0** is a Windows Android device-service, firmware and app-deployment toolkit.

## Downloads

- [GitHub Releases](https://github.com/waldwmar/ACID-FLASH/releases)
- [Windows build workflow](https://github.com/waldwmar/ACID-FLASH/actions/workflows/windows-build.yml)
- [Browse committed source](https://github.com/waldwmar/ACID-FLASH/tree/main/ACID-Flash)

**Synchronization status:** The complete 0.46.0 source archive is validated locally (196 files; 2,008,275 uncompressed bytes; SHA-256 `6eb51eb43daa27c7e0be3ed6a8989ab95e15353c1ed3b1e53ef1889b0b42ea68`). It has not yet been pushed to this repository. The files currently on `main` are not the complete 0.46.0 application.

## Publish the complete source

Place `ACID-Flash-v0.46.0-source.zip` beside `PUBLISH-ACID-FLASH.ps1` on a Windows computer with Git for Windows and GitHub CLI installed. Authenticate with `gh auth login`, then run:

```powershell
powershell -ExecutionPolicy Bypass -File .\PUBLISH-ACID-FLASH.ps1
```

The script validates the ZIP, replaces `ACID-Flash/` with the full source tree, copies the archive and SHA-256 file into `downloads/`, commits and pushes to `main`, and creates the `v0.46.0` source release. It does not force-push. The push triggers the Windows build workflow.

## What's new in 0.46.0

- Magisk/MagiskSU module management and Zygisk Next compatibility inspection.
- TWRP manifest analysis and recovery build-script generation.
- Termux and plugin inspection, package setup plans and APK signing-certificate compatibility checks.
- AIDL stability/HAL audit and GBL package compatibility inspection.
- Czech guides for Magisk, TWRP, Termux, bootloader workflows and Android platform topics.

## Windows installer

No verified Windows installer is currently published. It will be produced only after the complete source is pushed and the Windows Actions workflow successfully tests and packages the application.

Use device-changing operations only on devices you own or are authorized to service. Android still enforces account protection, OEM restrictions, bootloader policy, application signatures and device-management policies.