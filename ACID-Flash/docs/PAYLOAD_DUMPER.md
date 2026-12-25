# OTA Payload Dumper 0.8.0

ACID FLASH reads Android OTA `payload.bin` files directly or from an OTA ZIP. For ZIP input it stages only one member whose basename is `payload.bin`; the rest of the archive is not extracted.

## Reconstruction supported

Full OTA partitions can be reconstructed from `REPLACE`, `REPLACE_BZ` and `REPLACE_XZ` operations. Supported delta partitions can additionally use:

- `SOURCE_COPY`: copies selected extents from the original partition image.
- legacy `MOVE`: copies source extents to destination extents; all source bytes are read before writing destination extents, so overlapping ranges do not corrupt the read.
- `ZERO`: writes zero bytes to destination extents when permitted by the payload minor version.

For delta reconstruction, choose a folder containing the exact source firmware partition images named `<partition>.img` or `<partition>.bin` (for example `system.img`, `vendor.img`, `boot.img`). The source image must match `old_partition_info.size`; if the manifest includes an old partition SHA-256 it must match. Per-operation source extent hashes are checked when provided. The source image is rechecked immediately before extraction.

The reconstructed partition is checked against `new_partition_info.hash` when present. Output is written to a temporary file and atomically published only after validation. The source OTA and original source IMG files are never modified.

## Not currently reconstructed

- `DISCARD`: AOSP defines its readback data as undefined, so the dumper will not invent zero-filled data for it.
- `BSDIFF`, `SOURCE_BSDIFF`, `PUFFDIFF`, `BROTLI_BSDIFF`, `ZUCCHINI` and LZ4 diff variants: their patch engines are not yet integrated.
- Payload major version 1 (legacy) and unsupported metadata / operation versions.

Unsupported partitions are marked with the exact operation or validation reason. A partial or guessed IMG is never published. OTA vendor signature verification is not implemented; the SHA-256 fields validate the reconstructed data but do not replace signature verification.

## ZIP input validation

ZIP input is rejected when it has no `payload.bin`, more than one candidate, an encrypted payload member, or a payload larger than 64 GiB. Extracted operation input and output buffers are capped to bound memory use.
