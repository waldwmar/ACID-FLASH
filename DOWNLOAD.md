# ACID FLASH downloads

## Complete source 0.47.0

[Open GitHub Releases](https://github.com/waldwmar/ACID-FLASH/releases)

Source archive integrity verified locally: 199 files; 2,048,000 uncompressed bytes.

SHA-256: `08e13d0f7879a57f9117678dd3ebb7e2b015b80324df0b566ad0aeb1af8fd397`

The complete source archive has not yet been attached to a GitHub Release. The current repository snapshot is not the complete 0.47.0 application.

To publish it, put `ACID-Flash-v0.47.0-source.zip` beside `PUBLISH-ACID-FLASH.ps1` on Windows, install Git for Windows and GitHub CLI, then run:

```powershell
gh auth login
powershell -ExecutionPolicy Bypass -File .\PUBLISH-ACID-FLASH.ps1
```

The script pushes the full source tree and archive to `main` and creates the `v0.47.0` source release.

## Windows installer

Not yet published. Check the [Windows build workflow](https://github.com/waldwmar/ACID-FLASH/actions/workflows/windows-build.yml) after source synchronization.

[Download current committed GitHub snapshot](https://github.com/waldwmar/ACID-FLASH/archive/refs/heads/main.zip) (not the complete 0.47.0 application).