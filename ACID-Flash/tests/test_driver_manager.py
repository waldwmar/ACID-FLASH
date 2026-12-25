from __future__ import annotations

import subprocess
import tempfile
import unittest
from pathlib import Path

from src.core.driver_manager import DriverManagerError, WindowsDriverManager


class DriverManagerTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        def runner(command, **kwargs):
            self.calls.append((command, kwargs))
            return subprocess.CompletedProcess(command, 0, stdout="Driver package added.", stderr="")
        self.manager = WindowsDriverManager("pnputil.exe", runner=runner, is_windows=True)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

    def test_enumerate_drivers(self):
        result = self.manager.enumerate_drivers()
        self.assertIn("/enum-drivers", result.command)

    def test_enumerate_driver_files(self):
        self.manager.enumerate_drivers(include_files=True)
        self.assertEqual(self.calls[-1][0][1:], ["/enum-drivers", "/files"])

    def test_install_inf(self):
        inf = Path(self.temp.name) / "android_usb.inf"
        inf.write_text("[Version]\n", encoding="utf-8")
        self.manager.install_inf(inf, install_matching=True)
        self.assertEqual(self.calls[-1][0][1], "/add-driver")
        self.assertIn("/install", self.calls[-1][0])

    def test_install_inf_without_auto_match(self):
        inf = Path(self.temp.name) / "device.inf"
        inf.write_text("[Version]\n", encoding="utf-8")
        self.manager.install_inf(inf, install_matching=False)
        self.assertNotIn("/install", self.calls[-1][0])

    def test_reject_non_inf(self):
        file = Path(self.temp.name) / "driver.exe"
        file.write_text("not inf", encoding="utf-8")
        with self.assertRaises(DriverManagerError):
            self.manager.install_inf(file)

    def test_reject_missing_inf(self):
        with self.assertRaises(DriverManagerError):
            self.manager.install_inf(Path(self.temp.name) / "missing.inf")

    def test_install_directory(self):
        folder = Path(self.temp.name) / "drivers"
        folder.mkdir()
        (folder / "a.inf").write_text("[Version]", encoding="utf-8")
        self.manager.install_directory(folder)
        self.assertIn("/subdirs", self.calls[-1][0])

    def test_reject_empty_directory(self):
        folder = Path(self.temp.name) / "empty"
        folder.mkdir()
        with self.assertRaises(DriverManagerError):
            self.manager.install_directory(folder)

    def test_remove_published_driver(self):
        self.manager.remove_driver("oem42.inf")
        self.assertEqual(self.calls[-1][0][1:], ["/delete-driver", "oem42.inf", "/uninstall"])

    def test_force_remove_is_explicit(self):
        self.manager.remove_driver("oem42.inf", force=True)
        self.assertIn("/force", self.calls[-1][0])

    def test_reject_arbitrary_removal_name(self):
        for name in ("usb.inf", "oem.inf", "oem-1.inf", "oem2.inf;del"):
            with self.subTest(name=name), self.assertRaises(DriverManagerError):
                self.manager.remove_driver(name)

    def test_export_driver(self):
        target = Path(self.temp.name) / "export"
        self.manager.export_driver("oem13.inf", target)
        self.assertTrue(target.is_dir())
        self.assertIn("/export-driver", self.calls[-1][0])

    def test_export_all(self):
        target = Path(self.temp.name) / "all"
        self.manager.export_driver("*", target)
        self.assertIn("*", self.calls[-1][0])

    def test_scan_devices(self):
        self.manager.scan_devices()
        self.assertIn("/scan-devices", self.calls[-1][0])

    def test_enable_usb_device(self):
        instance = r"USB\VID_18D1&PID_4EE7\ABC123"
        self.manager.device_action("enable", instance)
        self.assertEqual(self.calls[-1][0][1:], ["/enable-device", instance])

    def test_disable_usb_device(self):
        instance = r"USBSTOR\DISK&VEN_TEST\123"
        self.manager.device_action("disable", instance)
        self.assertEqual(self.calls[-1][0][1:], ["/disable-device", instance])

    def test_restart_usb_device(self):
        instance = r"USB\VID_18D1&PID_4EE7\ABC123"
        self.manager.device_action("restart", instance)
        self.assertEqual(self.calls[-1][0][1], "/restart-device")

    def test_reject_arbitrary_pnp_device_id(self):
        for instance in (r"PCI\VEN_1234", "not-an-id", r"USB\bad;command", "-evil"):
            with self.subTest(instance=instance), self.assertRaises(DriverManagerError):
                self.manager.device_action("disable", instance)

    def test_reject_unknown_device_action(self):
        with self.assertRaises(DriverManagerError):
            self.manager.device_action("remove", r"USB\VID_18D1&PID_4EE7\ABC123")

    def test_non_windows(self):
        manager = WindowsDriverManager("pnputil.exe", runner=lambda *_a, **_k: None, is_windows=False)
        with self.assertRaises(DriverManagerError):
            manager.enumerate_drivers()

    def test_access_denied_guidance(self):
        def denied(command, **kwargs):
            return subprocess.CompletedProcess(command, 5, stdout="", stderr="Access is denied")
        manager = WindowsDriverManager("pnputil.exe", runner=denied, is_windows=True)
        with self.assertRaisesRegex(DriverManagerError, "správce Windows"):
            manager.enumerate_drivers()


if __name__ == "__main__":
    unittest.main()
