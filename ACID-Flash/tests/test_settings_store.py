import tempfile
import unittest
from pathlib import Path

from src.core.settings_store import SettingsStore


class SettingsStoreTests(unittest.TestCase):
    def test_round_trip(self):
        with tempfile.TemporaryDirectory() as temp:
            store = SettingsStore(Path(temp) / "settings.json")
            store.save({"adb_path": "C:/tools/adb.exe", "fastboot_path": "C:/tools/fastboot.exe"})
            self.assertEqual(store.load(), {
                "adb_path": "C:/tools/adb.exe",
                "fastboot_path": "C:/tools/fastboot.exe",
            })

    def test_keeps_optional_tool_paths_when_saving_other_settings(self):
        with tempfile.TemporaryDirectory() as temp:
            store = SettingsStore(Path(temp) / "settings.json")
            store.save({"bundletool_jar": "C:/tools/bundletool-all.jar", "java_path": "C:/Java/bin/java.exe"})
            store.save({"adb_path": "C:/platform-tools/adb.exe"})
            self.assertEqual(store.load(), {
                "bundletool_jar": "C:/tools/bundletool-all.jar",
                "java_path": "C:/Java/bin/java.exe",
                "adb_path": "C:/platform-tools/adb.exe",
            })

    def test_can_clear_optional_tool_paths_without_losing_other_settings(self):
        with tempfile.TemporaryDirectory() as temp:
            store = SettingsStore(Path(temp) / "settings.json")
            store.save({"ios_tools_dir": "C:/ios-tools", "bundletool_jar": "C:/tools/bundletool.jar"})
            store.save({"ios_tools_dir": None})
            self.assertEqual(store.load(), {"bundletool_jar": "C:/tools/bundletool.jar"})

    def test_dynamic_partition_tool_paths_persist(self):
        with tempfile.TemporaryDirectory() as temp:
            store = SettingsStore(Path(temp) / "settings.json")
            store.save({
                "lpdump_path": "C:/aosp/lpdump.exe",
                "lpunpack_path": "C:/aosp/lpunpack.exe",
                "simg2img_path": "C:/aosp/simg2img.exe",
                "lpadd_path": "C:/aosp/lpadd.exe",
            })
            self.assertEqual(store.load(), {
                "lpdump_path": "C:/aosp/lpdump.exe",
                "lpunpack_path": "C:/aosp/lpunpack.exe",
                "simg2img_path": "C:/aosp/simg2img.exe",
                "lpadd_path": "C:/aosp/lpadd.exe",
            })

    def test_lpmake_path_persists(self):
        with tempfile.TemporaryDirectory() as temp:
            store = SettingsStore(Path(temp) / "settings.json")
            store.save({"lpmake_path": "C:/aosp/lpmake.exe"})
            store.save({"adb_path": "C:/platform-tools/adb.exe"})
            self.assertEqual(store.load(), {
                "lpmake_path": "C:/aosp/lpmake.exe",
                "adb_path": "C:/platform-tools/adb.exe",
            })

    def test_boot_image_and_avb_tool_paths_persist(self):
        with tempfile.TemporaryDirectory() as temp:
            store = SettingsStore(Path(temp) / "settings.json")
            store.save({
                "python_path": "C:/Python/python.exe",
                "unpack_bootimg_path": "C:/aosp/unpack_bootimg.py",
                "avbtool_path": "C:/aosp/avbtool.py",
            })
            self.assertEqual(store.load(), {
                "python_path": "C:/Python/python.exe",
                "unpack_bootimg_path": "C:/aosp/unpack_bootimg.py",
                "avbtool_path": "C:/aosp/avbtool.py",
            })

    def test_android_enterprise_remote_operation_settings_persist_without_key_contents(self):
        with tempfile.TemporaryDirectory() as temp:
            store = SettingsStore(Path(temp) / "settings.json")
            store.save({
                "android_enterprise_id": "LC012345",
                "android_service_account_file": "C:/private/google-service-account.json",
            })
            self.assertEqual(store.load(), {
                "android_enterprise_id": "LC012345",
                "android_service_account_file": "C:/private/google-service-account.json",
            })
            raw = (Path(temp) / "settings.json").read_text(encoding="utf-8")
            self.assertNotIn("private_key", raw)

    def test_provider_executable_paths_persist(self):
        with tempfile.TemporaryDirectory() as temp:
            store = SettingsStore(Path(temp) / "settings.json")
            store.save({
                "provider_octoplus_path": "C:/Program Files/Octoplus/OctoplusFRP.exe",
                "provider_chimera_path": "C:/Program Files/Chimera/Chimera.exe",
                "provider_unlocktool_path": "C:/UnlockTool/UnlockTool.exe",
            })
            self.assertEqual(store.load(), {
                "provider_octoplus_path": "C:/Program Files/Octoplus/OctoplusFRP.exe",
                "provider_chimera_path": "C:/Program Files/Chimera/Chimera.exe",
                "provider_unlocktool_path": "C:/UnlockTool/UnlockTool.exe",
            })


    def test_xiaomi_external_tool_paths_persist_without_credentials(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "settings.json"
            store = SettingsStore(path)
            store.save({
                "miunlock_path": "C:/Xiaomi/MiUnlock/miflash_unlock.exe",
                "miforge_cli_path": "C:/venv/Scripts/miunlock.exe",
            })
            store.save({"adb_path": "C:/platform-tools/adb.exe"})
            self.assertEqual(store.load(), {
                "miunlock_path": "C:/Xiaomi/MiUnlock/miflash_unlock.exe",
                "miforge_cli_path": "C:/venv/Scripts/miunlock.exe",
                "adb_path": "C:/platform-tools/adb.exe",
            })
            raw = path.read_text(encoding="utf-8")
            self.assertNotIn("password", raw.casefold())
            self.assertNotIn("token", raw.casefold())

    def test_invalid_settings_file_returns_empty(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "settings.json"
            path.write_text("not-json", encoding="utf-8")
            self.assertEqual(SettingsStore(path).load(), {})


if __name__ == "__main__":
    unittest.main()
