import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.core.adb_file_manager import ADBFileError, ADBFileManager


class ADBFileManagerTests(unittest.TestCase):
    def setUp(self):
        self.manager = ADBFileManager("/fake/adb")
        self.manager._adb = lambda: "adb-test"

    def test_normalizes_full_device_paths(self):
        self.assertEqual(self.manager.normalize_remote_path("/sdcard/Download"), "/sdcard/Download")
        self.assertEqual(self.manager.normalize_remote_path("Download"), "/sdcard/Download")
        self.assertEqual(self.manager.normalize_remote_path("/data/app"), "/data/app")
        self.assertEqual(self.manager.normalize_remote_path("/sdcard/../data"), "/data")
        self.assertEqual(self.manager.normalize_remote_path("/"), "/")
        with self.assertRaises(ADBFileError):
            self.manager.normalize_remote_path("/data\nmalicious")

    def test_lists_android_ls_entries(self):
        listing = (
            "total 12\n"
            "drwxrwx--x 3 root sdcard_rw 4096 2026-12-21 12:00 Download\n"
            "-rw-rw---- 1 root sdcard_rw 1024 2026-12-21 12:01 hello world.txt\n"
        )
        with patch.object(ADBFileManager, "_run", return_value=(listing, "", 0)) as run:
            entries = self.manager.list_directory("SERIAL", "/sdcard")
        self.assertEqual(len(entries), 2)
        self.assertTrue(entries[0].is_dir)
        self.assertEqual(entries[1].name, "hello world.txt")
        self.assertEqual(entries[1].size, 1024)
        self.assertIn("/sdcard", run.call_args.args[0][-1])

    def test_push_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "notes.txt"
            source.write_text("x", encoding="utf-8")
            with patch.object(ADBFileManager, "_shell", return_value=("", "", 0)):
                with self.assertRaises(ADBFileError):
                    self.manager.push("SERIAL", source, "/sdcard/Download")

    def test_push_fails_closed_when_existence_check_is_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "notes.txt"
            source.write_text("x", encoding="utf-8")
            with patch.object(ADBFileManager, "_shell", return_value=("", "device unauthorized", 1)), \
                 patch.object(ADBFileManager, "_run") as run:
                with self.assertRaises(ADBFileError):
                    self.manager.push("SERIAL", source, "/sdcard/Download")
            run.assert_not_called()

    def test_push_accepts_system_paths_when_device_allows_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "notes.txt"
            source.write_text("x", encoding="utf-8")
            with patch.object(ADBFileManager, "_shell", return_value=("", "", 1)), \
                 patch.object(ADBFileManager, "_run", return_value=("1 file pushed", "", 0)) as run:
                self.manager.push("SERIAL", source, "/data/local/tmp")
            self.assertIn("/data/local/tmp/notes.txt", run.call_args.args[0][-1])

    def test_list_fails_when_adb_fails(self):
        with patch.object(ADBFileManager, "_run", return_value=("", "device unauthorized", 1)):
            with self.assertRaises(ADBFileError):
                self.manager.list_directory("SERIAL", "/sdcard")


if __name__ == "__main__":
    unittest.main()
