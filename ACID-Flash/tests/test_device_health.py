import subprocess
import unittest
from unittest.mock import Mock

from src.core.device_health import DeviceHealthMonitor, DeviceHealthError


class DeviceHealthTests(unittest.TestCase):
    def setUp(self):
        self.runner = Mock(return_value=subprocess.CompletedProcess([], 0, "health data", ""))
        self.monitor = DeviceHealthMonitor("adb-test", self.runner)

    def test_runs_fixed_serial_scoped_checks(self):
        result = self.monitor.collect("SERIAL")
        self.assertIn("Baterie", result)
        self.assertIn("Teploty", result)
        self.assertEqual(self.runner.call_args.args[0], ["adb-test", "-s", "SERIAL", "shell", "dumpsys", "wifi"])
        self.assertEqual(len(result), 7)

    def test_rejects_bad_serial_before_commands(self):
        with self.assertRaises(DeviceHealthError):
            self.monitor.collect("SERIAL;id")
        self.runner.assert_not_called()

    def test_timeout_is_reported_without_aborting_all_checks(self):
        self.runner.side_effect = [subprocess.TimeoutExpired("adb", 25)] + [
            subprocess.CompletedProcess([], 0, "ok", "") for _ in range(6)
        ]
        result = self.monitor.collect("SERIAL")
        self.assertIn("časový limit", result["Baterie"])
        self.assertEqual(result["Wi-Fi"], "ok")


if __name__ == "__main__":
    unittest.main()
