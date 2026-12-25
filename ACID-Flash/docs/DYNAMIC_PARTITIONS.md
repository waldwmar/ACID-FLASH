# Dynamic partitions and super images

ACID FLASH 0.31.0 includes a dedicated workspace for inspecting and extracting Android logical partitions stored in `super.img`. It uses external AOSP command-line tools; it does not bundle third-party binaries.

## Tools

Configure Windows-compatible builds of these AOSP tools in the **Dynamické oddíly** page:

- `lpdump.exe`: reads super metadata and lists logical partitions and groups.
- `lpunpack.exe`: extracts selected logical partition images from one or more super images.
- `simg2img.exe`: converts Android sparse images to raw images before `lpdump` / `lpunpack` metadata or extraction operations. It is only needed when the selected input image is sparse. `lpadd` handles sparse super and partition images itself, but may need substantial temporary free space.
- `lpmake.exe`: creates a new local super image from logical partition definitions.
- `lpadd.exe`: adds a logical partition or replaces a partition in an existing super image.

The paths are stored in the user's ACID FLASH settings. Android Platform Tools remain configured separately. Sparse images are converted for both metadata inspection and extraction; the temporary raw file is deleted when the operation finishes.

## Offline workflow

1. Select the primary `super.img` and metadata slot (normally 0 or 1 for A/B images).
2. Select **Načíst metadata (lpdump)** to inspect the partition table.
3. Optionally enter exact partition names (for example `system_a,vendor_a,product_a`). Leave the field empty to extract all partitions present in the selected slot.
4. Optionally add more super-image fragments with **Vybrat více souborů**. AOSP `lpunpack` receives them as repeated `--image` options.
5. Select a new output directory and start extraction. Sparse image fragments are converted with `simg2img` into temporary raw images before unpacking. Sparse images selected for metadata inspection are converted the same way before `lpdump` runs.

Extraction takes place in a temporary staging folder beside the destination. ACID FLASH verifies that files are non-empty, rejects symlinks and missing requested partitions, then renames the completed folder into place. It refuses to overwrite an existing destination. Temporary converted super images are removed after extraction.

## Connected-device workflow

The live-device panel reads device model, product, dynamic-partition properties, active slot, slot count, `/dev/block/by-name` links and `/dev/block/mapper`. It then attempts `lpdump` against likely super block links with the regular ADB shell. If that cannot read the metadata, it tries the same read-only lpdump command through an already-installed `su` provider. ACID FLASH does not install root, change permissions, mount partitions or write to the device.

A standard Android shell may not be allowed to read `/dev/block`. In that case the panel reports the device's error. Use a recovery / engineering build or an existing authorized root provider when the device owner has enabled it.

## AOSP behavior and limitations

`lpdump` accepts a slot selector and an image or block device. `lpunpack` supports multiple input images (`--image`), exact logical partition selection (`--partition`) and slot selection (`--slot`). AOSP `lpunpack` explicitly rejects Android sparse images, so ACID FLASH detects sparse magic and invokes `simg2img` when configured.

The application only inspects metadata and extracts image files. It does not write `super`, resize logical partitions, rewrite metadata, fastboot flash extracted outputs or modify dynamic-partition groups in this module. Flashing remains in the separate Flash Engine and is an explicit device-changing workflow.

## Building a new super image with lpmake

The Dynamic Partitions page can also create a new local super image using an AOSP `lpmake.exe` supplied by the operator. Set the tool path in the AOSP tools section, then define:

- Super device size in bytes, or `auto` for a minimum-sized development image. For a device intended to receive the image, use the exact capacity from its firmware/device layout rather than assuming `auto` is suitable.
- Metadata size and metadata slot count (normally 2 for A/B or 1 for non-A/B layouts).
- Each logical partition name, byte size, attributes (`none` or `readonly`), group and optional source image.
- Optional group size limits as `group_name:size_in_bytes` entries separated by semicolons.
- Sparse Fastboot output, block size, partition alignment, super name, force-full-image, automatic slot suffixing and Virtual A/B metadata options.

The builder uses the current AOSP `lpmake` partition syntax `name:attributes:size[:group]`, group syntax `name:size`, and image syntax `partition_name=path`. Sparse image inputs are measured by their logical expanded size, not merely their compressed file size. The builder checks duplicate names, invalid labels, missing images, image sizes larger than their partitions, group membership and group limits, metadata values, alignment and the minimum device capacity before starting AOSP `lpmake`.

The output is written to a temporary file beside the requested destination. ACID FLASH checks that it is non-empty, calculates SHA-256, and only then publishes it under the requested name. Existing output files are not overwritten. Building a super image is a local operation; it does not flash a connected device. The result still needs matching device metadata, correct partition sizing, AVB signing / verification as required by the ROM, and device-specific validation before flashing.

## Incrementally editing an existing super image with lpadd

The **Úprava existujícího super.img (lpadd)** panel can add a new logical partition or replace an existing partition's contents without rebuilding the complete super image. Select the same source `super.img` used by the offline metadata panel, enter the new / existing partition name, and choose a group that is already present in the image. An optional image file embeds partition contents; omitting it creates a metadata-only zero-sized partition. `--readonly` sets the read-only attribute. `--replace` removes the existing partition metadata before recreating that partition with the selected group and optional image.

Before running `lpadd`, ACID FLASH reads the selected source's metadata using `lpdump`, checks that the target group exists, rejects duplicate additions, and rejects replacement requests for partitions that are not present. It copies the source image into a temporary working directory and runs `lpadd` against that copy. Sparse images may require temporary unsparsed storage; ACID FLASH estimates the additional disk space, redirects `TMPDIR` / `TMP` / `TEMP` to the working directory, and reports when free space is insufficient. After `lpadd`, it re-runs `lpdump` and verifies that the target partition and group are present. Only then does it calculate SHA-256 and publish a new output file. The original super image is hash-checked before and after editing and is never modified by this workflow.

AOSP `lpadd` syntax is `lpadd [options] SUPER_FILE PART_NAME GROUP_NAME [IMAGE_FILE]`; current AOSP source also defines `--readonly` and `--replace`. The group should match the device's updateable dynamic-partition group. `lpadd` can consume a large amount of `TMPDIR` when processing sparse images, so leave substantial free space. `lpadd` here edits a file only; it does not flash a connected device. The resulting image still needs device-specific validation and an appropriate flash workflow.

## Comparing two super images

The **Porovnání dvou super obrazů** panel uses `lpdump` to compare two images independently, with separate metadata-slot selectors. For each logical partition it reports added / removed entries and changes to computed size (sum of extent sectors multiplied by 512), group, attributes and extent layout. It also compares group maximum sizes, metadata version / size / slot count, and physical block-device names / sizes. Sparse inputs are converted with `simg2img` before `lpdump` when needed. The report can be exported to CSV. This is a metadata comparison, not a byte-for-byte filesystem comparison; it does not change either image or a connected device.

