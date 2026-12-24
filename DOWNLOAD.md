# ACID FLASH downloads

## Complete source 0.41.0

[GitHub Releases](https://github.com/waldwmar/ACID-FLASH/releases)

Archive integrity verified locally: 159 files; 1,653,661 uncompressed bytes.

SHA-256: `50779b7dc1d1a0936284b61206acba55121b813c37548027a886a770960c3ee3`

The full source archive has not yet been uploaded to GitHub. The current repository snapshot is not the complete 0.41.0 project.

To publish it, put `ACID-Flash-v0.41.0-source.zip` beside `PUBLISH-ACID-FLASH.ps1` on Windows, install Git for Windows and GitHub CLI, then run:

```powershell
gh auth login
powershell -ExecutionPolicy Bypass -File .\PUBLISH-ACID-FLASH.ps1
```

The script pushes the full source tree and archive to `main` and creates the `v0.41.0` source release.

## Windows installer

Not yet published. Check the [Windows build workflow](https://github.com/waldwmar/ACID-FLASH/actions/workflows/windows-build.yml) after source synchronization.

[Download current committed GitHub snapshot](https://github.com/waldwmar/ACID-FLASH/archive/refs/heads/main.zip) (not the complete 0.41.0 application).