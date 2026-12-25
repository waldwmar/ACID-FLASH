import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from src.core.debloater import (
    AndroidDebloater,
    AndroidPackageRecord,
    DebloaterError,
    PackageCatalogEntry,
)


def completed(argv, stdout="", stderr="", code=0):
    return subprocess.CompletedProcess(argv, code, stdout, stderr)


class DebloaterTests(unittest.TestCase):
    def make_adb(self, temp: str) -> Path:
        adb = Path(temp) / "adb.exe"
        adb.write_text("test placeholder", encoding="utf-8")
        return adb

    def test_parse_users(self):
        users = AndroidDebloater.parse_users(
            "Users:\n  UserInfo{0:Owner:13} running\n  UserInfo{10:Work profile:30}"
        )
        self.assertEqual([(u.user_id, u.name) for u in users], [(0, "Owner"), (10, "Work profile")])

    def test_parse_current_user_id(self):
        self.assertEqual(AndroidDebloater.parse_current_user_id("10\n"), 10)
        self.assertEqual(AndroidDebloater.parse_current_user_id("  0  \r\n"), 0)
        self.assertIsNone(AndroidDebloater.parse_current_user_id("user 10"))
        self.assertIsNone(AndroidDebloater.parse_current_user_id("10000\n"))

    def test_list_users_detects_foreground_profile_even_when_flags_are_oem_specific(self):
        with tempfile.TemporaryDirectory() as temp:
            runner = Mock(side_effect=[
                completed([], "device\n"),
                completed([], "Users:\n  UserInfo{0:Owner:13} running\n  UserInfo{10:Work profile:30}"),
                completed([], "10\n"),
            ])
            manager = AndroidDebloater(str(self.make_adb(temp)), Path(temp) / "missing.json", runner)
            users = manager.list_users("SERIAL")
            self.assertEqual([u.user_id for u in users], [10, 0])
            self.assertTrue(users[0].current)
            self.assertFalse(users[1].current)

    def test_list_users_falls_back_to_am_for_older_android(self):
        with tempfile.TemporaryDirectory() as temp:
            runner = Mock(side_effect=[
                completed([], "device\n"),
                completed([], "Users:\n  UserInfo{0:Owner:13} running\n  UserInfo{10:Work profile:30}"),
                completed([], "", "Unknown command", 1),
                completed([], "10\n"),
            ])
            manager = AndroidDebloater(str(self.make_adb(temp)), Path(temp) / "missing.json", runner)
            users = manager.list_users("SERIAL")
            self.assertEqual(users[0].user_id, 10)
            self.assertTrue(users[0].current)

    def test_parse_package_lines(self):
        parsed = AndroidDebloater._parse_package_lines(
            "package:com.android.settings\npackage:com.example.app\nnot-a-package\npackage:android"
        )
        self.assertEqual(parsed, {"com.android.settings", "com.example.app", "android"})

    def test_catalog_parser_extracts_uad_fields(self):
        source = {
            "com.example.bloat": {
                "list": "Oem", "description": "Vendor app", "dependencies": ["com.example.core"],
                "neededBy": ["com.example.client"], "labels": ["vendor"], "removal": "Recommended"
            }
        }
        parsed = AndroidDebloater._parse_catalog_bytes(json.dumps(source).encode())
        item = parsed["com.example.bloat"]
        self.assertEqual(item.source, "Oem")
        self.assertEqual(item.description, "Vendor app")
        self.assertEqual(item.dependencies, ("com.example.core",))
        self.assertEqual(item.needed_by, ("com.example.client",))
        self.assertEqual(item.localized_removal, "Doporučeno")

    def test_catalog_parser_rejects_malformed_input(self):
        with self.assertRaises(DebloaterError):
            AndroidDebloater._parse_catalog_bytes(b"not json")
        with self.assertRaises(DebloaterError):
            AndroidDebloater._parse_catalog_bytes(b"{}")

    def test_catalog_refresh_is_explicit_and_cached(self):
        with tempfile.TemporaryDirectory() as temp:
            raw = json.dumps({"com.example.app": {"removal": "Recommended"}}).encode()
            fetcher = Mock(return_value=raw)
            manager = AndroidDebloater(catalog_path=Path(temp) / "uad.json", runner=Mock(), catalog_fetcher=fetcher)
            self.assertEqual(manager.load_catalog(), {})
            fetcher.assert_not_called()
            self.assertIn("com.example.app", manager.load_catalog(force_refresh=True))
            self.assertTrue(manager.catalog_path.is_file())
            fetcher.assert_called_once()

    def test_list_packages_identifies_system_and_disabled_state(self):
        with tempfile.TemporaryDirectory() as temp:
            runner = Mock(side_effect=[
                completed([], "device\n"),
                completed([], "package:com.android.settings\npackage:com.example.userapp\npackage:com.vendor.disabled\n"),
                completed([], "package:com.android.settings\npackage:com.vendor.disabled\n"),
                completed([], "package:com.vendor.disabled\n"),
            ])
            catalog = {"com.android.settings": {"removal": "Unsafe"}, "com.vendor.disabled": {"removal": "Recommended"}}
            (Path(temp) / "uad.json").write_text(json.dumps(catalog), encoding="utf-8")
            manager = AndroidDebloater(str(self.make_adb(temp)), Path(temp) / "uad.json", runner)
            records = manager.list_packages("SERIAL", 0, include_third_party=False)
            self.assertEqual([r.package for r in records], ["com.android.settings", "com.vendor.disabled"])
            self.assertEqual(records[1].state, "Zakázáno")
            self.assertTrue(all(r.is_system for r in records))

    def test_list_packages_can_include_third_party_apps(self):
        with tempfile.TemporaryDirectory() as temp:
            runner = Mock(side_effect=[
                completed([], "device\n"), completed([], "package:com.example.app\n"),
                completed([], ""), completed([], ""),
            ])
            manager = AndroidDebloater(str(self.make_adb(temp)), Path(temp) / "missing.json", runner)
            records = manager.list_packages("SERIAL", 0, include_third_party=True)
            self.assertEqual(len(records), 1)
            self.assertFalse(records[0].is_system)

    def test_uninstall_uses_user_scoped_preserve_data_command(self):
        with tempfile.TemporaryDirectory() as temp:
            runner = Mock(side_effect=[completed([], "device\n"), completed([], "Success\n")])
            manager = AndroidDebloater(str(self.make_adb(temp)), Path(temp) / "missing.json", runner)
            entry = PackageCatalogEntry("com.example.bloat", removal="Recommended")
            record = AndroidPackageRecord("com.example.bloat", 0, True, "Povoleno", entry)
            result = manager.change_package_state("SERIAL", 0, record.package, "uninstall", [record])
            command = runner.call_args.args[0]
            self.assertEqual(command[-5:], ["uninstall", "-k", "--user", "0", "com.example.bloat"])
            self.assertTrue(result.success)

    def test_core_android_packages_are_hard_protected(self):
        with tempfile.TemporaryDirectory() as temp:
            runner = Mock(side_effect=[completed([], "device\n")])
            manager = AndroidDebloater(str(self.make_adb(temp)), Path(temp) / "missing.json", runner)
            entry = PackageCatalogEntry("com.google.android.gms", removal="Recommended")
            record = AndroidPackageRecord("com.google.android.gms", 0, True, "Povoleno", entry)
            with self.assertRaisesRegex(DebloaterError, "chráněná základní součást"):
                manager.change_package_state("SERIAL", 0, record.package, "uninstall", [record], allow_risky=True)
            self.assertEqual(runner.call_count, 1)

    def test_expert_package_requires_explicit_override(self):
        with tempfile.TemporaryDirectory() as temp:
            runner = Mock(side_effect=[completed([], "device\n")])
            manager = AndroidDebloater(str(self.make_adb(temp)), Path(temp) / "missing.json", runner)
            record = AndroidPackageRecord("com.example.app", 0, True, "Povoleno", PackageCatalogEntry("com.example.app", removal="Expert"))
            with self.assertRaisesRegex(DebloaterError, "expertní/neznámé"):
                manager.change_package_state("SERIAL", 0, record.package, "disable", [record])
            self.assertEqual(runner.call_count, 1)

    def test_needed_by_dependency_blocks_regular_removal(self):
        with tempfile.TemporaryDirectory() as temp:
            runner = Mock(side_effect=[completed([], "device\n")])
            manager = AndroidDebloater(str(self.make_adb(temp)), Path(temp) / "missing.json", runner)
            record = AndroidPackageRecord(
                "com.example.core", 0, True, "Povoleno",
                PackageCatalogEntry("com.example.core", needed_by=("com.example.client",), removal="Recommended"),
            )
            client = AndroidPackageRecord("com.example.client", 0, True, "Povoleno", PackageCatalogEntry("com.example.client"))
            with self.assertRaisesRegex(DebloaterError, "používají další nainstalované"):
                manager.change_package_state("SERIAL", 0, record.package, "uninstall", [record, client])

    def test_disable_and_enable_commands_are_user_scoped(self):
        with tempfile.TemporaryDirectory() as temp:
            runner = Mock(side_effect=[completed([], "device\n"), completed([], "new state: disabled-user\n"), completed([], "device\n"), completed([], "Package com.example.app new state: enabled\n")])
            manager = AndroidDebloater(str(self.make_adb(temp)), Path(temp) / "missing.json", runner)
            record = AndroidPackageRecord("com.example.app", 0, True, "Povoleno", PackageCatalogEntry("com.example.app", removal="Recommended"))
            disabled = manager.change_package_state("SERIAL", 0, record.package, "disable", [record])
            enabled = manager.change_package_state("SERIAL", 0, record.package, "enable", [record])
            self.assertTrue(disabled.success)
            self.assertTrue(enabled.success)
            self.assertIn("disable-user", runner.call_args_list[1].args[0])

    def test_restore_uses_install_existing(self):
        with tempfile.TemporaryDirectory() as temp:
            runner = Mock(side_effect=[completed([], "device\n"), completed([], "Package com.example.app installed for user: 0\n")])
            manager = AndroidDebloater(str(self.make_adb(temp)), Path(temp) / "missing.json", runner)
            result = manager.change_package_state("SERIAL", 0, "com.example.app", "restore", [])
            self.assertTrue(result.success)
            self.assertIn("install-existing", runner.call_args.args[0])

    def test_batch_preflights_every_package_before_first_change(self):
        with tempfile.TemporaryDirectory() as temp:
            runner = Mock(side_effect=[completed([], "device\n")])
            manager = AndroidDebloater(str(self.make_adb(temp)), Path(temp) / "missing.json", runner)
            safe = AndroidPackageRecord("com.example.safe", 0, True, "Povoleno", PackageCatalogEntry("com.example.safe", removal="Recommended"))
            expert = AndroidPackageRecord("com.example.expert", 0, True, "Povoleno", PackageCatalogEntry("com.example.expert", removal="Expert"))
            with self.assertRaises(DebloaterError):
                manager.batch_change("SERIAL", 0, [safe.package, expert.package], "uninstall", [safe, expert])
            self.assertEqual(runner.call_count, 1)

    def test_snapshot_round_trip_and_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as temp:
            record = AndroidPackageRecord("com.example.app", 0, True, "Zakázáno", PackageCatalogEntry("com.example.app"))
            snapshot = AndroidDebloater.create_snapshot("SERIAL", 0, [record])
            path = Path(temp) / "snapshot.json"
            AndroidDebloater.save_snapshot(path, snapshot)
            loaded = AndroidDebloater.load_snapshot(path)
            self.assertEqual(loaded.states, {"com.example.app": "disabled"})
            with self.assertRaisesRegex(DebloaterError, "již existuje"):
                AndroidDebloater.save_snapshot(path, snapshot)

    def test_snapshot_rejects_other_device(self):
        with tempfile.TemporaryDirectory() as temp:
            manager = AndroidDebloater(str(self.make_adb(temp)), Path(temp) / "missing.json", Mock())
            snapshot = AndroidDebloater.create_snapshot("OTHER", 0, [])
            with self.assertRaisesRegex(DebloaterError, "patří zařízení"):
                manager.apply_snapshot("SERIAL", 0, snapshot, [])

    def test_snapshot_restores_removed_system_package_and_disabled_state(self):
        with tempfile.TemporaryDirectory() as temp:
            runner = Mock(side_effect=[
                completed([], "device\n"),
                completed([], "device\n"),
                completed([], "Package com.example.app installed for user: 0\n"),
                completed([], "device\n"),
                completed([], "new state: disabled-user\n"),
            ])
            manager = AndroidDebloater(str(self.make_adb(temp)), Path(temp) / "missing.json", runner)
            original = AndroidPackageRecord(
                "com.example.app", 0, True, "Zakázáno", PackageCatalogEntry("com.example.app", removal="Recommended")
            )
            snapshot = AndroidDebloater.create_snapshot("SERIAL", 0, [original])
            results = manager.apply_snapshot("SERIAL", 0, snapshot, [])
            self.assertEqual([item.action for item in results], ["restore", "disable"])
            self.assertTrue(all(item.success for item in results))
            self.assertIn("install-existing", runner.call_args_list[2].args[0])
            self.assertIn("disable-user", runner.call_args_list[4].args[0])

    def test_export_selection_writes_package_names(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "selection.csv"
            AndroidDebloater.export_selection(path, ["com.example.a", "com.example.b", "com.example.a"])
            self.assertEqual(path.read_text(encoding="utf-8").splitlines(), ["package", "com.example.a", "com.example.b"])


if __name__ == "__main__":
    unittest.main()
