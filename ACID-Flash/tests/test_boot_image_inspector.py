import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from src.core.boot_image_inspector import BootImageError, BootImageInspector


class BootImageInspectorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.python = self.root / "python.exe"
        self.python.write_bytes(b"python")
        self.unpack = self.root / "unpack_bootimg.py"
        self.unpack.write_text("# AOSP unpack_bootimg", encoding="utf-8")
        self.avb = self.root / "avbtool.py"
        self.avb.write_text("# AOSP avbtool", encoding="utf-8")
        self.image = self.root / "boot.img"
        self.image.write_bytes(b"ANDROID!" + b"\x00" * 128)
        self.runner = Mock()
        self.inspector = BootImageInspector(str(self.python), str(self.unpack), str(self.avb), self.runner)

    def tearDown(self):
        self.temp.cleanup()

    def test_detects_boot_and_vendor_boot_image_types(self):
        self.assertEqual(self.inspector.detect_image_type(self.image), "Android boot/recovery image")
        vendor = self.root / "vendor_boot.img"
        vendor.write_bytes(b"VNDRBOOT" + b"\x00" * 128)
        self.assertEqual(self.inspector.detect_image_type(vendor), "Android vendor_boot image")

    def test_rejects_unknown_image_before_running_unpack_tool(self):
        unknown = self.root / "unknown.img"
        unknown.write_bytes(b"nope" + b"\x00" * 32)
        with self.assertRaises(BootImageError):
            self.inspector.inspect_boot_image(unknown)
        self.runner.assert_not_called()

    def test_inspect_extracts_metadata_in_temporary_folder_and_cleans_it(self):
        captured = {}

        def run(command, **kwargs):
            captured["command"] = command
            output_dir = Path(command[command.index("--out") + 1])
            (output_dir / "kernel").write_bytes(b"kernel")
            (output_dir / "ramdisk").write_bytes(b"ramdisk")
            return subprocess.CompletedProcess(command, 0, "header_version: 4\ncmdline: test", "")

        inspector = BootImageInspector(str(self.python), str(self.unpack), str(self.avb), run)
        report = inspector.inspect_boot_image(self.image)
        self.assertIn("kernel", report.extracted_files)
        self.assertEqual(report.image_type, "Android boot/recovery image")
        self.assertIn("--format=info", captured["command"])
        out_dir = Path(captured["command"][captured["command"].index("--out") + 1])
        self.assertFalse(out_dir.exists())

    def test_unpack_publishes_to_new_directory_and_never_overwrites(self):
        def run(command, **kwargs):
            output_dir = Path(command[command.index("--out") + 1])
            (output_dir / "kernel").write_bytes(b"kernel")
            (output_dir / "vendor_ramdisk00").write_bytes(b"ramdisk")
            return subprocess.CompletedProcess(command, 0, "vendor boot details", "")

        inspector = BootImageInspector(str(self.python), str(self.unpack), str(self.avb), run)
        target = self.root / "extracted"
        report = inspector.unpack_boot_image(self.image, target)
        self.assertTrue((target / "kernel").is_file())
        self.assertTrue((target / "vendor_ramdisk00").is_file())
        self.assertEqual(len(report.extracted_files), 2)
        with self.assertRaisesRegex(BootImageError, "existuje"):
            inspector.unpack_boot_image(self.image, target)

    def test_unpack_failure_cleans_staging_and_keeps_target_absent(self):
        self.runner.return_value = subprocess.CompletedProcess([], 1, "", "bad image")
        target = self.root / "failed-out"
        with self.assertRaisesRegex(BootImageError, "bad image"):
            self.inspector.unpack_boot_image(self.image, target)
        self.assertFalse(target.exists())
        self.assertEqual(list(self.root.glob(".acid-unpack-boot-*")), [])

    def test_unpack_rejects_symlink_outputs(self):
        def run(command, **kwargs):
            output_dir = Path(command[command.index("--out") + 1])
            (output_dir / "kernel").symlink_to(self.image)
            return subprocess.CompletedProcess(command, 0, "done", "")

        inspector = BootImageInspector(str(self.python), str(self.unpack), str(self.avb), run)
        with self.assertRaisesRegex(BootImageError, "symlink"):
            inspector.unpack_boot_image(self.image, self.root / "symlink-out")

    def test_requires_existing_python_and_unpack_script(self):
        inspector = BootImageInspector(str(self.root / "missing-python.exe"), str(self.unpack), str(self.avb), self.runner)
        with self.assertRaisesRegex(BootImageError, "Python nebyl nalezen"):
            inspector.inspect_boot_image(self.image)
        inspector = BootImageInspector(str(self.python), str(self.root / "missing.py"), str(self.avb), self.runner)
        with self.assertRaisesRegex(BootImageError, "skript nebyl nalezen"):
            inspector.inspect_boot_image(self.image)
        self.runner.assert_not_called()

    def test_avb_info_image_builds_aosp_command(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0, "Algorithm: SHA256_RSA2048\nRollback Index: 3", "")
        report = self.inspector.inspect_avb_image(self.image)
        command = self.runner.call_args.args[0]
        self.assertIn("info_image", command)
        self.assertIn("--image", command)
        self.assertTrue(report.success)
        self.assertIn("Rollback Index: 3", report.output)

    def test_avb_verify_supports_key_and_chained_partitions_and_reports_failure(self):
        key = self.root / "avb-key.pem"
        key.write_text("key", encoding="utf-8")
        self.runner.return_value = subprocess.CompletedProcess([], 1, "", "signature mismatch")
        report = self.inspector.verify_avb_image(
            self.image, key, ["vbmeta_system:2:/keys/system.pem", "vbmeta_vendor:1:/keys/vendor.pem"]
        )
        command = self.runner.call_args.args[0]
        self.assertIn("verify_image", command)
        self.assertIn("--key", command)
        self.assertEqual(command.count("--expected_chain_partition"), 2)
        self.assertFalse(report.success)
        self.assertIn("signature mismatch", report.output)

    def test_invalid_chain_or_missing_key_is_rejected(self):
        with self.assertRaises(BootImageError):
            self.inspector.verify_avb_image(self.image, expected_chain_partitions=["bad chain"])
        with self.assertRaises(BootImageError):
            self.inspector.verify_avb_image(self.image, self.root / "missing.pem")
        self.runner.assert_not_called()

    def test_calculates_only_supported_vbmeta_digest_algorithms(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0, "a" * 64, "")
        report = self.inspector.calculate_vbmeta_digest(self.image)
        command = self.runner.call_args.args[0]
        self.assertIn("calculate_vbmeta_digest", command)
        self.assertIn("sha256", command)
        self.assertTrue(report.success)
        with self.assertRaises(BootImageError):
            self.inspector.calculate_vbmeta_digest(self.image, "md5")


if __name__ == "__main__":
    unittest.main()
