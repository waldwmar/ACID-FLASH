import csv
import hashlib
import tempfile
import unittest
from pathlib import Path

from src.core.firmware_library import FirmwareLibrary, FirmwareLibraryError


class FirmwareLibraryTests(unittest.TestCase):
    def test_scan_catalogues_supported_files_and_hashes_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload = root / "payload.bin"
            payload.write_bytes(b"payload-data")
            image = root / "boot.img"
            image.write_bytes(b"image-data")
            (root / "notes.txt").write_text("skip")
            nested = root / "sub"
            nested.mkdir()
            (nested / "rom.zip").write_bytes(b"zip-data")
            (root / ".venv").mkdir()
            (root / ".venv" / "hidden.img").write_bytes(b"hidden")

            records, skipped = FirmwareLibrary().scan(root)
            self.assertEqual(skipped, 0)
            self.assertEqual({item.name for item in records}, {"payload.bin", "boot.img", "rom.zip"})
            by_name = {item.name: item for item in records}
            self.assertEqual(by_name["payload.bin"].sha256, hashlib.sha256(b"payload-data").hexdigest())
            self.assertEqual(by_name["boot.img"].file_type, "Android partition image")

    def test_scan_requires_existing_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FirmwareLibraryError):
                FirmwareLibrary().scan(Path(tmp) / "missing")

    def test_export_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "boot.img"
            source.write_bytes(b"boot")
            records, _ = FirmwareLibrary().scan(root)
            target = root / "out" / "firmware.csv"
            saved = FirmwareLibrary.export_csv(records, target)
            self.assertEqual(Path(saved), target.resolve())
            with target.open(encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(rows[0]["name"], "boot.img")
            self.assertEqual(rows[0]["sha256"], hashlib.sha256(b"boot").hexdigest())


    def test_csv_export_escapes_spreadsheet_formulas(self):
        from src.core.firmware_library import FirmwareRecord
        import csv
        with tempfile.TemporaryDirectory() as tmp:
            record = FirmwareRecord("=HYPERLINK(\"x\")", "/tmp/=unsafe.img", "Android image", 1,
                                    "2026-01-01T00:00:00+00:00", "0" * 64)
            target = Path(tmp) / "catalog.csv"
            FirmwareLibrary.export_csv([record], target)
            with target.open(encoding="utf-8-sig", newline="") as handle:
                row = next(csv.DictReader(handle))
            self.assertTrue(row["name"].startswith("'="))
            self.assertEqual(row["path"], "/tmp/=unsafe.img")

    def test_scan_enforces_catalog_file_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.img").write_bytes(b"a")
            (root / "b.img").write_bytes(b"b")
            scanner = FirmwareLibrary()
            scanner.MAX_FILES = 1
            with self.assertRaisesRegex(FirmwareLibraryError, "limit"):
                scanner.scan(root)

    def test_file_type_recognizes_tar_gz_and_tgz(self):
        self.assertEqual(FirmwareLibrary._type(Path("rom.tar.gz")), "TAR.GZ firmware archive")
        self.assertEqual(FirmwareLibrary._type(Path("rom.tgz")), "TAR.GZ firmware archive")


if __name__ == "__main__":
    unittest.main()
