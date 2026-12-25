import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from src.core.dynamic_partition_builder import (
    DynamicPartitionBuildError,
    DynamicPartitionBuilder,
    GroupInput,
    PartitionInput,
)


class DynamicPartitionBuilderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.lpmake = self.root / "lpmake.exe"
        self.lpmake.write_bytes(b"tool")
        self.system = self.root / "system.img"
        self.system.write_bytes(b"S" * 1024)
        self.vendor = self.root / "vendor.img"
        self.vendor.write_bytes(b"V" * 512)
        self.runner = Mock()
        self.builder = DynamicPartitionBuilder(str(self.lpmake), self.runner)

    def tearDown(self):
        self.temp.cleanup()

    def _partitions(self):
        return [
            PartitionInput("system_a", 4096, "readonly", "main", str(self.system)),
            PartitionInput("vendor_a", 2048, "none", "main", str(self.vendor)),
        ]

    def _run_success(self, command, **kwargs):
        output = Path(command[command.index("--output") + 1])
        output.write_bytes(b"sparse-super-image")
        return subprocess.CompletedProcess(command, 0, "Successfully generated image", "")

    def test_builds_sparse_super_image_with_partition_groups_and_images(self):
        self.runner.side_effect = self._run_success
        target = self.root / "super.img"
        result = self.builder.build(
            target, "auto", 65536, 2, self._partitions(), [GroupInput("main", 8192)],
            sparse=True, alignment=4096, block_size=4096, super_name="super",
        )
        command = list(result.command)
        self.assertTrue(target.is_file())
        self.assertTrue(result.sparse)
        self.assertEqual(result.partitions, ("system_a", "vendor_a"))
        self.assertIn("--sparse", command)
        self.assertIn("--force-full-image", command)
        self.assertIn("--group", command)
        self.assertIn("main:8192", command)
        self.assertIn("system_a=", " ".join(command))
        self.assertEqual(len(result.sha256), 64)
        self.assertEqual(list(self.root.glob(".acid-lpmake-*")), [])

    def test_builds_metadata_only_super_image_without_image_files(self):
        self.runner.side_effect = self._run_success
        partitions = [PartitionInput("system", 4096)]
        result = self.builder.build(
            self.root / "super-empty.img", 1_048_576, 65536, 1, partitions, sparse=False,
            force_full_image=False,
        )
        command = list(result.command)
        self.assertNotIn("--sparse", command)
        self.assertNotIn("--image", command)
        self.assertFalse(result.sparse)

    def test_refuses_to_overwrite_existing_output(self):
        target = self.root / "existing.img"
        target.write_bytes(b"keep")
        with self.assertRaisesRegex(DynamicPartitionBuildError, "existuje"):
            self.builder.build(target, "auto", 65536, 2, [PartitionInput("system", 4096)])
        self.runner.assert_not_called()
        self.assertEqual(target.read_bytes(), b"keep")

    def test_requires_lpmake_and_partitions(self):
        with self.assertRaises(DynamicPartitionBuildError):
            DynamicPartitionBuilder(None).build(self.root / "out.img", "auto", 65536, 2, self._partitions())
        with self.assertRaises(DynamicPartitionBuildError):
            self.builder.build(self.root / "out.img", "auto", 65536, 2, [])

    def test_validates_device_metadata_and_alignment(self):
        invalid_cases = [
            {"device_size": "1000bytes"},
            {"device_size": 1001},
            {"metadata_size": 128},
            {"metadata_slots": 0},
            {"metadata_slots": 5},
            {"block_size": 3000},
            {"alignment": 3000},
            {"alignment_offset": 9999999},
        ]
        defaults = dict(device_size="auto", metadata_size=65536, metadata_slots=2,
                        partitions=self._partitions())
        for overrides in invalid_cases:
            with self.subTest(overrides=overrides), self.assertRaises(DynamicPartitionBuildError):
                self.builder.build(self.root / "out.img", **(defaults | overrides))
        self.runner.assert_not_called()

    def test_validates_duplicate_partition_and_group_names(self):
        duplicate = [PartitionInput("system", 4096), PartitionInput("system", 4096)]
        with self.assertRaisesRegex(DynamicPartitionBuildError, "vícekrát"):
            self.builder.build(self.root / "out.img", "auto", 65536, 1, duplicate)
        duplicate_groups = [GroupInput("main", 8192), GroupInput("main", 8192)]
        with self.assertRaisesRegex(DynamicPartitionBuildError, "vícekrát"):
            self.builder.build(self.root / "out.img", "auto", 65536, 1,
                               [PartitionInput("system", 4096, group="main")], duplicate_groups)
        self.runner.assert_not_called()

    def test_validates_group_membership_and_capacity(self):
        with self.assertRaisesRegex(DynamicPartitionBuildError, "nedefinovanou skupinu"):
            self.builder.build(self.root / "out.img", "auto", 65536, 1,
                               [PartitionInput("system", 4096, group="main")])
        with self.assertRaisesRegex(DynamicPartitionBuildError, "překračuje limit"):
            self.builder.build(self.root / "out.img", "auto", 65536, 1,
                               [PartitionInput("system", 4096, group="main")], [GroupInput("main", 2048)])
        self.runner.assert_not_called()

    def test_rejects_image_larger_than_partition_and_invalid_names(self):
        with self.assertRaisesRegex(DynamicPartitionBuildError, "větší než oddíl"):
            self.builder.build(self.root / "out.img", "auto", 65536, 1,
                               [PartitionInput("system", 512, image_path=str(self.system))])
        for name in ("../system", "system;reboot", "a b", "--help"):
            with self.subTest(name=name), self.assertRaises(DynamicPartitionBuildError):
                self.builder.build(self.root / "out.img", "auto", 65536, 1, [PartitionInput(name, 4096)])
        self.runner.assert_not_called()

    def test_rejects_partition_group_not_declared_and_oversized_device(self):
        with self.assertRaises(DynamicPartitionBuildError):
            self.builder.build(self.root / "out.img", 4096, 65536, 1, [PartitionInput("system", 4096)])
        with self.assertRaisesRegex(DynamicPartitionBuildError, "překračuje velikost super"):
            self.builder.build(self.root / "out.img", 4096, 512, 1, [PartitionInput("system", 4096)])
        self.runner.assert_not_called()

    def test_sparse_only_accepts_image_inputs_and_checks_raw_output(self):
        with self.assertRaisesRegex(DynamicPartitionBuildError, "pouze při sestavení sparse"):
            self.builder.build(self.root / "out.img", "auto", 65536, 1,
                               [PartitionInput("system", 4096, image_path=str(self.system))], sparse=False)
        self.runner.return_value = subprocess.CompletedProcess([], 0, "done", "")
        with self.assertRaisesRegex(DynamicPartitionBuildError, "nevrátil platný"):
            self.builder.build(self.root / "empty.img", "auto", 65536, 1, [PartitionInput("system", 4096)])
        self.assertEqual(list(self.root.glob(".acid-lpmake-*")), [])

    def test_lpmake_failure_cleans_temporary_output(self):
        self.runner.return_value = subprocess.CompletedProcess([], 1, "", "bad group")
        with self.assertRaisesRegex(DynamicPartitionBuildError, "bad group"):
            self.builder.build(self.root / "failed.img", "auto", 65536, 1, [PartitionInput("system", 4096)])
        self.assertFalse((self.root / "failed.img").exists())
        self.assertEqual(list(self.root.glob(".acid-lpmake-*")), [])


if __name__ == "__main__":
    unittest.main()
