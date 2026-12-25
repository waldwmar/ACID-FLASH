import subprocess
import unittest
from unittest.mock import Mock

from src.core.ios_device_diagnostics import IOSDeviceDiagnostics, IOSDeviceDiagnosticsError


class IOSDeviceDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.runner = Mock()
        self.tools = IOSDeviceDiagnostics("/tools", self.runner)
        self.tools._tool = Mock(side_effect=lambda name: f"/tools/{name}.exe")

    def test_lists_valid_usb_udids(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0,
            "0123456789abcdef0123456789abcdef01234567\nnot-a-udid\n0123456789abcdef\n", "")
        devices = self.tools.list_devices()
        self.assertEqual([d.udid for d in devices], [
            "0123456789abcdef", "0123456789abcdef0123456789abcdef01234567"
        ])
        self.assertEqual(self.runner.call_args.args[0], ["/tools/idevice_id.exe", "-l"])

    def test_validates_udid_before_info_queries(self):
        with self.assertRaises(IOSDeviceDiagnosticsError):
            self.tools.inspect_device("abc;reboot")
        self.runner.assert_not_called()

    def test_inspects_selected_keys_only_and_redacts_full_udid(self):
        self.runner.side_effect = [
            subprocess.CompletedProcess([], 0, "iPad", ""),
            subprocess.CompletedProcess([], 0, "iPad", ""),
            subprocess.CompletedProcess([], 0, "iPad14,3", ""),
            subprocess.CompletedProcess([], 0, "17.2", ""),
            subprocess.CompletedProcess([], 0, "21C62", ""),
            subprocess.CompletedProcess([], 1, "", "unknown key"),
            subprocess.CompletedProcess([], 0, "J507AP", ""),
            subprocess.CompletedProcess([], 0, "Activated", ""),
        ]
        udid = "0123456789abcdef0123456789abcdef01234567"
        report = self.tools.inspect_device(udid)
        self.assertEqual(report["Produkt"], "iPad14,3")
        self.assertEqual(report["Verze iOS/iPadOS"], "17.2")
        self.assertNotEqual(report["Identifikátor zařízení"], udid)
        for call in self.runner.call_args_list:
            args = call.args[0]
            self.assertEqual(args[0], "/tools/ideviceinfo.exe")
            self.assertEqual(args[1:3], ["-u", udid])
            self.assertEqual(args[3], "-k")
            self.assertIn(args[4], {key for _, key in self.tools.INFO_KEYS})

    def test_recovery_report_keeps_mode_and_redacts_ecid_imei(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0, "",
            "MODE: DFU\nPRODUCT: iPad14,3\nMODEL: J507AP\nECID: 0x12345678\nIMEI: 123456789012345\nSRTG: iBoot-9999.0.0.1.2\n")
        report = self.tools.inspect_recovery()
        self.assertEqual(report["MODE"], "DFU")
        self.assertEqual(report["PRODUCT"], "iPad14,3")
        text = "\n".join(report.values())
        self.assertNotIn("12345678", text)
        self.assertNotIn("123456789012345", text)

    def test_no_recovery_device_returns_clear_status(self):
        self.runner.return_value = subprocess.CompletedProcess([], 1, "", "ERROR: No device found")
        report = self.tools.inspect_recovery()
        self.assertIn("nebylo detekováno", report["Stav"])

    def test_missing_tool_is_reported(self):
        self.tools._tool = Mock(return_value=None)
        with self.assertRaises(IOSDeviceDiagnosticsError):
            self.tools.list_devices()

    def test_tool_timeout_is_bounded(self):
        self.runner.side_effect = subprocess.TimeoutExpired("idevice_id", 15)
        with self.assertRaisesRegex(IOSDeviceDiagnosticsError, "časový limit"):
            self.tools.list_devices()


if __name__ == "__main__":
    unittest.main()
