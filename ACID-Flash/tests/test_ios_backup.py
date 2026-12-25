import hashlib
import plistlib
import sqlite3
import tempfile
import sys
from types import SimpleNamespace
import unittest
from pathlib import Path
from unittest.mock import patch

from src.core.ios_backup import IOSBackupError, IOSBackupManager


class IOSBackupTests(unittest.TestCase):
    def make_backup(self, root: Path, encrypted: bool = False) -> tuple[Path, str, bytes]:
        root.mkdir(parents=True, exist_ok=True)
        (root / "Info.plist").write_bytes(plistlib.dumps({
            "Device Name": "Test iPhone",
            "Product Type": "iPhone15,2",
            "Product Version": "18.1",
            "Last Backup Date": "2026-12-20",
        }))
        (root / "Manifest.plist").write_bytes(plistlib.dumps({"IsEncrypted": encrypted}))
        file_id = hashlib.sha1(b"HomeDomain-Library/test.txt").hexdigest()
        payload = b"hello backup"
        if not encrypted:
            db = sqlite3.connect(root / "Manifest.db")
            db.execute("CREATE TABLE Files (fileID TEXT PRIMARY KEY, domain TEXT, relativePath TEXT, flags INTEGER, file BLOB)")
            db.execute(
                "INSERT INTO Files(fileID, domain, relativePath, flags, file) VALUES (?, ?, ?, ?, ?)",
                (file_id, "HomeDomain", "Library/test.txt", 1, plistlib.dumps({"Size": len(payload)})),
            )
            db.commit()
            db.close()
            file_dir = root / file_id[:2]
            file_dir.mkdir()
            (file_dir / file_id).write_bytes(payload)
        return root, file_id, payload

    def test_inspects_unencrypted_backup_metadata_and_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, file_id, payload = self.make_backup(Path(tmp) / "backup")
            manager = IOSBackupManager()
            metadata = manager.inspect_backup(root)
            records = manager.list_files(root)
            self.assertEqual(metadata.device_name, "Test iPhone")
            self.assertFalse(metadata.encrypted)
            self.assertEqual(metadata.file_count, 1)
            self.assertEqual(records[0].file_id, file_id)
            self.assertEqual(records[0].size, len(payload))

    def test_encrypted_backup_is_detected_without_opening_manifest_db(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, _, _ = self.make_backup(Path(tmp) / "backup", encrypted=True)
            manager = IOSBackupManager()
            metadata = manager.inspect_backup(root)
            self.assertTrue(metadata.encrypted)
            with self.assertRaises(IOSBackupError):
                manager.list_files(root)

    def test_exports_selected_file_and_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, file_id, payload = self.make_backup(Path(tmp) / "backup")
            manager = IOSBackupManager()
            record = manager.list_files(root)[0]
            target = Path(tmp) / "export" / "test.txt"
            output, size, digest = manager.export_file(root, record, target)
            self.assertEqual(Path(output).read_bytes(), payload)
            self.assertEqual(size, len(payload))
            self.assertEqual(digest, hashlib.sha256(payload).hexdigest())
            with self.assertRaises(IOSBackupError):
                manager.export_file(root, record, target)

    def test_exports_index_csv_without_overwriting(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, _, _ = self.make_backup(Path(tmp) / "backup")
            manager = IOSBackupManager()
            target = Path(tmp) / "files.csv"
            self.assertEqual(manager.export_index_csv(root, target), 1)
            self.assertIn("relative_path", target.read_text(encoding="utf-8-sig"))
            with self.assertRaises(IOSBackupError):
                manager.export_index_csv(root, target)

    def test_discovers_valid_backups_from_default_locations_and_skips_noise(self):
        with tempfile.TemporaryDirectory() as tmp:
            backup_root = Path(tmp) / "MobileSync" / "Backup"
            self.make_backup(backup_root / "device-backup")
            (backup_root / "not-a-backup").mkdir()
            with patch.object(IOSBackupManager, "default_backup_locations", return_value=(backup_root,)):
                found = IOSBackupManager().discover_backups()
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].device_name, "Test iPhone")
        self.assertTrue(found[0].path.endswith("device-backup"))

    def test_discovery_ignores_symlinked_backup_candidates(self):
        with tempfile.TemporaryDirectory() as tmp:
            backup_root = Path(tmp) / "Backup"
            actual, _, _ = self.make_backup(Path(tmp) / "actual")
            backup_root.mkdir()
            link = backup_root / "linked"
            try:
                link.symlink_to(actual, target_is_directory=True)
            except (OSError, NotImplementedError):
                self.skipTest("Symlinks are unavailable in this environment")
            with patch.object(IOSBackupManager, "default_backup_locations", return_value=(backup_root,)):
                found = IOSBackupManager().discover_backups()
        self.assertEqual(found, [])


    def test_decrypts_encrypted_backup_with_known_password_via_optional_adapter(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, _, _ = self.make_backup(Path(tmp) / "backup", encrypted=True)
            target = Path(tmp) / "decrypted"
            observed = {}

            class FakeBackup:
                @staticmethod
                def from_path(path, password):
                    observed["path"] = path
                    observed["password"] = password
                    return FakeBackup()

                def unback(self, output):
                    Path(output).mkdir()
                    (Path(output) / "sample.txt").write_text("decoded", encoding="utf-8")

            with patch.dict(sys.modules, {"pyiosbackup": SimpleNamespace(Backup=FakeBackup)}):
                output = IOSBackupManager().decrypt_encrypted_backup(root, "correct horse battery", target)

            self.assertEqual(output, str(target))
            self.assertEqual(observed["password"], "correct horse battery")
            self.assertEqual((target / "sample.txt").read_text(encoding="utf-8"), "decoded")
            self.assertTrue((root / "Manifest.plist").exists())

    def test_refuses_decrypting_into_existing_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, _, _ = self.make_backup(Path(tmp) / "backup", encrypted=True)
            target = Path(tmp) / "existing"
            target.mkdir()
            with self.assertRaises(IOSBackupError):
                IOSBackupManager().decrypt_encrypted_backup(root, "correct horse battery", target)

    def test_rejects_path_without_backup_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(IOSBackupError):
                IOSBackupManager().inspect_backup(tmp)


if __name__ == "__main__":
    unittest.main()
