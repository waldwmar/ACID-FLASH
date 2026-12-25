import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from src.core.sideload import SideloadError, SideloadManager


class SideloadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.manager = SideloadManager()

    def tearDown(self):
        self.tmp.cleanup()

    def package(self, name="ota.zip", entries=None):
        path = self.root / name
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
            for filename, data in (entries or {"payload.bin": b"CrAUtest"}).items():
                archive.writestr(filename, data)
        return path

    def test_inspects_payload_ota_zip(self):
        path = self.package(entries={
            "payload.bin": b"CrAUtest",
            "META-INF/com/android/metadata": b"ota-type=AB\npre-device=panther\n",
        })
        report = self.manager.inspect(path)
        self.assertTrue(report.has_payload)
        self.assertTrue(report.has_android_metadata)
        self.assertIn("panther", " ".join(report.notes))

    def test_inspects_recovery_installer_zip(self):
        path = self.package(entries={"META-INF/com/google/android/update-binary": b"binary"})
        report = self.manager.inspect(path)
        self.assertTrue(report.has_recovery_installer)
        self.assertEqual(report.package_type, "Recovery update ZIP")

    def test_rejects_unrelated_zip(self):
        path = self.package(entries={"readme.txt": b"hello"})
        with self.assertRaises(SideloadError):
            self.manager.inspect(path)

    def test_rejects_multiple_payloads(self):
        path = self.package(entries={"payload.bin": b"a", "nested/payload.bin": b"b"})
        with self.assertRaises(SideloadError):
            self.manager.inspect(path)

    def test_rejects_non_zip(self):
        path = self.root / "image.img"
        path.write_bytes(b"not zip")
        with self.assertRaises(SideloadError):
            self.manager.inspect(path)

    def test_sideload_invokes_fixed_command(self):
        path = self.package()
        adb = self.root / "adb"
        adb.write_text("fake", encoding="utf-8")
        fake = type("Proc", (), {"returncode": 0, "communicate": lambda self, timeout: ("Total xfer: 1.00x", None)})
        with patch("src.core.sideload.subprocess.Popen", return_value=fake()) as popen:
            result = self.manager.sideload(adb, "SERIAL-1", path)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(popen.call_args.args[0][:4], [str(adb.resolve()), "-s", "SERIAL-1", "sideload"])
        self.assertNotIn("shell", popen.call_args.args[0])

    def test_rejects_invalid_serial(self):
        path = self.package()
        adb = self.root / "adb"
        adb.write_text("fake", encoding="utf-8")
        with patch("src.core.sideload.subprocess.Popen") as popen:
            with self.assertRaises(SideloadError):
                self.manager.sideload(adb, "bad serial", path)
        popen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
