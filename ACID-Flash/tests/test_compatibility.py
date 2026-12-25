import tempfile
import unittest
import zipfile
from pathlib import Path

from src.core.compatibility import CompatibilityAnalyzer
from src.core.rom_inspector import RomInspector


class CompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.inspector = RomInspector()
        self.analyzer = CompatibilityAnalyzer()

    def tearDown(self):
        self.temp.cleanup()

    def _rom(self, name: str, metadata: str) -> Path:
        path = self.root / name
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("META-INF/com/android/metadata", metadata)
        return path

    def test_matches_explicit_pre_device(self):
        path = self._rom("rom.zip", "pre-device=bluejay\npost-build=Google/bluejay/bluejay:14/ABC/123:user/release-keys\n")
        report = self.inspector.inspect(path)
        self.assertEqual(report.target_devices, ["bluejay"])
        result = self.analyzer.evaluate(report, {"Zařízení": "bluejay", "Produkt": "bluejay"})
        self.assertEqual(result.status, "match")

    def test_detects_mismatched_target(self):
        path = self._rom("rom.zip", "pre-device=bluejay\n")
        report = self.inspector.inspect(path)
        result = self.analyzer.evaluate(report, {"Zařízení": "oriole"})
        self.assertEqual(result.status, "incompatible")

    def test_unknown_when_rom_has_no_device_metadata(self):
        path = self.root / "plain.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("system/build.prop", "ro.build.version.release=14")
        report = self.inspector.inspect(path)
        result = self.analyzer.evaluate(report, {"Zařízení": "bluejay"})
        self.assertEqual(result.status, "unknown")

    def test_reads_fastboot_product_requirement(self):
        path = self.root / "factory.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("android-info.txt", "require product=panther\n")
        report = self.inspector.inspect(path)
        self.assertEqual(report.target_products, ["panther"])
        result = self.analyzer.evaluate(report, {"Produkt": "panther"})
        self.assertEqual(result.status, "match")


if __name__ == "__main__":
    unittest.main()
