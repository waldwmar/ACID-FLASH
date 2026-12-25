import hashlib
import plistlib
import tempfile
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace

from src.core.credential_store import CredentialStore, CredentialStoreError
from src.core.service_token_manager import ServiceTokenManager
from src.core.device_intelligence import DeviceIntelligence, DiagnosticFact
from src.core.firmware_lab import FirmwareLab, FirmwareLabReport
from src.core.usb_lab import USBLab
from src.core.ios_recovery_planner import IOSRecoveryPlanner
from src.core.oem_unlock_matrix import OEMUnlockMatrix, UnlockStatus
from src.core.mcp_readonly_manifest import list_tools
from src.core.provider_adapters.google_android_management import GoogleAndroidManagementAdapter
from src.core.provider_adapters.base import ProviderAdapterError
from src.core.app_logging import SecretRedactionFilter
from src.core.payload_dumper_go import PayloadDumperGo, PayloadDumperGoError
from src.core.customer_portal_export import CustomerPortalExport
import logging
import json


class FakeKeyring:
    __module__ = "keyring.backends.windows"
    def __init__(self): self.values = {}
    def get_keyring(self): return SimpleNamespace(__class__=None) if False else self
    def set_password(self, service, account, secret): self.values[(service, account)] = secret
    def get_password(self, service, account): return self.values.get((service, account))
    def delete_password(self, service, account): self.values.pop((service, account), None)


class FakeDeviceService:
    def device_info(self, device): return {"Model": "TestPhone", "Stav": device.state}
    def extended_diagnostics(self, serial): return {"Android": "14", "SDK": "34"}


class V051FeatureTests(unittest.TestCase):
    def test_credential_store_and_token_lifecycle(self):
        backend = FakeKeyring()
        store = CredentialStore(backend)
        manager = ServiceTokenManager(store)
        status = manager.save("test_provider", "operator", "secret-token", scopes=["device.read"])
        self.assertTrue(status.secret_present)
        self.assertEqual(manager.load_secret("test_provider", "operator"), "secret-token")
        manager.save("test_provider", "operator", "refresh-secret", kind="refresh")
        refreshed = manager.refresh("test_provider", "operator", lambda value: {
            "access_token": "new-access", "expires_at": "2099-01-01T00:00:00+00:00"})
        self.assertTrue(refreshed.connected)
        self.assertEqual(manager.load_secret("test_provider", "operator", "refresh"), "refresh-secret")
        self.assertEqual(manager.load_secret("test_provider", "operator"), "new-access")
        manager.revoke_local("test_provider", "operator")
        self.assertIsNone(manager.load_secret("test_provider", "operator"))
        self.assertIsNone(manager.load_secret("test_provider", "operator", "refresh"))

    def test_credential_store_rejects_plaintext_backend(self):
        class PlaintextKeyring(FakeKeyring):
            __module__ = "keyring.backends.file"
        store = CredentialStore(PlaintextKeyring())
        # The class name deliberately identifies the plaintext backend.
        self.assertFalse(store.available())
        with self.assertRaises(CredentialStoreError): store.set("acct", "secret")

    def test_device_intelligence_aggregates_sources(self):
        device = SimpleNamespace(serial="SERIAL-1", mode="ADB", state="device")
        report = DeviceIntelligence(FakeDeviceService()).collect(device)
        self.assertEqual(report.serial, "SERIAL-1")
        self.assertTrue(any(f.name == "Android" and f.value == "14" for f in report.facts))
        self.assertIn("system-reported", report.to_text())

    def test_device_intelligence_fastboot_returns_limited_report(self):
        device = SimpleNamespace(serial="SERIAL-2", mode="Fastboot", state="connected")
        report = DeviceIntelligence(FakeDeviceService()).collect(device)
        self.assertTrue(report.warnings)
        self.assertFalse(any(f.name == "Android" for f in report.facts))

    def test_firmware_lab_ota_uses_existing_payload_dumper(self):
        class FakePayload:
            def inspect(self, path, source_images=None):
                return SimpleNamespace(major_version=2, minor_version=0, block_size=4096,
                    partitions=[SimpleNamespace(name="boot", size_bytes=4096, old_size_bytes=0,
                        operations=[SimpleNamespace(name="REPLACE")], extractable=True, reason="")],
                    extractable_count=1, warnings=["signature not checked"])
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "payload.bin"; source.write_bytes(b"CrAU-test")
            report = FirmwareLab(payload_dumper=FakePayload()).inspect(source)
            self.assertEqual(report.kind, "Android OTA payload")
            self.assertEqual(report.details["extractable_count"], 1)
            self.assertEqual(len(report.sha256), 64)

    def test_firmware_lab_rejects_missing_file(self):
        with self.assertRaises(FileNotFoundError): FirmwareLab().inspect("missing.img")

    def test_firmware_lab_compare_uses_hash_identity(self):
        first = FirmwareLabReport("a", "a" * 64, 10, "IMG", {})
        second = FirmwareLabReport("b", "a" * 64, 10, "IMG", {})
        self.assertTrue(FirmwareLab.compare(first, second)["same_file"])

    def test_usb_lab_validates_size_and_serial(self):
        lab = USBLab("adb", runner=lambda *a, **k: None)
        with self.assertRaises(ValueError): lab.transfer_test("bad serial with spaces", 4096)
        with self.assertRaises(ValueError): lab.transfer_test("SERIAL", 1024)
        with self.assertRaises(ValueError): lab.transfer_test("SERIAL", USBLab.MAX_BYTES + 1)

    def test_usb_lab_cleans_remote_file_after_pull_failure(self):
        class Runner:
            def __init__(self): self.cleaned = False
            def __call__(self, args, **kwargs):
                if args[3] == "push": return SimpleNamespace(returncode=0, stdout=b"", stderr=b"")
                if args[3] == "pull": return SimpleNamespace(returncode=1, stdout=b"", stderr=b"pull failed")
                if args[3] == "shell" and args[4] == "rm": self.cleaned = True
                return SimpleNamespace(returncode=0, stdout=b"", stderr=b"")
        runner = Runner()
        with self.assertRaises(RuntimeError): USBLab("adb", runner).transfer_test("SERIAL", 4096)
        self.assertTrue(runner.cleaned)

    def test_usb_lab_transfer_hash_and_cleanup(self):
        class Runner:
            def __init__(self): self.remote = b""
            def __call__(self, args, **kwargs):
                if args[3] == "push": self.remote = Path(args[4]).read_bytes(); return SimpleNamespace(returncode=0, stdout=b"", stderr=b"")
                if args[3] == "pull": Path(args[5]).write_bytes(self.remote); return SimpleNamespace(returncode=0, stdout=b"", stderr=b"")
                return SimpleNamespace(returncode=0, stdout=b"", stderr=b"")
        report = USBLab("adb", Runner()).transfer_test("SERIAL", 4096)
        self.assertTrue(report.sha256_match)
        self.assertTrue(report.cleanup_ok)

    def test_ios_planner_validates_manifest_and_product(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "test.ipsw"
            manifest = {"ProductBuildVersion": "22A123", "BuildIdentities": [{"Info": {"DeviceClass": "iPad5,3"}}]}
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("BuildManifest.plist", plistlib.dumps(manifest))
            diagnostics = SimpleNamespace(available_tools=lambda: {"idevice_id": True}, tool_directory="")
            report = IOSRecoveryPlanner(diagnostics).inspect_ipsw(path, "iPad5,3")
            self.assertTrue(report.valid_archive)
            self.assertTrue(report.product_match)
            self.assertEqual(report.build_version, "22A123")

    def test_ios_planner_rejects_model_mismatch(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "test.ipsw"
            manifest = {"ProductBuildVersion": "22A123", "BuildIdentities": [{"Info": {"DeviceClass": "iPad5,3"}}]}
            with zipfile.ZipFile(path, "w") as archive: archive.writestr("BuildManifest.plist", plistlib.dumps(manifest))
            diagnostics = SimpleNamespace(available_tools=lambda: {}, tool_directory="")
            report = IOSRecoveryPlanner(diagnostics).inspect_ipsw(path, "iPhone15,2")
            self.assertFalse(report.product_match)
            self.assertTrue(any("neodpovídá" in item for item in report.warnings))

    def test_ios_planner_rejects_traversal(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "test.ipsw"
            manifest = {"ProductBuildVersion": "22A123", "BuildIdentities": [{"Info": {"DeviceClass": "iPad5,3"}}]}
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("../evil", b"x")
                archive.writestr("BuildManifest.plist", plistlib.dumps(manifest))
            diagnostics = SimpleNamespace(available_tools=lambda: {}, tool_directory="")
            with self.assertRaises(ValueError): IOSRecoveryPlanner(diagnostics).inspect_ipsw(path)

    def test_payload_dumper_go_uses_read_only_list_command(self):
        calls = []
        def runner(args, **kwargs):
            calls.append(args)
            return SimpleNamespace(returncode=0, stdout="boot\nsystem", stderr="")
        with tempfile.TemporaryDirectory() as temp:
            exe = Path(temp) / "payload-dumper.exe"; exe.write_bytes(b"stub")
            payload = Path(temp) / "payload.bin"; payload.write_bytes(b"CrAU")
            tool = PayloadDumperGo(str(exe), runner)
            self.assertEqual(tool.list_partitions(payload), "boot\nsystem")
            self.assertEqual(calls[0][1], "list")
            with self.assertRaises(PayloadDumperGoError): tool._run("extract", payload)

    def test_customer_portal_export_masks_serial_and_filters_sensitive_facts(self):
        from src.core.device_intelligence import DeviceIntelligenceReport, DiagnosticFact
        report = DeviceIntelligenceReport("SERIAL-123456", "2026-12-25T00:00:00+00:00", [
            DiagnosticFact("Model", "TestPhone", "getprop"),
            DiagnosticFact("Wi-Fi", "192.168.1.5", "dumpsys"),
        ])
        data = CustomerPortalExport.sanitized_report(report)
        self.assertNotIn("SERIAL-123456", json.dumps(data))
        self.assertNotIn("192.168.1.5", json.dumps(data))
        self.assertEqual(len(data["facts"]), 1)

    def test_oem_matrix_unknown_is_not_promoted_to_supported(self):
        profile = OEMUnlockMatrix().find("UnknownBrand", "X")
        self.assertEqual(profile.status, UnlockStatus.UNKNOWN)

    def test_oem_matrix_vendor_specific_is_not_generic_fastboot(self):
        profile = OEMUnlockMatrix().find("Xiaomi", "Redmi")
        self.assertEqual(profile.status, UnlockStatus.VENDOR_APP_REQUIRED)

    def test_token_metadata_survives_manager_restart_without_secret(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "token-meta.json"
            backend = FakeKeyring()
            manager = ServiceTokenManager(CredentialStore(backend), path)
            manager.save("test_provider", "operator", "do-not-write-this", expires_at="2099-01-01T00:00:00+00:00")
            raw = path.read_text(encoding="utf-8")
            self.assertNotIn("do-not-write-this", raw)
            restarted = ServiceTokenManager(CredentialStore(backend), path)
            self.assertTrue(restarted.status("test_provider", "operator").connected)

    def test_mcp_manifest_is_read_only(self):
        tools = list_tools()
        self.assertGreaterEqual(len(tools), 5)
        self.assertTrue(all(item["read_only"] for item in tools))

    def test_log_filter_redacts_oauth_secrets(self):
        record = logging.LogRecord("x", logging.INFO, "", 1,
            "Authorization: Bearer abcdefghijkl access_token=secret123 refresh_token=secret456", (), None)
        SecretRedactionFilter().filter(record)
        self.assertNotIn("abcdefghijkl", record.getMessage())
        self.assertNotIn("secret123", record.getMessage())
        self.assertNotIn("secret456", record.getMessage())

    def test_ui_registers_all_new_sections(self):
        from src.ui.app import NAV_ITEMS
        for name in ("Device Intelligence", "Firmware Lab", "USB Lab", "Service Token Center"):
            self.assertIn(name, NAV_ITEMS)

    def test_google_adapter_requires_existing_client(self):
        with self.assertRaises(ProviderAdapterError): GoogleAndroidManagementAdapter(None)

    def test_google_adapter_wraps_existing_client(self):
        class Client:
            def issue_command(self, device, command_type, **kwargs): return "ok"
        adapter = GoogleAndroidManagementAdapter(Client())
        device = SimpleNamespace(name="enterprises/e/devices/d", enterprise_id="e")
        self.assertTrue(adapter.preflight(device, "LOCK")["ready"])
        self.assertEqual(adapter.execute(device, "LOCK"), "ok")


if __name__ == "__main__": unittest.main()
