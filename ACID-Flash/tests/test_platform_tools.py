import os
import tempfile
import unittest
import zipfile
from unittest.mock import patch
from pathlib import Path

from src.core.platform_tools import PlatformToolsManager


class PlatformToolsManagerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.manager = PlatformToolsManager(self.root / "installed" / "platform-tools")

    def tearDown(self):
        self.temp.cleanup()

    def _make_archive(self, path: Path, names=None):
        adb_name = "adb.exe" if os.name == "nt" else "adb"
        fastboot_name = "fastboot.exe" if os.name == "nt" else "fastboot"
        if names is None:
            names = [f"platform-tools/{adb_name}", f"platform-tools/{fastboot_name}", "platform-tools/source.properties"]
        with zipfile.ZipFile(path, "w") as archive:
            for name in names:
                archive.writestr(name, b"test-binary" if name.endswith(("adb", "fastboot")) else b"revision=1")

    def test_imports_platform_tools_pair(self):
        archive = self.root / "platform-tools.zip"
        self._make_archive(archive)
        with patch("src.core.platform_tools.subprocess.run") as run:
            run.return_value.returncode = 0
            run.return_value.stdout = "tool version"
            run.return_value.stderr = ""
            status = self.manager.import_archive(archive)
        self.assertTrue(status.adb_path)
        self.assertTrue(status.fastboot_path)
        self.assertTrue(Path(status.adb_path).is_file())
        self.assertTrue(Path(status.fastboot_path).is_file())

    def test_rejects_archive_without_fastboot(self):
        archive = self.root / "missing-fastboot.zip"
        self._make_archive(archive, [f"platform-tools/{'adb.exe' if os.name == 'nt' else 'adb'}"])
        with self.assertRaisesRegex(ValueError, "adb a fastboot"):
            self.manager.import_archive(archive)

    def test_rejects_path_traversal(self):
        archive = self.root / "unsafe.zip"
        self._make_archive(archive, [f"platform-tools/{'adb.exe' if os.name == 'nt' else 'adb'}",
                                     f"platform-tools/{'fastboot.exe' if os.name == 'nt' else 'fastboot'}",
                                     "platform-tools/../../escape"])
        with self.assertRaisesRegex(ValueError, "nebezpečnou cestu"):
            self.manager.import_archive(archive)
        self.assertFalse((self.root / "escape").exists())


if __name__ == "__main__":
    unittest.main()
