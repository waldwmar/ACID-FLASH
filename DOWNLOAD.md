# ACID FLASH downloads

## Current release status

There is currently **no verified public Windows installer or source release** in GitHub Releases.

The current [main-branch ZIP](https://github.com/waldwmar/ACID-FLASH/archive/refs/heads/main.zip) is only a snapshot of the committed repository. It is not a complete application because the current tree is missing `ACID-Flash/src/ui/app.py` and several core modules.

## Newest source archive recorded in project storage: 0.46.0

- File: `ACID-Flash-v0.46.0-source.zip`
- Size: 575,583 bytes
- SHA-256 recorded in adjacent sidecar: `6eb51eb43daa27c7e0be3ed6a8989ab95e15353c1ed3b1e53ef1889b0b42ea68`
- Location: project Library, `/ACID FLASH/`
- Status: archive exists in Library metadata, but raw bytes could not be materialized into the active build workspace during the 2026-12-25 recovery pass. Its SHA-256 has therefore not been independently recomputed, and its tests have not yet been run.

This is the newest available source version. It is the only version to use as the source-recovery target. Do not replace it with 0.26.0.

## 0.47.0 and 0.48.0

A previous README mentioned a 0.47.0 source archive and checksum, but no matching ZIP is available in the accessible project file inventory or current GitHub tree. Treat that claim as unverified.

The 0.48.0 upload branch has no `chunks/0.48.0/part-*.b64` payload, and no 0.48.0 release exists.

## Historical baseline

The 0.26.0 archive was previously extracted and tested (332 tests passed). Keep it only as a historical comparison point. It is not the current development target.

## Windows installer

Not published. The [Windows build workflow](https://github.com/waldwmar/ACID-FLASH/actions/workflows/windows-build.yml) can only produce an installer after the complete 0.46.0 source tree is restored and its preflight, compilation, tests, PyInstaller and Inno Setup steps pass.
