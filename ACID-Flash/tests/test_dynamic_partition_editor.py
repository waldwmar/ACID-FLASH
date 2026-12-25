import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from src.core.dynamic_partition_editor import (
    DynamicPartitionEditError,
    DynamicPartitionEditor,
)


LPDUMP_BEFORE = """Metadata version: 10.2
Partition table:
------------------------
  Name: system_a
  Group: main_a
  Attributes: readonly
  Extents:
------------------------
Block device table:
------------------------
  Partition name: super
  Size: 8589934592 bytes
------------------------
Group table:
------------------------
  Name: main_a
  Maximum size: 8000000000 bytes
  Flags: none
------------------------
"""

LPDUMP_AFTER = """Metadata version: 10.2
Partition table:
------------------------
  Name: system_a
  Group: main_a
  Attributes: readonly
  Extents:
------------------------
  Name: vendor_a
  Group: main_a
  Attributes: readonly
  Extents:
------------------------
Block device table:
------------------------
  Partition name: super
  Size: 8589934592 bytes
------------------------
Group table:
------------------------
  Name: main_a
  Maximum size: 8000000000 bytes
  Flags: none
------------------------
"""


class DynamicPartitionEditorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.lpadd = self.root / "lpadd.exe"
        self.lpdump = self.root / "lpdump.exe"
        self.lpadd.write_bytes(b"tool")
        self.lpdump.write_bytes(b"tool")
        self.source = self.root / "super.img"
        self.source.write_bytes(b"original-super-image")
        self.image = self.root / "vendor.img"
        self.image.write_bytes(b"vendor-image")
        self.runner = Mock()
        self.editor = DynamicPartitionEditor(str(self.lpadd), str(self.lpdump), runner=self.runner)

    def tearDown(self):
        self.temp.cleanup()

    def _runner_success(self, command, **kwargs):
        if command[0] == str(self.lpdump):
            previous = sum(1 for call in self.runner.call_args_list if call.args[0][0] == str(self.lpdump))
            text = LPDUMP_BEFORE if previous == 1 else LPDUMP_AFTER
            return subprocess.CompletedProcess(command, 0, text, "")
        staged = next(Path(item) for item in command if str(item).startswith(str(self.root / ".acid-lpadd-")) and Path(item).suffix == ".img")
        staged.write_bytes(staged.read_bytes() + b"-edited")
        return subprocess.CompletedProcess(command, 0, "Done.", "")

    def test_add_partition_to_staged_copy_and_verify_metadata(self):
        self.runner.side_effect = self._runner_success
        target = self.root / "super-edited.img"
        result = self.editor.edit(self.source, target, "vendor_a", "main_a", self.image, readonly=True)
        self.assertTrue(target.is_file())
        self.assertEqual(self.source.read_bytes(), b"original-super-image")
        self.assertTrue(target.read_bytes().endswith(b"-edited"))
        self.assertEqual(result.operation, "add")
        self.assertEqual(result.partition_name, "vendor_a")
        self.assertEqual(result.group_name, "main_a")
        self.assertTrue(result.readonly)
        self.assertIn("--readonly", result.command)
        self.assertNotIn("--replace", result.command)
        self.assertEqual(result.command[-2:], ("main_a", str(self.image.resolve())))
        self.assertEqual(len(result.sha256), 64)
        self.assertEqual(len(result.source_sha256), 64)
        self.assertTrue(result.verify_command[0].endswith("lpdump.exe"))
        self.assertEqual(list(self.root.glob(".acid-lpadd-*")), [])

    def test_replace_existing_partition_adds_replace_switch(self):
        self.runner.side_effect = self._runner_success
        target = self.root / "super-replaced.img"
        result = self.editor.edit(
            self.source, target, "system_a", "main_a", self.image,
            replace=True, readonly=False,
        )
        self.assertIn("--replace", result.command)
        self.assertNotIn("--readonly", result.command)
        self.assertEqual(result.operation, "replace")
        self.assertTrue(target.is_file())
        self.assertEqual(self.source.read_bytes(), b"original-super-image")

    def test_can_add_zero_sized_metadata_only_partition(self):
        self.runner.side_effect = self._runner_success
        target = self.root / "metadata-only.img"
        result = self.editor.edit(self.source, target, "vendor_a", "main_a")
        self.assertIsNone(result.image_path)
        self.assertEqual(result.command[-2:], ("vendor_a", "main_a"))
        self.assertTrue(Path(result.command[-3]).parent.name.startswith(".acid-lpadd-"))
        self.assertEqual(result.operation, "add")

    def test_refuses_existing_partition_without_replace(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0, LPDUMP_BEFORE, "")
        with self.assertRaisesRegex(DynamicPartitionEditError, "už existuje"):
            self.editor.edit(self.source, self.root / "out.img", "system_a", "main_a")
        self.assertEqual(self.runner.call_count, 1)

    def test_refuses_replace_when_partition_is_missing(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0, LPDUMP_BEFORE, "")
        with self.assertRaisesRegex(DynamicPartitionEditError, "neexistuje"):
            self.editor.edit(self.source, self.root / "out.img", "vendor_a", "main_a", replace=True)
        self.assertEqual(self.runner.call_count, 1)

    def test_refuses_unknown_group_before_lpadd(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0, LPDUMP_BEFORE, "")
        with self.assertRaisesRegex(DynamicPartitionEditError, "neexistuje"):
            self.editor.edit(self.source, self.root / "out.img", "vendor_a", "not_a_group")
        self.assertEqual(self.runner.call_count, 1)

    def test_requires_parseable_group_table(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0, "Partition table:\nName: system_a", "")
        with self.assertRaisesRegex(DynamicPartitionEditError, "Group table"):
            self.editor.edit(self.source, self.root / "out.img", "vendor_a", "main_a")
        self.assertEqual(self.runner.call_count, 1)

    def test_rejects_bad_names_before_running_any_tool(self):
        for name in ("../system", "vendor;reboot", "bad name", "--help"):
            with self.subTest(name=name), self.assertRaises(DynamicPartitionEditError):
                self.editor.edit(self.source, self.root / "out.img", name, "main_a")
        with self.assertRaises(DynamicPartitionEditError):
            self.editor.edit(self.source, self.root / "out.img", "vendor_a", "../group")
        self.runner.assert_not_called()

    def test_requires_tools_and_existing_inputs(self):
        with self.assertRaises(DynamicPartitionEditError):
            DynamicPartitionEditor(None, str(self.lpdump)).edit(self.source, self.root / "out.img", "vendor_a", "main_a")
        with self.assertRaises(DynamicPartitionEditError):
            DynamicPartitionEditor(str(self.lpadd), None).edit(self.source, self.root / "out.img", "vendor_a", "main_a")
        with self.assertRaises(DynamicPartitionEditError):
            self.editor.edit(self.root / "missing.img", self.root / "out.img", "vendor_a", "main_a")
        with self.assertRaises(DynamicPartitionEditError):
            self.editor.edit(self.source, self.root / "out.img", "vendor_a", "main_a", self.root / "missing.img")
        self.runner.assert_not_called()

    def test_refuses_source_as_output_and_existing_output(self):
        with self.assertRaises(DynamicPartitionEditError):
            self.editor.edit(self.source, self.source, "vendor_a", "main_a")
        existing = self.root / "existing.img"
        existing.write_bytes(b"do not overwrite")
        with self.assertRaisesRegex(DynamicPartitionEditError, "už existuje"):
            self.editor.edit(self.source, existing, "vendor_a", "main_a")
        self.runner.assert_not_called()
        self.assertEqual(existing.read_bytes(), b"do not overwrite")

    def test_lpadd_failure_cleans_work_directory_and_preserves_source(self):
        def fail(command, **kwargs):
            if command[0] == str(self.lpdump):
                return subprocess.CompletedProcess(command, 0, LPDUMP_BEFORE, "")
            return subprocess.CompletedProcess(command, 1, "", "No space left")
        self.runner.side_effect = fail
        with self.assertRaisesRegex(DynamicPartitionEditError, "No space left"):
            self.editor.edit(self.source, self.root / "failed.img", "vendor_a", "main_a")
        self.assertEqual(self.source.read_bytes(), b"original-super-image")
        self.assertFalse((self.root / "failed.img").exists())
        self.assertEqual(list(self.root.glob(".acid-lpadd-*")), [])

    def test_post_edit_metadata_must_contain_new_partition(self):
        def invalid_verify(command, **kwargs):
            if command[0] == str(self.lpdump):
                return subprocess.CompletedProcess(command, 0, LPDUMP_BEFORE, "")
            staged = next(Path(item) for item in command if str(item).startswith(str(self.root / ".acid-lpadd-")) and Path(item).suffix == ".img")
            staged.write_bytes(staged.read_bytes() + b"-edited")
            return subprocess.CompletedProcess(command, 0, "Done", "")
        self.runner.side_effect = invalid_verify
        with self.assertRaisesRegex(DynamicPartitionEditError, "neobsahují oddíl"):
            self.editor.edit(self.source, self.root / "invalid.img", "vendor_a", "main_a")
        self.assertFalse((self.root / "invalid.img").exists())
        self.assertEqual(self.source.read_bytes(), b"original-super-image")

    def test_group_parser_reads_only_group_table(self):
        self.assertEqual(DynamicPartitionEditor.parse_group_names(LPDUMP_BEFORE), ("main_a",))

    def test_partition_group_parser_reads_partition_mapping_only(self):
        self.assertEqual(DynamicPartitionEditor.parse_partition_groups(LPDUMP_AFTER), {
            "system_a": "main_a", "vendor_a": "main_a",
        })

    def test_post_edit_metadata_must_assign_partition_to_requested_group(self):
        wrong_group = LPDUMP_AFTER.replace("  Name: vendor_a\n  Group: main_a", "  Name: vendor_a\n  Group: other_group", 1)
        calls = {"lpdump": 0}

        def run(command, **kwargs):
            if command[0] == str(self.lpdump):
                calls["lpdump"] += 1
                metadata = LPDUMP_BEFORE if calls["lpdump"] == 1 else wrong_group
                return subprocess.CompletedProcess(command, 0, metadata, "")
            staged = next(Path(item) for item in command if str(item).startswith(str(self.root / ".acid-lpadd-")) and Path(item).suffix == ".img")
            staged.write_bytes(staged.read_bytes() + b"-edited")
            return subprocess.CompletedProcess(command, 0, "Done", "")

        self.runner.side_effect = run
        with self.assertRaisesRegex(DynamicPartitionEditError, "nikoli"):
            self.editor.edit(self.source, self.root / "wrong-group.img", "vendor_a", "main_a")
        self.assertFalse((self.root / "wrong-group.img").exists())
        self.assertEqual(self.source.read_bytes(), b"original-super-image")


if __name__ == "__main__":
    unittest.main()
