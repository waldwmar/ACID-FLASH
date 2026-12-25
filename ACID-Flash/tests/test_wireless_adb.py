import subprocess
import unittest
from unittest.mock import Mock

from src.core.wireless_adb import WirelessADBManager, WirelessADBError


class WirelessADBTests(unittest.TestCase):
    def setUp(self):
        self.runner = Mock(return_value=subprocess.CompletedProcess([], 0, "Successfully paired to 192.168.1.10:37123 code 123456\n", ""))
        self.manager = WirelessADBManager("adb-test", self.runner)

    def test_pair_uses_endpoint_and_redacts_pairing_code(self):
        output = self.manager.pair("192.168.1.10", "37123", "123456")
        self.assertIn("[SKRYTÝ KÓD]", output)
        self.assertNotIn("123456", output)
        self.assertEqual(self.runner.call_args.args[0], ["adb-test", "pair", "192.168.1.10:37123", "123456"])

    def test_pair_rejects_bad_code_or_endpoint(self):
        with self.assertRaises(WirelessADBError):
            self.manager.pair("192.168.1.10", 37123, "12345")
        with self.assertRaises(WirelessADBError):
            self.manager.connect("192.168.1.10;whoami", 5555)
        with self.assertRaises(WirelessADBError):
            self.manager.connect("192.168.1.10", 65536)
        self.runner.assert_not_called()

    def test_connect_and_disconnect_use_fixed_adb_commands(self):
        self.manager.connect("PHONE.local", 5555)
        self.assertEqual(self.runner.call_args.args[0], ["adb-test", "connect", "phone.local:5555"])
        self.manager.disconnect("PHONE.local", 5555)
        self.assertEqual(self.runner.call_args.args[0], ["adb-test", "disconnect", "phone.local:5555"])

    def test_ipv6_must_be_bracketed(self):
        endpoint = self.manager.endpoint("[fe80::1]", 5555)
        self.assertEqual(endpoint, "[fe80::1]:5555")
        with self.assertRaises(WirelessADBError):
            self.manager.endpoint("fe80::1", 5555)

    def test_adb_failure_is_reported(self):
        self.runner.return_value = subprocess.CompletedProcess([], 1, "", "failed to connect")
        with self.assertRaisesRegex(WirelessADBError, "failed to connect"):
            self.manager.connect("192.168.1.10", 5555)


if __name__ == "__main__":
    unittest.main()
