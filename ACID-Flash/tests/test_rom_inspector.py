import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

from src.core.rom_inspector import RomInspector


class RomInspectorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.inspector = RomInspector()

    def tearDown(self):
        self.temp.cleanup()

    def test_scans_zip_for_payload_and_images(self):
        archive_path = self.root / "rom.zip"
        with zipfile.ZipFile(archive_path, "w") as archive:
            archive.writestr("payload.bin", b"payload")
            archive.writestr("images/boot.img", b"boot")
            archive.writestr("META-INF/com/google/android/updater-script", "")
        report = self.inspector.inspect(archive_path)
        self.assertEqual(report.file_type, "ZIP ROM balíček")
        self.assertTrue(report.payload_found)
        self.assertIn("images/boot.img", report.partition_images)
        self.assertTrue(any("updater-script" in note for note in report.notes))

    def test_detects_standalone_image(self):
        image_path = self.root / "vendor_boot.img"
        image_path.write_bytes(b"not a real partition image")
        report = self.inspector.inspect(image_path)
        self.assertEqual(report.file_type, "Android partition image (.img)")
        self.assertEqual(report.partition_images, ["vendor_boot.img"])

    def test_scans_tar(self):
        source = self.root / "boot.img"
        source.write_bytes(b"image")
        archive_path = self.root / "rom.tar"
        with tarfile.open(archive_path, "w") as archive:
            archive.add(source, arcname="images/boot.img")
        report = self.inspector.inspect(archive_path)
        self.assertEqual(report.file_type, "TAR ROM balíček")
        self.assertEqual(report.partition_images, ["images/boot.img"])

    def test_missing_file_raises_clear_error(self):
        with self.assertRaises(FileNotFoundError):
            self.inspector.inspect(self.root / "missing.zip")


if __name__ == "__main__":
    unittest.main()
