# ACID FLASH downloads

## Complete source

[Open GitHub Releases](https://github.com/waldwmar/ACID-FLASH/releases)

The 0.40.0 source archive is validated locally (155 files; SHA-256 `aa2351db1de13b3e03c30b391e19a0f44039e79b0e73b2e1ca44b30ef79fdaf7`) but has not yet been uploaded as a GitHub Release asset.

To publish it, put `ACID-Flash-v0.40.0-source.zip` beside `PUBLISH-ACID-FLASH.ps1` and run the script on Windows after installing Git for Windows and GitHub CLI:

```powershell
gh auth login
powershell -ExecutionPolicy Bypass -File .\PUBLISH-ACID-FLASH.ps1
```

The script copies the full source tree and archive into the repository, pushes to `main`, and creates the versioned source release.

## Windows installer

The installer is not available until the [Windows build workflow](https://github.com/waldwmar/ACID-FLASH/actions/workflows/windows-build.yml) succeeds. Do not treat a source ZIP as a Windows installer.

## Current repository snapshot

[Download the current committed GitHub snapshot](https://github.com/waldwmar/ACID-FLASH/archive/refs/heads/main.zip). This is not yet the complete ACID FLASH 0.40.0 application.