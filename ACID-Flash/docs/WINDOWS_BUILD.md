# Windows x64 build

## Local build

1. Install 64-bit Python 3.12 and add the Python launcher (`py`) to PATH.
2. Install Inno Setup 6 if you also want the Setup executable.
3. Run `build_windows.bat` from the project directory.
4. The portable application is created in `dist/ACID-Flash/`.
5. The optional installer is created in `dist/`.

The script creates a local `.venv`, installs `requirements.txt` and PyInstaller, compiles the source, runs the test suite, then creates the portable build. It never needs a connected Android device to build the desktop application.

## GitHub Actions

The workflow at `.github/workflows/windows-build.yml` runs on a GitHub-hosted Windows runner when the project under `ACID-Flash/` is pushed to the `main` branch, or when manually dispatched. It runs compile checks and unit tests before packaging. The portable build, installer, and SHA-256 manifest are uploaded as a workflow artifact.

## Limitations

A successful Windows build only proves that the desktop package was produced. It does not replace testing ADB, Recovery Sideload, MTP, USB drivers, Fastboot, or firmware compatibility on physical Android devices. Flash Engine write operations are implemented with explicit confirmation and host-side revalidation, but still require tests on physical devices before this build can be called production-ready.
