import subprocess
import unittest
from unittest.mock import Mock

from src.core.storage_inspector import AndroidStorageInspector, StorageInspectorError


class AndroidStorageInspectorTests(unittest.TestCase):
    def setUp(self):
        self.runner = Mock(return_value=subprocess.CompletedProcess([], 0, "storage data", ""))
        self.inspector = AndroidStorageInspector("adb-test", self.runner)

    def test_runs_fixed_serial_scoped_read_only_checks(self):
        report = self.inspector.collect("SERIAL-1")
        self.assertIn("Volné místo a velikosti", report)
        self.assertIn("Kernel partition table", report)
        self.assertIn("Android storage volumes", report)
        self.assertEqual(self.runner.call_count, 6)
        self.assertEqual(self.runner.call_args_list[-1].args[0], [
            "adb-test", "-s", "SERIAL-1", "shell", "ls", "-la", "/dev/block/by-name"
        ])

    def test_rejects_bad_serial_before_commands(self):
        with self.assertRaises(StorageInspectorError):
            self.inspector.collect("SERIAL;id")
        self.runner.assert_not_called()

    def test_partial_failures_and_timeouts_do_not_discard_report(self):
        self.runner.side_effect = [
            subprocess.CompletedProcess([], 1, "", "permission denied"),
            subprocess.TimeoutExpired("adb", 25),
            subprocess.CompletedProcess([], 0, "mount output", ""),
            subprocess.CompletedProcess([], 0, "disk output", ""),
            subprocess.CompletedProcess([], 0, "volume output", ""),
            subprocess.CompletedProcess([], 0, "partition links", ""),
        ]
        report = self.inspector.collect("SERIAL")
        self.assertIn("permission denied", report["Volné místo a velikosti"])
        self.assertIn("časový limit", report["Kernel partition table"])
        self.assertEqual(report["Připojené souborové systémy"], "mount output")

    def test_requires_adb(self):
        with self.assertRaises(StorageInspectorError):
            AndroidStorageInspector(None).collect("SERIAL")


if __name__ == "__main__":
    unittest.main()
