# ACID FLASH 0.55.0 — complete main-tree source package report

## Source reconciliation

The complete source package was rebuilt from the 0.55.0 local source archive plus the 13 additional files already present in GitHub main but absent from that archive. The additional files include the service-core foundation, its tests, and two historical recovery/reconciliation documents.

- Source files in resulting archive: **290**
- Transient cache and compiled files: excluded
- Source ZIP size: **767,242 bytes**
- Source ZIP SHA-256: `69501e3bcd0c63e249df8d55011ee1148e06c5a4a637723f919accc9503f9841`
- ZIP CRC: passed
- Per-file manifest: `ACID-FLASH-v0.55.0-MAIN-COMPLETE-MANIFEST.csv`

All 13 restored files were checked against their GitHub blob SHA-1 values before packaging; all 13 matched exactly.

## Validation on clean extraction

- `python -m compileall -q src tests`: passed
- `python -m pytest -q`: **876 passed, 96 subtests passed**
- `python -m unittest discover -s tests -q`: **876 passed**
- ZIP integrity: passed
- SHA-256 sidecar: generated and verified

## Bundle

- Bundle: `ACID-FLASH-v0.55.0-MAIN-COMPLETE-BUNDLE.zip`
- Bundle size: **764,663 bytes**
- Bundle SHA-256: `24099c5fc3a6f78e35cd4a12d954d13ab5c71e743a2e8dfdcc98676bada88706`
- Bundle ZIP CRC: passed

## Not performed

- No physical Android/iOS device was connected.
- No real-device flash, erase, wipe, reset, restore, or account operation was performed.
- No Windows EXE or Inno Setup installer was built.
- GitHub Release asset publication is still pending because the Actions job failed before runner allocation and the connected GitHub integration does not expose a binary release-asset upload operation.
