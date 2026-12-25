import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import Mock

from src.core.root_platform_manager import RootPlatformManager, RootPlatformManagerError


def completed(code=0, out="", err=""):
    return subprocess.CompletedProcess([], code, out, err)


class RootPlatformManagerTests(unittest.TestCase):
    def test_detects_multiple_providers_and_lists_modules_without_running_scripts(self):
        runner = Mock(side_effect=[
            completed(out="device\n"),
            completed(out="uid=0(root) gid=0(root)\n"),
            completed(out="/data/adb/magisk/magisk\n"),
            completed(out="/data/adb/ksud\n"),
            completed(code=1, err="not found\n"),
            completed(out="test.module\n"),
            completed(out="id=test.module\nname=Test Module\nversion=1.0\nversionCode=10\n"),
            completed(out="disable\n"),
        ])
        report = RootPlatformManager("adb", runner).inspect_device("SER123")
        self.assertEqual([p.provider_id for p in report.providers], ["magisk", "kernelsu"])
        self.assertEqual(len(report.modules), 1)
        self.assertEqual(report.modules[0].state, "Vypnuto")
        self.assertIn("žádný nevybírá automaticky", report.note)
        self.assertEqual(runner.call_count, 8)

    def test_refuses_install_without_explicit_confirmation_before_device_access(self):
        runner = Mock()
        manager = RootPlatformManager("adb", runner)
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / "module.zip"
            with zipfile.ZipFile(archive, "w") as zf:
                zf.writestr("module.prop", "id=demo\nname=Demo\nversion=1\n")
            with self.assertRaisesRegex(RootPlatformManagerError, "výslovné potvrzení"):
                manager.install_module("SER123", "magisk", archive)
        runner.assert_not_called()

    def test_install_uses_selected_native_provider_and_cleans_staged_file(self):
        runner = Mock(side_effect=[
            completed(out="device\n"), completed(out="uid=0(root)\n"),
            completed(code=1, err="not found"), completed(out="/data/adb/ksud\n"),
            completed(code=1, err="not found"), completed(), completed(out="Success: installed"), completed(),
        ])
        manager = RootPlatformManager("adb", runner)
        with tempfile.TemporaryDirectory() as temp:
            archive = Path(temp) / "demo.zip"
            with zipfile.ZipFile(archive, "w") as zf:
                zf.writestr("module.prop", "id=demo\nname=Demo\nversion=1\n")
                zf.writestr("service.sh", "#!/system/bin/sh\necho test\n")
            result = manager.install_module("SER123", "kernelsu", archive, confirmed=True)
        self.assertIn("kernelsu", result)
        calls = [item.args[0] for item in runner.call_args_list]
        self.assertEqual(calls[5][3], "push")
        self.assertIn("ksud module install", calls[6][-1])
        self.assertIn("rm -f", calls[7][-1])

    def test_magisk_enable_and_disable_use_state_markers(self):
        runner = Mock(side_effect=[
            completed(out="device"), completed(out="uid=0(root)"),
            completed(out="/data/adb/magisk/magisk"), completed(code=1), completed(code=1),
            completed(), completed(),
            completed(out="device"), completed(out="uid=0(root)"),
            completed(out="/data/adb/magisk/magisk"), completed(code=1), completed(code=1),
            completed(), completed(),
        ])
        manager = RootPlatformManager("adb", runner)
        manager.set_module_enabled("SER123", "magisk", "demo.module", False)
        manager.set_module_enabled("SER123", "magisk", "demo.module", True)
        commands = [c.args[0][-1] for c in runner.call_args_list if len(c.args[0]) > 5 and c.args[0][3:5] == ["shell", "su"]]
        self.assertTrue(any("touch /data/adb/modules/demo.module/disable" in cmd for cmd in commands))
        self.assertTrue(any("rm -f /data/adb/modules/demo.module/disable" in cmd for cmd in commands))

    def test_kernelsu_enable_uses_ksud_native_cli(self):
        runner = Mock(side_effect=[
            completed(out="device"), completed(out="uid=0(root)"),
            completed(code=1), completed(out="/data/adb/ksud"), completed(code=1), completed(), completed(),
        ])
        RootPlatformManager("adb", runner).set_module_enabled("SER123", "kernelsu", "demo", True)
        self.assertIn("ksud module enable demo", runner.call_args_list[-1].args[0][-1])

    def test_apatch_disable_uses_apd_native_cli(self):
        runner = Mock(side_effect=[
            completed(out="device"), completed(out="uid=0(root)"),
            completed(code=1), completed(code=1), completed(out="/data/adb/apd"),
            completed(), completed(),
        ])
        RootPlatformManager("adb", runner).set_module_enabled("SER123", "apatch", "demo", False)
        self.assertIn("apd module disable demo", runner.call_args_list[-1].args[0][-1])

    def test_uninstall_and_undo_use_magisk_markers(self):
        runner = Mock(side_effect=[
            completed(out="device"), completed(out="uid=0(root)"),
            completed(out="/data/adb/magisk/magisk"), completed(code=1), completed(code=1),
            completed(), completed(),
            completed(out="device"), completed(out="uid=0(root)"),
            completed(out="/data/adb/magisk/magisk"), completed(code=1), completed(code=1),
            completed(), completed(),
        ])
        manager = RootPlatformManager("adb", runner)
        manager.request_module_uninstall("SER123", "magisk", "demo")
        manager.undo_module_uninstall("SER123", "magisk", "demo")
        commands = [c.args[0][-1] for c in runner.call_args_list]
        self.assertTrue(any("touch /data/adb/modules/demo/remove" in cmd for cmd in commands))
        self.assertTrue(any("rm -f /data/adb/modules/demo/remove" in cmd for cmd in commands))

    def test_kernel_su_uninstall_and_undo_use_provider_cli(self):
        runner = Mock(side_effect=[
            completed(out="device"), completed(out="uid=0(root)"),
            completed(code=1), completed(out="/data/adb/ksud"), completed(code=1), completed(), completed(),
            completed(out="device"), completed(out="uid=0(root)"),
            completed(code=1), completed(out="/data/adb/ksud"), completed(code=1), completed(), completed(),
        ])
        manager = RootPlatformManager("adb", runner)
        manager.request_module_uninstall("SER123", "kernelsu", "demo")
        manager.undo_module_uninstall("SER123", "kernelsu", "demo")
        commands = [c.args[0][-1] for c in runner.call_args_list]
        self.assertTrue(any("ksud module uninstall demo" in cmd for cmd in commands))
        self.assertTrue(any("ksud module undo-uninstall demo" in cmd for cmd in commands))

    def test_rejects_module_id_injection_before_adb(self):
        runner = Mock()
        manager = RootPlatformManager("adb", runner)
        with self.assertRaises(RootPlatformManagerError):
            manager.set_module_enabled("SER123", "magisk", "../../system", False)
        runner.assert_not_called()

    def test_rejects_unavailable_provider_before_module_action(self):
        runner = Mock(side_effect=[
            completed(out="device"), completed(out="uid=0(root)"),
            completed(code=1, err="not found"), completed(code=1, err="not found"),
            completed(code=1, err="not found"),
        ])
        with self.assertRaisesRegex(RootPlatformManagerError, "nebylo nalezeno CLI"):
            RootPlatformManager("adb", runner).request_module_uninstall("SER123", "apatch", "demo")
        self.assertEqual(runner.call_count, 5)

    def test_requires_authorized_device_and_root(self):
        runner = Mock(side_effect=[completed(code=1, out="unauthorized\n")])
        with self.assertRaisesRegex(RootPlatformManagerError, "autorizováno"):
            RootPlatformManager("adb", runner).inspect_device("SER123")
        self.assertEqual(runner.call_count, 1)

    def test_rejects_invalid_serial(self):
        runner = Mock()
        with self.assertRaises(RootPlatformManagerError):
            RootPlatformManager("adb", runner).inspect_device("SER123; reboot")
        runner.assert_not_called()


if __name__ == "__main__":
    unittest.main()
