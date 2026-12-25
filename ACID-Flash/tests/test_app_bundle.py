import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import Mock

from src.core.app_bundle import AppBundleManager, AppBundleError


class AppBundleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.adb = self.root / "adb"
        self.adb.write_text("adb", encoding="utf-8")
        self.jar = self.root / "bundletool-all.jar"
        with zipfile.ZipFile(self.jar, "w") as archive:
            archive.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\n")
            archive.writestr("bundletool/Main.class", b"class")
        self.aab = self.root / "test.aab"
        with zipfile.ZipFile(self.aab, "w") as archive:
            archive.writestr("BundleConfig.pb", b"cfg")
            archive.writestr("base/manifest/AndroidManifest.xml", b"manifest")
        self.output = self.root / "test.apks"
        self.java = self.root / "java"
        self.java.write_text("java", encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def manager(self, runner):
        return AppBundleManager(str(self.adb), str(self.java), runner)

    def test_build_apks_targets_selected_device_and_validates_result(self):
        def runner(args, **kwargs):
            if args[1:] == ["-s", "SERIAL", "get-state"]:
                return subprocess.CompletedProcess(args, 0, "device", "")
            with zipfile.ZipFile(self.output, "w") as archive:
                archive.writestr("toc.pb", b"toc")
                archive.writestr("splits/base-master.apk", b"apk")
            return subprocess.CompletedProcess(args, 0, "Built", "")
        run = Mock(side_effect=runner)
        result = self.manager(run).build_for_device("SERIAL", self.aab, self.output, self.jar)
        self.assertEqual(result, self.output.resolve())
        command = run.call_args.args[0]
        self.assertIn("build-apks", command)
        self.assertIn("--connected-device", command)
        self.assertIn("--device-id=SERIAL", command)

    def test_existing_output_requires_overwrite(self):
        self.output.write_bytes(b"old")
        with self.assertRaisesRegex(AppBundleError, "už existuje"):
            self.manager(Mock()).build_for_device("SERIAL", self.aab, self.output, self.jar)

    def test_bad_aab_rejected(self):
        bad = self.root / "bad.aab"
        with zipfile.ZipFile(bad, "w") as archive:
            archive.writestr("some/file", b"x")
        with self.assertRaises(AppBundleError):
            AppBundleManager.inspect_aab(bad)

    def test_invalid_serial_rejected_before_runner(self):
        runner = Mock()
        with self.assertRaises(AppBundleError):
            self.manager(runner).build_for_device("bad;serial", self.aab, self.output, self.jar)
        runner.assert_not_called()

    def test_non_ready_device_rejected(self):
        runner = Mock(return_value=subprocess.CompletedProcess([], 1, "unauthorized", ""))
        with self.assertRaisesRegex(AppBundleError, "autorizované"):
            self.manager(runner).build_for_device("SERIAL", self.aab, self.output, self.jar)

    def test_output_must_be_apks(self):
        with self.assertRaisesRegex(AppBundleError, "příponu .apks"):
            self.manager(Mock()).build_for_device("SERIAL", self.aab, self.root / "out.zip", self.jar)


if __name__ == "__main__":
    unittest.main()
