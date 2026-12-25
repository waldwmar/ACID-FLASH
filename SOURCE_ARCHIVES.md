# ACID FLASH source archive inventory

This inventory is based on the ZIP files present in project storage on 2026-12-25. It distinguishes available local artifacts from published GitHub Releases.

## Available source versions

| Version | Source ZIP | Notes |
|---|---|---|
| 0.32.0 | Yes | Historical source |
| 0.40.0 | Yes | Historical source |
| 0.41.0 | Yes | Historical source |
| 0.45.0 | Yes | Two byte-identical copies |
| 0.46.0 | Yes | Multiple byte-identical copies; recovery bundle also available |
| 0.47.0 | **No** | No matching verified ZIP found |
| 0.47.1 | Yes | Reconstructed source; label as reconstructed |
| 0.47.2 | Yes | Reconstructed source; label as reconstructed |
| 0.48.0 | Yes | Source ZIP and development bundle |
| 0.48.1 | Yes | Source ZIP and development bundle |
| 0.49.0 | Yes | Source ZIP and development bundle |
| 0.50.0 | Yes | Source ZIP and development bundle |
| 0.51.0 | Yes | Source ZIP and development bundle |
| 0.52.0 | Yes | Source ZIP and development bundle |
| 0.53.0 | Yes | Source ZIP and development bundle |
| 0.54.0 | Yes | Source ZIP and development bundle |
| 0.55.0 | Yes | Original source plus reconciled complete main-tree archive and complete bundle |

## Latest complete source: 0.55.0

- File: `ACID-Flash-v0.55.0-main-complete-source.zip`
- Size: 767,242 bytes
- Files: 290
- ZIP CRC: passed
- SHA-256: `69501e3bcd0c63e249df8d55011ee1148e06c5a4a637723f919accc9503f9841`
- Clean extraction: 876 tests and 96 subtests passed; compileall passed.

The reconciled archive includes all files from the current GitHub `ACID-Flash/` tree and excludes transient cache and compiled files.

## Publication status

GitHub currently has no published Releases and no version tags. The source archives and bundles remain local artifacts until uploaded and verified on the GitHub Releases page.

All 38 ACID FLASH ZIP artifacts found in the workspace passed ZIP CRC testing. The full catalog includes exact sizes, entry counts, SHA-256 values and duplicate relationships:

[ACID-FLASH-RELEASE-ARCHIVE-CATALOG.csv](ACID-FLASH-RELEASE-ARCHIVE-CATALOG.csv)

## Publication order

Publish available versions in ascending order, skipping 0.47.0. See [release/RELEASE_INDEX.md](release/RELEASE_INDEX.md) and [docs/RELEASE_PUBLICATION_PLAN.md](docs/RELEASE_PUBLICATION_PLAN.md).
