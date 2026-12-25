import bz2
import hashlib
import lzma
import tempfile
import unittest
import struct
import zipfile
from pathlib import Path

from src.core.payload_dumper import PayloadDumper, PayloadError


def varint(value):
    out = bytearray()
    while value > 0x7F:
        out.append((value & 0x7F) | 0x80)
        value >>= 7
    out.append(value)
    return bytes(out)


def vfield(number, value):
    return varint(number << 3) + varint(value)


def bfield(number, value):
    return varint((number << 3) | 2) + varint(len(value)) + value


def build_payload(blob, op_type=0, minor_version=0, compression=None):
    expanded = b"ACID-FLASH-PAYLOAD".ljust(512, b"\x00")
    if compression == "bz2":
        blob = bz2.compress(expanded)
        op_type = 1
    elif compression == "xz":
        blob = lzma.compress(expanded)
        op_type = 8
        if minor_version < 3:
            minor_version = 3
    else:
        blob = expanded[:len(blob)] if blob else expanded
        expanded = blob.ljust(512, b"\x00")
    operation = (
        vfield(1, op_type)
        + vfield(2, 0)
        + vfield(3, len(blob))
        + bfield(6, vfield(1, 0) + vfield(2, 1))
        + bfield(8, hashlib.sha256(blob).digest())
    )
    partition_info = vfield(1, 512) + bfield(2, hashlib.sha256(expanded).digest())
    partition = bfield(1, b"boot") + bfield(7, partition_info) + bfield(8, operation)
    manifest = vfield(3, 512) + vfield(12, minor_version) + bfield(13, partition)
    header = b"CrAU" + struct.pack(">QQI", 2, len(manifest), 0)
    return header + manifest + blob, expanded


def build_delta_move_payload(old_image):
    block_size = 512
    target = old_image[block_size:] + old_image[:block_size]
    old_info = vfield(1, len(old_image)) + bfield(2, hashlib.sha256(old_image).digest())
    new_info = vfield(1, len(target)) + bfield(2, hashlib.sha256(target).digest())
    move_first = (vfield(1, 2) + bfield(4, vfield(1, 1) + vfield(2, 1))
                  + bfield(6, vfield(1, 0) + vfield(2, 1)))
    move_second = (vfield(1, 2) + bfield(4, vfield(1, 0) + vfield(2, 1))
                   + bfield(6, vfield(1, 1) + vfield(2, 1)))
    partition = (bfield(1, b"system") + bfield(6, old_info) + bfield(7, new_info)
                 + bfield(8, move_first) + bfield(8, move_second))
    manifest = vfield(3, block_size) + vfield(12, 0) + bfield(13, partition)
    header = b"CrAU" + struct.pack(">QQI", 2, len(manifest), 0)
    return header + manifest, target


def build_delta_source_copy_payload(old_image, src_digest=None):
    block_size = 512
    target = old_image[:block_size] + (b"\x00" * block_size)
    old_info = vfield(1, len(old_image)) + bfield(2, hashlib.sha256(old_image).digest())
    new_info = vfield(1, len(target)) + bfield(2, hashlib.sha256(target).digest())
    source_copy = (
        vfield(1, 4)
        + bfield(4, vfield(1, 0) + vfield(2, 1))
        + bfield(6, vfield(1, 0) + vfield(2, 1))
        + bfield(9, src_digest if src_digest is not None else hashlib.sha256(old_image[:block_size]).digest())
    )
    zero = vfield(1, 6) + bfield(6, vfield(1, 1) + vfield(2, 1))
    partition = (
        bfield(1, b"system")
        + bfield(6, old_info)
        + bfield(7, new_info)
        + bfield(8, source_copy)
        + bfield(8, zero)
    )
    manifest = vfield(3, block_size) + vfield(12, 4) + bfield(13, partition)
    header = b"CrAU" + struct.pack(">QQI", 2, len(manifest), 0)
    return header + manifest, target


class PayloadDumperTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.dumper = PayloadDumper()

    def tearDown(self):
        self.temp.cleanup()

    def write_payload(self, name="payload.bin", **kwargs):
        blob, expected = build_payload(b"", **kwargs)
        path = self.root / name
        path.write_bytes(blob)
        return path, expected

    def test_inspects_full_payload_and_extracts_partition(self):
        path, expected = self.write_payload()
        report = self.dumper.inspect(path)
        self.assertEqual(report.major_version, 2)
        self.assertEqual(report.minor_version, 0)
        self.assertEqual(report.extractable_count, 1)
        self.assertEqual(report.partitions[0].name, "boot")
        output = self.dumper.extract_partition(path, "boot", self.root / "out")
        self.assertEqual(output.read_bytes(), expected)

    def test_extracts_bzip2_replace_operation(self):
        path, expected = self.write_payload(compression="bz2")
        report = self.dumper.inspect(path)
        self.assertTrue(report.partitions[0].extractable)
        output = self.dumper.extract_partition(path, "boot", self.root / "bz2")
        self.assertEqual(output.read_bytes(), expected)

    def test_extracts_xz_replace_operation(self):
        path, expected = self.write_payload(compression="xz")
        report = self.dumper.inspect(path)
        self.assertTrue(report.partitions[0].extractable)
        output = self.dumper.extract_partition(path, "boot", self.root / "xz")
        self.assertEqual(output.read_bytes(), expected)

    def test_delta_payload_with_only_replace_operations_is_extractable(self):
        path, expected = self.write_payload(minor_version=1)
        report = self.dumper.inspect(path)
        self.assertTrue(report.partitions[0].extractable)
        output = self.dumper.extract_partition(path, "boot", self.root / "delta-replace")
        self.assertEqual(output.read_bytes(), expected)
        self.assertTrue(any("delta metadata" in item.casefold() for item in report.warnings))

    def test_delta_move_reconstructs_overlapping_source_destination_ranges(self):
        old_image = b"A" * 512 + b"B" * 512
        payload, expected = build_delta_move_payload(old_image)
        path = self.root / "delta-move.bin"
        path.write_bytes(payload)
        source = self.root / "move-system.img"
        source.write_bytes(old_image)
        source_map = {"SYSTEM": source}
        report = self.dumper.inspect(path, source_images=source_map)
        self.assertTrue(report.partitions[0].extractable, report.partitions[0].reason)
        output = self.dumper.extract_partition(
            path, "system", self.root / "delta-move-out", source_images=source_map
        )
        self.assertEqual(output.read_bytes(), expected)

    def test_delta_discard_is_not_fabricated_as_zero(self):
        old = b"A" * 512
        old_info = vfield(1, 512) + bfield(2, hashlib.sha256(old).digest())
        new_info = vfield(1, 512)
        discard = vfield(1, 7) + bfield(6, vfield(1, 0) + vfield(2, 1))
        partition = bfield(1, b"system") + bfield(6, old_info) + bfield(7, new_info) + bfield(8, discard)
        manifest = vfield(3, 512) + vfield(12, 4) + bfield(13, partition)
        blob = b"CrAU" + struct.pack(">QQI", 2, len(manifest), 0) + manifest
        path = self.root / "delta-discard.bin"
        path.write_bytes(blob)
        report = self.dumper.inspect(path)
        self.assertFalse(report.partitions[0].extractable)
        self.assertIn("DISCARD", report.partitions[0].reason)

    def test_delta_source_copy_and_zero_reconstruct_with_matching_source_img(self):
        old_image = b"OLD-SYSTEM".ljust(512, b"\xA5")
        payload, expected = build_delta_source_copy_payload(old_image)
        path = self.root / "delta-source.bin"
        path.write_bytes(payload)
        source = self.root / "system.img"
        source.write_bytes(old_image)

        report_without_source = self.dumper.inspect(path)
        self.assertFalse(report_without_source.partitions[0].extractable)
        self.assertIn("původní IMG", report_without_source.partitions[0].reason)

        source_map = {"system": source}
        report = self.dumper.inspect(path, source_images=source_map)
        self.assertTrue(report.partitions[0].extractable, report.partitions[0].reason)
        output = self.dumper.extract_partition(
            path, "system", self.root / "delta-source-out", source_images=source_map
        )
        self.assertEqual(output.read_bytes(), expected)

    def test_delta_source_copy_rejects_wrong_base_hash(self):
        payload, _ = build_delta_source_copy_payload(b"A" * 512)
        path = self.root / "delta-bad-hash.bin"
        path.write_bytes(payload)
        source = self.root / "wrong-system.img"
        source.write_bytes(b"B" * 512)
        report = self.dumper.inspect(path, source_images={"system": source})
        self.assertFalse(report.partitions[0].extractable)
        self.assertIn("SHA-256 původního", report.partitions[0].reason)

    def test_delta_source_copy_rejects_wrong_source_extent_size(self):
        payload, _ = build_delta_source_copy_payload(b"A" * 512)
        path = self.root / "delta-bad-size.bin"
        path.write_bytes(payload)
        source = self.root / "oversized-system.img"
        source.write_bytes(b"A" * 1024)
        report = self.dumper.inspect(path, source_images={"system": source})
        self.assertFalse(report.partitions[0].extractable)
        self.assertIn("Velikost původního", report.partitions[0].reason)

    def test_delta_source_copy_rejects_wrong_operation_source_hash(self):
        old_image = b"A" * 512
        payload, _ = build_delta_source_copy_payload(old_image, src_digest=b"x" * 32)
        path = self.root / "delta-bad-source-hash.bin"
        path.write_bytes(payload)
        source = self.root / "matching-system.img"
        source.write_bytes(old_image)
        report = self.dumper.inspect(path, source_images={"SYSTEM": source})
        self.assertFalse(report.partitions[0].extractable)
        self.assertIn("SHA-256 zdrojových dat", report.partitions[0].reason)

    def test_delta_rejects_unsupported_source_bsdiff(self):
        old = b"A" * 512
        source_op = (
            vfield(1, 5)
            + bfield(4, vfield(1, 0) + vfield(2, 1))
            + bfield(6, vfield(1, 0) + vfield(2, 1))
            + vfield(2, 0)
            + vfield(3, 10)
        )
        old_info = vfield(1, 512) + bfield(2, hashlib.sha256(old).digest())
        new_info = vfield(1, 512) + bfield(2, hashlib.sha256(old).digest())
        partition = bfield(1, b"system") + bfield(6, old_info) + bfield(7, new_info) + bfield(8, source_op)
        manifest = vfield(3, 512) + vfield(12, 4) + bfield(13, partition)
        blob = b"CrAU" + struct.pack(">QQI", 2, len(manifest), 0) + manifest + b"1234567890"
        path = self.root / "delta-bsdiff.bin"
        path.write_bytes(blob)
        source = self.root / "source-bsdiff.img"
        source.write_bytes(old)
        report = self.dumper.inspect(path, source_images={"system": source})
        self.assertFalse(report.partitions[0].extractable)
        self.assertIn("SOURCE_BSDIFF", report.partitions[0].reason)

    def test_delta_source_image_is_rechecked_before_extraction(self):
        old_image = b"OLD-SYSTEM".ljust(512, b"\xA5")
        payload, _ = build_delta_source_copy_payload(old_image)
        path = self.root / "delta-toctou.bin"
        path.write_bytes(payload)
        source = self.root / "mutable-system.img"
        source.write_bytes(old_image)
        source_map = {"system": source}
        report = self.dumper.inspect(path, source_images=source_map)
        self.assertTrue(report.partitions[0].extractable)
        source.write_bytes(b"CHANGED".ljust(512, b"\x00"))
        with self.assertRaises(PayloadError):
            self.dumper.extract_partition(
                path, "system", self.root / "delta-toctou-out", source_images=source_map
            )

    def test_refuses_source_dependent_operations(self):
        path, _ = self.write_payload(op_type=4)
        report = self.dumper.inspect(path)
        self.assertFalse(report.partitions[0].extractable)
        self.assertIn("SOURCE_COPY", report.partitions[0].reason)

    def test_refuses_zero_operation_in_full_payload(self):
        path, _ = self.write_payload(op_type=6)
        report = self.dumper.inspect(path)
        self.assertFalse(report.partitions[0].extractable)
        self.assertIn("ZERO", report.partitions[0].reason)

    def test_rejects_bad_magic(self):
        path = self.root / "bad.bin"
        path.write_bytes(b"not an OTA payload")
        with self.assertRaises(PayloadError):
            self.dumper.inspect(path)

    def test_does_not_overwrite_existing_output_without_permission(self):
        path, _ = self.write_payload()
        output_dir = self.root / "out"
        output_dir.mkdir()
        existing = output_dir / "boot.img"
        existing.write_bytes(b"keep")
        with self.assertRaises(FileExistsError):
            self.dumper.extract_partition(path, "boot", output_dir)
        self.assertEqual(existing.read_bytes(), b"keep")

    def test_inspects_and_extracts_payload_directly_from_ota_zip(self):
        blob, expected = build_payload(b"")
        archive_path = self.root / "ota-update.zip"
        with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("META-INF/com/android/metadata", "ota-type=AB\n")
            archive.writestr("payload.bin", blob)
            archive.writestr("../../outside.txt", "must not be extracted")
        report = self.dumper.inspect(archive_path)
        self.assertEqual(report.path, str(archive_path.resolve()))
        self.assertEqual(report.extractable_count, 1)
        self.assertTrue(any("přímo z OTA ZIP" in item for item in report.warnings))
        output = self.dumper.extract_partition(archive_path, "boot", self.root / "zip-out")
        self.assertEqual(output.read_bytes(), expected)
        self.assertFalse((self.root.parent / "outside.txt").exists())

    def test_rejects_ota_zip_without_payload(self):
        archive_path = self.root / "no-payload.zip"
        with zipfile.ZipFile(archive_path, "w") as archive:
            archive.writestr("metadata", "no payload")
        with self.assertRaises(PayloadError):
            self.dumper.inspect(archive_path)

    def test_rejects_ota_zip_with_multiple_payloads(self):
        blob, _ = build_payload(b"")
        archive_path = self.root / "ambiguous.zip"
        with zipfile.ZipFile(archive_path, "w") as archive:
            archive.writestr("payload.bin", blob)
            archive.writestr("nested/payload.bin", blob)
        with self.assertRaises(PayloadError):
            self.dumper.inspect(archive_path)

    def test_rejects_corrupt_zip(self):
        archive_path = self.root / "broken.zip"
        archive_path.write_bytes(b"not a zip")
        with self.assertRaises(PayloadError):
            self.dumper.inspect(archive_path)

    def test_rejects_duplicate_partition_names(self):
        # Duplicate names are rejected during manifest parse before extraction.
        blob, _ = build_payload(b"")
        # Duplicating the last encoded PartitionUpdate changes only the manifest;
        # construct a valid extra same-name record with no operations.
        header_size = 24
        manifest_size = struct.unpack(">Q", blob[12:20])[0]
        manifest = blob[header_size:header_size + manifest_size]
        duplicate = bfield(13, bfield(1, b"boot"))
        manifest2 = manifest + duplicate
        rebuilt = b"CrAU" + struct.pack(">QQI", 2, len(manifest2), 0) + manifest2 + blob[header_size + manifest_size:]
        path = self.root / "duplicate.bin"
        path.write_bytes(rebuilt)
        with self.assertRaises(PayloadError):
            self.dumper.inspect(path)


if __name__ == "__main__":
    unittest.main()
