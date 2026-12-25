import tempfile
import unittest
from pathlib import Path

from src.core.aidl_inspector import AIDLInspector, AIDLInspectorError


class AIDLInspectorTests(unittest.TestCase):
    def test_detects_stable_aidl_without_vintf_build_stability(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/"Android.bp").write_text('aidl_interface { name: "test", srcs: ["**/*.aidl"] }')
            path=root/"vendor"/"example"/"IFoo.aidl"
            path.parent.mkdir(parents=True)
            path.write_text("@VintfStability\ninterface IFoo { void call(); }")
            report=AIDLInspector.inspect(root)
            self.assertEqual(report.files_scanned,2)
            self.assertTrue(any('stability: "vintf"' in f.message for f in report.findings))

    def test_flags_vendor_path_without_stable_annotation(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"vendor"/"aidl"/"IFoo.aidl"
            path.parent.mkdir(parents=True); path.write_text("interface IFoo { void call(); }")
            report=AIDLInspector.inspect(path)
            self.assertTrue(any("chybí @VintfStability" in f.message for f in report.findings))

    def test_requires_aidl_or_android_bp(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"notes.txt"; path.write_text("hello")
            with self.assertRaises(AIDLInspectorError):
                AIDLInspector.inspect(path)


if __name__ == "__main__":
    unittest.main()
