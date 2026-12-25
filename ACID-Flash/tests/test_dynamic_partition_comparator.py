import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from src.core.dynamic_partition_comparator import (
    DynamicPartitionCompareError,
    DynamicPartitionComparator,
)
from src.core.dynamic_partition_inspector import DynamicPartitionInspector


FIRST = """Metadata version: 10.2
Metadata size: 65536 bytes
Metadata max size: 65536 bytes
Metadata slot count: 2
Partition table:
------------------------
  Name: system_a
  Group: main_a
  Attributes: readonly
  Extents:
    0 .. 99 linear super 2048
------------------------
  Name: vendor_a
  Group: main_a
  Attributes: readonly
  Extents:
    0 .. 49 linear super 2148
------------------------
Block device table:
------------------------
  Partition name: super
  First sector: 2048
  Size: 8589934592 bytes
------------------------
Group table:
------------------------
  Name: main_a
  Maximum size: 8000000000 bytes
  Flags: none
------------------------
"""

SECOND = """Metadata version: 10.2
Metadata size: 65536 bytes
Metadata max size: 65536 bytes
Metadata slot count: 2
Partition table:
------------------------
  Name: system_a
  Group: main_a
  Attributes: readonly
  Extents:
    0 .. 79 linear super 2048
------------------------
  Name: vendor_a
  Group: vendor_a
  Attributes: none
  Extents:
    0 .. 49 linear super 2128
------------------------
  Name: product_a
  Group: main_a
  Attributes: readonly
  Extents:
    0 .. 9 linear super 2178
------------------------
Block device table:
------------------------
  Partition name: super
  First sector: 2048
  Size: 8589934592 bytes
------------------------
Group table:
------------------------
  Name: main_a
  Maximum size: 7000000000 bytes
  Flags: none
------------------------
  Name: vendor_a
  Maximum size: 1000000000 bytes
  Flags: none
------------------------
"""


class DynamicPartitionComparatorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.lpdump = self.root / "lpdump.exe"
        self.lpdump.write_bytes(b"tool")
        self.first = self.root / "first-super.img"
        self.second = self.root / "second-super.img"
        self.first.write_bytes(b"first-super")
        self.second.write_bytes(b"second-super")
        self.runner = Mock()
        self.runner.side_effect = lambda command, **kwargs: subprocess.CompletedProcess(
            command, 0, FIRST if Path(command[-1]) == self.first else SECOND, ""
        )
        self.inspector = DynamicPartitionInspector(lpdump_path=str(self.lpdump), runner=self.runner)
        self.comparator = DynamicPartitionComparator(self.inspector)

    def tearDown(self):
        self.temp.cleanup()

    def test_parser_extracts_partition_sizes_groups_extents_and_slots(self):
        metadata = self.comparator.parse_lpdump(self.first, 0, FIRST)
        self.assertEqual(metadata.metadata_version, "10.2")
        self.assertEqual(metadata.metadata_slots, 2)
        self.assertEqual(metadata.metadata_size, 65536)
        self.assertEqual(metadata.partitions[0].name, "system_a")
        self.assertEqual(metadata.partitions[0].group, "main_a")
        self.assertEqual(metadata.partitions[0].size_bytes, 100 * 512)
        self.assertEqual(metadata.partitions[1].size_bytes, 50 * 512)
        self.assertEqual(metadata.groups[0].name, "main_a")
        self.assertEqual(metadata.groups[0].maximum_size, 8000000000)
        self.assertEqual(metadata.block_devices, (("super", 8589934592),))

    def test_compare_reports_added_and_modified_partitions_and_groups(self):
        result = self.comparator.compare(self.first, self.second, 0, 1)
        by_category = {(item.category, item.name): item for item in result.changes}
        self.assertIn(("Změněný oddíl", "system_a"), by_category)
        self.assertIn(("Změněný oddíl", "vendor_a"), by_category)
        self.assertIn(("Přidaný oddíl", "product_a"), by_category)
        self.assertIn(("Změněná skupina", "main_a"), by_category)
        self.assertIn(("Přidaná skupina", "vendor_a"), by_category)
        self.assertEqual(result.first_slot, 0)
        self.assertEqual(result.second_slot, 1)
        self.assertEqual(result.unchanged_partition_count, 0)
        self.assertIn("system_a", result.csv_text)
        self.assertFalse(result.identical)

    def test_identical_images_return_identical_report(self):
        self.runner.side_effect = lambda command, **kwargs: subprocess.CompletedProcess(command, 0, FIRST, "")
        result = self.comparator.compare(self.first, self.first, 0, 0)
        self.assertTrue(result.identical)
        self.assertEqual(result.unchanged_partition_count, 2)
        self.assertEqual(result.changes, ())
        self.assertEqual(result.metadata_changes, ())

    def test_parser_rejects_output_without_partition_table(self):
        with self.assertRaisesRegex(DynamicPartitionCompareError, "Partition table"):
            self.comparator.parse_lpdump(self.first, 0, "Metadata version: 10.2")

    def test_compare_validates_slots_images_and_tool(self):
        with self.assertRaises(DynamicPartitionCompareError):
            self.comparator.compare(self.first, self.second, "1;reboot", 0)
        with self.assertRaises(DynamicPartitionCompareError):
            self.comparator.compare(self.first, self.root / "missing.img", 0, 0)
        no_tool = DynamicPartitionComparator(DynamicPartitionInspector())
        with self.assertRaisesRegex(DynamicPartitionCompareError, "lpdump"):
            no_tool.compare(self.first, self.second)


if __name__ == "__main__":
    unittest.main()
