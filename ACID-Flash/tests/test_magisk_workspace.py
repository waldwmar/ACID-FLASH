import subprocess
import tempfile
import unittest
import zipfile
import hashlib
from pathlib import Path
from unittest.mock import Mock

from src.core.magisk_workspace import (
    MagiskWorkspace, MagiskWorkspaceError, check_zygisk_compatibility, inspect_zygisk_module,
)


class MagiskWorkspaceTests(unittest.TestCase):
    def test_module_control_uses_only_selected_module_and_marker(self):
        runner = Mock(side_effect=[
            subprocess.CompletedProcess([], 0, "device\n", ""),
            subprocess.CompletedProcess([], 0, "uid=0(root) gid=0(root)\n", ""),
            subprocess.CompletedProcess([], 0, "", ""),
            subprocess.CompletedProcess([], 0, "", ""),
        ])
        result = MagiskWorkspace("adb", runner).set_module_enabled("SER123", "test.module", False)
        self.assertIn("vypnut", result)
        command = runner.call_args_list[-1].args[0]
        self.assertEqual(command[:5], ["adb", "-s", "SER123", "shell", "su"])
        self.assertIn("touch /data/adb/modules/test.module/disable", command[-1])

    def test_rejects_module_path_injection(self):
        manager = MagiskWorkspace("adb", Mock())
        with self.assertRaises(MagiskWorkspaceError):
            manager.set_module_enabled("SER123", "../../system", False)

    def test_requires_root_access_before_change(self):
        runner = Mock(side_effect=[
            subprocess.CompletedProcess([], 0, "device\n", ""),
            subprocess.CompletedProcess([], 1, "permission denied\n", ""),
        ])
        with self.assertRaisesRegex(MagiskWorkspaceError, "Root není dostupný"):
            MagiskWorkspace("adb", runner).request_module_uninstall("SER123", "module")
        self.assertEqual(runner.call_count, 2)

    def test_zygisk_compatibility_magisk(self):
        issues = check_zygisk_compatibility(
            root_implementation="magisk", magisk_version_code=26402,
            built_in_zygisk_enabled=True,
        )
        self.assertTrue(any("Vypni vestavěný Zygisk" in item for item in issues))

    def test_zygisk_compatibility_kernel_su(self):
        self.assertEqual(
            check_zygisk_compatibility(root_implementation="kernelsu",
                                       kernelsu_version_code=10940,
                                       kernelsu_manager_version_code=11575),
            (),
        )

    def test_inspects_supplied_zygisk_next_zip(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "zygisk.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("module.prop", "id=zygisksu\nname=Zygisk Next\nversion=1.5.3\nversionCode=880\n")
                archive.writestr("README.md", "### Magisk\n+ Minimal version: 26402\n")
                archive.writestr("bin/arm64-v8a/zygiskd", b"binary")
                archive.writestr("bin/x86_64/zygiskd", b"binary")
            report = inspect_zygisk_module(path)
            self.assertEqual(report.module_id, "zygisksu")
            self.assertIn("arm64-v8a", report.architectures)
            self.assertEqual(report.minimum_magisk_version, "26402")

    def test_lists_module_state_without_running_module_scripts(self):
        runner = Mock(side_effect=[
            subprocess.CompletedProcess([], 0, "device\n", ""),
            subprocess.CompletedProcess([], 0, "uid=0(root) gid=0(root)\n", ""),
            subprocess.CompletedProcess([], 0, "30.4\n", ""),
            subprocess.CompletedProcess([], 0, "/data/adb/magisk\n", ""),
            subprocess.CompletedProcess([], 0, "test.module\n", ""),
            subprocess.CompletedProcess([], 0, "id=test.module\nname=Test\nversion=1.0\n", ""),
            subprocess.CompletedProcess([], 0, "disable\n", ""),
        ])
        report = MagiskWorkspace("adb", runner).inspect_device("SER123")
        self.assertEqual(report.magisk_version, "30.4")
        self.assertEqual(len(report.modules), 1)
        self.assertEqual(report.modules[0].state, "Vypnuto")
        self.assertEqual(runner.call_count, 7)

    def test_checks_embedded_zygisk_sha256_files(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "zygisk.zip"
            payload = b"zygisk test binary"
            expected = hashlib.sha256(payload).hexdigest()
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("module.prop", "id=zygisksu\nname=Zygisk Next\nversion=1.0\nversionCode=1\n")
                archive.writestr("bin/arm64-v8a/zygiskd", payload)
                archive.writestr("bin/arm64-v8a/zygiskd.sha256", expected + "  zygiskd\n")
            report = inspect_zygisk_module(path)
            self.assertEqual(report.embedded_checksums_valid, 1)
            self.assertEqual(report.embedded_checksums_invalid, ())

    def test_rejects_zip_traversal(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "evil.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("module.prop", "id=zygisksu\n")
                archive.writestr("../outside", "bad")
            with self.assertRaisesRegex(MagiskWorkspaceError, "nebezpečnou cestu"):
                inspect_zygisk_module(path)


if __name__ == "__main__":
    unittest.main()
