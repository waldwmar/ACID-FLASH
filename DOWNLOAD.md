# ACID FLASH downloads

## Complete source 0.46.0

[Open GitHub Releases](https://github.com/waldwmar/ACID-FLASH/releases)

Archive integrity verified locally: 196 files; 2,008,275 uncompressed bytes.

SHA-256: `6eb51eb43daa27c7e0be3ed6a8989ab95e15353c1ed3b1e53ef1889b0b42ea68`

The full source archive has not yet been uploaded to GitHub. The current repository snapshot is not the complete 0.46.0 project.

To publish it, put `ACID-Flash-v0.46.0-source.zip` beside `PUBLISH-ACID-FLASH.ps1` on Windows, install Git for Windows and GitHub CLI, then run:

```powershell
gh auth login
powershell -ExecutionPolicy Bypass -File .\PUBLISH-ACID-FLASH.ps1
```

The script pushes the full source tree and archive to `main` and creates the `v0.46.0` source release. It does not force-push.

## Windows installer

Not yet published. Check the [Windows build workflow](https://github.com/waldwmar/ACID-FLASH/actions/workflows/windows-build.yml) after source synchronization.

[Download current committed GitHub snapshot](https://github.com/waldwmar/ACID-FLASH/archive/refs/heads/main.zip) (not the complete 0.46.0 application).