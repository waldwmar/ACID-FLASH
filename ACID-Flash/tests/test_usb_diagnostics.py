import json
import unittest
from unittest.mock import patch

from src.core.usb_diagnostics import UsbDiagnostics, UsbDevice, UsbDiagnosticReport


class UsbDiagnosticsTests(unittest.TestCase):
    def test_health_status(self):
        self.assertTrue(UsbDevice("Android", "OK", "USB", "USB\\VID_1234").healthy)
        self.assertFalse(UsbDevice("Unknown", "Error", "USB", "USB\\VID_1234").healthy)

    def test_classifies_known_service_usb_modes_from_names_and_ids(self):
        classify = UsbDiagnostics.classify_service_mode
        self.assertEqual(classify("Qualcomm HS-USB QDLoader 9008", "USB\\VID_05C6&PID_9008"), "Qualcomm EDL / 9008")
        self.assertEqual(classify("MediaTek PreLoader USB VCOM", "USB\\VID_0E8D"), "MediaTek Preloader / BROM")
        self.assertEqual(classify("Apple Mobile Device (DFU Mode)", "USB\\VID_05AC"), "Apple Recovery / DFU")
        self.assertEqual(classify("Android Composite ADB Interface", "USB\\VID_18D1"), "Android ADB")

    @patch("src.core.usb_diagnostics.os.name", "posix")
    def test_non_windows_is_reported_as_unsupported(self):
        report = UsbDiagnostics().scan()
        self.assertFalse(report.supported)
        self.assertIn("Windows", report.message)

    @patch("src.core.usb_diagnostics.os.name", "nt")
    @patch("src.core.usb_diagnostics.subprocess.run")
    def test_parses_windows_pnp_json(self, run):
        run.return_value = type("Result", (), {
            "returncode": 0,
            "stdout": json.dumps({"Name": "Android Composite ADB Interface", "Status": "OK", "DeviceClass": "USB", "InstanceId": "USB\\VID_18D1"}),
            "stderr": "",
        })()
        report = UsbDiagnostics().scan()
        self.assertTrue(report.supported)
        self.assertEqual(len(report.devices), 1)
        self.assertEqual(report.devices[0].name, "Android Composite ADB Interface")
        self.assertEqual(report.devices[0].service_mode, "Android ADB")
        self.assertEqual(report.problem_count, 0)

    @patch("src.core.usb_diagnostics.os.name", "nt")
    @patch("src.core.usb_diagnostics.subprocess.run")
    def test_reports_pnp_errors(self, run):
        run.return_value = type("Result", (), {
            "returncode": 0,
            "stdout": json.dumps([{"Name": "Android Device", "Status": "Error", "DeviceClass": "USB", "InstanceId": "USB\\VID_0000"}]),
            "stderr": "",
        })()
        report = UsbDiagnostics().scan()
        self.assertEqual(report.problem_count, 1)


if __name__ == "__main__":
    unittest.main()
