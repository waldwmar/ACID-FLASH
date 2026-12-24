# ACID FLASH

**ACID FLASH 0.41.0** is a Windows Android device-service, firmware and application-deployment toolkit.

## Downloads

- [GitHub Releases](https://github.com/waldwmar/ACID-FLASH/releases)
- [Windows build workflow](https://github.com/waldwmar/ACID-FLASH/actions/workflows/windows-build.yml)
- [Browse committed source](https://github.com/waldwmar/ACID-FLASH/tree/main/ACID-Flash)

**Synchronization status:** The complete 0.41.0 source archive has been generated and checksum-verified locally (159 files, 1,653,661 uncompressed bytes; SHA-256 `50779b7dc1d1a0936284b61206acba55121b813c37548027a886a770960c3ee3`). The full source tree and archive have not yet been pushed to this repository. The files currently on `main` are not the complete 0.41.0 source.

## Publish the complete source

Place `ACID-Flash-v0.41.0-source.zip` beside `PUBLISH-ACID-FLASH.ps1` on a Windows computer with Git for Windows and GitHub CLI installed. Authenticate with `gh auth login`, then run:

```powershell
powershell -ExecutionPolicy Bypass -File .\PUBLISH-ACID-FLASH.ps1
```

The script validates the archive, replaces `ACID-Flash/` with the full source tree, copies the archive and checksum into `downloads/`, commits and pushes to `main`, and creates the `v0.41.0` source release. It does not force-push. The push triggers the Windows build workflow.

## What's in 0.41.0

- Android Debloater inspired by UAD-NG, with package catalogue classifications, dependency-aware selection and risk confirmations.
- Rootless per-user package uninstall, disable/enable and restore using Android Package Manager.
- Multi-user profile detection, package-state snapshots and CSV export.
- APK deployment, ADB/Fastboot utilities, firmware workflows and other existing modules.

## Windows installer

No verified Windows installer is published yet. It will be produced only after the full source is pushed and the Windows Actions workflow completes successfully.

Use device-changing operations only on devices you own or are authorized to service. Android account protection and OEM security controls are not bypassed.