# ACID FLASH

**ACID FLASH** is a Windows-based Android/iOS service, firmware and device-management toolkit.

## ⬇️ Download

| Package | Download |
|---|---|
| **GitHub source snapshot** | [Download ZIP](https://github.com/waldwmar/ACID-FLASH/archive/refs/heads/main.zip) |
| **All releases and installers** | [Open Releases](https://github.com/waldwmar/ACID-FLASH/releases) |
| **Source code and documentation** | [Browse ACID-Flash](https://github.com/waldwmar/ACID-FLASH/tree/main/ACID-Flash) |

**Windows installer status:** No ACID FLASH EXE installer has been published yet. The ZIP link above downloads the files currently committed to this repository; it is a source snapshot, not an installer. A Windows installer will appear in Releases only after a Windows build completes and the installer has been verified.

## Current source snapshot

- **Target version:** 0.36.0
- **Application:** Python desktop app with a Tkinter UI.
- **Windows target:** Windows 10/11 x64, Python 3.12 for local source builds.
- **Build configuration:** see [Windows build instructions](https://github.com/waldwmar/ACID-FLASH/blob/main/ACID-Flash/docs/WINDOWS_BUILD.md).

## Build from source

1. Download the [GitHub source snapshot](https://github.com/waldwmar/ACID-FLASH/archive/refs/heads/main.zip).
2. Extract the ZIP.
3. Install 64-bit Python 3.12.
4. Open the ACID-Flash folder in PowerShell.
5. Run:

    py -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    python main.py

For a packaged Windows application, run build_windows.bat on Windows. The installer requires Inno Setup 6. See [docs/WINDOWS_BUILD.md](https://github.com/waldwmar/ACID-FLASH/blob/main/ACID-Flash/docs/WINDOWS_BUILD.md).

## Current GitHub contents

The repository currently contains the README, import helpers, selected application files, tests and documentation. The full 137-file 0.36.0 source archive is validated locally but has not yet been committed as a downloadable GitHub asset. The source ZIP link above therefore refers to the current repository snapshot, not the complete archive.

## Safety and authorization

Use device-management and service operations only on devices you own or are explicitly authorized to service. Account-protection and FRP controls must be handled through legitimate owner-verification and manufacturer-supported procedures. ACID FLASH does not claim to bypass protected account locks.