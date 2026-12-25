import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.core.app_backup import AppBackupError, AppBackupManager


class AppBackupTests(unittest.TestCase):
    def setUp(self):
        self.manager = AppBackupManager("/fake/adb")
        self.manager._adb = lambda: "adb-test"

    def test_lists_only_valid_package_names(self):
        with patch.object(AppBackupManager, "_run", return_value=(
            "package:com.example.one\npackage:com.example_two\npackage:bad name\n", "", 0
        )) as run:
            packages = self.manager.list_packages("SERIAL", third_party_only=True)
        self.assertEqual(packages, ["com.example.one", "com.example_two"])
        self.assertIn("-3", run.call_args.args[0])

    def test_rejects_bad_serial_before_command(self):
        with patch.object(AppBackupManager, "_run") as run:
            with self.assertRaises(AppBackupError):
                self.manager.list_packages("SERIAL;reboot")
        run.assert_not_called()

    def test_exports_package_list_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "apps.csv"
            with patch.object(self.manager, "list_packages", return_value=["com.example.app"]):
                result = self.manager.export_package_list("SERIAL", target)
            self.assertEqual(result, ["com.example.app"])
            with target.open(encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.reader(handle))
            self.assertEqual(rows[1][1], "com.example.app")

    def test_backup_copies_readable_apk_and_writes_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            def fake_run(args, timeout=60):
                if "path" in args:
                    return "package:/data/app/com.example.app/base.apk\n", "", 0
                if "pull" in args:
                    Path(args[-1]).write_bytes(b"apk-test")
                    return "1 file pulled", "", 0
                return "", "unexpected", 1
            with patch.object(self.manager, "list_packages", return_value=["com.example.app"]), \
                 patch.object(AppBackupManager, "_run", side_effect=fake_run):
                result = self.manager.backup_apks("SERIAL", tmp)
            self.assertEqual(len(result), 1)
            self.assertEqual(result[0].status, "ok")
            self.assertTrue(Path(result[0].local_path).is_file())
            self.assertTrue((Path(tmp) / "backup-manifest.csv").is_file())

    def test_backup_manifest_records_unavailable_apk(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(self.manager, "list_packages", return_value=["com.example.app"]), \
                 patch.object(AppBackupManager, "_run", return_value=("", "Permission denied", 1)):
                result = self.manager.backup_apks("SERIAL", tmp)
            self.assertEqual(len(result), 1)
            self.assertEqual(result[0].status, "failed")
            self.assertTrue((Path(tmp) / "backup-manifest.csv").is_file())


if __name__ == "__main__":
    unittest.main()
