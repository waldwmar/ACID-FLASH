import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.core.adb_file_manager import ADBFileError
from src.core.encrypted_data import EncryptedDataError
from src.core.device_data_backup import (
    BACKUP_FOLDERS, MANIFEST_NAME, DeviceDataBackupError,
    DeviceDataBackupManager,
)


class FakeFileManager:
    def __init__(self):
        self.adb_path = "adb-test"
        self.remote_files = {}
        self.existing_remote = set()
        self.pulled = []
        self.pushed = []

    def list_directory(self, serial, remote_path):
        if remote_path not in self.remote_files and remote_path not in BACKUP_FOLDERS.values():
            raise ADBFileError("missing")
        if remote_path in self.remote_files:
            return self.remote_files[remote_path]
        if remote_path.endswith("/Ringtones"):
            raise ADBFileError("directory does not exist")
        return []

    def pull(self, serial, remote_path, local_directory, timeout=1800):
        self.pulled.append((serial, remote_path))
        folder_name = Path(remote_path).name
        folder = Path(local_directory) / folder_name
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "sample.txt").write_text(f"from {folder_name}", encoding="utf-8")
        return "pulled"

    def normalize_remote_path(self, path):
        from src.core.adb_file_manager import ADBFileManager
        return ADBFileManager.normalize_remote_path(path)

    def _shell(self, serial, *parts, timeout=30):
        command = " ".join(parts)
        if parts[0] == "test" and parts[1] == "-d":
            return ("", "", 0 if command.split(" -d ", 1)[1] in self.existing_remote else 1)
        if parts[0] == "test" and parts[1] == "-e":
            target = parts[-1]
            return ("", "", 0 if target in self.existing_remote else 1)
        return "", "", 0

    def make_directory(self, serial, remote_path):
        self.existing_remote.add(remote_path)
        return "created"

    def push(self, serial, local_file, remote_directory, timeout=1800):
        target = f"{remote_directory}/{Path(local_file).name}"
        if target in self.existing_remote:
            raise ADBFileError(f"Soubor už v zařízení existuje: {target}")
        self.pushed.append(target)
        self.existing_remote.add(target)
        return "pushed"


class DeviceDataBackupTests(unittest.TestCase):
    def setUp(self):
        self.fm = FakeFileManager()
        self.manager = DeviceDataBackupManager("adb-test", self.fm)

    def test_backup_copies_whitelisted_folders_and_writes_hash_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = self.manager.backup_shared_data("SERIAL", tmp, ["DCIM", "Pictures"])
            manifest_path = Path(report.manifest_path)
            self.assertTrue(manifest_path.is_file())
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(data["format"], "acid-flash-shared-storage-backup")
            self.assertFalse(data["private_app_data_included"])
            self.assertEqual(len(data["entries"]), 2)
            self.assertTrue(all(len(item["sha256"]) == 64 for item in data["entries"]))
            self.assertEqual(report.files, 2)

    def test_whatsapp_media_backup_uses_limited_public_media_path(self):
        category = "WhatsApp média (novější Android)"
        remote = "/sdcard/Android/media/com.whatsapp/WhatsApp/Media"
        with tempfile.TemporaryDirectory() as tmp:
            report = self.manager.backup_shared_data("SERIAL", tmp, [category])
            manifest = json.loads(Path(report.manifest_path).read_text(encoding="utf-8"))
            self.assertEqual(self.fm.pulled, [("SERIAL", remote)])
            self.assertEqual(manifest["entries"][0]["category"], category)
            self.assertTrue((Path(report.backup_directory) / category / "sample.txt").is_file())
            restored = self.manager.restore_shared_data("SERIAL", report.manifest_path)
            self.assertEqual(restored.restored, 1)
            self.assertIn(f"{remote}/sample.txt", self.fm.pushed)

    def test_transfers_shared_data_between_two_different_devices(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = self.manager.transfer_shared_data("SOURCE", "TARGET", tmp, ["DCIM"])
            self.assertEqual(report.source_serial, "SOURCE")
            self.assertEqual(report.target_serial, "TARGET")
            self.assertEqual(report.backup.files, 1)
            self.assertEqual(report.transferred, 1)
            self.assertEqual(report.skipped, 0)
            self.assertEqual(report.failed, 0)
            self.assertEqual(self.fm.pulled, [("SOURCE", BACKUP_FOLDERS["DCIM"])])
            self.assertIn("/sdcard/DCIM/sample.txt", self.fm.pushed)
            self.assertTrue(Path(report.backup.manifest_path).is_file())

    def test_encrypted_backup_rejects_short_password_before_phone_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "android-backup.acidvault"
            with self.assertRaises(EncryptedDataError):
                self.manager.backup_shared_data_encrypted("SERIAL", target, ["DCIM"], "short")
            self.assertEqual(self.fm.pulled, [])
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_encrypted_backup_keeps_only_vault_file_in_destination(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "android-backup.acidvault"
            report = self.manager.backup_shared_data_encrypted(
                "SERIAL", target, ["DCIM"], "long secure passphrase"
            )
            self.assertTrue(target.is_file())
            self.assertEqual(report.source_serial, "SERIAL")
            self.assertEqual(report.files, 1)
            self.assertEqual([item.name for item in Path(tmp).iterdir()], ["android-backup.acidvault"])

    def test_encrypted_backup_restore_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "android-backup.acidvault"
            backup = self.manager.backup_shared_data_encrypted(
                "SOURCE", target, ["DCIM"], "long secure passphrase"
            )
            restored = self.manager.restore_shared_data_encrypted(
                "TARGET", backup.vault_file, "long secure passphrase"
            )
            self.assertEqual(restored.original_serial, "SOURCE")
            self.assertEqual(restored.target_serial, "TARGET")
            self.assertEqual(restored.restored, 1)
            self.assertIn("/sdcard/DCIM/sample.txt", self.fm.pushed)
            self.assertEqual([item.name for item in Path(tmp).iterdir()], ["android-backup.acidvault"])

    def test_encrypted_backup_rejects_wrong_password_before_device_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "android-backup.acidvault"
            backup = self.manager.backup_shared_data_encrypted(
                "SOURCE", target, ["DCIM"], "long secure passphrase"
            )
            with self.assertRaises(EncryptedDataError):
                self.manager.restore_shared_data_encrypted("TARGET", backup.vault_file, "wrong password")
            self.assertEqual(self.fm.pushed, [])

    def test_encrypted_device_to_device_transfer_retains_encrypted_vault_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "transfer.acidvault"
            report = self.manager.transfer_shared_data_encrypted(
                "SOURCE", "TARGET", target, ["DCIM"], "long secure passphrase"
            )
            self.assertTrue(target.is_file())
            self.assertEqual(report.source_serial, "SOURCE")
            self.assertEqual(report.target_serial, "TARGET")
            self.assertEqual(report.transferred, 1)
            self.assertIn("/sdcard/DCIM/sample.txt", self.fm.pushed)
            self.assertEqual([item.name for item in Path(tmp).iterdir()], ["transfer.acidvault"])

    def test_transfer_rejects_same_source_and_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(DeviceDataBackupError):
                self.manager.transfer_shared_data("SAME", "SAME", tmp, ["DCIM"])
            self.assertEqual(self.fm.pulled, [])

    def test_transfer_requires_existing_staging_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing"
            with self.assertRaises(DeviceDataBackupError):
                self.manager.transfer_shared_data("SOURCE", "TARGET", missing, ["DCIM"])
            self.assertEqual(self.fm.pulled, [])

    def test_transfer_rejects_unapproved_remote_folder_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(DeviceDataBackupError):
                self.manager.transfer_shared_data("SOURCE", "TARGET", tmp, ["/data/data"])
            self.assertEqual(self.fm.pulled, [])

    def test_whatsapp_private_data_path_is_not_whitelisted(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(DeviceDataBackupError):
                self.manager.backup_shared_data("SERIAL", tmp, ["/data/data/com.whatsapp"])

    def test_rejects_non_whitelisted_remote_folders(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(DeviceDataBackupError):
                self.manager.backup_shared_data("SERIAL", tmp, ["/data/data"])

    def test_requires_existing_destination(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(DeviceDataBackupError):
                self.manager.backup_shared_data("SERIAL", Path(tmp) / "missing", ["DCIM"])

    def test_restore_verifies_hash_and_does_not_overwrite_existing_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = self.manager.backup_shared_data("SERIAL", tmp, ["DCIM"])
            self.fm.existing_remote.add("/sdcard/DCIM/sample.txt")
            restored = self.manager.restore_shared_data("SERIAL", report.manifest_path)
            self.assertEqual(restored.restored, 0)
            self.assertEqual(restored.skipped, 1)
            self.assertEqual(restored.failed, 0)

    def test_restore_detects_modified_backup_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = self.manager.backup_shared_data("SERIAL", tmp, ["DCIM"])
            data_dir = Path(report.backup_directory) / "DCIM" / "sample.txt"
            data_dir.write_text("tampered", encoding="utf-8")
            restored = self.manager.restore_shared_data("SERIAL", report.manifest_path)
            self.assertEqual(restored.failed, 1)
            self.assertEqual(self.fm.pushed, [])

    def test_rejects_manifest_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = self.manager.backup_shared_data("SERIAL", tmp, ["DCIM"])
            manifest = Path(report.manifest_path)
            data = json.loads(manifest.read_text(encoding="utf-8"))
            data["entries"][0]["relative_path"] = "../outside.txt"
            manifest.write_text(json.dumps(data), encoding="utf-8")
            restored = self.manager.restore_shared_data("SERIAL", manifest)
            self.assertEqual(restored.failed, 1)
            self.assertEqual(self.fm.pushed, [])

    def test_restore_rejects_windows_drive_and_reserved_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = self.manager.backup_shared_data("SERIAL", tmp, ["DCIM"])
            manifest = Path(report.manifest_path)
            data = json.loads(manifest.read_text(encoding="utf-8"))
            data["entries"][0]["relative_path"] = "C:/Windows/system.ini"
            manifest.write_text(json.dumps(data), encoding="utf-8")
            restored = self.manager.restore_shared_data("SERIAL", manifest)
            self.assertEqual(restored.failed, 1)
            self.assertEqual(self.fm.pushed, [])

    def test_manifest_must_have_expected_filename_and_format(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "other.json"
            bad.write_text("{}", encoding="utf-8")
            with self.assertRaises(DeviceDataBackupError):
                self.manager.inspect_manifest(bad)


if __name__ == "__main__":
    unittest.main()
