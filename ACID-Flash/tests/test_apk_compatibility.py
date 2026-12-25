import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import Mock

from src.core.apk_compatibility import APKCompatibilityAnalyzer, APKCompatibilityError


class APKCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.sdk = self.root / "sdk"
        tools = self.sdk / "build-tools" / "36.0.0"
        tools.mkdir(parents=True)
        (tools / "aapt").write_text("tool", encoding="utf-8")
        (tools / "apksigner").write_text("tool", encoding="utf-8")
        self.adb = self.root / "adb"
        self.adb.write_text("tool", encoding="utf-8")
        self.apk = self.root / "demo.apk"
        self.apk.write_bytes(b"not parsed by analyzer; AAPT is mocked")
        self.calls = []

        def runner(args, **kwargs):
            self.calls.append(args)
            if args[1:] == ["-s", "SERIAL", "get-state"]:
                return subprocess.CompletedProcess(args, 0, "device\n", "")
            if args[1:] == ["-s", "SERIAL", "shell", "getprop"]:
                props = """[ro.product.model]: [Pixel Test]
[ro.product.manufacturer]: [Google]
[ro.build.version.release]: [16]
[ro.build.version.sdk]: [36]
[ro.product.cpu.abilist]: [arm64-v8a,armeabi-v7a]
[ro.sf.lcd_density]: [420]
"""
                return subprocess.CompletedProcess(args, 0, props, "")
            if args[1:] == ["-s", "SERIAL", "shell", "pm", "list", "features"]:
                return subprocess.CompletedProcess(args, 0, "feature:android.hardware.camera\nfeature:android.hardware.location\n", "")
            if args[1:3] == ["dump", "badging"]:
                output = """package: name='com.example.demo' versionCode='1' versionName='1.0'
sdkVersion:'23'
targetSdkVersion:'35'
native-code: 'arm64-v8a' 'armeabi-v7a'
uses-feature: name='android.hardware.camera' required='true'
uses-feature: name='android.hardware.nfc' required='false'
"""
                return subprocess.CompletedProcess(args, 0, output, "")
            if args[1:4] == ["verify", "--verbose", "--print-certs"]:
                return subprocess.CompletedProcess(args, 0, "Verified using v2 scheme (APK Signature Scheme v2): true\nSigner #1 certificate SHA-256 digest: ABCD1234\n", "")
            raise AssertionError(args)

        self.runner = Mock(side_effect=runner)
        self.analyzer = APKCompatibilityAnalyzer(str(self.adb), self.sdk, self.runner)

    def tearDown(self):
        self.temp.cleanup()

    def test_device_profile_and_apk_preflight_pass(self):
        report = self.analyzer.analyze("SERIAL", self.apk)
        self.assertTrue(report.compatible)
        self.assertTrue(report.signature_verified)
        self.assertEqual(report.package, "com.example.demo")
        self.assertEqual(report.device.sdk_level, 36)
        self.assertEqual(report.device.abis, ("arm64-v8a", "armeabi-v7a"))
        self.assertEqual(report.signer_sha256, ("ABCD1234",))

    def test_required_feature_missing_is_blocking(self):
        self.runner.side_effect = None
        original = self.runner._mock_wraps
        def runner(args, **kwargs):
            if args[1:] == ["-s", "SERIAL", "get-state"]:
                return subprocess.CompletedProcess(args, 0, "device", "")
            if args[1:] == ["-s", "SERIAL", "shell", "getprop"]:
                return subprocess.CompletedProcess(args, 0, "[ro.build.version.sdk]: [36]\n[ro.product.cpu.abilist]: [arm64-v8a]\n", "")
            if args[1:] == ["-s", "SERIAL", "shell", "pm", "list", "features"]:
                return subprocess.CompletedProcess(args, 0, "feature:android.hardware.camera\n", "")
            if args[1:3] == ["dump", "badging"]:
                return subprocess.CompletedProcess(args, 0, "package: name='com.example.demo'\nsdkVersion:'23'\nuses-feature: name='android.hardware.nfc'\n", "")
            if args[1:4] == ["verify", "--verbose", "--print-certs"]:
                return subprocess.CompletedProcess(args, 0, "Verified using v2 scheme (APK Signature Scheme v2): true", "")
            raise AssertionError(args)
        self.analyzer._runner = runner
        report = self.analyzer.analyze("SERIAL", self.apk)
        self.assertFalse(report.compatible)
        self.assertIn("android.hardware.nfc", report.errors[0])

    def test_min_sdk_and_abi_mismatch_are_blocking(self):
        def runner(args, **kwargs):
            if args[1:] == ["-s", "SERIAL", "get-state"]:
                return subprocess.CompletedProcess(args, 0, "device", "")
            if args[1:] == ["-s", "SERIAL", "shell", "getprop"]:
                return subprocess.CompletedProcess(args, 0, "[ro.build.version.sdk]: [21]\n[ro.product.cpu.abilist]: [armeabi-v7a]\n", "")
            if args[1:] == ["-s", "SERIAL", "shell", "pm", "list", "features"]:
                return subprocess.CompletedProcess(args, 0, "", "")
            if args[1:3] == ["dump", "badging"]:
                return subprocess.CompletedProcess(args, 0, "package: name='com.example.demo'\nsdkVersion:'23'\nnative-code: 'arm64-v8a'\n", "")
            if args[1:4] == ["verify", "--verbose", "--print-certs"]:
                return subprocess.CompletedProcess(args, 0, "Verified using v2 scheme (APK Signature Scheme v2): true", "")
            raise AssertionError(args)
        self.analyzer._runner = runner
        report = self.analyzer.analyze("SERIAL", self.apk)
        self.assertEqual(len(report.errors), 2)
        self.assertTrue(any("API 21" in item for item in report.errors))
        self.assertTrue(any("arm64-v8a" in item for item in report.errors))

    def test_bad_serial_rejected_without_command(self):
        with self.assertRaises(APKCompatibilityError):
            self.analyzer.inspect_device("SERIAL;id")
        self.runner.assert_not_called()

    def test_missing_aapt_fails_with_sdk_guidance(self):
        analyzer = APKCompatibilityAnalyzer(str(self.adb), self.root / "missing", self.runner)
        with self.assertRaisesRegex(APKCompatibilityError, "AAPT nebylo nalezeno"):
            analyzer.analyze("SERIAL", self.apk)

    def test_parser_rejects_bad_package_metadata(self):
        with self.assertRaises(APKCompatibilityError):
            APKCompatibilityAnalyzer._parse_badging("sdkVersion:'23'\n")

    def test_optional_feature_does_not_block_install(self):
        self.assertEqual(
            APKCompatibilityAnalyzer._parse_badging(
                "package: name='com.example.demo'\nuses-feature: name='android.hardware.nfc' required='false'\n"
            )["features"],
            (),
        )


if __name__ == "__main__":
    unittest.main()
