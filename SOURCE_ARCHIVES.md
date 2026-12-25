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
| 0.55.0 | Yes | Latest source ZIP, development bundle and sync kit |

## Latest source: 0.55.0

- Size: 788,454 bytes
- ZIP CRC: passed
- ZIP entries: 295 (282 files)
- SHA-256: `e4f81acfe90041495ecbcefb4fc4ebd1028163b490c59bc0722021e18e029066`

The current GitHub `main` tree contains 290 application files. Thirteen files in the service-core foundation and recovery/reconciliation documentation are present in GitHub but not in this ZIP. See [the current repository audit](ACID-Flash/docs/REPOSITORY_AUDIT_2026-12-25_CURRENT.md). Any regenerated full-source archive must include those files and exclude transient cache files.

## Publication status

GitHub currently has no published Releases and no version tags. The source archives and bundles remain local artifacts until uploaded and verified on the GitHub Releases page.

All 38 ACID FLASH ZIP artifacts found in the workspace passed ZIP CRC testing. The full catalog includes exact sizes, entry counts, SHA-256 values and duplicate relationships:

[ACID-FLASH-RELEASE-ARCHIVE-CATALOG.csv](ACID-FLASH-RELEASE-ARCHIVE-CATALOG.csv)

## Publication order

Publish available versions in ascending order, skipping 0.47.0. See [release/RELEASE_INDEX.md](release/RELEASE_INDEX.md) and [docs/RELEASE_PUBLICATION_PLAN.md](docs/RELEASE_PUBLICATION_PLAN.md).
