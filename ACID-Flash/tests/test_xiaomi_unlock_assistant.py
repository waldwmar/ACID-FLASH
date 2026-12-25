import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from src.core.xiaomi_unlock_assistant import XiaomiUnlockAssistant, XiaomiUnlockError


def result(code=0, out="", err=""):
    return subprocess.CompletedProcess(args=[], returncode=code, stdout=out, stderr=err)


class XiaomiUnlockAssistantTests(unittest.TestCase):
    def test_detects_hyperos_xiaomi_device(self):
        runner = Mock(side_effect=[
            result(out="device\n"),
            result(out=(
                "[ro.product.manufacturer]: [Xiaomi]\n"
                "[ro.product.brand]: [Xiaomi]\n"
                "[ro.product.model]: [2312DRA50G]\n"
                "[ro.product.device]: [garnet]\n"
                "[ro.mi.os.version.name]: [2.0]\n"
                "[ro.build.version.release]: [15]\n"
                "[ro.boot.flash.locked]: [1]\n"
                "[ro.oem_unlock_supported]: [1]\n"
            )),
        ])
        assistant = XiaomiUnlockAssistant("adb", "fastboot", runner=runner)
        profile = assistant.inspect_android("SER123")
        self.assertEqual(profile["Systém"], "HyperOS")
        self.assertEqual(profile["Bootloader"], "Zamčený")
        self.assertIn("Xiaomi Community", profile["Doporučená cesta"])
        self.assertEqual(runner.call_count, 2)

    def test_detects_miui_branch(self):
        runner = Mock(side_effect=[
            result(out="device\n"),
            result(out="[ro.product.manufacturer]: [Redmi]\n[ro.miui.ui.version.name]: [V14]\n"),
        ])
        profile = XiaomiUnlockAssistant("adb", "fastboot", runner=runner).inspect_android("SER123")
        self.assertEqual(profile["Systém"], "MIUI")
        self.assertIn("oficiální Mi Unlock", profile["Doporučená cesta"])

    def test_rejects_non_xiaomi_device(self):
        runner = Mock(side_effect=[result(out="device\n"), result(out="[ro.product.manufacturer]: [Google]\n")])
        assistant = XiaomiUnlockAssistant("adb", "fastboot", runner=runner)
        with self.assertRaisesRegex(XiaomiUnlockError, "nebylo rozpoznáno"):
            assistant.inspect_android("SER123")

    def test_rejects_unauthorized_adb(self):
        assistant = XiaomiUnlockAssistant("adb", "fastboot", runner=Mock(return_value=result(code=1, out="unauthorized")))
        with self.assertRaisesRegex(XiaomiUnlockError, "autorizováno"):
            assistant.inspect_android("SER123")

    def test_fastboot_inspection_is_read_only(self):
        runner = Mock(side_effect=[
            result(out="SER123 fastboot usb:1-1\n"),
            result(err="(bootloader) product: garnet\n"),
            result(err="(bootloader) unlocked: no\n"),
            result(err="(bootloader) secure: yes\n"),
        ])
        result_map = XiaomiUnlockAssistant("adb", "fastboot", runner=runner).inspect_fastboot("SER123")
        self.assertEqual(result_map["Produkt / codename"], "garnet")
        self.assertEqual(result_map["Bootloader"], "no")
        commands = [" ".join(call.args[0]).casefold() for call in runner.call_args_list]
        self.assertFalse(any(command.endswith(" flashing unlock") or command.endswith(" oem unlock") for command in commands))

    def test_fastboot_rejects_wrong_serial(self):
        runner = Mock(return_value=result(out="OTHER fastboot\n"))
        assistant = XiaomiUnlockAssistant("adb", "fastboot", runner=runner)
        with self.assertRaisesRegex(XiaomiUnlockError, "není viditelné"):
            assistant.inspect_fastboot("SER123")

    def test_classifies_wait_period_without_bypass(self):
        info = XiaomiUnlockAssistant.classify_error("Please unlock 72 hours later (20036)")
        self.assertEqual(info["code"], "20036")
        self.assertIn("Počkej", info["action"])
        self.assertNotIn("bypass", info["action"].casefold())

    def test_classifies_account_denial(self):
        info = XiaomiUnlockAssistant.classify_error("Your account is not authorized to unlock (20033)")
        self.assertIn("oprávnění", info["title"].casefold())
        self.assertIn("Xiaomi Community", info["action"])

    def test_classifies_device_region_mismatch(self):
        info = XiaomiUnlockAssistant.classify_error("account region device region mismatch 20045")
        self.assertEqual(info["code"], "20045")
        self.assertIn("region", info["title"].casefold())

    def test_rejects_invalid_official_tool_name(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "other.exe"
            p.write_bytes(b"not executed")
            with self.assertRaisesRegex(XiaomiUnlockError, "očekávaný název"):
                XiaomiUnlockAssistant.validate_official_tool_path(p)

    def test_launch_official_tool_uses_argv_no_shell(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "miflash_unlock.exe"
            p.write_bytes(b"MZ")
            popen = Mock(return_value=Mock(pid=77))
            assistant = XiaomiUnlockAssistant("adb", "fastboot", popen=popen)
            result_obj = assistant.launch_official_tool(p)
            self.assertEqual(result_obj.pid, 77)
            args, kwargs = popen.call_args
            self.assertEqual(args[0], [str(p.resolve())])
            self.assertNotIn("shell", kwargs)

    def test_miforge_cli_path_requires_expected_name(self):
        with tempfile.TemporaryDirectory() as temp:
            good = Path(temp) / "miunlock.exe"
            bad = Path(temp) / "unknown.exe"
            good.write_bytes(b"MZ")
            bad.write_bytes(b"MZ")
            self.assertEqual(XiaomiUnlockAssistant.validate_miforge_cli_path(good), good.resolve())
            with self.assertRaises(XiaomiUnlockError):
                XiaomiUnlockAssistant.validate_miforge_cli_path(bad)

    def test_serial_validation(self):
        assistant = XiaomiUnlockAssistant("adb", "fastboot", runner=Mock())
        with self.assertRaises(XiaomiUnlockError):
            assistant.inspect_android("SER123; rm -rf")


if __name__ == "__main__":
    unittest.main()
