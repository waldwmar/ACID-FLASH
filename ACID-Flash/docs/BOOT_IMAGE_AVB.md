# Boot Image / AVB Inspector

ACID FLASH 0.28.0 adds a dedicated service workspace for Android boot-family images and Android Verified Boot metadata. It calls AOSP tools that the operator supplies; it does not download unknown binaries or modify the source image.

## Configure the tools

Set three paths in the **Boot Image / AVB** page:

- `python.exe`: Python 3 interpreter used to run AOSP scripts.
- `unpack_bootimg.py`: AOSP script from `platform/system/tools/mkbootimg`.
- `avbtool.py`: AOSP script from `platform/external/avb`.

The paths are stored in ACID FLASH settings. The AOSP scripts may require the corresponding source checkout / Python dependencies to be available. The project does not bundle these upstream tools.

## Boot image inspection and extraction

The module detects the image magic before invoking the AOSP unpacker:

- `ANDROID!`: boot or recovery image.
- `VNDRBOOT`: vendor_boot image.

`unpack_bootimg.py --boot_img IMAGE --out DIR --format=info` reports header information and extracts the components available in that image. Depending on the header version and image contents, these can include kernel, ramdisk, second-stage bootloader, recovery DTBO, DTB, vendor ramdisk fragments and bootconfig.

Inspection extracts into a temporary directory and deletes it after collecting the report. Explicit extraction uses a staging directory beside the selected output and publishes it only after validation. It refuses to overwrite an existing destination and rejects symlinks or paths escaping the staging area.

## AVB operations

The module supports read / verification commands:

- `avbtool info_image --image IMAGE` reads vbmeta or AVB footer information.
- `avbtool verify_image --image IMAGE` checks the AVB structure, signature and available image descriptors. An optional PEM public key can be supplied, along with one or more `--expected_chain_partition` values in `name:rollback_index:key_path` format.
- `avbtool calculate_vbmeta_digest --hash_algorithm sha256 --image IMAGE` calculates the vbmeta digest.

`verify_image` may require partition images referenced by descriptors to be present in the expected directory. Chained partition verification also requires the expected chain metadata / key inputs. A failure is shown as a failure; ACID FLASH does not reinterpret missing files or missing keys as a successful verification.

These operations are non-writing. They do not sign, patch, disable verification, change rollback indexes or flash images.
