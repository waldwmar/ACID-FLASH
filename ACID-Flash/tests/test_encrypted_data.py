import os
import tempfile
import unittest
import zipfile
import sys
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path

from src.core.encrypted_data import (
    EncryptedArchiveManager,
    EncryptedDataError,
    SecureVaultManager,
)


class EncryptedDataTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.vaults = SecureVaultManager()
        self.archives = EncryptedArchiveManager()

    def tearDown(self):
        self.temp.cleanup()

    def test_create_and_restore_password_protected_vault(self):
        source = self.root / "source"
        source.mkdir()
        (source / "notes.txt").write_text("sensitive service note", encoding="utf-8")
        nested = source / "photos"
        nested.mkdir()
        (nested / "photo.bin").write_bytes(b"\x00\x01\x02" * 1024)
        vault = self.root / "backup.acidvault"
        report = self.vaults.create_vault(source, vault, "long secure passphrase")
        self.assertEqual(report.files, 2)
        self.assertTrue(report.encrypted)
        self.assertEqual(self.vaults.inspect_vault(vault)["header"]["cipher"], "AES-256-GCM")
        target = self.root / "restored"
        restored = self.vaults.extract_vault(vault, target, "long secure passphrase")
        self.assertEqual(restored.files, 2)
        self.assertEqual((target / "notes.txt").read_text(encoding="utf-8"), "sensitive service note")
        self.assertEqual((target / "photos" / "photo.bin").read_bytes(), b"\x00\x01\x02" * 1024)

    def test_wrong_password_does_not_create_output(self):
        source = self.root / "source"
        source.mkdir()
        (source / "a.txt").write_text("hello", encoding="utf-8")
        vault = self.root / "backup.acidvault"
        self.vaults.create_vault(source, vault, "long secure passphrase")
        target = self.root / "not-created"
        with self.assertRaises(EncryptedDataError):
            self.vaults.extract_vault(vault, target, "incorrect passphrase")
        self.assertFalse(target.exists())

    def test_rejects_short_password_and_overwrite(self):
        source = self.root / "source"
        source.mkdir()
        vault = self.root / "backup.acidvault"
        with self.assertRaises(EncryptedDataError):
            self.vaults.create_vault(source, vault, "short")
        self.vaults.create_vault(source, vault, "long secure passphrase")
        with self.assertRaises(EncryptedDataError):
            self.vaults.create_vault(source, vault, "another secure passphrase")

    def test_tampered_vault_is_rejected(self):
        source = self.root / "source"
        source.mkdir()
        (source / "a.txt").write_text("hello", encoding="utf-8")
        vault = self.root / "backup.acidvault"
        self.vaults.create_vault(source, vault, "long secure passphrase")
        data = bytearray(vault.read_bytes())
        data[-20] ^= 0x40
        vault.write_bytes(data)
        with self.assertRaises(EncryptedDataError):
            self.vaults.extract_vault(vault, self.root / "restored", "long secure passphrase")

    def test_rejects_tar_path_traversal_in_authenticated_payload(self):
        # The path validator is shared by encrypted vault and ZIP extraction.
        from src.core.encrypted_data import _safe_relative_path
        with self.assertRaises(EncryptedDataError):
            _safe_relative_path("../../outside.txt")
        with self.assertRaises(EncryptedDataError):
            _safe_relative_path("C:/Windows/system.ini")
        for unsafe in ("CON.txt", "folder/AUX", "file:stream", "trailing."):
            with self.assertRaises(EncryptedDataError):
                _safe_relative_path(unsafe)

    def test_lists_and_extracts_plain_zip_without_overwriting(self):
        archive = self.root / "files.zip"
        with zipfile.ZipFile(archive, "w") as zf:
            zf.writestr("folder/readme.txt", "zip content")
        report = self.archives.inspect_zip(archive)
        self.assertEqual(report.entries, 1)
        target = self.root / "zip-out"
        self.archives.extract_zip(archive, target)
        self.assertEqual((target / "folder" / "readme.txt").read_text(), "zip content")
        with self.assertRaises(EncryptedDataError):
            self.archives.extract_zip(archive, target)

    def test_zip_path_traversal_is_rejected(self):
        archive = self.root / "bad.zip"
        with zipfile.ZipFile(archive, "w") as zf:
            zf.writestr("../outside.txt", "bad")
        with self.assertRaises(EncryptedDataError):
            self.archives.extract_zip(archive, self.root / "out")
        self.assertFalse((self.root / "out").exists())

    def test_aes_zip_extra_field_is_detected_before_extract(self):
        import importlib.util
        if importlib.util.find_spec("pyzipper") is not None:
            self.skipTest("pyzipper is installed; synthetic AES header is not a real AES archive")
        archive = self.root / "aes-header.zip"
        info = zipfile.ZipInfo("protected.txt")
        info.extra = b"\x01\x99\x07\x00\x02\x00AE\x03\x08\x00"
        with zipfile.ZipFile(archive, "w") as zf:
            zf.writestr(info, "placeholder")
        with self.assertRaisesRegex(EncryptedDataError, "pyzipper"):
            self.archives.inspect_zip(archive, "password")


    def _fake_py7zr(self, members, expected_password="correct horse battery"):
        extracted = {"called": False}

        class FakeSevenZipFile:
            def __init__(self, path, mode="r", password=None, max_extract_size=None):
                self.path = path
                self.password = password
                self.max_extract_size = max_extract_size
                self.closed = False

            def __enter__(self):
                return self

            def __exit__(self, *args):
                self.close()

            def needs_password(self):
                return True

            def list(self):
                return members

            def extractall(self, path, enable_symlink=True):
                extracted["called"] = True
                if self.password != expected_password:
                    raise ValueError("bad password")
                output = Path(path) / "folder" / "payload.bin"
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_bytes(b"valid encrypted 7z payload")

            def close(self):
                self.closed = True

        return SimpleNamespace(SevenZipFile=FakeSevenZipFile), extracted

    def test_creates_encrypted_7z_with_encrypted_header(self):
        source = self.root / "private-data"
        source.mkdir()
        (source / "secret.txt").write_text("private payload", encoding="utf-8")
        capture = {}

        class FakeSevenZipFile:
            def __init__(self, path, mode="r", **kwargs):
                capture["path"] = Path(path)
                capture["mode"] = mode
                capture.update(kwargs)
                self.path = Path(path)

            def __enter__(self):
                return self

            def __exit__(self, *args):
                self.path.write_bytes(b"mock encrypted 7z archive")

            def write(self, file_path, arcname, dereference=False):
                capture.setdefault("files", []).append((Path(file_path).name, arcname, dereference))

        module = SimpleNamespace(SevenZipFile=FakeSevenZipFile)
        target = self.root / "private-data.7z"
        with patch.dict(sys.modules, {"py7zr": module}):
            report = self.archives.create_7z(source, target, "correct horse battery")
        self.assertTrue(target.is_file())
        self.assertEqual(report.format, "7z AES")
        self.assertEqual(report.entries, 1)
        self.assertEqual(capture["mode"], "w")
        self.assertTrue(capture["header_encryption"])
        self.assertEqual(capture["password"], "correct horse battery")
        self.assertEqual(capture["files"][0][1], "private-data/secret.txt")

    def test_7z_creation_refuses_output_inside_source(self):
        source = self.root / "private-data"
        source.mkdir()
        module = SimpleNamespace(SevenZipFile=object)
        with patch.dict(sys.modules, {"py7zr": module}):
            with self.assertRaisesRegex(EncryptedDataError, "uvnitř zdrojové složky"):
                self.archives.create_7z(source, source / "encrypted.7z", "correct horse battery")

    def test_inspects_encrypted_7z_with_known_password(self):
        archive = self.root / "encrypted.7z"
        archive.write_bytes(b"7z fixture placeholder")
        members = [SimpleNamespace(filename="folder/", is_symlink=False, is_file=False, is_directory=True, uncompressed=0),
                   SimpleNamespace(filename="folder/payload.bin", is_symlink=False, is_file=True, is_directory=False, uncompressed=27)]
        module, _ = self._fake_py7zr(members)
        with patch.dict(sys.modules, {"py7zr": module}):
            report = self.archives.inspect_7z(archive, "correct horse battery")
        self.assertEqual(report.format, "7z AES")
        self.assertEqual(report.entries, 2)
        self.assertEqual(report.encrypted_entries, 1)
        self.assertEqual(report.total_uncompressed_bytes, 27)

    def test_encrypted_7z_requires_password(self):
        archive = self.root / "encrypted.7z"
        archive.write_bytes(b"7z fixture placeholder")
        members = [SimpleNamespace(filename="payload.bin", is_symlink=False, is_file=True, is_directory=False, uncompressed=10)]
        module, _ = self._fake_py7zr(members)
        with patch.dict(sys.modules, {"py7zr": module}):
            with self.assertRaisesRegex(EncryptedDataError, "Zadej jeho heslo"):
                self.archives.inspect_7z(archive)

    def test_extracts_encrypted_7z_to_new_directory(self):
        archive = self.root / "encrypted.7z"
        archive.write_bytes(b"7z fixture placeholder")
        members = [SimpleNamespace(filename="folder/payload.bin", is_symlink=False, is_file=True, is_directory=False, uncompressed=27)]
        module, extracted = self._fake_py7zr(members)
        target = self.root / "restored-7z"
        with patch.dict(sys.modules, {"py7zr": module}):
            report = self.archives.extract_7z(archive, target, "correct horse battery")
        self.assertTrue(extracted["called"])
        self.assertEqual((target / "folder" / "payload.bin").read_bytes(), b"valid encrypted 7z payload")
        self.assertEqual(report.format, "7z AES")
        self.assertEqual(report.encrypted_entries, 1)

    def test_7z_traversal_is_rejected_before_extract(self):
        archive = self.root / "bad.7z"
        archive.write_bytes(b"7z fixture placeholder")
        members = [SimpleNamespace(filename="../outside.txt", is_symlink=False, is_file=True, is_directory=False, uncompressed=5)]
        module, extracted = self._fake_py7zr(members)
        target = self.root / "bad-7z-out"
        with patch.dict(sys.modules, {"py7zr": module}):
            with self.assertRaises(EncryptedDataError):
                self.archives.extract_7z(archive, target, "correct horse battery")
        self.assertFalse(extracted["called"])
        self.assertFalse(target.exists())

    def test_detects_symlink_in_zip(self):
        archive = self.root / "link.zip"
        with zipfile.ZipFile(archive, "w") as zf:
            info = zipfile.ZipInfo("link")
            info.create_system = 3
            info.external_attr = (0o120777 << 16)
            zf.writestr(info, "../../outside")
        with self.assertRaises(EncryptedDataError):
            self.archives.inspect_zip(archive)


if __name__ == "__main__":
    unittest.main()
