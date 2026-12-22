import subprocess
import unittest
from unittest.mock import Mock

from src.core.device_control import DeviceControlManager, DeviceControlError


class DeviceControlTests(unittest.TestCase):
    def setUp(self):
        self.runner = Mock(return_value=subprocess.CompletedProcess([], 0, "", ""))
        self.manager = DeviceControlManager("adb-test", self.runner)

    def test_reboot_targets_are_serial_scoped(self):
        expected = {
            "System": ["adb-test", "-s", "SERIAL", "reboot"],
            "Recovery": ["adb-test", "-s", "SERIAL", "reboot", "recovery"],
            "Bootloader": ["adb-test", "-s", "SERIAL", "reboot", "bootloader"],
            "FastbootD": ["adb-test", "-s", "SERIAL", "reboot", "fastboot"],
        }
        for target, command in expected.items():
            self.manager.reboot("SERIAL", target)
            self.assertEqual(self.runner.call_args.args[0], command)

    def test_rejects_invalid_serial_and_target(self):
        with self.assertRaises(DeviceControlError):
            self.manager.reboot("SERIAL;erase", "Recovery")
        with self.assertRaises(DeviceControlError):
            self.manager.reboot("SERIAL", "EDL")
        self.runner.assert_not_called()

    def test_missing_adb(self):
        with self.assertRaises(DeviceControlError):
            DeviceControlManager(None).reboot("SERIAL", "System")

    def test_adb_error_is_reported(self):
        self.runner.return_value = subprocess.CompletedProcess([], 1, "", "device offline")
        with self.assertRaisesRegex(DeviceControlError, "device offline"):
            self.manager.reboot("SERIAL", "Recovery")


if __name__ == "__main__":
    unittest.main()
