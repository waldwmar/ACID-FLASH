import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from src.core.termux_workspace import TermuxWorkspace, TermuxWorkspaceError


class TermuxWorkspaceTests(unittest.TestCase):
    def test_generates_only_allowlisted_package_script(self):
        script = TermuxWorkspace.generate_setup_script(["git", "python", "openssh"], True, True)
        self.assertIn("pkg update", script)
        self.assertIn("pkg upgrade", script)
        self.assertIn("pkg install git python openssh", script)
        self.assertTrue(script.startswith("#!/data/data/com.termux/files/usr/bin/bash"))

    def test_rejects_untrusted_package_argument(self):
        with self.assertRaises(TermuxWorkspaceError):
            TermuxWorkspace.generate_setup_script(["git; rm -rf /"])

    def test_inspects_termux_and_api_plugins(self):
        def runner(command, **kwargs):
            package = command[-1]
            if command[-3:-1] == ["pm", "path"]:
                return subprocess.CompletedProcess(command, 0 if package in {"com.termux","com.termux.api"} else 1,
                    "package:/data/app/base.apk\n" if package in {"com.termux","com.termux.api"} else "", "")
            if command[-3:-1] == ["dumpsys", "package"]:
                return subprocess.CompletedProcess(command, 0, "versionName=0.118.3 versionCode=123\n", "")
            if command[-1] == "get-state":
                return subprocess.CompletedProcess(command, 0, "device\n", "")
            return subprocess.CompletedProcess(command, 0, "", "")
        result = TermuxWorkspace("adb", runner=runner).inspect_device("SER123")
        installed = {item.package_id: item.installed for item in result}
        self.assertTrue(installed["com.termux"])
        self.assertTrue(installed["com.termux.api"])
        self.assertFalse(installed["com.termux.boot"])

    def test_compares_apk_signature_fingerprints(self):
        with tempfile.TemporaryDirectory() as temp:
            a, b = Path(temp)/"a.apk", Path(temp)/"b.apk"
            a.write_bytes(b"a")
            b.write_bytes(b"b")
            def runner(command, **kwargs):
                digest = "a" * 64
                return subprocess.CompletedProcess(command, 0, f"Signer #1 certificate SHA-256 digest: {digest}\\n", "")
            result = TermuxWorkspace("adb", "apksigner", runner).compare_apk_signatures([a, b])
            self.assertTrue(result.compatible)

    def test_reports_mixed_signature_sources(self):
        with tempfile.TemporaryDirectory() as temp:
            first, second = Path(temp)/"first.apk", Path(temp)/"second.apk"
            first.write_bytes(b"a"); second.write_bytes(b"b")
            def runner(command, **kwargs):
                digest = "a" * 64 if command[-1].endswith("first.apk") else "b" * 64
                return subprocess.CompletedProcess(command, 0, f"certificate SHA-256 digest: {digest}\n", "")
            result = TermuxWorkspace("adb", "apksigner", runner).compare_apk_signatures([first,second])
            self.assertFalse(result.compatible)
            self.assertIn("certifikáty se liší", result.message)

    def test_stage_script_checks_authorized_device(self):
        runner = Mock(return_value=subprocess.CompletedProcess([], 1, "unauthorized\n", ""))
        with tempfile.TemporaryDirectory() as temp:
            script=Path(temp)/"setup.sh"; script.write_text("echo ok\n")
            with self.assertRaisesRegex(TermuxWorkspaceError, "autorizováno"):
                TermuxWorkspace("adb", runner=runner).stage_script("SER123", script)
        self.assertEqual(runner.call_count, 1)


if __name__ == "__main__":
    unittest.main()
