import tempfile
import unittest
import zipfile
from pathlib import Path

from src.core.gbl_inspector import GBLDeviceFacts, GBLInspector, GBLInspectorError


class GBLInspectorTests(unittest.TestCase):
    def test_inspects_signed_release_archive(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"release.zip"
            with zipfile.ZipFile(path,"w") as z:
                z.writestr("signed-gbl-img-123.zip",b"signed")
                z.writestr("manifest_123.xml",'<manifest><project name="a"/><project name="b"/></manifest>')
            report=GBLInspector.inspect_release_zip(path)
            self.assertEqual(report.build_id,"123")
            self.assertEqual(report.project_count,2)
            self.assertEqual(len(report.sha256),64)

    def test_flags_developer_only_archive(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"release.zip"
            with zipfile.ZipFile(path,"w") as z:
                z.writestr("gbl_aarch64_dev.efi",b"dev")
            report=GBLInspector.inspect_release_zip(path)
            self.assertFalse(report.production_images)
            self.assertTrue(any("Chybí soubor signed-gbl-img" in f for f in report.findings))

    def test_assesses_missing_hardware_requirements_as_unknown(self):
        report=GBLInspector.assess_device(GBLDeviceFacts("arm64-v8a","16"))
        self.assertEqual(report.status,"Nelze potvrdit")
        self.assertTrue(any(value=="Neznámé" for _,value in report.checks))

    def test_rejects_non_zip(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"gbl.zip"; path.write_text("not zip")
            with self.assertRaises(GBLInspectorError):
                GBLInspector.inspect_release_zip(path)


if __name__ == "__main__":
    unittest.main()
