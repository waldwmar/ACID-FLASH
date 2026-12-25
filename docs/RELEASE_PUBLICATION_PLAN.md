# Historical release publication plan

This file is an operational checklist for publishing the verified local archives. It does not create GitHub Releases or tags.

## Sequence

1. v0.32.0
2. v0.40.0
3. v0.41.0
4. v0.45.0
5. v0.46.0
6. v0.47.1 (reconstructed)
7. v0.47.2 (reconstructed)
8. v0.48.0
9. v0.48.1
10. v0.49.0
11. v0.50.0
12. v0.51.0
13. v0.52.0
14. v0.53.0
15. v0.54.0
16. v0.55.0

Do not publish v0.47.0: no matching verified source ZIP is present.

## Per-release acceptance checklist

- [ ] Create the exact version tag from the matching source snapshot (never point all historical tags at current main).
- [ ] Create a GitHub Release with a version-specific title and notes.
- [ ] Upload the exact source archive from the catalog.
- [ ] Upload the matching SHA-256 sidecar when present or generate and verify one from the exact archive.
- [ ] Upload the version's development/recovery bundle only when it is a distinct artifact.
- [ ] Upload the version's report and manifest.
- [ ] Confirm every asset is visible on the release page.
- [ ] Download each asset back and compare SHA-256.
- [ ] Mark the version published only after the round-trip verification.

## Known blocker

The current GitHub connector supports repository reads and text-file commits but does not expose the GitHub Release creation or binary asset upload endpoints. GitHub Actions is enabled and the v0.55.0 workflow is active, but the latest run failed before runner allocation and returned no steps. Until runner allocation or a direct authenticated release upload path works, the assets remain local and the Releases page remains empty.
