import unittest
from pathlib import Path

from src import __version__

ROOT = Path(__file__).resolve().parents[1]


class ReleaseMetadataTests(unittest.TestCase):
    def test_release_version_matches_installer_and_readme(self):
        installer = (ROOT / "installer" / "ACIDFlash.iss").read_text(encoding="utf-8")
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f'#define MyAppVersion "{__version__}"', installer)
        self.assertIn(f"## Version {__version__}", readme)

    def test_permission_profiles_are_documented_and_integrated(self):
        docs = ROOT / "docs" / "PERMISSION_PROFILES.md"
        source = (ROOT / "src" / "core" / "permission_profiles.py").read_text(encoding="utf-8")
        ui = (ROOT / "src" / "ui" / "app.py").read_text(encoding="utf-8")
        self.assertTrue(docs.is_file())
        self.assertIn("scrypt", docs.read_text(encoding="utf-8"))
        self.assertIn("PermissionProfileManager", source)
        self.assertIn("export_permission_profile", ui)
        self.assertIn("restore_permission_profile", ui)


    def test_xiaomi_and_magisk_features_are_documented_and_integrated(self):
        xiaomi_doc = ROOT / "docs" / "XIAOMI_UNLOCK.md"
        magisk_doc = ROOT / "docs" / "MAGISK_MODULE_INSPECTOR.md"
        settings_doc = ROOT / "docs" / "ANDROID_SETTINGS_SHORTCUTS.md"
        ui = (ROOT / "src" / "ui" / "app.py").read_text(encoding="utf-8")
        wizard = (ROOT / "src" / "core" / "bootloader_wizard.py").read_text(encoding="utf-8")
        self.assertTrue(xiaomi_doc.is_file())
        self.assertTrue(magisk_doc.is_file())
        self.assertTrue(settings_doc.is_file())
        self.assertIn("_build_xiaomi_unlock_tab", ui)
        self.assertIn("_build_magisk_module_tab", ui)
        self.assertIn("_android_settings_shortcuts_page", ui)
        self.assertIn("supported_vendors", wizard)
        self.assertIn("miunlock_path", (ROOT / "src" / "core" / "settings_store.py").read_text(encoding="utf-8"))


    def test_external_tool_catalog_and_apk_component_audit_are_documented(self):
        external_doc = ROOT / "docs" / "XIAOMI_EXTERNAL_TOOLS.md"
        inspector_doc = ROOT / "docs" / "APK_COMPONENT_INSPECTOR.md"
        catalog = (ROOT / "src" / "core" / "external_tool_catalog.py").read_text(encoding="utf-8")
        inspector = (ROOT / "src" / "core" / "apk_component_inspector.py").read_text(encoding="utf-8")
        ui = (ROOT / "src" / "ui" / "app.py").read_text(encoding="utf-8")
        self.assertTrue(external_doc.is_file())
        self.assertTrue(inspector_doc.is_file())
        self.assertIn("MiForge MiUnlockTool", external_doc.read_text(encoding="utf-8"))
        self.assertIn("instant-unlock-provider", catalog)
        self.assertIn("class APKComponentInspector", inspector)
        self.assertIn("_apk_component_inspector_page", ui)

    def test_external_catalog_keeps_unverified_providers_non_automated(self):
        catalog = (ROOT / "src" / "core" / "external_tool_catalog.py").read_text(encoding="utf-8")
        self.assertIn("NEOVĚŘENÁ SLUŽBA", catalog)
        self.assertIn("žádné API, remote-control, formulář", catalog)
        self.assertIn("NEDOSTUPNÝ – 404", catalog)

    def test_root_platform_manager_is_documented_and_integrated(self):
        docs = ROOT / "docs" / "ROOT_PROVIDER_MANAGER.md"
        source = (ROOT / "src" / "core" / "root_platform_manager.py").read_text(encoding="utf-8")
        ui = (ROOT / "src" / "ui" / "app.py").read_text(encoding="utf-8")
        self.assertTrue(docs.is_file())
        self.assertIn("Magisk", docs.read_text(encoding="utf-8"))
        self.assertIn("KernelSU", source)
        self.assertIn("APatch", docs.read_text(encoding="utf-8"))
        self.assertIn("def _root_platform_manager_page", ui)
        self.assertIn("undo_module_uninstall", ui)
        self.assertIn("confirmed=True", ui)

    def test_adb_connection_manager_is_documented_and_integrated(self):
        docs = ROOT / "docs" / "ADB_CONNECTION_MANAGER.md"
        roadmap = ROOT / "docs" / "ROADMAP_NEXT_FEATURES_0.48.1.md"
        source = (ROOT / "src" / "core" / "adb_connection_manager.py").read_text(encoding="utf-8")
        ui = (ROOT / "src" / "ui" / "app.py").read_text(encoding="utf-8")
        self.assertTrue(docs.is_file())
        self.assertTrue(roadmap.is_file())
        self.assertIn("Perfetto", roadmap.read_text(encoding="utf-8"))
        self.assertIn("class ADBConnectionManager", source)
        self.assertIn("connect_mdns_service", source)
        self.assertIn("def _build_adb_connection_tab", ui)
        self.assertIn("_adb_mapping_add", ui)
        self.assertIn("_adb_mdns_connect_selected", ui)

    def test_bugreport_inspector_is_documented_and_integrated(self):
        docs = ROOT / "docs" / "BUGREPORT_INSPECTOR.md"
        source = (ROOT / "src" / "core" / "bugreport_inspector.py").read_text(encoding="utf-8")
        ui = (ROOT / "src" / "ui" / "app.py").read_text(encoding="utf-8")
        self.assertTrue(docs.is_file())
        self.assertIn("Bugreport ZIP", docs.read_text(encoding="utf-8"))
        self.assertIn("class BugreportInspector", source)
        self.assertIn("_inspect_android_bugreport_zip", ui)
        self.assertIn("Analyzovat Bugreport ZIP", ui)
        self.assertIn("_compare_android_bugreport_zips", ui)
        self.assertIn("Porovnat 2 Bugreporty", ui)
        compare_source = (ROOT / "src" / "core" / "bugreport_compare.py").read_text(encoding="utf-8")
        self.assertIn("def compare_bugreports", compare_source)

    def test_049_android_diagnostics_features_are_documented_and_integrated(self):
        docs = ROOT / "docs" / "ANDROID_DIAGNOSTICS_0.49.0.md"
        roadmap = ROOT / "docs" / "ROADMAP_NEXT_FEATURES_0.48.1.md"
        ui = (ROOT / "src" / "ui" / "app.py").read_text(encoding="utf-8")
        self.assertTrue(docs.is_file())
        self.assertTrue(roadmap.is_file())
        content = docs.read_text(encoding="utf-8")
        for name in ("Live Device Watch", "Perfetto System Trace Recorder", "Batterystats History", "QR Wireless Pairing", "Advanced Bugreport Analyzer"):
            self.assertIn(name, content)
        for symbol in ("_adb_device_watch_start", "_perfetto_record", "_battery_stats_capture", "_adb_qr_pairing"):
            self.assertIn(f"def {symbol}", ui)
        self.assertIn("_advanced_findings", (ROOT / "src" / "core" / "bugreport_inspector.py").read_text(encoding="utf-8"))

    def test_artifact_inspector_is_documented_and_integrated(self):
        docs = ROOT / "docs" / "ARTIFACT_INSPECTOR.md"
        audit = ROOT / "docs" / "REFERENCE_FILES_AUDIT_2026-12-25_CS.md"
        source = (ROOT / "src" / "core" / "artifact_inspector.py").read_text(encoding="utf-8")
        ui = (ROOT / "src" / "ui" / "app.py").read_text(encoding="utf-8")
        self.assertTrue(docs.is_file())
        self.assertTrue(audit.is_file())
        self.assertIn("class ArtifactInspector", source)
        self.assertIn("def _artifact_inspector_page", ui)
        self.assertIn('elif name == "Kontrola souborů"', ui)
        self.assertIn("FRP_Bypass.apk", audit.read_text(encoding="utf-8"))

    def test_destructive_service_actions_are_documented_and_integrated(self):
        docs = ROOT / "docs" / "DESTRUCTIVE_SERVICE_ACTIONS.md"
        source = (ROOT / "src" / "core" / "destructive_actions.py").read_text(encoding="utf-8")
        ui = (ROOT / "src" / "ui" / "app.py").read_text(encoding="utf-8")
        self.assertTrue(docs.is_file())
        self.assertIn("class DestructiveActionManager", source)
        self.assertIn("SMAZAT VSECHNA DATA", source)
        self.assertIn("VYMAZAT DATA APLIKACE", source)
        self.assertIn("def _destructive_actions_page", ui)
        self.assertIn('elif name == "Pokročilé mazání"', ui)

    def test_ios_erase_restore_is_documented_and_integrated_without_activation_bypass(self):
        docs = ROOT / "docs" / "DESTRUCTIVE_SERVICE_ACTIONS.md"
        source = (ROOT / "src" / "core" / "ios_service_tools.py").read_text(encoding="utf-8")
        ui = (ROOT / "src" / "ui" / "app.py").read_text(encoding="utf-8")
        self.assertIn("idevicerestore", source)
        self.assertIn("--erase", source)
        self.assertIn("--udid", source)
        self.assertIn("Activation Lock", docs.read_text(encoding="utf-8"))
        self.assertIn("def _ios_erase_restore", ui)
        self.assertIn("ERASE AND RESTORE IOS", ui)

    def test_windows_workflow_builds_portable_and_installer_artifacts(self):
        workflow = (ROOT / ".github" / "workflows" / "windows-build.yml").read_text(encoding="utf-8")
        self.assertIn("actions/checkout@v7", workflow)
        self.assertIn("actions/setup-python@v7", workflow)
        self.assertIn("actions/upload-artifact@v7", workflow)
        self.assertIn(f"name: ACID-FLASH-Windows-x64-{__version__}", workflow)
        self.assertIn("installer/ACIDFlash.iss", workflow)
        self.assertIn("python -m unittest discover -s tests -v", workflow)


if __name__ == "__main__":
    unittest.main()
