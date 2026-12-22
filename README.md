# ACID FLASH

**ACID FLASH** is a Windows-based Android/iOS service, firmware and device-management toolkit.

## Current source snapshot

- **Version:** 0.36.0
- **Source tree:** included in the complete source package linked from the associated ChatGPT conversation.
- **Historical archives:** the package includes all versioned source ZIP/TAR.XZ archives and available SHA-256 files found in the working directory.
- **Build:** Windows x64 packaging workflow is included in the source tree. The Windows executable is not considered built until the Windows workflow completes and its artifact is verified.

## Import the complete source into this repository

1. Download and extract `ACID-FLASH-COMPLETE-GITHUB-PACKAGE.zip`.
2. Install Git for Windows and authenticate to GitHub.
3. Open PowerShell in the extracted `ACID-FLASH-GITHUB-PACKAGE` folder.
4. Run:

```powershell
powershell -ExecutionPolicy Bypass -File .\IMPORT-TO-GITHUB.ps1
```

The script clones this repository, copies the clean source tree and all available historical source archives/checksums, then commits and pushes them to `main`. It does not force-push.

## Package layout

- `project/` - clean ACID FLASH 0.36.0 source tree, including UI, core modules, tests, docs, installer and CI workflow.
- `source-archives/` - versioned source ZIP/TAR.XZ archives and SHA-256 files.
- `IMPORT-TO-GITHUB.ps1` - Windows PowerShell import helper.

## Validation

The 0.36.0 source archive was checked for ZIP integrity and its SHA-256 checksum was verified. The Windows executable has not yet been built or validated on a physical Windows machine. Hardware-specific workflows still require device testing.

## Safety and authorization

Use device-management and service operations only on devices you own or are authorized to service. Account-protection and FRP controls must be handled through legitimate owner-verification and manufacturer-supported procedures. The project does not claim to bypass protected account locks.
