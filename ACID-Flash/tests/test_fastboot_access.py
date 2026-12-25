from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from src.core.fastboot_access import FastbootAccessError, FastbootDeviceAccess


class FastbootAccessTests(unittest.TestCase):
    def setUp(self):
        self.runner = Mock(side_effect=[
            subprocess.CompletedProcess([], 0, "SERIAL fastboot", ""),
            subprocess.CompletedProcess([], 0, "OKAY", ""),
        ])
        self.access = FastbootDeviceAccess("fastboot", self.runner)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def test_existing_actions_are_serial_scoped(self):
        # The standard run method asks the device list before issuing a write action.
        self.runner.side_effect = [
            subprocess.CompletedProcess([], 0, "SERIAL fastboot", ""),
            subprocess.CompletedProcess([], 0, "Finished. Total time: 0.1s", ""),
        ]
        self.access.run("SERIAL", "set-active-a")
        self.assertEqual(self.runner.call_args.args[0], ["fastboot", "-s", "SERIAL", "set_active", "a"])

    def test_erase_partition(self):
        self.access.erase_partition("SERIAL", "cache")
        self.assertEqual(self.runner.call_args.args[0], ["fastboot", "-s", "SERIAL", "erase", "cache"])

    def test_format_partition(self):
        self.access.format_partition("SERIAL", "userdata", "f2fs")
        self.assertEqual(self.runner.call_args.args[0], ["fastboot", "-s", "SERIAL", "format:f2fs", "userdata"])

    def test_reject_frp_erase(self):
        with self.assertRaises(FastbootAccessError):
            self.access.erase_partition("SERIAL", "frp")
        self.runner.assert_not_called()

    def test_reject_frp_prefixed_partition(self):
        with self.assertRaises(FastbootAccessError):
            self.access.format_partition("SERIAL", "frp_a")
        self.runner.assert_not_called()

    def test_reject_invalid_partition(self):
        for partition in ("../boot", "system;id", "a" * 129):
            with self.subTest(partition=partition), self.assertRaises(FastbootAccessError):
                self.access.erase_partition("SERIAL", partition)
        self.runner.assert_not_called()

    def test_partition_names_preserve_case_and_extended_characters(self):
        self.assertEqual(self.access.validate_partition("Boot-2.custom"), "Boot-2.custom")

    def test_erase_custom_partition_with_hyphen_and_dot(self):
        self.access.erase_partition("SERIAL", "vendor-custom.2")
        self.assertEqual(self.runner.call_args.args[0], [
            "fastboot", "-s", "SERIAL", "erase", "vendor-custom.2"
        ])

    def test_reject_invalid_filesystem(self):
        with self.assertRaises(FastbootAccessError):
            self.access.format_partition("SERIAL", "userdata", "ext4;id")
        self.runner.assert_not_called()

    def test_boot_image(self):
        image = Path(self.temp.name) / "recovery.img"
        image.write_bytes(b"boot image")
        self.access.boot_image("SERIAL", image)
        self.assertEqual(self.runner.call_args.args[0], ["fastboot", "-s", "SERIAL", "boot", str(image.resolve())])

    def test_reject_missing_boot_image(self):
        with self.assertRaises(FastbootAccessError):
            self.access.boot_image("SERIAL", Path(self.temp.name) / "missing.img")
        self.runner.assert_not_called()

    def test_reject_wrong_boot_image_type(self):
        image = Path(self.temp.name) / "image.zip"
        image.write_bytes(b"not an image")
        with self.assertRaises(FastbootAccessError):
            self.access.boot_image("SERIAL", image)
        self.runner.assert_not_called()

    def test_require_exact_serial_connected(self):
        self.runner.side_effect = [subprocess.CompletedProcess([], 0, "OTHER fastboot", "")]
        with self.assertRaises(FastbootAccessError):
            self.access.erase_partition("SERIAL", "cache")
        self.assertEqual(self.runner.call_count, 1)


if __name__ == "__main__":
    unittest.main()
