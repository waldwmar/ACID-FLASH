# ACID FLASH release index

This index records the historical source archives and bundles found in project storage. It is not a claim that GitHub Releases have been published.

| Version | Source archive available | Development / recovery bundle available |
|---|---|---|
| 0.32.0 | Yes | No |
| 0.40.0 | Yes | No |
| 0.41.0 | Yes | No |
| 0.45.0 | Yes (two identical copies) | No |
| 0.46.0 | Yes (multiple identical source copies) | Yes: recovery bundle and GitHub package |
| 0.47.0 | **No verified source archive** | No |
| 0.47.1 | Yes, reconstructed source | Yes: preservation bundle and restore kit |
| 0.47.2 | Yes, reconstructed source | Yes: Windows restore kit |
| 0.48.0 | Yes | Yes: local development bundle |
| 0.48.1 | Yes | Yes: local development bundle |
| 0.49.0 | Yes | Yes: local development bundle |
| 0.50.0 | Yes | Yes: local development bundle |
| 0.51.0 | Yes | Yes: local development bundle |
| 0.52.0 | Yes | Yes: local development bundle |
| 0.53.0 | Yes | Yes: local development bundle |
| 0.54.0 | Yes | Yes: local development bundle |
| 0.55.0 | Yes | Yes: local development bundle and sync kit |

## Publication order

Publish the available versions in ascending order, skipping 0.47.0 because no verified archive exists. For each version, source archive first, then distinct bundle(s), then checksums and documentation. Verify each asset on the GitHub release page before moving to the next version.

## Current status

The complete reconciled 0.55.0 source archive (290 files) and complete development bundle have been prepared locally and passed clean-extraction validation: 876 tests and 96 subtests. Their hashes are listed in the archive catalog. They are not yet published as GitHub Release assets.


- GitHub Releases: none published.
- Git tags: none present.
- Latest source tree on `main`: 0.55.0.
- The full archive inventory, sizes, ZIP CRC results and SHA-256 values are in [RELEASE_ARCHIVE_CATALOG.csv](../RELEASE_ARCHIVE_CATALOG.csv).
- The latest repository audit is [REPOSITORY_AUDIT_2026-12-25_CURRENT.md](../docs/REPOSITORY_AUDIT_2026-12-25_CURRENT.md).
