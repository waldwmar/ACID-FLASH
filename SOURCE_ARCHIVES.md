# ACID FLASH source archive inventory

This file preserves the archive history recorded by the earlier ACID FLASH workspace. A filename in this historical inventory does not by itself prove that the archive is currently available or published.

## Verified archive currently accessible

| Archive | Size | SHA-256 | Verification |
|---|---:|---|---|
| `ACID-Flash-v0.26.0-source.zip` | 265,538 bytes | `76c04fe618228e547749f138630efeb4337387bbce84a59f8d3b4f5eafa4225f` | ZIP integrity passed; 106 file entries; `compileall` passed; 332 unit tests passed. Available in project storage, not yet committed to this GitHub repository. |

## Historical archive names recorded by the workspace

The previous archive inventory listed the following versions:

- 0.1.0, 0.2.0, 0.3.0, 0.4.0, 0.5.0, 0.6.0, 0.7.0 and 0.8.0
- 0.9.0, 0.9.1 and 0.9.2
- 0.10.0, 0.11.0, 0.12.0, 0.15.0, 0.16.0, 0.17.0, 0.21.0 and 0.26.0
- 0.27.0, 0.29.0, 0.31.0, 0.32.0, 0.33.0, 0.35.0 and 0.36.0

Only the 0.26.0 source ZIP and its checksum are currently accessible in project storage among the complete ACID FLASH source archives. The later 0.27.0–0.36.0 archive files and the previously referenced `ACID-FLASH-COMPLETE-GITHUB-PACKAGE.zip` were not available in the current project file inventory or GitHub branch during the 2026-12-25 audit. They must be recovered before being used as source inputs.

## 0.47.0 and 0.48.0

The prior README records a 0.47.0 source archive with SHA-256 `08e13d0f7879a57f9117678dd3ebb7e2b015b80324df0b566ad0aeb1af8fd397`, 199 files and 2,048,000 uncompressed bytes. The archive itself was not accessible for independent verification during this audit.

The 0.48.0 delivery workflow expects Base64 parts in `upload/0.48.0/chunks/0.48.0/`. The branch currently contains no such directory or part files, and no GitHub Release has been published.

## Source-of-truth rule

Do not overwrite the current application tree with an older archive while claiming it is 0.47.0 or 0.48.0. Preserve each recovered version under its own version identity, verify its SHA-256 and tests, then reconcile code with the newer roadmap before changing the advertised release version.
