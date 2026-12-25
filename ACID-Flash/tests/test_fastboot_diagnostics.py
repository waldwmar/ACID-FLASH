import subprocess
import unittest
from unittest.mock import Mock

from src.core.fastboot_diagnostics import FastbootDiagnostics, FastbootDiagnosticsError


class FastbootDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.runner = Mock()
        self.diagnostics = FastbootDiagnostics("fastboot-test", self.runner)

    def test_collect_uses_only_allowlisted_serial_scoped_getvar(self):
        def run(args, **kwargs):
            variable = args[-1]
            values = {
                "product": "pixel-test", "current-slot": "a", "unlocked": "yes",
                "is-userspace": "no", "secure": "yes", "slot-count": "2",
            }
            value = values.get(variable)
            output = f"(bootloader) {variable}: {value}" if value is not None else "FAILED (remote: unknown variable)"
            return subprocess.CompletedProcess(args, 0 if value is not None else 1, "", output)
        self.runner.side_effect = run
        report = self.diagnostics.collect("SERIAL-1")
        self.assertEqual(report["Produkt"], "pixel-test")
        self.assertEqual(report["Aktivní slot"], "a")
        self.assertIn("odemčený", report["Interpretace bootloaderu"])
        self.assertEqual(self.runner.call_count, len(self.diagnostics.VARIABLES) + len(self.diagnostics.PARTITIONS))
        for call in self.runner.call_args_list:
            args = call.args[0]
            self.assertEqual(args[:3], ["fastboot-test", "-s", "SERIAL-1"])
            self.assertEqual(args[3], "getvar")
            self.assertIn(args[4], {item[1] for item in self.diagnostics.VARIABLES + self.diagnostics.PARTITIONS})

    def test_uses_stderr_and_parses_fastbootd(self):
        def run(args, **kwargs):
            variable = args[-1]
            value = "yes" if variable == "is-userspace" else "no" if variable == "unlocked" else "ok"
            return subprocess.CompletedProcess(args, 0, "", f"(bootloader) {variable}: {value}")
        self.runner.side_effect = run
        report = self.diagnostics.collect("SERIAL")
        self.assertIn("FastbootD", report["Interpretace režimu"])
        self.assertIn("zamčený", report["Interpretace bootloaderu"])

    def test_custom_getvar_all_returns_full_bootloader_output(self):
        self.runner.return_value = subprocess.CompletedProcess(
            ["fastboot-test"], 0, "", "(bootloader) product: test\n(bootloader) partition-size:boot: 0x1000"
        )
        report = self.diagnostics.custom_getvar("SERIAL", "all")
        self.assertIn("getvar all", report)
        self.assertIn("product: test", report)
        self.assertIn("partition-size:boot", report)
        self.assertEqual(self.runner.call_args.args[0], [
            "fastboot-test", "-s", "SERIAL", "getvar", "all"
        ])

    def test_custom_getvar_accepts_vendor_variables(self):
        self.runner.return_value = subprocess.CompletedProcess([], 0, "", "(bootloader) vendor-sku: sku2")
        report = self.diagnostics.custom_getvar("SERIAL", "vendor-sku")
        self.assertIn("vendor-sku: sku2", report)

    def test_custom_getvar_rejects_command_injection(self):
        for variable in ("product;reboot", "--help", "a b", "../boot"):
            with self.subTest(variable=variable), self.assertRaises(FastbootDiagnosticsError):
                self.diagnostics.custom_getvar("SERIAL", variable)
        self.runner.assert_not_called()

    def test_timeout_keeps_partial_report(self):
        self.runner.side_effect = [subprocess.TimeoutExpired("fastboot", 6)] + [
            subprocess.CompletedProcess([], 1, "", "unknown")
            for _ in range(len(self.diagnostics.VARIABLES) + len(self.diagnostics.PARTITIONS) - 1)
        ]
        report = self.diagnostics.collect("SERIAL")
        self.assertIn("Časový limit", report["Produkt"])
        self.assertIn("Poznámka", report)

    def test_rejects_bad_serial_before_execution(self):
        with self.assertRaises(FastbootDiagnosticsError):
            self.diagnostics.collect("SERIAL;reboot")
        self.runner.assert_not_called()

    def test_requires_fastboot(self):
        with self.assertRaises(FastbootDiagnosticsError):
            FastbootDiagnostics(None).collect("SERIAL")


if __name__ == "__main__":
    unittest.main()
