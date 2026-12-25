# ACID FLASH source archive inventory

This inventory distinguishes the newest source archive recorded in project storage from archives whose bytes were actually extracted and tested.

## Newest available source archive

| Archive | Size | SHA-256 sidecar | Verification status |
|---|---:|---|---|
| `ACID-Flash-v0.46.0-source.zip` | 575,583 bytes | `6eb51eb43daa27c7e0be3ed6a8989ab95e15353c1ed3b1e53ef1889b0b42ea68` | Present in project Library at `/ACID FLASH/`. Raw-byte materialization was denied by the file service during the 2026-12-25 pass, so ZIP integrity, actual SHA-256, source tree and tests remain unverified. **This is the required recovery target.** |

## Other version records

| Version | Evidence | Role |
|---|---|---|
| 0.47.0 | Previous workspace README reported 199 files and a SHA-256, but no matching ZIP was found in the accessible project inventory | Unverified claim; do not treat as current source |
| 0.48.0 | GitHub delivery branch exists but has no Base64 source chunks and no published release | Incomplete upload |
| 0.26.0 | 265,538-byte ZIP, SHA-256 `76c04fe618228e547749f138630efeb4337387bbce84a59f8d3b4f5eafa4225f`; 106 entries, compile passed, 332 tests passed | Historical comparison only; never use as the new development base |

Earlier Library records also include source ZIPs for 0.45.0, 0.43.0, 0.41.0, 0.40.0, 0.37.0, 0.36.0, 0.33.0 and 0.32.0. These are older than 0.46.0 and are not the target for recovery.

## Source-of-truth rule

Use the newest available archive, 0.46.0. First obtain its raw bytes, verify the SHA-256 against the sidecar, inspect the ZIP safely, then run its tests. Reconcile its contents with later GitHub documentation and project work without deleting newer modules or history. Do not label an older archive as a newer release.
