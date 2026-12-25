import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from src.core.dynamic_partition_inspector import (
    DynamicPartitionError,
    DynamicPartitionInspector,
)


class DynamicPartitionInspectorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.image = self.root / "super.img"
        self.image.write_bytes(b"super-image")
        self.runner = Mock()
        self.tool = DynamicPartitionInspector("adb-test", "lpdump-test", "lpunpack-test", self.runner)

    def tearDown(self):
        self.temp.cleanup()

    def test_parser_reads_partition_names_without_duplicates(self):
        output = """Metadata version: 10
Partitions:
  Name: system_a
  Name: vendor_a
  Name: system_a
  Name: product_a
"""
        self.assertEqual(self.tool.parse_partition_names(output), ("system_a", "vendor_a", "product_a"))

    def test_inspect_super_image_runs_lpdump_for_selected_slot(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0, "Name: system_a\nName: vendor_a", "")
        result = self.tool.inspect_super_image(self.image, 1)
        self.assertEqual(result.slot, 1)
        self.assertEqual(result.partition_names, ("system_a", "vendor_a"))
        self.assertEqual(self.runner.call_args.args[0][:2], ["lpdump-test", "--slot=1"])


    def test_parser_stops_before_group_and_block_device_tables(self):
        output = """Partition table:
  Name: system_a
  Name: vendor_a
Group table:
  Name: default
Block device table:
  Name: super
"""
        self.assertEqual(self.tool.parse_partition_names(output), ("system_a", "vendor_a"))

    def test_sparse_super_metadata_is_converted_before_lpdump(self):
        sparse = self.root / "sparse-meta.img"
        sparse.write_bytes(bytes.fromhex("3aff26ed") + b"sparse-data")
        calls = []

        def run(command, **kwargs):
            calls.append(command)
            if command[0] == "simg2img-test":
                Path(command[-1]).write_bytes(b"raw-super")
                return subprocess.CompletedProcess(command, 0, "converted", "")
            return subprocess.CompletedProcess(command, 0, "Name: system_a\nName: vendor_a", "")

        tool = DynamicPartitionInspector(
            "adb-test", "lpdump-test", "lpunpack-test", runner=run, simg2img_path="simg2img-test"
        )
        result = tool.inspect_super_image(sparse, 1)
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0][0], "simg2img-test")
        self.assertEqual(calls[1][0:2], ["lpdump-test", "--slot=1"])
        self.assertIn("super.raw.img", calls[1][-1])
        self.assertEqual(result.preprocessing_commands, (tuple(calls[0]),))
        self.assertEqual(result.partition_names, ("system_a", "vendor_a"))
        self.assertFalse(Path(calls[1][-1]).exists())

    def test_sparse_super_metadata_requires_converter(self):
        sparse = self.root / "sparse-meta-no-converter.img"
        sparse.write_bytes(bytes.fromhex("3aff26ed") + b"sparse-data")
        with self.assertRaisesRegex(DynamicPartitionError, "simg2img"):
            self.tool.inspect_super_image(sparse)
        self.runner.assert_not_called()

    def test_inspect_fails_for_missing_tool_or_image(self):
        with self.assertRaises(DynamicPartitionError):
            DynamicPartitionInspector(None, None, None).inspect_super_image(self.image)
        with self.assertRaises(DynamicPartitionError):
            self.tool.inspect_super_image(self.root / "missing.img")

    def test_extract_unpacks_selected_partitions_to_new_directory(self):
        def run(command, **kwargs):
            out = Path(command[-1])
            (out / "system_a.img").write_bytes(b"system")
            (out / "vendor_a.img").write_bytes(b"vendor")
            return subprocess.CompletedProcess(command, 0, "done", "")
        self.runner.side_effect = run
        target = self.root / "out"
        result = self.tool.extract_super_image(self.image, target, 0, ["system_a", "vendor_a"])
        self.assertTrue((target / "system_a.img").is_file())
        self.assertEqual(len(result.extracted_files), 2)
        command = self.runner.call_args.args[0]
        self.assertIn("--partition=system_a", command)
        self.assertIn("--partition=vendor_a", command)

    def test_extract_refuses_existing_target_and_removes_staging_on_failure(self):
        target = self.root / "exists"
        target.mkdir()
        with self.assertRaises(DynamicPartitionError):
            self.tool.extract_super_image(self.image, target)
        target.rmdir()
        self.runner.return_value = subprocess.CompletedProcess([], 1, "", "bad metadata")
        with self.assertRaises(DynamicPartitionError):
            self.tool.extract_super_image(self.image, target)
        self.assertFalse(target.exists())
        self.assertEqual(list(self.root.glob(".acid-lpunpack-*")), [])

    def test_extract_rejects_empty_or_missing_partition_output(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0, "", "")
        with self.assertRaises(DynamicPartitionError):
            self.tool.extract_super_image(self.image, self.root / "empty")
        def run(command, **kwargs):
            Path(command[-1], "system_a.img").write_bytes(b"system")
            return subprocess.CompletedProcess(command, 0, "", "")
        self.runner.side_effect = run
        with self.assertRaises(DynamicPartitionError):
            self.tool.extract_super_image(self.image, self.root / "missing", partitions=["vendor_a"])

    def test_rejects_command_injection_and_invalid_slot_before_running_tool(self):
        for slot in ("1;reboot", "-1", "5", "a"):
            with self.subTest(slot=slot), self.assertRaises(DynamicPartitionError):
                self.tool.inspect_super_image(self.image, slot)
        for name in ("system;reboot", "../boot", "a b", "--help"):
            with self.subTest(name=name), self.assertRaises(DynamicPartitionError):
                self.tool.extract_super_image(self.image, self.root / "out", partitions=[name])
        self.runner.assert_not_called()

    def test_multiple_super_images_are_passed_to_lpunpack(self):
        extra = self.root / "super-part2.img"
        extra.write_bytes(b"super-part-two")
        def run(command, **kwargs):
            out = Path(command[-1])
            (out / "system_a.img").write_bytes(b"system")
            return subprocess.CompletedProcess(command, 0, "unpacked", "")
        self.runner.side_effect = run
        target = self.root / "multi-out"
        result = self.tool.extract_super_image(
            self.image, target, partitions=["system_a"], additional_images=[extra]
        )
        command = self.runner.call_args.args[0]
        self.assertIn(f"--image={extra.resolve()}", command)
        self.assertTrue((target / "system_a.img").is_file())
        self.assertEqual(len(result.extracted_files), 1)

    def test_sparse_super_image_is_converted_before_lpunpack(self):
        sparse = self.root / "sparse-super.img"
        sparse.write_bytes(bytes.fromhex("3aff26ed") + b"sparse-data")
        calls = []
        def run(command, **kwargs):
            calls.append(command)
            if command[0] == "simg2img-test":
                Path(command[-1]).write_bytes(b"raw-super")
                return subprocess.CompletedProcess(command, 0, "converted", "")
            out = Path(command[-1])
            (out / "system_a.img").write_bytes(b"system")
            return subprocess.CompletedProcess(command, 0, "unpacked", "")
        tool = DynamicPartitionInspector(
            "adb-test", "lpdump-test", "lpunpack-test", runner=run, simg2img_path="simg2img-test"
        )
        result = tool.extract_super_image(sparse, self.root / "sparse-out", partitions=["system_a"])
        self.assertEqual(len(calls), 2)
        self.assertEqual(calls[0][0], "simg2img-test")
        self.assertIn("super-0.raw.img", calls[1][-2])
        self.assertEqual(result.preprocessing_commands, (tuple(calls[0]),))
        self.assertTrue((self.root / "sparse-out" / "system_a.img").is_file())

    def test_sparse_super_requires_simg2img_when_not_configured(self):
        sparse = self.root / "sparse-super.img"
        sparse.write_bytes(bytes.fromhex("3aff26ed") + b"sparse-data")
        with self.assertRaisesRegex(DynamicPartitionError, "simg2img"):
            self.tool.extract_super_image(sparse, self.root / "no-converter")
        self.runner.assert_not_called()

    def test_device_inspection_keeps_partial_results(self):
        def run(command, **kwargs):
            if command[-1] == "get-number-slots":
                return subprocess.CompletedProcess(command, 0, "2", "")
            if command[-1] == "get-current-slot":
                return subprocess.CompletedProcess(command, 0, "1", "")
            if command[-1] == "ro.boot.super_partition":
                return subprocess.CompletedProcess(command, 0, "", "")
            if "/super" in command[-1] or "\\super" in command[-1]:
                return subprocess.CompletedProcess(command, 1, "", "permission denied")
            return subprocess.CompletedProcess(command, 0, "ok", "")
        self.runner.side_effect = run
        report = self.tool.inspect_device("SERIAL-1")
        self.assertEqual(report["Použitý slot pro lpdump"], "1")
        self.assertIn("permission denied", report["Metadata super přes zařízení"])
        self.assertIn("Poznámka", report)

    def test_invalid_serial_is_rejected(self):
        with self.assertRaises(DynamicPartitionError):
            self.tool.inspect_device("SERIAL;reboot")
        self.runner.assert_not_called()


if __name__ == "__main__":
    unittest.main()
