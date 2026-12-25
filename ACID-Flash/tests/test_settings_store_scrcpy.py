import tempfile
import unittest
from pathlib import Path

from src.core.settings_store import SettingsStore


class SettingsStoreScrcpyTests(unittest.TestCase):
    def test_scrcpy_path_is_persisted_and_loaded(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "settings.json"
            store = SettingsStore(path)
            store.save({"scrcpy_path": r"C:\Tools\scrcpy\scrcpy.exe"})
            loaded = store.load()
            self.assertEqual(loaded["scrcpy_path"], r"C:\Tools\scrcpy\scrcpy.exe")

    def test_scrcpy_path_can_be_removed(self):
        with tempfile.TemporaryDirectory() as temp:
            store = SettingsStore(Path(temp) / "settings.json")
            store.save({"scrcpy_path": r"C:\Tools\scrcpy\scrcpy.exe"})
            store.save({"scrcpy_path": ""})
            self.assertNotIn("scrcpy_path", store.load())


if __name__ == "__main__":
    unittest.main()
