import subprocess
import unittest
from unittest.mock import Mock

from src.core.network_diagnostics import AndroidNetworkDiagnostics, NetworkDiagnosticsError


class AndroidNetworkDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.runner = Mock(return_value=subprocess.CompletedProcess([], 0, "ok", ""))
        self.monitor = AndroidNetworkDiagnostics("adb-test", self.runner)

    def test_collect_runs_serial_scoped_fixed_checks_and_dns_probes(self):
        report = self.monitor.collect("SERIAL-1", "example.com")
        self.assertIn("IP adresy a rozhraní", report)
        self.assertIn("DNS resolvery", report)
        self.assertIn("Ping – IP (1.1.1.1)", report)
        self.assertIn("Ping – DNS (example.com)", report)
        self.assertEqual(self.runner.call_count, 10)
        first = self.runner.call_args_list[0].args[0]
        self.assertEqual(first, ["adb-test", "-s", "SERIAL-1", "shell", "ip", "-f", "inet", "addr", "show"])
        last = self.runner.call_args_list[-1].args[0]
        self.assertEqual(last[-1], "example.com")

    def test_rejects_bad_serial_before_commands(self):
        with self.assertRaises(NetworkDiagnosticsError):
            self.monitor.collect("SERIAL;id")
        self.runner.assert_not_called()

    def test_rejects_injection_in_host(self):
        for host in ("example.com;id", "-c 99", "foo bar", "a..b"):
            with self.subTest(host=host):
                with self.assertRaises(NetworkDiagnosticsError):
                    self.monitor.collect("SERIAL", host)
        self.runner.assert_not_called()

    def test_host_accepts_ip_and_valid_domain(self):
        self.assertEqual(self.monitor.validate_host("1.1.1.1"), "1.1.1.1")
        self.assertEqual(self.monitor.validate_host("Example.COM."), "Example.COM")

    def test_per_check_timeout_is_recorded(self):
        self.runner.side_effect = [subprocess.TimeoutExpired("adb", 30)] + [
            subprocess.CompletedProcess([], 0, "ok", "") for _ in range(9)
        ]
        report = self.monitor.collect("SERIAL")
        self.assertIn("časový limit", report["IP adresy a rozhraní"])


if __name__ == "__main__":
    unittest.main()
