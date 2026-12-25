from __future__ import annotations

import tkinter as tk
import tarfile
import zipfile
import webbrowser
import threading
import queue
import csv
import shutil
import re
import subprocess
from tkinter import ttk, filedialog, messagebox, simpledialog
from pathlib import Path

from src.core.device_service import Device, DeviceService
from src.core.rom_inspector import RomInspector, RomReport
from src.core.compatibility import CompatibilityAnalyzer
from src.core.platform_tools import PlatformToolsManager, OFFICIAL_RELEASES_URL
from src.core.android_runtime import (
    AndroidSDKManager, AndroidRuntimeError, ANDROID_STUDIO_URL,
    ANDROID_CMDLINE_TOOLS_URL, ANDROID_CLI_URL, ANDROID_EMULATOR_URL,
)
from src.core.android_settings_shortcuts import AndroidSettingsShortcuts, AndroidSettingsShortcutError
from src.core.apk_compatibility import APKCompatibilityAnalyzer, APKCompatibilityError
from src.core.apk_component_inspector import APKComponentInspector, APKComponentInspectorError, APKManifestReport
from src.core.app_bundle import AppBundleManager, AppBundleError
from src.core.app_smoke_test import AndroidAppSmokeTester, AppSmokeTestError
from src.core.settings_store import SettingsStore
from src.core.flash_planner import FlashPlanner, FlashExecutor, FlashExecutionError, ALLOWED_PARTITIONS, SLOT_AWARE_PARTITIONS
from src.core.flash_batch import FlashBatchManager, FlashQueueEntry, FlashBatchPlan, FlashBatchExecutionReport
from src.core.permission_profiles import (
    PermissionProfileManager, PermissionProfile, PermissionProfileRestoreReport,
)
from src.core.fastboot_access import FastbootDeviceAccess, FastbootAccessError
from src.core.payload_dumper import PayloadDumper, PayloadError
from src.core.img_analyzer import ImageAnalyzer, ImageAnalysisError
from src.core.sparse_converter import SparseImageConverter, SparseConversionError
from src.core.device_database import DeviceDatabase, DeviceRecord
from src.core.sideload import SideloadManager, SideloadError, SideloadResult
from src.core.usb_diagnostics import UsbDiagnostics
from src.core.driver_manager import WindowsDriverManager, DriverManagerError, DriverOperationResult
from src.core.adb_file_manager import ADBFileManager, ADBFileError
from src.core.app_backup import AppBackupManager, AppBackupError
from src.core.apk_manager import APKManager, APKManagerError
from src.core.debloater import AndroidDebloater, DebloaterError, AndroidPackageRecord, DebloatSnapshot
from src.core.firmware_library import FirmwareLibrary, FirmwareLibraryError, FirmwareRecord
from src.core.device_data_backup import (
    BACKUP_FOLDERS, DeviceDataBackupManager, DeviceDataBackupError,
)
from src.core.ios_backup import IOSBackupManager, IOSBackupError, IOSBackupFileRecord
from src.core.encrypted_data import SecureVaultManager, EncryptedArchiveManager, EncryptedDataError
from src.core.android_diagnostics import AndroidDiagnostics, AndroidDiagnosticsError
from src.core.bugreport_inspector import BugreportInspector, BugreportReport
from src.core.bugreport_compare import BugreportComparison, compare_bugreports
from src.core.logcat_stream import AndroidLogcatMonitor, AndroidLogcatStreamError
from src.core.logcat_analyzer import AndroidLogcatAnalyzer, LogcatAnalysisError
from src.core.wireless_adb import WirelessADBManager, WirelessADBError
from src.core.adb_connection_manager import ADBConnectionManager, ADBConnectionError, ADBPortMapping
from src.core.adb_device_watch import ADBDeviceWatch, ADBDeviceWatchError
from src.core.perfetto_recorder import PerfettoRecorder, PerfettoRecorderError
from src.core.perfetto_profiles import PerfettoProfileLibrary, PerfettoProfileError
from src.core.battery_stats import BatteryStatsManager, BatteryStatsError, BatteryStatsReport
from src.core.battery_trends import BatteryTrendAnalyzer, BatteryTrendError, BatteryTrend
from src.core.cli_capability_audit import CLICapabilityAuditor, CLICapabilityReport
from src.core.scrcpy_manager import ScrcpyManager, ScrcpyError, ScrcpyLaunchOptions
from src.core.device_control import DeviceControlManager, DeviceControlError
from src.core.process_monitor import AndroidProcessMonitor, ProcessMonitorError
from src.core.device_health import DeviceHealthMonitor, DeviceHealthError
from src.core.device_intelligence import DeviceIntelligence
from src.core.firmware_lab import FirmwareLab
from src.core.usb_lab import USBLab
from src.core.credential_store import CredentialStore
from src.core.service_token_manager import ServiceTokenManager
from src.core.ios_recovery_planner import IOSRecoveryPlanner
from src.core.payload_dumper_go import PayloadDumperGo, PayloadDumperGoError
from src.core.customer_portal_export import CustomerPortalExport
from src.core.oem_unlock_matrix import OEMUnlockMatrix
from src.core.mcp_readonly_manifest import list_tools as list_mcp_readonly_tools
from src.core.lock_service_center import LockServiceCenter
from src.core.lock_evidence_collector import LockEvidenceCollector
from src.core.network_diagnostics import AndroidNetworkDiagnostics, NetworkDiagnosticsError
from src.core.storage_inspector import AndroidStorageInspector, StorageInspectorError
from src.core.fastboot_diagnostics import FastbootDiagnostics, FastbootDiagnosticsError
from src.core.package_inspector import AndroidPackageInspector, PackageInspectorError
from src.core.dynamic_partition_inspector import DynamicPartitionInspector, DynamicPartitionError
from src.core.dynamic_partition_builder import (
    DynamicPartitionBuilder, DynamicPartitionBuildError, PartitionInput, GroupInput, SuperImageBuildResult,
)
from src.core.dynamic_partition_editor import DynamicPartitionEditor, DynamicPartitionEditError, DynamicPartitionEditResult
from src.core.dynamic_partition_comparator import DynamicPartitionComparator, DynamicPartitionCompareError, SuperImageComparison
from src.core.boot_image_inspector import BootImageInspector, BootImageError, BootImageReport, AvbImageReport
from src.core.ios_device_diagnostics import IOSDeviceDiagnostics, IOSDeviceDiagnosticsError
from src.core.ios_service_tools import IOSServiceTools, IOSServiceToolsError
from src.core.bootloader_wizard import BootloaderWizard, BootloaderWizardError
from src.core.rooting_workflow import RootingWorkflow, RootingWorkflowError
from src.core.xiaomi_unlock_assistant import XiaomiUnlockAssistant, XiaomiUnlockError
from src.core.magisk_module_inspector import MagiskModuleInspector, MagiskModuleError, MagiskModuleReport
from src.core.external_tool_catalog import ExternalToolCatalog, ExternalToolEntry
from src.core.artifact_inspector import ArtifactInspector, ArtifactReport
from src.core.destructive_actions import DestructiveActionManager, FastbootWipePlan
from src.core.magisk_workspace import MagiskWorkspace, MagiskWorkspaceError, inspect_zygisk_module, check_zygisk_compatibility
from src.core.root_platform_manager import RootPlatformManager, RootPlatformManagerError
from src.core.twrp_workspace import TWRPWorkspace, TWRPWorkspaceError
from src.core.termux_workspace import TermuxWorkspace, TermuxWorkspaceError
from src.core.aidl_inspector import AIDLInspector, AIDLInspectorError
from src.core.gbl_inspector import GBLInspector, GBLInspectorError, GBLDeviceFacts
from src.core.dial_codes import DialCodeCatalog, DialCode
from src.core.command_reference import CommandReference, CommandEntry
from src.core.service_center import (
    ServiceCenter, ServiceCenterError, TICKET_STATUSES, STATUS_LABELS, GRADES, CHECK_RESULTS, RISK_STATUSES,
)
from src.core.provider_catalog import ProviderCatalog, ProviderCatalogError, PROVIDERS
from src.core.remote_operations import (
    AndroidManagementClient, ManagedAndroidDevice, RemoteOperationsError,
    open_android_account_settings, FIND_HUB_URL, GOOGLE_RECOVERY_URL, GOOGLE_DEVICE_PROTECTION_URL,
)
from src.core.device_access import AndroidDeviceAccess, DeviceAccessError
from src import APP_NAME, __version__
from src.core.app_logging import configure_logging

PALETTES = {
    "Lime": {"bg": "#0b1014", "panel": "#141f25", "panel2": "#1c2b33", "text": "#edf5f7", "muted": "#9aaeb5", "accent": "#9be564", "accent2": "#41c7b9", "border": "#2c4148", "selected": "#243b3a"},
    "Aurora": {"bg": "#0b111b", "panel": "#151f31", "panel2": "#1e2c43", "text": "#f1f5ff", "muted": "#9aa9c3", "accent": "#4fd1c5", "accent2": "#66a6ff", "border": "#2c4160", "selected": "#213e55"},
    "Violet": {"bg": "#100d19", "panel": "#201a30", "panel2": "#2b2340", "text": "#f5f0ff", "muted": "#b3a7cb", "accent": "#c49bff", "accent2": "#7bceff", "border": "#45365f", "selected": "#3a2a57"},
    "Sunset": {"bg": "#171015", "panel": "#281c24", "panel2": "#38252e", "text": "#fff3ed", "muted": "#c4a8a2", "accent": "#ff9d72", "accent2": "#f6c85f", "border": "#59404a", "selected": "#4b2d35"},
    "Ocean": {"bg": "#08151b", "panel": "#102630", "panel2": "#173541", "text": "#eafaff", "muted": "#91b5bf", "accent": "#5bd5ed", "accent2": "#67e2b4", "border": "#28505d", "selected": "#1d4650"},
}
BG = "#0b1014"
PANEL = "#141f25"
PANEL2 = "#1c2b33"
TEXT = "#edf5f7"
MUTED = "#9aaeb5"
ACCENT = "#9be564"
ACCENT2 = "#41c7b9"
BORDER = "#2c4148"
SELECTED = "#243b3a"

NAV_GROUPS = [
    ("DOMŮ", ["Přehled"]),
    ("VZDÁLENÉ OPERACE", ["Vzdálené operace", "Servisní poskytovatelé"]),
    ("ANDROID", ["Device Intelligence", "Flash ROM", "Flash Engine", "APK Manager", "APK Komponenty", "Debloater", "Android SDK & Emulátor", "Zrcadlení a ovládání", "Správce souborů", "Logcat & Bugreport", "Správa zařízení", "Skrytá nastavení", "Dial Codes"]),
    ("FIRMWARE & BOOT", ["Firmware Lab", "Payload Dumper", "Oddíly IMG", "Boot Image / AVB", "Dynamické oddíly", "Firmware Manager", "Fastboot Diagnostika", "Bootloader & Root", "Magisk & Zygisk", "Root Platform Manager", "TWRP & Recovery", "ADB Sideload", "Databáze zařízení"]),
    ("TERMINÁL & PLATFORM", ["Termux & CLI", "Android Platform AIDL / GBL"]),
    ("APPLE", ["iOS Diagnostika", "iOS Backup Inspector"]),
    ("NÁSTROJE", ["USB Lab", "Lock Service Center", "Service Token Center", "Příručka ADB / Fastboot", "Nástroje", "Kontrola souborů", "Pokročilé mazání", "Ovladače USB", "Šifrovaná data", "Záloha APK", "Záloha a obnova dat"]),
    ("PŘEDVOLBY", ["Nastavení"]),
]
NAV_ITEMS = [item for _, items in NAV_GROUPS for item in items]
NAV_ICONS = {
    "Přehled": "▦", "Device Intelligence": "◉", "Firmware Lab": "▥", "USB Lab": "⌁", "Service Token Center": "🔐", "Lock Service Center": "🔒", "Vzdálené operace": "⇄", "Servisní poskytovatelé": "↗", "Servisní centrum": "▣", "Flash ROM": "⚡", "Flash Engine": "◈", "APK Manager": "▣", "APK Komponenty": "⌗", "Debloater": "✂", "Android SDK & Emulátor": "▣",
    "Správce souborů": "▤", "Logcat & Bugreport": "≋", "Správa zařízení": "⌘", "Skrytá nastavení": "⚙",
    "Zrcadlení a ovládání": "▣", "Dial Codes": "⌗", "Payload Dumper": "⇩", "Oddíly IMG": "▧", "Boot Image / AVB": "◉",
    "Dynamické oddíly": "▱", "Firmware Manager": "▥", "Fastboot Diagnostika": "⌁",
    "Bootloader & Root": "⬡", "Magisk & Zygisk": "◉", "Root Platform Manager": "⚙", "TWRP & Recovery": "▧", "Termux & CLI": ">_", "Android Platform AIDL / GBL": "⌘", "ADB Sideload": "⇧", "Databáze zařízení": "▤",
    "iOS Diagnostika": "●", "iOS Backup Inspector": "◫", "Příručka ADB / Fastboot": "?",
    "Nástroje": "⚙", "Kontrola souborů": "⌕", "Pokročilé mazání": "⚠", "Ovladače USB": "▤", "Šifrovaná data": "◇",
    "Záloha APK": "⇧", "Záloha a obnova dat": "↻", "Nastavení": "⚙",
}


class AcidFlashApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.logger, self.log_path = configure_logging()
        self.root.report_callback_exception = self._report_callback_exception
        self.root.title(f"{APP_NAME} {__version__} | Android Service Suite")
        # Fit common 1280/1366px laptop displays instead of silently clipping the right side.
        screen_width = max(800, self.root.winfo_screenwidth())
        screen_height = max(600, self.root.winfo_screenheight())
        min_width = min(1120, screen_width - 24)
        min_height = min(740, screen_height - 48)
        window_width = max(min_width, min(1380, screen_width - 24))
        window_height = max(min_height, min(900, screen_height - 48))
        self.root.geometry(f"{window_width}x{window_height}")
        self.root.minsize(min_width, min_height)
        self.root.configure(bg=BG)
        self.settings_store = SettingsStore()
        self.saved_settings = self.settings_store.load()
        self.theme_name = self.saved_settings.get("theme_name", "Lime")
        if self.theme_name not in PALETTES:
            self.theme_name = "Lime"
        self.auto_theme_var = tk.BooleanVar(value=self.saved_settings.get("auto_theme", "0") == "1")
        self.theme_choice = tk.StringVar(value=self.theme_name)
        self._theme_cycle_after = None
        self._apply_palette_values(self.theme_name)
        self.bundletool_jar_path = self.saved_settings.get("bundletool_jar", "")
        self.java_path = self.saved_settings.get("java_path", "")
        self.platform_manager = PlatformToolsManager(self.saved_settings.get("platform_tools_dir") or None)
        managed = self.platform_manager.status()
        adb_override = self.saved_settings.get("adb_path") or managed.adb_path
        fastboot_override = self.saved_settings.get("fastboot_path") or managed.fastboot_path
        self.service = DeviceService(adb_override, fastboot_override)
        self.android_sdk_manager = AndroidSDKManager(
            self.saved_settings.get("android_sdk_root") or None,
            adb_path=self.service.adb,
        )
        self.android_runtime_apk_manager = APKManager(
            self.android_sdk_manager.status().adb_path or self.service.adb
        )
        self.android_settings_shortcuts = AndroidSettingsShortcuts(self.service.adb)
        runtime_adb = self.android_sdk_manager.status().adb_path or self.service.adb
        self.apk_compatibility_analyzer = APKCompatibilityAnalyzer(
            runtime_adb, self.android_sdk_manager.sdk_root
        )
        self.app_bundle_manager = AppBundleManager(
            runtime_adb, self.java_path or None
        )
        self.android_app_smoke_tester = AndroidAppSmokeTester(runtime_adb)
        self.service_center = ServiceCenter()
        self.remote_ops_enterprise_id_var = tk.StringVar(value=self.saved_settings.get("android_enterprise_id", ""))
        self.remote_ops_key_path_var = tk.StringVar(value=self.saved_settings.get("android_service_account_file", ""))
        self.remote_ops_preserve_frp_var = tk.BooleanVar(value=True)
        self.remote_ops_client: AndroidManagementClient | None = None
        self.remote_ops_devices: list[ManagedAndroidDevice] = []
        self.remote_ops_device_map: dict[str, ManagedAndroidDevice] = {}
        self.remote_ops_last_operation: str | None = None
        self.remote_ops_output = None
        self.provider_catalog = ProviderCatalog()
        self.provider_path_vars = {
            provider.provider_id: tk.StringVar(value=self.saved_settings.get(f"provider_{provider.provider_id}_path", ""))
            for provider in PROVIDERS
        }
        self.provider_search_var = tk.StringVar()
        self.rom_inspector = RomInspector()
        self.compatibility_analyzer = CompatibilityAnalyzer()
        self.flash_planner = FlashPlanner()
        self.flash_executor = FlashExecutor()
        self.flash_batch_manager = FlashBatchManager(self.flash_planner, self.flash_executor)
        self.fastboot_access = FastbootDeviceAccess(self.service.fastboot)
        self.bootloader_wizard = BootloaderWizard(self.service.adb, self.service.fastboot)
        self.xiaomi_unlock_assistant = XiaomiUnlockAssistant(self.service.adb, self.service.fastboot)
        self.xiaomi_official_tool_var = tk.StringVar(value=self.saved_settings.get("miunlock_path", ""))
        self.xiaomi_miforge_cli_var = tk.StringVar(value=self.saved_settings.get("miforge_cli_path", ""))
        self.magisk_module_inspector = MagiskModuleInspector(self.service.adb)
        self.magisk_workspace = MagiskWorkspace(self.service.adb)
        self.root_platform_manager = RootPlatformManager(self.service.adb)
        self.twrp_workspace = TWRPWorkspace(self.service.fastboot)
        self.termux_workspace = TermuxWorkspace(self.service.adb)
        self.aidl_inspector = AIDLInspector()
        self.gbl_inspector = GBLInspector()
        self.external_tool_catalog = ExternalToolCatalog()
        self.artifact_inspector = ArtifactInspector()
        self.apk_component_inspector = APKComponentInspector()
        self.apk_component_path_var = tk.StringVar()
        self.apk_component_report: APKManifestReport | None = None
        self.magisk_module_path_var = tk.StringVar()
        self.magisk_module_last_report: MagiskModuleReport | None = None
        self.bootloader_last_android_info = {}
        self.bootloader_last_android_serial = None
        self.root_magisk_pending = None
        self.rooting_workflow = RootingWorkflow(self.service.adb, self.service.fastboot)
        self.dial_code_catalog = DialCodeCatalog()
        self.command_reference = CommandReference()
        self.payload_dumper = PayloadDumper()
        self.image_analyzer = ImageAnalyzer()
        self.firmware_lab = FirmwareLab(self.payload_dumper, self.image_analyzer)
        self.payload_dumper_go = PayloadDumperGo(self.saved_settings.get("payload_dumper_go_path") or None)
        self.sparse_converter = SparseImageConverter(self.image_analyzer)
        self.device_database = DeviceDatabase()
        self.sideload_manager = SideloadManager()
        self.usb_diagnostics = UsbDiagnostics()
        self.driver_manager = WindowsDriverManager()
        self.file_manager = ADBFileManager(self.service.adb)
        self.app_backup_manager = AppBackupManager(self.service.adb)
        self.apk_manager = APKManager(self.service.adb)
        self.debloater_manager = AndroidDebloater(self.service.adb)
        self.firmware_library = FirmwareLibrary()
        self.device_data_backup = DeviceDataBackupManager(self.service.adb, self.file_manager)
        self.ios_backup_manager = IOSBackupManager()
        self.vault_manager = SecureVaultManager()
        self.permission_profile_manager = PermissionProfileManager(self.service.adb, self.vault_manager)
        self.pending_permission_profile: PermissionProfile | None = None
        self.encrypted_archive_manager = EncryptedArchiveManager()
        self.android_diagnostics = AndroidDiagnostics(self.service.adb)
        self.logcat_monitor = AndroidLogcatMonitor(self.service.adb)
        self.logcat_analyzer = AndroidLogcatAnalyzer()
        self.bugreport_inspector = BugreportInspector()
        self.logcat_analysis_report = None
        self.logcat_stream_active = False
        self.logcat_stream_after = None
        self.logcat_stream_serial = ""
        self.logcat_pending_serial = ""
        self.wireless_adb = WirelessADBManager(self.service.adb)
        self.adb_connection_manager = ADBConnectionManager(self.service.adb)
        self.adb_device_watch = ADBDeviceWatch(self.service.adb)
        self.device_watch_queue: queue.Queue = queue.Queue()
        self.device_watch_running = False
        self.device_watch_after = None
        self.perfetto_recorder = PerfettoRecorder(self.service.adb)
        self.perfetto_profile_library = PerfettoProfileLibrary()
        self.battery_stats_manager = BatteryStatsManager(self.service.adb)
        self.battery_trend_analyzer = BatteryTrendAnalyzer()
        self.battery_stats_last_report: BatteryStatsReport | None = None
        self.battery_trend_last_result: BatteryTrend | None = None
        self.cli_capability_auditor = CLICapabilityAuditor()
        self.scrcpy_manager = ScrcpyManager(self.saved_settings.get("scrcpy_path") or None)
        self.device_control = DeviceControlManager(self.service.adb)
        self.device_access = AndroidDeviceAccess(self.service.adb)
        self.process_monitor = AndroidProcessMonitor(self.service.adb)
        self.device_health = DeviceHealthMonitor(self.service.adb)
        self.device_intelligence = DeviceIntelligence(self.service, self.device_health)
        self.usb_lab = USBLab(self.service.adb)
        self.credential_store = CredentialStore()
        self.service_token_manager = ServiceTokenManager(self.credential_store)
        self.oem_unlock_matrix = OEMUnlockMatrix()
        self.network_diagnostics = AndroidNetworkDiagnostics(self.service.adb)
        self.storage_inspector = AndroidStorageInspector(self.service.adb)
        self.dynamic_partition_inspector = DynamicPartitionInspector(
            self.service.adb, self.saved_settings.get("lpdump_path") or None,
            self.saved_settings.get("lpunpack_path") or None,
            simg2img_path=self.saved_settings.get("simg2img_path") or None,
        )
        self.dynamic_partition_builder = DynamicPartitionBuilder(self.saved_settings.get("lpmake_path") or None)
        self.dynamic_partition_editor = DynamicPartitionEditor(
            self.saved_settings.get("lpadd_path") or None,
            self.saved_settings.get("lpdump_path") or None,
            self.saved_settings.get("simg2img_path") or None,
        )
        self.dynamic_partition_comparator = DynamicPartitionComparator(self.dynamic_partition_inspector)
        self.boot_image_inspector = BootImageInspector(
            self.saved_settings.get("python_path") or None,
            self.saved_settings.get("unpack_bootimg_path") or None,
            self.saved_settings.get("avbtool_path") or None,
        )
        self.fastboot_diagnostics = FastbootDiagnostics(self.service.fastboot)
        self.package_inspector = AndroidPackageInspector(self.service.adb)
        self.package_inventory_records = []
        self.ios_device_diagnostics = IOSDeviceDiagnostics(self.saved_settings.get("ios_tools_dir") or None)
        self.ios_service_tools = IOSServiceTools(self.saved_settings.get("ios_tools_dir") or None)
        self.ios_recovery_planner = IOSRecoveryPlanner(self.ios_device_diagnostics)
        self.ios_device_map = {}
        self.ios_backup_records: list[IOSBackupFileRecord] = []
        self.ios_backup_metadata = None
        self.firmware_records: list[FirmwareRecord] = []
        self.background_queue: queue.Queue = queue.Queue()
        self.background_busy = False
        self.sideload_queue: queue.Queue = queue.Queue()
        self.sideload_running = False
        self.sideload_package = tk.StringVar()
        self.db_search_var = tk.StringVar()
        self.db_visible_records: list[DeviceRecord] = []
        self.payload_path = tk.StringVar()
        self.payload_source_dir = tk.StringVar()
        self.img_analysis_path = tk.StringVar()
        self.payload_report = None
        self.flash_image_path = tk.StringVar()
        self.last_flash_plan = None
        self.flash_batch_items: list[FlashQueueEntry] = []
        self.last_flash_batch_plan: FlashBatchPlan | None = None
        self.last_rom_report: RomReport | None = None
        self.rom_path = tk.StringVar()
        self.status = tk.StringVar(value="Připraveno. Připojte Android zařízení přes USB.")
        self.devices: list[Device] = []
        self.selected_device: Device | None = None
        self.active_section = "Přehled"
        self.nav_buttons: dict[str, tk.Button] = {}
        self.nav_filter_var = tk.StringVar()
        self.header_device_var = tk.StringVar(value="Žádné zařízení")
        self.header_device_map: dict[str, Device] = {}
        self._style()
        self._layout()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.refresh_devices()
        if self.auto_theme_var.get():
            self._schedule_theme_rotation()
        self.root.after(250, self._poll_sideload_result)
        self.root.after(250, self._poll_background_task)

    def _report_callback_exception(self, exc, value, traceback) -> None:
        self.logger.error(
            "Unhandled Tkinter callback exception",
            exc_info=(exc, value, traceback),
        )
        try:
            messagebox.showerror(
                "ACID FLASH – chyba",
                f"Operaci se nepodařilo dokončit. Podrobnosti jsou v logu:\n{self.log_path}",
                parent=self.root,
            )
        except Exception:
            pass

    @staticmethod
    def _apply_palette_values(name: str) -> None:
        global BG, PANEL, PANEL2, TEXT, MUTED, ACCENT, ACCENT2, BORDER, SELECTED
        palette = PALETTES.get(name, PALETTES["Lime"])
        BG, PANEL, PANEL2 = palette["bg"], palette["panel"], palette["panel2"]
        TEXT, MUTED = palette["text"], palette["muted"]
        ACCENT, ACCENT2 = palette["accent"], palette["accent2"]
        BORDER, SELECTED = palette["border"], palette["selected"]

    def _style(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Treeview", background=PANEL, foreground=TEXT, fieldbackground=PANEL,
                        rowheight=31, borderwidth=0, font=("Segoe UI", 9))
        style.configure("Treeview.Heading", background=PANEL2, foreground=ACCENT,
                        relief="flat", font=("Segoe UI", 9, "bold"))
        style.map("Treeview", background=[("selected", SELECTED)], foreground=[("selected", TEXT)])
        style.configure("TProgressbar", troughcolor=PANEL2, background=ACCENT, bordercolor=PANEL2)
        style.configure("TCombobox", fieldbackground=PANEL2, background=PANEL2, foreground=TEXT,
                        arrowcolor=ACCENT, bordercolor=BORDER)
        style.map("TCombobox", fieldbackground=[("readonly", PANEL2)], foreground=[("readonly", TEXT)])
        style.configure("TNotebook", background=BG, borderwidth=0)
        style.configure("TNotebook.Tab", background=PANEL2, foreground=MUTED, padding=(14, 8),
                        font=("Segoe UI", 9, "bold"))
        style.map("TNotebook.Tab", background=[("selected", SELECTED)], foreground=[("selected", ACCENT)])

    def _button(self, parent, text, command, primary=False):
        return tk.Button(parent, text=text, command=command, bg=ACCENT if primary else PANEL2,
                         fg=BG if primary else TEXT, activebackground=ACCENT2 if primary else SELECTED,
                         activeforeground=BG if primary else TEXT, relief="flat", bd=0,
                         padx=15, pady=9, font=("Segoe UI", 9, "bold"), cursor="hand2",
                         highlightthickness=0)

    def _card(self, parent, title, subtitle=""):
        frame = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        tk.Label(frame, text=title, bg=PANEL, fg=TEXT, font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=16, pady=(14, 2))
        if subtitle:
            tk.Label(frame, text=subtitle, bg=PANEL, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w", padx=16)
        return frame

    def _layout(self) -> None:
        self.root.configure(bg=BG)
        header = tk.Frame(self.root, bg=BG)
        header.pack(fill="x", padx=20, pady=(14, 12))

        brand = tk.Frame(header, bg=BG)
        brand.pack(side="left", fill="y")
        tk.Label(brand, text="ACID", bg=BG, fg=ACCENT, font=("Segoe UI", 24, "bold")).pack(side="left")
        tk.Label(brand, text="FLASH", bg=BG, fg=TEXT, font=("Segoe UI", 24, "bold")).pack(side="left", padx=(5, 0))
        tk.Label(brand, text=f"  SERVICE WORKSPACE  •  v{__version__}", bg=BG, fg=MUTED,
                 font=("Segoe UI", 8, "bold")).pack(side="left", padx=(10, 0), pady=(11, 0))

        device_box = tk.Frame(header, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        device_box.pack(side="left", padx=(24, 10), fill="y")
        tk.Label(device_box, text="ZAŘÍZENÍ", bg=PANEL, fg=MUTED, font=("Segoe UI", 7, "bold")).pack(side="left", padx=(10, 4), pady=8)
        self.header_device_combo = ttk.Combobox(device_box, textvariable=self.header_device_var,
                                                state="readonly", width=27, values=["Žádné zařízení"])
        self.header_device_combo.pack(side="left", padx=(0, 10), pady=6)
        self.header_device_combo.bind("<<ComboboxSelected>>", self._on_header_device_selected)

        controls = tk.Frame(header, bg=BG)
        controls.pack(side="right", fill="y")
        self.theme_combo = ttk.Combobox(controls, textvariable=self.theme_choice, state="readonly",
                                        width=10, values=list(PALETTES))
        self.theme_combo.pack(side="left", padx=(0, 6), pady=4)
        self.theme_combo.bind("<<ComboboxSelected>>", self._on_theme_selected)
        self.auto_theme_check = tk.Checkbutton(
            controls, text="AUTO", variable=self.auto_theme_var, command=self._toggle_auto_theme,
            bg=BG, fg=MUTED, selectcolor=PANEL2, activebackground=BG, activeforeground=ACCENT,
            font=("Segoe UI", 8, "bold"), relief="flat", bd=0,
        )
        self.auto_theme_check.pack(side="left", padx=(0, 8))
        self._button(controls, "↻ Obnovit", self.refresh_devices, True).pack(side="left", pady=3)

        body = tk.Frame(self.root, bg=BG)
        body.pack(fill="both", expand=True, padx=20, pady=(0, 12))
        nav = tk.Frame(body, bg=PANEL, width=248, highlightthickness=1, highlightbackground=BORDER)
        nav.pack(side="left", fill="y", padx=(0, 14))
        nav.pack_propagate(False)
        nav_top = tk.Frame(nav, bg=PANEL)
        nav_top.pack(fill="x", padx=12, pady=(14, 8))
        tk.Label(nav_top, text="WORKSPACE", bg=PANEL, fg=ACCENT, font=("Segoe UI", 8, "bold")).pack(anchor="w")
        search = tk.Entry(nav_top, textvariable=self.nav_filter_var, bg=PANEL2, fg=TEXT,
                          insertbackground=TEXT, relief="flat", font=("Segoe UI", 9),
                          highlightthickness=1, highlightbackground=BORDER, highlightcolor=ACCENT)
        search.pack(fill="x", pady=(8, 2), ipady=7)
        search.insert(0, "")
        if not hasattr(self, "_nav_trace_id"):
            self._nav_trace_id = self.nav_filter_var.trace_add("write", lambda *_: self._draw_nav_items())

        nav_body = tk.Frame(nav, bg=PANEL)
        nav_body.pack(fill="both", expand=True, padx=(8, 3), pady=(0, 8))
        nav_canvas = tk.Canvas(nav_body, bg=PANEL, highlightthickness=0, bd=0)
        nav_scroll = ttk.Scrollbar(nav_body, orient="vertical", command=nav_canvas.yview)
        nav_canvas.configure(yscrollcommand=nav_scroll.set)
        nav_scroll.pack(side="right", fill="y")
        nav_canvas.pack(side="left", fill="both", expand=True)
        self.nav_inner = tk.Frame(nav_canvas, bg=PANEL)
        self.nav_window = nav_canvas.create_window((0, 0), window=self.nav_inner, anchor="nw")
        self.nav_inner.bind("<Configure>", lambda _e: nav_canvas.configure(scrollregion=nav_canvas.bbox("all")))
        nav_canvas.bind("<Configure>", lambda e: nav_canvas.itemconfigure(self.nav_window, width=e.width))
        nav_canvas.bind("<MouseWheel>", lambda e: nav_canvas.yview_scroll(int(-1 * (e.delta / 120)), "units"))
        self.nav_canvas = nav_canvas
        self.nav_buttons: dict[str, tk.Button] = {}
        self._draw_nav_items()
        tk.Label(nav, text=f"ACID FLASH  •  {len(NAV_ITEMS)} MODULŮ", bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 7, "bold")).pack(side="bottom", anchor="w", padx=14, pady=12)

        self.content = tk.Frame(body, bg=BG)
        self.content.pack(side="left", fill="both", expand=True)
        footer = tk.Frame(self.root, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        footer.pack(fill="x", side="bottom")
        tk.Label(footer, textvariable=self.status, bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 8), anchor="w").pack(fill="x", padx=20, pady=8)
        self.select_section(self.active_section if self.active_section in NAV_ITEMS else "Přehled")

    def _draw_nav_items(self) -> None:
        if not hasattr(self, "nav_inner") or not self.nav_inner.winfo_exists():
            return
        query = self.nav_filter_var.get().strip().casefold()
        for child in self.nav_inner.winfo_children():
            child.destroy()
        self.nav_buttons = {}
        for group, items in NAV_GROUPS:
            matches = [item for item in items if not query or query in item.casefold()]
            if not matches:
                continue
            tk.Label(self.nav_inner, text=group, bg=PANEL, fg=MUTED,
                     font=("Segoe UI", 7, "bold")).pack(anchor="w", padx=10, pady=(12, 4))
            for name in matches:
                active = name == self.active_section
                label = f"{NAV_ICONS.get(name, '•')}   {name}"
                button = tk.Button(
                    self.nav_inner, text=label, anchor="w", relief="flat", bd=0,
                    bg=SELECTED if active else PANEL, fg=ACCENT if active else TEXT,
                    activebackground=SELECTED, activeforeground=ACCENT,
                    padx=11, pady=8, font=("Segoe UI", 9, "bold" if active else "normal"),
                    cursor="hand2", command=lambda n=name: self.select_section(n),
                )
                button.pack(fill="x", padx=3, pady=1)
                self.nav_buttons[name] = button
        self.nav_inner.update_idletasks()
        if hasattr(self, "nav_canvas") and self.nav_canvas.winfo_exists():
            self.nav_canvas.configure(scrollregion=self.nav_canvas.bbox("all"))

    def _on_theme_selected(self, _event=None) -> None:
        name = self.theme_choice.get().strip()
        if name in PALETTES:
            self._set_theme(name, persist=True, rebuild=True)

    def _set_theme(self, name: str, persist: bool = True, rebuild: bool = True) -> None:
        if name not in PALETTES:
            return
        self.theme_name = name
        self.theme_choice.set(name)
        self._apply_palette_values(name)
        self._style()
        if persist:
            self.settings_store.save({"theme_name": name})
        if rebuild:
            self._rebuild_layout()

    def _rebuild_layout(self) -> None:
        section = self.active_section
        for child in self.root.winfo_children():
            child.destroy()
        self.nav_buttons = {}
        self._layout()
        self.active_section = section if section in NAV_ITEMS else "Přehled"
        self.select_section(self.active_section)
        self.refresh_devices()

    def _toggle_auto_theme(self) -> None:
        enabled = bool(self.auto_theme_var.get())
        self.settings_store.save({"auto_theme": "1" if enabled else "0"})
        if self._theme_cycle_after:
            try:
                self.root.after_cancel(self._theme_cycle_after)
            except tk.TclError:
                pass
            self._theme_cycle_after = None
        if enabled:
            self._schedule_theme_rotation()
        self.status.set("Automatická změna barev zapnuta." if enabled else "Automatická změna barev vypnuta.")

    def _schedule_theme_rotation(self) -> None:
        if self.auto_theme_var.get():
            self._theme_cycle_after = self.root.after(22000, self._rotate_theme)

    def _rotate_theme(self) -> None:
        self._theme_cycle_after = None
        if not self.auto_theme_var.get():
            return
        names = list(PALETTES)
        next_name = names[(names.index(self.theme_name) + 1) % len(names)]
        self._set_theme(next_name, persist=True, rebuild=True)
        self._schedule_theme_rotation()

    def _on_header_device_selected(self, _event=None) -> None:
        label = self.header_device_var.get()
        self.selected_device = self.header_device_map.get(label)
        if self.selected_device:
            self.status.set(f"Vybrané zařízení: {self.selected_device.serial} | {self.selected_device.mode} | {self.selected_device.state}")
            if hasattr(self, "tree") and self.tree.winfo_exists():
                for item in self.tree.get_children():
                    values = self.tree.item(item, "values")
                    if values and values[0] == self.selected_device.serial:
                        self.tree.selection_set(item)
                        self.tree.focus(item)
                        break

    def _selected_device_for(self, mode: str | None = None, require_ready: bool = True) -> Device | None:
        device = self.selected_device
        if not device and len(self.devices) == 1:
            device = self.devices[0]
            self.selected_device = device
        if not device:
            messagebox.showinfo("ACID FLASH", "Připoj a vyber cílové zařízení v horní liště.", parent=self.root)
            return None
        if mode and device.mode.casefold() != mode.casefold():
            messagebox.showinfo("ACID FLASH", f"Tato operace vyžaduje režim {mode}. Aktuální režim: {device.mode}.", parent=self.root)
            return None
        if require_ready and device.state.casefold() not in {"device", "connected"}:
            messagebox.showinfo("ACID FLASH", f"Zařízení není autorizované/připravené (stav: {device.state}).", parent=self.root)
            return None
        return device

    def clear_content(self):
        for child in self.content.winfo_children():
            child.destroy()

    def _section_heading(self, title: str, subtitle: str):
        tk.Label(self.content, text=title, bg=BG, fg=TEXT, font=("Segoe UI", 21, "bold")).pack(anchor="w", pady=(2, 4))
        tk.Label(self.content, text=subtitle, bg=BG, fg=MUTED, font=("Segoe UI", 10)).pack(anchor="w", pady=(0, 16))

    def _stat(self, parent, title, value, hint):
        frame = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground="#222b3b")
        frame.pack(side="left", fill="x", expand=True, padx=(0, 10))
        tk.Label(frame, text=title, bg=PANEL, fg=MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=14, pady=(12, 0))
        val = tk.Label(frame, text=value, bg=PANEL, fg=ACCENT, font=("Segoe UI", 17, "bold"))
        val.pack(anchor="w", padx=14, pady=2)
        tk.Label(frame, text=hint, bg=PANEL, fg=MUTED, font=("Segoe UI", 8)).pack(anchor="w", padx=14, pady=(0, 12))
        return val

    def _overview(self):
        self.clear_content()
        self._section_heading("Přehled připojení", "Rychlý přístup k připojeným telefonům a vzdáleným servisním operacím.")
        stats = tk.Frame(self.content, bg=BG)
        stats.pack(fill="x", pady=(0, 14))
        self.device_stat = self._stat(stats, "ZAŘÍZENÍ", str(len(self.devices)), "Aktuálně detekováno")
        self.adb_stat = self._stat(stats, "ADB", "Kontrola…", "Android Debug Bridge")
        self.fb_stat = self._stat(stats, "FASTBOOT", "Kontrola…", "Bootloader interface")

        conn = self._card(self.content, "Připojená zařízení", "Vyber zařízení pro načtení parametrů. Neautorizované a offline stavy jsou zobrazeny samostatně.")
        conn.pack(fill="both", expand=True, pady=(0, 12))
        cols = ("serial", "mode", "state", "details")
        self.tree = ttk.Treeview(conn, columns=cols, show="headings", height=6)
        for col, label, width in [("serial", "SÉRIOVÉ ČÍSLO", 180), ("mode", "REŽIM", 135),
                                  ("state", "STAV", 115), ("details", "PODROBNOSTI", 300)]:
            self.tree.heading(col, text=label)
            self.tree.column(col, width=width, anchor="w")
        self.tree.pack(fill="both", expand=True, padx=14, pady=12)
        self.tree.bind("<<TreeviewSelect>>", self._on_device_selected)
        row = tk.Frame(conn, bg=PANEL)
        row.pack(fill="x", padx=14, pady=(0, 12))
        self._button(row, "Načíst základní údaje", self.load_selected_info).pack(side="left")
        self._button(row, "VZDÁLENÉ OPERACE", lambda: self.select_section("Vzdálené operace"), True).pack(side="left", padx=8)
        self._button(row, "Bootloader / Root", lambda: self.select_section("Bootloader & Root")).pack(side="left", padx=8)

        self.info_card = self._card(self.content, "Informace o zařízení", "Vyber zařízení v tabulce a stiskni Načíst informace.")
        self.info_card.pack(fill="x")
        self.info_text = tk.Text(self.info_card, height=6, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                 relief="flat", font=("Consolas", 9), wrap="word")
        self.info_text.pack(fill="x", padx=14, pady=12)
        self.info_text.insert("1.0", "Zatím nebylo vybráno žádné zařízení.")
        self.info_text.configure(state="disabled")
        self.refresh_devices()

    def _on_device_selected(self, _event=None):
        if not hasattr(self, "tree"):
            return
        selection = self.tree.selection()
        if not selection:
            return
        serial = self.tree.item(selection[0], "values")[0]
        self.selected_device = next((d for d in self.devices if d.serial == serial), None)
        if self.selected_device:
            if hasattr(self, "header_device_var"):
                self.header_device_var.set(self._device_label(self.selected_device))
            self.status.set(f"Vybráno zařízení {serial} | {self.selected_device.mode} | {self.selected_device.state}")

    def load_selected_info(self):
        if not self.selected_device:
            messagebox.showinfo("ACID FLASH", "Nejdřív vyber zařízení v tabulce.")
            return
        info = self.service.device_info(self.selected_device)
        lines = [f"{key}: {value}" for key, value in info.items()]
        matches = self.device_database.identify(info)
        lines.extend(["", "DATABÁZE ZAŘÍZENÍ:"])
        if matches:
            lines.extend(f"{item.manufacturer} {item.model} | codename: {item.codename}" for item in matches)
            lines.append("Katalogový záznam není potvrzením kompatibility konkrétní ROM.")
        else:
            lines.append("V lokálním výběrovém katalogu nebyla nalezena přesná shoda.")
        self._set_text(self.info_text, "\n".join(lines))
        self.status.set(f"Informace načteny: {self.selected_device.serial}")

    def load_extended_selected_info(self):
        if not self.selected_device:
            messagebox.showinfo("ACID FLASH", "Nejdřív vyber zařízení v tabulce.")
            return
        if self.selected_device.mode == "Fastboot":
            messagebox.showinfo("ACID FLASH", "Rozšířená Android diagnostika vyžaduje režim ADB.")
            return
        try:
            report = self.service.extended_diagnostics(self.selected_device.serial)
            lines = ["ACID FLASH | ROZŠÍŘENÁ DIAGNOSTIKA", f"Zařízení: {self.selected_device.serial}", "=" * 68]
            lines.extend(f"{key}:\n{value}" for key, value in report.items())
            self._set_text(self.info_text, "\n\n".join(lines))
            self.status.set(f"Rozšířená diagnostika dokončena: {self.selected_device.serial}")
        except (OSError, RuntimeError, ValueError) as exc:
            messagebox.showerror("Diagnostika", str(exc))

    @staticmethod
    def _device_label(device: Device) -> str:
        return f"{device.serial}  •  {device.mode}  •  {device.state}"

    def refresh_devices(self):
        previous_serial = self.selected_device.serial if self.selected_device else ""
        devices, errors = self.service.scan()
        self.devices = devices
        self.selected_device = next((item for item in devices if item.serial == previous_serial), None)
        if self.selected_device is None and len(devices) == 1:
            self.selected_device = devices[0]
        if hasattr(self, "header_device_combo") and self.header_device_combo.winfo_exists():
            self.header_device_map = {self._device_label(item): item for item in devices}
            choices = list(self.header_device_map) or ["Žádné zařízení"]
            self.header_device_combo.configure(values=choices)
            if self.selected_device:
                self.header_device_var.set(self._device_label(self.selected_device))
            else:
                self.header_device_var.set(choices[0])
        dashboard_alive = bool(getattr(self, "tree", None) and self.tree.winfo_exists())
        if dashboard_alive:
            self.tree.delete(*self.tree.get_children())
            for device in devices:
                self.tree.insert("", "end", values=(device.serial, device.mode, device.state, device.details))
        versions = self.service.versions()
        if dashboard_alive and getattr(self, "device_stat", None) and self.device_stat.winfo_exists():
            self.device_stat.configure(text=str(len(devices)))
            self.adb_stat.configure(text="Dostupné" if versions["adb"] not in ("Nenalezeno", "Chyba") else "Chybí")
            self.fb_stat.configure(text="Dostupné" if versions["fastboot"] not in ("Nenalezeno", "Chyba") else "Chybí")
        msg = f"Nalezeno zařízení: {len(devices)} | ADB: {versions['adb']} | Fastboot: {versions['fastboot']}"
        if errors:
            msg += " | " + "; ".join(errors)
        self.status.set(msg)

    @staticmethod
    def _set_text(widget: tk.Text, value: str):
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", value)
        widget.configure(state="disabled")

    def _rom_page(self):
        self.clear_content()
        self._section_heading("Kontrola ROM balíčku", "Analyzuj ZIP / TAR / 7Z, OTA payload.bin nebo samostatný IMG soubor před dalšími kroky.")
        card = self._card(self.content, "Zdrojový soubor", "Inspekce čte pouze seznam souborů a metadata. Nic nerozbaluje ani nezapisuje do telefonu.")
        card.pack(fill="x", pady=(0, 12))
        row = tk.Frame(card, bg=PANEL)
        row.pack(fill="x", padx=14, pady=14)
        entry = tk.Entry(row, textvariable=self.rom_path, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                         relief="flat", font=("Segoe UI", 10))
        entry.pack(side="left", fill="x", expand=True, ipady=9, padx=(0, 8))
        self._button(row, "Vybrat soubor", self.pick_rom).pack(side="left")
        self._button(row, "Analyzovat", self.inspect_rom, True).pack(side="left", padx=(8, 0))

        target = self._card(self.content, "Kontrola cílového zařízení", "Porovnává pouze výslovná metadata nalezená v ROM. Nejde o záruku bezpečného flashování.")
        target.pack(fill="x", pady=(0, 12))
        target_row = tk.Frame(target, bg=PANEL)
        target_row.pack(fill="x", padx=14, pady=14)
        self.rom_device_target = tk.StringVar()
        self.rom_device_combo = ttk.Combobox(target_row, textvariable=self.rom_device_target,
                                             state="readonly", width=48)
        self.rom_device_combo.pack(side="left", padx=(0, 8))
        self._button(target_row, "Obnovit zařízení", self._refresh_rom_targets).pack(side="left")
        self._button(target_row, "Ověřit kompatibilitu", self.check_rom_compatibility, True).pack(side="left", padx=8)
        self._refresh_rom_targets()

        result = self._card(self.content, "Výsledek analýzy", "Nalezené payloady, obrazy oddílů a důležité instalační soubory.")
        result.pack(fill="both", expand=True)
        self.rom_result = tk.Text(result, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat",
                                  font=("Consolas", 9), wrap="none")
        self.rom_result.pack(fill="both", expand=True, padx=14, pady=12)
        self.rom_result.insert("1.0", "Vyber ROM soubor a spusť analýzu.")
        self.rom_result.configure(state="disabled")

    def pick_rom(self):
        path = filedialog.askopenfilename(title="Vybrat ROM nebo image soubor",
            filetypes=[("Android ROM", "*.zip *.7z *.tar *.gz *.tgz *.img *.bin"), ("Všechny soubory", "*.*")])
        if path:
            self.rom_path.set(path)

    def inspect_rom(self):
        source = self.rom_path.get().strip()
        if not source:
            messagebox.showinfo("ACID FLASH", "Nejdřív vyber soubor.")
            return
        try:
            report = self.rom_inspector.inspect(source)
            self.last_rom_report = report
            self._set_text(self.rom_result, self._format_rom_report(report))
            self.status.set(f"Analýza dokončena: {Path(source).name} | {report.file_type}")
        except (OSError, ValueError, zipfile.BadZipFile, tarfile.TarError) as exc:
            messagebox.showerror("Chyba analýzy", str(exc))

    @staticmethod
    def _format_rom_report(report: RomReport) -> str:
        lines = [f"Soubor: {Path(report.path).name}", f"Typ: {report.file_type}", f"Velikost: {report.size_text}",
                 f"Položky archivu: {len(report.entries)}", f"payload.bin: {'ANO' if report.payload_found else 'NE'}",
                 f"Obrazy oddílů: {len(report.partition_images)}", ""]
        if report.target_devices or report.target_products:
            lines.append("DEKLAROVANÉ CÍLOVÉ IDENTIFIKÁTORY:")
            if report.target_devices:
                lines.append("  Device: " + ", ".join(report.target_devices))
            if report.target_products:
                lines.append("  Product: " + ", ".join(report.target_products))
            lines.append("")
        if report.metadata:
            lines.append("METADATA ROM:")
            lines.extend(f"  {key}: {value}" for key, value in sorted(report.metadata.items()))
            lines.append("")
        if report.partition_images:
            lines.append("NALEZENÉ IMAGE SOUBORY:")
            lines.extend(f"  • {name}" for name in report.partition_images)
            lines.append("")
        if report.notes:
            lines.append("POZNÁMKY:")
            lines.extend(f"  • {note}" for note in report.notes)
            lines.append("")
        if report.entries:
            lines.append("OBSAH ARCHIVU:")
            lines.extend(f"  {size:>12} B  {name}" for name, size in report.entries[:500])
            if len(report.entries) > 500:
                lines.append(f"  … dalších {len(report.entries) - 500} položek")
        return "\n".join(lines)

    def _refresh_rom_targets(self):
        if not hasattr(self, "rom_device_combo"):
            return
        self.refresh_devices()
        values = [f"{device.serial}  [{device.mode} / {device.state}]" for device in self.devices]
        self.rom_device_combo.configure(values=values)
        if values:
            selected_index = next((i for i, d in enumerate(self.devices)
                                   if self.selected_device and d.serial == self.selected_device.serial), 0)
            self.rom_device_combo.current(selected_index)
        else:
            self.rom_device_target.set("")

    def check_rom_compatibility(self):
        source = self.rom_path.get().strip()
        if not source:
            messagebox.showinfo("ACID FLASH", "Nejdřív vyber ROM soubor.")
            return
        if (not self.last_rom_report
                or Path(self.last_rom_report.path) != Path(source).expanduser().resolve()):
            self.inspect_rom()
        if not self.last_rom_report:
            return
        selected = self.rom_device_target.get()
        if not selected:
            messagebox.showinfo("ACID FLASH", "Připoj a vyber zařízení, se kterým se má ROM porovnat.")
            return
        serial = selected.split("  [", 1)[0]
        device = next((item for item in self.devices if item.serial == serial), None)
        if not device:
            messagebox.showerror("ACID FLASH", "Zařízení už není dostupné. Obnov seznam zařízení.")
            return
        info = self.service.device_info(device)
        result = self.compatibility_analyzer.evaluate(self.last_rom_report, info)
        labels = {"match": "IDENTIFIKÁTORY ODPOVÍDAJÍ", "incompatible": "ROZPOR V IDENTIFIKÁTORECH",
                  "unknown": "NELZE OVĚŘIT"}
        content = (f"KONTROLA ROM / ZAŘÍZENÍ\nROM: {Path(self.last_rom_report.path).name}\n"
                   f"Zařízení: {device.serial}\nRežim: {device.mode}\n"
                   f"Výsledek: {labels.get(result.status, result.status)}\n{'=' * 68}\n"
                   f"{result.summary}\n\n" + "\n".join("• " + item for item in result.checks))
        self._set_text(self.rom_result, content + "\n\n" + self._format_rom_report(self.last_rom_report))
        self.status.set(f"Kontrola ROM dokončena: {result.status} | {device.serial}")

    def _payload_dumper_page(self):
        self.clear_content()
        self._section_heading(
            "Payload Dumper | OTA extrakce",
            "Analyzuje Android OTA payload a rekonstruuje oddíly z full i podporovaných delta OTA balíčků. Do telefonu nic nezapisuje.",
        )
        source_card = self._card(self.content, "1. Zdroj OTA", "Vyber payload.bin nebo OTA ZIP. U delta OTA navíc vyber složku s původními oddíly IMG ze stejné verze firmware.")
        source_card.pack(fill="x", pady=(0, 10))
        source_row = tk.Frame(source_card, bg=PANEL)
        source_row.pack(fill="x", padx=14, pady=14)
        tk.Entry(source_row, textvariable=self.payload_path, bg=PANEL2, fg=TEXT,
                 insertbackground=TEXT, relief="flat", font=("Segoe UI", 10)).pack(
                     side="left", fill="x", expand=True, ipady=9, padx=(0, 8))
        self._button(source_row, "Vybrat payload / OTA ZIP", self.pick_payload).pack(side="left")
        self._button(source_row, "Analyzovat OTA", self.inspect_payload, True).pack(side="left", padx=(8, 0))

        source_base_row = tk.Frame(source_card, bg=PANEL)
        source_base_row.pack(fill="x", padx=14, pady=(0, 14))
        tk.Label(source_base_row, text="PŮVODNÍ IMG (pro delta OTA)", bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 8, "bold")).pack(side="left", padx=(0, 10))
        tk.Entry(source_base_row, textvariable=self.payload_source_dir, bg=PANEL2, fg=TEXT,
                 insertbackground=TEXT, relief="flat", font=("Segoe UI", 9)).pack(
                     side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
        self._button(source_base_row, "Vybrat složku IMG", self.pick_payload_source_dir).pack(side="left")

        partitions_card = self._card(self.content, "2. Oddíly v OTA", "Extrahovatelnost je vypočtena z typu operací, zdrojových/cílových extentů a deklarovaných hashů.")
        partitions_card.pack(fill="both", expand=True, pady=(0, 10))
        columns = ("partition", "size", "operations", "status")
        self.payload_tree = ttk.Treeview(partitions_card, columns=columns, show="headings", height=7)
        for column, label, width in [
            ("partition", "ODDÍL", 180), ("size", "VELIKOST", 150),
            ("operations", "OPERACE", 110), ("status", "STAV", 260),
        ]:
            self.payload_tree.heading(column, text=label)
            self.payload_tree.column(column, width=width, anchor="w")
        self.payload_tree.pack(fill="both", expand=True, padx=14, pady=(12, 8))
        action_row = tk.Frame(partitions_card, bg=PANEL)
        action_row.pack(fill="x", padx=14, pady=(0, 14))
        self._button(action_row, "Extrahovat vybraný oddíl IMG", self.extract_selected_payload_partition, True).pack(side="left")

        result_card = self._card(self.content, "3. Diagnostika payloadu", "Podpis výrobce OTA se neověřuje. Po extrakci se kontroluje SHA-256 oddílu, pokud ji manifest obsahuje.")
        result_card.pack(fill="both", expand=True)
        self.payload_result = tk.Text(result_card, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                      relief="flat", font=("Consolas", 9), wrap="word", height=8)
        self.payload_result.pack(fill="both", expand=True, padx=14, pady=12)
        self.payload_result.insert("1.0", "Vyber payload.bin a spusť analýzu.")
        self.payload_result.configure(state="disabled")

    def pick_payload(self):
        path = filedialog.askopenfilename(
            title="Vybrat Android OTA ZIP nebo payload.bin",
            filetypes=[("Android OTA ZIP", "*.zip"), ("payload.bin", "payload.bin"), ("BIN soubory", "*.bin"), ("Všechny soubory", "*.*")],
        )
        if path:
            self.payload_path.set(path)
            self.payload_report = None

    def pick_payload_source_dir(self):
        path = filedialog.askdirectory(title="Vybrat složku s původními IMG oddílů")
        if path:
            self.payload_source_dir.set(path)
            self.payload_report = None
            self.status.set("Složka původních IMG nastavena. Znovu analyzuj OTA.")

    def _payload_source_map(self) -> dict[str, Path]:
        root_value = self.payload_source_dir.get().strip()
        if not root_value:
            return {}
        root = Path(root_value).expanduser()
        if not root.is_dir():
            raise FileNotFoundError(f"Složka původních IMG neexistuje: {root}")
        found: dict[str, Path] = {}
        for item in root.iterdir():
            if item.is_file() and item.suffix.casefold() in {".img", ".bin"}:
                found.setdefault(item.stem.casefold(), item.resolve())
        return found

    @staticmethod
    def _human_bytes(value: int) -> str:
        size = float(value)
        for unit in ("B", "KB", "MB", "GB", "TB"):
            if size < 1024 or unit == "TB":
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} TB"

    def inspect_payload(self):
        source = self.payload_path.get().strip()
        if not source:
            messagebox.showinfo("ACID FLASH", "Nejdřív vyber payload.bin.")
            return
        try:
            source_images = self._payload_source_map()
            report = self.payload_dumper.inspect(source, source_images=source_images)
            self.payload_report = report
            for item in self.payload_tree.get_children():
                self.payload_tree.delete(item)
            for partition in report.partitions:
                state = "PŘIPRAVENO K EXTRAKCI" if partition.extractable else "NELZE EXTRAHOVAT"
                self.payload_tree.insert("", "end", iid=partition.name,
                    values=(partition.name, self._human_bytes(partition.size_bytes),
                            len(partition.operations), state))
            lines = [
                f"Soubor: {Path(report.path).name}",
                f"Velikost: {self._human_bytes(report.file_size)}",
                f"Payload major/minor: {report.major_version}/{report.minor_version}",
                f"Block size: {report.block_size} B",
                f"Metadata signature size: {report.metadata_signature_size} B",
                f"Data offset: {report.data_offset:,} B",
                f"Oddíly: {len(report.partitions)} | extrahovatelné: {report.extractable_count}",
                f"Původní IMG: {len(source_images)} souborů",
                "",
                "DETAILY ODDÍLŮ:",
            ]
            for partition in report.partitions:
                lines.append(f"• {partition.name}: {self._human_bytes(partition.size_bytes)} | {len(partition.operations)} operací")
                if partition.reason:
                    lines.append(f"    Důvod: {partition.reason}")
                kinds = sorted({operation.name for operation in partition.operations})
                lines.append("    Operace: " + (", ".join(kinds) if kinds else "žádné"))
            if report.warnings:
                lines.extend(["", "UPOZORNĚNÍ:"])
                lines.extend("• " + item for item in report.warnings)
            self._set_text(self.payload_result, "\n".join(lines))
            self.status.set(f"OTA analyzováno: {report.extractable_count}/{len(report.partitions)} oddílů lze rekonstruovat.")
        except (OSError, PayloadError, ValueError) as exc:
            self.payload_report = None
            messagebox.showerror("Analýza OTA payloadu", str(exc))

    def extract_selected_payload_partition(self):
        if not self.payload_report:
            messagebox.showinfo("ACID FLASH", "Nejdřív analyzuj payload.bin.")
            return
        selection = self.payload_tree.selection()
        if not selection:
            messagebox.showinfo("ACID FLASH", "Vyber oddíl v seznamu.")
            return
        partition_name = selection[0]
        partition = next((item for item in self.payload_report.partitions if item.name == partition_name), None)
        if partition is None or not partition.extractable:
            messagebox.showwarning("ACID FLASH", partition.reason if partition else "Oddíl nebyl nalezen.")
            return
        output_dir = filedialog.askdirectory(title="Vybrat složku pro IMG výstup")
        if not output_dir:
            return
        output_path = Path(output_dir) / f"{partition_name}.img"
        overwrite = False
        if output_path.exists():
            overwrite = messagebox.askyesno("Přepsat existující soubor?", f"Soubor již existuje:\n{output_path}\n\nPřepsat ho až po úspěšné extrakci?")
            if not overwrite:
                return
        try:
            self.status.set(f"Extrahuji {partition_name}.img…")
            self.root.update_idletasks()
            result = self.payload_dumper.extract_partition(
                self.payload_path.get().strip(), partition_name, output_dir, overwrite=overwrite,
                source_images=self._payload_source_map(),
            )
            messagebox.showinfo("ACID FLASH", f"Oddíl byl extrahován a ověřen:\n{result}")
            self.status.set(f"Extrakce dokončena: {result.name}")
        except (OSError, PayloadError, ValueError) as exc:
            messagebox.showerror("Extrakce oddílu", str(exc))
            self.status.set("Extrakce se nezdařila. Zdroj payload.bin zůstal zachován.")

    def _img_analyzer_page(self):
        self.clear_content()
        self._section_heading(
            "IMG Analyzer | kontrola a převod",
            "Rozpozná běžné Android image hlavičky a kontroluje Sparse strukturu. Převod vytváří samostatný RAW soubor v počítači, do telefonu nic nezapisuje.",
        )
        source_card = self._card(self.content, "Zdrojový IMG / BIN", "Název souboru není důkaz typu oddílu. Analyzer kontroluje skutečný obsah hlavičky.")
        source_card.pack(fill="x", pady=(0, 12))
        row = tk.Frame(source_card, bg=PANEL)
        row.pack(fill="x", padx=14, pady=14)
        tk.Entry(row, textvariable=self.img_analysis_path, bg=PANEL2, fg=TEXT,
                 insertbackground=TEXT, relief="flat", font=("Segoe UI", 10)).pack(
                     side="left", fill="x", expand=True, ipady=9, padx=(0, 8))
        self._button(row, "Vybrat IMG", self.pick_img_for_analysis).pack(side="left")
        self._button(row, "Analyzovat", self.inspect_img, True).pack(side="left", padx=(8, 0))
        self._button(row, "Převést Sparse → RAW", self.convert_sparse_img).pack(side="left", padx=(8, 0))
        result_card = self._card(self.content, "Výsledek", "Podpora: Android boot image, AVB vbmeta, Android sparse, ext filesystem, EROFS, DTB a komprimované streamy.")
        result_card.pack(fill="both", expand=True)
        self.img_analysis_result = tk.Text(result_card, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                           relief="flat", font=("Consolas", 10), wrap="word")
        self.img_analysis_result.pack(fill="both", expand=True, padx=14, pady=12)
        self.img_analysis_result.insert("1.0", "Vyber IMG nebo BIN soubor a spusť analýzu.")
        self.img_analysis_result.configure(state="disabled")

    def pick_img_for_analysis(self):
        path = filedialog.askopenfilename(
            title="Vybrat Android IMG", filetypes=[("Android images", "*.img *.bin"), ("Všechny soubory", "*.*")]
        )
        if path:
            self.img_analysis_path.set(path)

    def inspect_img(self):
        source = self.img_analysis_path.get().strip()
        if not source:
            messagebox.showinfo("ACID FLASH", "Nejdřív vyber IMG soubor.")
            return
        try:
            report = self.image_analyzer.inspect(source)
            lines = [
                f"Soubor: {Path(report.path).name}",
                f"Rozpoznaný formát: {report.detected_format}",
                f"Velikost souboru: {self._human_bytes(report.file_size)}",
                f"Logická velikost: {self._human_bytes(report.logical_size)}",
                "",
                "DETAILY:",
                *["• " + item for item in report.details],
            ]
            if report.warnings:
                lines.extend(["", "UPOZORNĚNÍ:"])
                lines.extend("• " + item for item in report.warnings)
            self._set_text(self.img_analysis_result, "\n".join(lines))
            self.status.set(f"IMG analyzováno: {Path(source).name} | {report.detected_format}")
        except (OSError, ImageAnalysisError, ValueError) as exc:
            messagebox.showerror("Analýza IMG", str(exc))

    def convert_sparse_img(self):
        source = self.img_analysis_path.get().strip()
        if not source:
            messagebox.showinfo("ACID FLASH", "Nejdřív vyber Sparse IMG.")
            return
        output_dir = filedialog.askdirectory(title="Vybrat složku pro RAW IMG výstup")
        if not output_dir:
            return
        expected = Path(output_dir) / f"{Path(source).stem}.raw.img"
        overwrite = False
        if expected.exists():
            overwrite = messagebox.askyesno(
                "Přepsat existující soubor?",
                f"Výstup již existuje:\n{expected}\n\nPřepsat ho až po úspěšné konverzi?",
            )
            if not overwrite:
                return
        try:
            self.status.set("Převádím Android Sparse IMG na RAW…")
            self.root.update_idletasks()
            report = self.sparse_converter.convert(source, output_dir, overwrite=overwrite)
            current = self.img_analysis_result.get("1.0", "end").strip()
            details = (
                f"\n\nKONVERZE SPARSE → RAW\nVýstup: {report.destination}\n"
                f"Velikost: {self._human_bytes(report.logical_size)}\n"
                f"CRC32: {report.crc32}\nSHA-256: {report.sha256}"
            )
            self._set_text(self.img_analysis_result, current + details)
            self.status.set(f"Sparse IMG převeden: {Path(report.destination).name}")
            messagebox.showinfo("ACID FLASH", f"RAW IMG byl vytvořen a kontrolní součty ověřeny:\n{report.destination}")
        except (OSError, SparseConversionError, ValueError) as exc:
            messagebox.showerror("Konverze Sparse IMG", str(exc))
            self.status.set("Konverze Sparse IMG se nezdařila; zdrojový soubor zůstal zachován.")

    def _device_database_page(self):
        self.clear_content()
        self._section_heading(
            "Databáze Android zařízení",
            "Lokální výběrový katalog modelů a codename. Záznam v databázi není potvrzením kompatibility ROM ani přesné hardwarové varianty.",
        )
        search_card = self._card(self.content, "Vyhledávání", "Hledej podle výrobce, názvu zařízení, aliasu nebo codename.")
        search_card.pack(fill="x", pady=(0, 12))
        search_row = tk.Frame(search_card, bg=PANEL)
        search_row.pack(fill="x", padx=14, pady=14)
        entry = tk.Entry(search_row, textvariable=self.db_search_var, bg=PANEL2, fg=TEXT,
                         insertbackground=TEXT, relief="flat", font=("Segoe UI", 10))
        entry.pack(side="left", fill="x", expand=True, ipady=9, padx=(0, 8))
        entry.bind("<Return>", lambda _event: self.search_device_database())
        self._button(search_row, "Vyhledat", self.search_device_database, True).pack(side="left")
        self._button(search_row, "Zobrazit vše", lambda: (self.db_search_var.set(""), self.search_device_database())).pack(side="left", padx=8)

        results_card = self._card(self.content, "Výsledky katalogu", f"Počet záznamů v této verzi: {len(self.device_database.records)}")
        results_card.pack(fill="both", expand=True, pady=(0, 12))
        columns = ("manufacturer", "model", "codename")
        self.db_tree = ttk.Treeview(results_card, columns=columns, show="headings", height=11)
        for column, label, width in (("manufacturer", "VÝROBCE", 150), ("model", "MODEL", 350), ("codename", "CODENAME", 180)):
            self.db_tree.heading(column, text=label)
            self.db_tree.column(column, width=width, anchor="w")
        self.db_tree.pack(fill="both", expand=True, padx=14, pady=12)
        self.db_tree.bind("<<TreeviewSelect>>", self._on_database_record_selected)

        detail_card = self._card(self.content, "Detail záznamu", "Vyber položku pro zobrazení aliasů a původu záznamu.")
        detail_card.pack(fill="x")
        self.db_detail = tk.Text(detail_card, height=5, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                 relief="flat", font=("Consolas", 9), wrap="word")
        self.db_detail.pack(fill="x", padx=14, pady=12)
        self.db_detail.insert("1.0", "Katalog je výběrový, nikoli úplný seznam všech zařízení Android.")
        self.db_detail.configure(state="disabled")
        self.search_device_database()

    def search_device_database(self):
        if not hasattr(self, "db_tree") or not self.db_tree.winfo_exists():
            return
        self.db_tree.delete(*self.db_tree.get_children())
        self.db_visible_records = self.device_database.search(self.db_search_var.get())
        for index, record in enumerate(self.db_visible_records):
            self.db_tree.insert("", "end", iid=str(index),
                                values=(record.manufacturer, record.model, record.codename))
        self.status.set(f"Databáze zařízení: nalezeno {len(self.db_visible_records)} záznamů.")

    def _on_database_record_selected(self, _event=None):
        if not hasattr(self, "db_tree"):
            return
        selection = self.db_tree.selection()
        if not selection:
            return
        try:
            record = self.db_visible_records[int(selection[0])]
        except (ValueError, IndexError):
            return
        lines = [
            f"Výrobce: {record.manufacturer}",
            f"Model: {record.model}",
            f"Codename: {record.codename}",
            "Alias: " + (", ".join(record.aliases) if record.aliases else "neuvedeno"),
            f"Zdroj: {record.source}",
            f"Poznámka: {record.catalogue_note}",
            f"Odkaz: {record.source_url}",
            "Katalogový záznam neznamená kompatibilitu libovolné ROM ani každé regionální varianty.",
        ]
        self._set_text(self.db_detail, "\n".join(lines))

    def _flash_engine_page(self):
        self.clear_content()
        self._section_heading(
            "Flash Engine | expertní Fastboot",
            "Zápis IMG/BIN do oddílů, vlastní názvy oddílů, opakovaná kontrola zařízení a SHA-256. Flash se spustí až po výslovném potvrzení.",
        )

        image_card = self._card(self.content, "1. Obraz oddílu", "Vyber samostatný obraz .img/.bin/.mbn/.elf/.sin/.fls. ROM ZIP a OTA payload.bin nejprve zpracuj ve Firmware/Payload nástrojích.")
        image_card.pack(fill="x", pady=(0, 10))
        image_row = tk.Frame(image_card, bg=PANEL)
        image_row.pack(fill="x", padx=14, pady=14)
        tk.Entry(image_row, textvariable=self.flash_image_path, bg=PANEL2, fg=TEXT,
                 insertbackground=TEXT, relief="flat", font=("Segoe UI", 10)).pack(
                     side="left", fill="x", expand=True, ipady=9, padx=(0, 8))
        self._button(image_row, "Vybrat obraz", self.pick_flash_image).pack(side="left")

        target_card = self._card(self.content, "2. Cílové zařízení a oddíl", "Rozbalovací seznam obsahuje běžné oddíly; můžeš také ručně zadat vlastní název. U A/B oddílů vyber slot.")
        target_card.pack(fill="x", pady=(0, 10))
        target_row = tk.Frame(target_card, bg=PANEL)
        target_row.pack(fill="x", padx=14, pady=(14, 8))
        tk.Label(target_row, text="ZAŘÍZENÍ", bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 8, "bold")).pack(side="left", padx=(0, 8))
        self.flash_device_target = tk.StringVar()
        self.flash_device_combo = ttk.Combobox(target_row, textvariable=self.flash_device_target,
                                               state="readonly", width=37)
        self.flash_device_combo.pack(side="left", padx=(0, 8))
        self._button(target_row, "Obnovit", self._refresh_flash_targets).pack(side="left")

        partition_row = tk.Frame(target_card, bg=PANEL)
        partition_row.pack(fill="x", padx=14, pady=(4, 14))
        tk.Label(partition_row, text="ODDÍL", bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 8, "bold")).pack(side="left", padx=(0, 8))
        self.flash_partition = tk.StringVar(value="boot")
        self.flash_partition_combo = ttk.Combobox(
            partition_row, textvariable=self.flash_partition, state="normal", width=22,
            values=sorted(ALLOWED_PARTITIONS),
        )
        self.flash_partition_combo.pack(side="left", padx=(0, 16))
        tk.Label(partition_row, text="SLOT", bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 8, "bold")).pack(side="left", padx=(0, 8))
        self.flash_slot = tk.StringVar(value="")
        self.flash_slot_combo = ttk.Combobox(
            partition_row, textvariable=self.flash_slot, state="readonly", width=8,
            values=("", "a", "b"),
        )
        self.flash_slot_combo.pack(side="left", padx=(0, 14))
        self.flash_partition_combo.bind("<<ComboboxSelected>>", self._on_flash_partition_changed)
        self._button(partition_row, "Ověřit a připravit plán", self.prepare_flash_preview, True).pack(side="left", padx=(0, 8))
        self._button(partition_row, "Přidat tento obraz do fronty", self.add_current_flash_to_queue).pack(side="left")

        batch_card = self._card(
            self.content,
            "3. Fastboot Flash Queue | více obrazů v jedné sekvenci",
            "Připrav několik samostatných obrazů a zapiš je postupně do jednoho zařízení. Všechny kroky se předem ověří; před každým zápisem se znovu zkontroluje zařízení, režim, bootloader, kapacita a SHA-256. Fronta sama nepřepíná Fastboot/FastbootD, nemění aktivní slot a nemaže data.",
        )
        batch_card.pack(fill="x", pady=(0, 10))
        self.flash_batch_tree = ttk.Treeview(
            batch_card, columns=("partition", "slot", "image", "size"),
            show="headings", selectmode="extended", height=5,
        )
        for column, heading, width in (
            ("partition", "ODDÍL", 130), ("slot", "SLOT", 60),
            ("image", "SOUBOR OBRAZU", 430), ("size", "VELIKOST", 110),
        ):
            self.flash_batch_tree.heading(column, text=heading)
            self.flash_batch_tree.column(column, width=width, anchor="w" if column == "image" else "center")
        self.flash_batch_tree.pack(fill="x", padx=14, pady=(12, 6))
        batch_controls = tk.Frame(batch_card, bg=PANEL)
        batch_controls.pack(fill="x", padx=14, pady=(0, 10))
        self._button(batch_controls, "Odebrat vybrané", self.remove_flash_batch_items).pack(side="left", padx=(0, 6))
        self._button(batch_controls, "Vymazat frontu", self.clear_flash_batch).pack(side="left", padx=(0, 6))
        self.flash_batch_prepare_button = self._button(batch_controls, "Zkontrolovat celou frontu", self.prepare_flash_batch_preview, True)
        self.flash_batch_prepare_button.pack(side="left", padx=(8, 6))
        self.flash_batch_execute_button = self._button(batch_controls, "SPUSTIT FLASH FRONTU", self.execute_flash_batch, True)
        self.flash_batch_execute_button.configure(state="disabled")
        self.flash_batch_execute_button.pack(side="left")
        self.flash_batch_result = tk.Text(
            batch_card, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat",
            font=("Consolas", 8), wrap="word", height=9,
        )
        self.flash_batch_result.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        self.flash_batch_result.insert(
            "1.0",
            "Fronta je prázdná.\n\n"
            "1. Vyber obraz v části 1.\n"
            "2. Zvol cílový oddíl a případný A/B slot.\n"
            "3. Klikni na Přidat tento obraz do fronty.\n"
            "4. Opakuj pro další obrazy a potom zkontroluj celou frontu.\n\n"
            "Sekvence se zastaví při první chybě. Již zapsané oddíly nelze automaticky vrátit zpět.",
        )
        self.flash_batch_result.configure(state="disabled")
        self._render_flash_batch_queue()

        boot_card = self._card(self.content, "4. Bootloader a A/B sloty", "Oficiální Fastboot ovládání. Odemčení/zamčení může vymazat data; telefon vyžaduje potvrzení na obrazovce a OEM může operaci odmítnout.")
        boot_card.pack(fill="x", pady=(0, 10))
        boot_row = tk.Frame(boot_card, bg=PANEL)
        boot_row.pack(fill="x", padx=14, pady=12)
        for label, action in (("Odemknout bootloader", "unlock"), ("Zamknout bootloader", "lock"),
                              ("Legacy OEM unlock", "legacy-unlock"), ("Legacy OEM lock", "legacy-lock"),
                              ("Aktivovat slot A", "set-active-a"), ("Aktivovat slot B", "set-active-b")):
            self._button(boot_row, label, lambda selected_action=action: self.run_fastboot_control(selected_action)).pack(side="left", padx=(0, 6))
        reboot_row = tk.Frame(boot_card, bg=PANEL)
        reboot_row.pack(fill="x", padx=14, pady=(0, 12))
        for label, action in (("Restart systém", "reboot-system"), ("Bootloader", "reboot-bootloader"),
                              ("Recovery", "reboot-recovery"), ("FastbootD", "reboot-fastbootd")):
            self._button(reboot_row, label, lambda selected_action=action: self.run_fastboot_control(selected_action)).pack(side="left", padx=(0, 6))

        custom_ops = self._card(self.content, "5. Expertní Fastboot operace", "Dočasné spuštění obrazu, erase a format vlastního oddílu. Výrobce může vyžadovat FastbootD. Operace jsou destruktivní a zobrazí samostatné potvrzení.")
        custom_ops.pack(fill="x", pady=(0, 10))
        boot_image_row = tk.Frame(custom_ops, bg=PANEL)
        boot_image_row.pack(fill="x", padx=14, pady=(12, 6))
        self.fastboot_boot_image_var = tk.StringVar()
        tk.Entry(boot_image_row, textvariable=self.fastboot_boot_image_var, bg=PANEL2, fg=TEXT,
                 insertbackground=TEXT, relief="flat", font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
        self._button(boot_image_row, "Vybrat boot image…", self.pick_fastboot_boot_image).pack(side="left", padx=(0, 8))
        self._button(boot_image_row, "BOOT (dočasně)", self.run_fastboot_boot_image, True).pack(side="left")
        partition_action_row = tk.Frame(custom_ops, bg=PANEL)
        partition_action_row.pack(fill="x", padx=14, pady=(6, 12))
        tk.Label(partition_action_row, text="Oddíl", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 6))
        self.fastboot_admin_partition = tk.StringVar(value="cache")
        tk.Entry(partition_action_row, textvariable=self.fastboot_admin_partition, width=20, bg=PANEL2, fg=TEXT,
                 insertbackground=TEXT, relief="flat").pack(side="left", ipady=7, padx=(0, 12))
        tk.Label(partition_action_row, text="FS", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 6))
        self.fastboot_admin_filesystem = tk.StringVar(value="ext4")
        ttk.Entry(partition_action_row, textvariable=self.fastboot_admin_filesystem, width=10).pack(side="left", ipady=5, padx=(0, 10))
        self._button(partition_action_row, "ERASE oddíl", lambda: self.run_fastboot_partition_action("erase")).pack(side="left", padx=(0, 8))
        self._button(partition_action_row, "FORMAT oddíl", lambda: self.run_fastboot_partition_action("format")).pack(side="left")

        result_card = self._card(self.content, "6. Výsledek předletové kontroly", "Při chybějících nebo nejednoznačných údajích se plán nevytvoří.")
        result_card.pack(fill="both", expand=True)
        self.flash_result = tk.Text(result_card, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                    relief="flat", font=("Consolas", 9), wrap="word", height=14)
        self.flash_result.pack(fill="both", expand=True, padx=14, pady=12)
        self.flash_result.insert("1.0", "Vyber IMG, připoj telefon ve Fastboot a zvol cílový oddíl.\n\n"
                                 "Bez potvrzené informace o odemčeném bootloaderu, režimu a velikosti oddílu se příkaz nevygeneruje.")
        self.flash_result.configure(state="disabled")
        bottom = tk.Frame(result_card, bg=PANEL)
        bottom.pack(fill="x", padx=14, pady=(0, 12))
        self.flash_copy_button = self._button(bottom, "Kopírovat příkaz", self.copy_flash_command)
        self.flash_copy_button.configure(state="disabled")
        self.flash_copy_button.pack(side="left")
        self.flash_execute_button = self._button(bottom, "SPUSTIT FLASH", self.execute_flash_plan, True)
        self.flash_execute_button.configure(state="disabled")
        self.flash_execute_button.pack(side="left", padx=(10, 0))
        tk.Label(bottom, text="Před zápisem se znovu ověří serial, režim, bootloader, velikost oddílu a SHA-256.",
                 bg=PANEL, fg=MUTED, font=("Segoe UI", 8)).pack(side="left", padx=12)
        self._refresh_flash_targets()

    def _render_flash_batch_queue(self):
        tree = getattr(self, "flash_batch_tree", None)
        if tree is None or not tree.winfo_exists():
            return
        tree.delete(*tree.get_children())
        for index, entry in enumerate(self.flash_batch_items):
            try:
                path = Path(entry.image_path)
                size = path.stat().st_size if path.is_file() else 0
                display_size = f"{size:,} B" if size else "nedostupný"
                filename = path.name
            except OSError:
                display_size, filename = "nedostupný", entry.image_path
            slot = entry.slot or "—"
            tree.insert("", "end", iid=str(index), values=(entry.partition, slot, filename, display_size))
        self.last_flash_batch_plan = None
        if hasattr(self, "flash_batch_execute_button") and self.flash_batch_execute_button.winfo_exists():
            self.flash_batch_execute_button.configure(state="disabled")

    def add_current_flash_to_queue(self):
        image_path = self.flash_image_path.get().strip()
        partition = self.flash_partition.get().strip()
        slot = self.flash_slot.get().strip() or None
        if not image_path or not Path(image_path).is_file():
            messagebox.showinfo("ACID FLASH", "Nejdřív vyber existující obraz oddílu.")
            return
        if not partition:
            messagebox.showinfo("ACID FLASH", "Zadej cílový oddíl.")
            return
        if len(self.flash_batch_items) >= self.flash_batch_manager.MAX_STEPS:
            messagebox.showwarning("ACID FLASH", f"Fronta může obsahovat nejvýše {self.flash_batch_manager.MAX_STEPS} kroků.")
            return
        self.flash_batch_items.append(FlashQueueEntry(image_path=image_path, partition=partition, slot=slot))
        self._render_flash_batch_queue()
        self.status.set(f"Flash Queue: přidán {partition}{'_' + slot if slot else ''}.")

    def remove_flash_batch_items(self):
        tree = getattr(self, "flash_batch_tree", None)
        if tree is None or not tree.winfo_exists():
            return
        selected = sorted((int(value) for value in tree.selection()), reverse=True)
        if not selected:
            return
        for index in selected:
            if 0 <= index < len(self.flash_batch_items):
                del self.flash_batch_items[index]
        self._render_flash_batch_queue()
        self.status.set("Flash Queue: vybrané kroky odebrány.")

    def clear_flash_batch(self):
        if not self.flash_batch_items:
            return
        if not messagebox.askyesno("Vymazat Fastboot frontu", "Odebrat všechny obrazy z připravené fronty? Zařízení se nezmění."):
            return
        self.flash_batch_items.clear()
        self._render_flash_batch_queue()
        self.status.set("Flash Queue: fronta vymazána.")

    def _prepare_flash_batch_plan(self, serial: str, entries: tuple[FlashQueueEntry, ...]) -> FlashBatchPlan:
        partition_sizes: dict[str, int | None] = {}
        modes: set[str] = set()
        unlock_states: set[str] = set()
        for entry in entries:
            base = entry.partition.strip()
            slot = (entry.slot or "").strip().lower()
            target = base if base.lower().endswith(("_a", "_b")) else f"{base}_{slot}" if slot else base
            preflight = self.service.fastboot_preflight(serial, target)
            mode = str(preflight.get("mode", "unknown"))
            unlocked = str(preflight.get("unlocked", "unknown")).strip().lower()
            modes.add(mode)
            unlock_states.add(unlocked)
            size = preflight.get("partition_size")
            partition_sizes[target] = size if isinstance(size, int) else None
        if len(modes) != 1:
            raise RuntimeError("Fastboot režim se během předběžné kontroly změnil. Obnov stav zařízení a kontrolu opakuj.")
        if len(unlock_states) != 1:
            raise RuntimeError("Stav odemčení bootloaderu nebyl během kontroly konzistentní.")
        mode = next(iter(modes))
        unlocked = next(iter(unlock_states))
        return self.flash_batch_manager.prepare(
            fastboot_path=self.service.fastboot,
            serial=serial,
            device_mode=mode,
            unlocked=unlocked,
            entries=entries,
            partition_sizes=partition_sizes,
        )

    def prepare_flash_batch_preview(self):
        serial = self._selected_fastboot_serial()
        entries = tuple(self.flash_batch_items)
        if not serial:
            messagebox.showinfo("ACID FLASH", "Vyber připojené Fastboot zařízení.")
            return
        if not entries:
            messagebox.showinfo("ACID FLASH", "Fronta je prázdná. Přidej alespoň jeden obraz.")
            return
        self.last_flash_batch_plan = None
        self.flash_batch_execute_button.configure(state="disabled")
        self.flash_batch_prepare_button.configure(state="disabled")
        self._set_text(self.flash_batch_result, "Probíhá předběžná kontrola všech obrazů a cílových oddílů…")
        self._start_background_task(
            f"Fastboot flash queue preflight ({serial})",
            lambda: self._prepare_flash_batch_plan(serial, entries),
            self._flash_batch_prepared,
        )

    def _flash_batch_prepared(self, plan, error):
        self.flash_batch_prepare_button.configure(state="normal")
        if error:
            self.last_flash_batch_plan = None
            self.flash_batch_execute_button.configure(state="disabled")
            self._set_text(self.flash_batch_result, f"PŘEDBĚŽNÁ KONTROLA FRONTY SELHALA\n\n{error}")
            self.status.set("Fastboot Flash Queue: kontrola selhala.")
            return
        self.last_flash_batch_plan = plan
        lines = [
            "ACID FLASH | FASTBOOT FLASH QUEUE PREFLIGHT",
            "=" * 72,
            f"Zařízení: {plan.serial}",
            f"Režim: {plan.device_mode}",
            f"Počet kroků: {len(plan.entries)}",
            f"Celkem dat k zápisu: {plan.total_bytes:,} B",
            "",
            "KONTROLY:",
        ]
        lines.extend("[OK] " + item for item in plan.checks)
        if plan.warnings:
            lines += ["", "DŮLEŽITÁ UPOZORNĚNÍ:"]
            lines.extend("[!] " + item for item in plan.warnings)
        if plan.errors:
            lines += ["", "BLOKUJÍCÍ PROBLÉMY:"]
            lines.extend("[STOP] " + item for item in plan.errors)
        if plan.plans:
            lines += ["", "PLÁNOVANÉ ZÁPISY:"]
            for index, item in enumerate(plan.plans, start=1):
                lines += [
                    f"{index}. {item.partition} ← {Path(item.image_path).name}",
                    f"   {item.image_size:,} B | SHA-256 {item.image_sha256}",
                    f"   {item.command_preview}",
                ]
        lines += ["", "Úspěšný Fastboot zápis není potvrzením funkčního bootu. Ověř kompatibilitu obrazu s přesným modelem a firmwarem."]
        self._set_text(self.flash_batch_result, "\n".join(lines))
        self.flash_batch_execute_button.configure(state="normal" if plan.ready else "disabled")
        self.status.set(f"Fastboot Flash Queue: {'fronta připravena' if plan.ready else 'kontrola frontu zablokovala'} | {plan.serial}")

    def execute_flash_batch(self):
        plan = self.last_flash_batch_plan
        if plan is None or not plan.ready:
            return
        partitions = ", ".join(plan.partitions)
        warning = (
            f"Zařízení: {plan.serial}\nRežim: {plan.device_mode}\n\n"
            f"Zapsat {len(plan.plans)} oddílů v pořadí:\n{partitions}\n\n"
            "Tato operace mění firmware a může zařízení znebootovat. Předchozí kroky nelze vrátit automaticky. "
            "Fronta se zastaví při první chybě. Sama nemaže uživatelská data, nemění aktivní slot ani nepřepíná režimy.\n\n"
            "Pokračovat se zápisem všech kroků?"
        )
        if not messagebox.askyesno("Potvrdit Fastboot Flash Queue", warning, icon="warning"):
            return
        self.flash_batch_execute_button.configure(state="disabled")
        self.flash_batch_prepare_button.configure(state="disabled")
        self._set_text(self.flash_batch_result, "Zápis fronty probíhá. Neodpojuj USB kabel ani nevypínej zařízení…")
        self._start_background_task(
            f"Fastboot flash queue ({plan.serial})",
            lambda: self.flash_batch_manager.execute(plan, confirmed=True, step_timeout=1800),
            self._flash_batch_completed,
        )

    def _flash_batch_completed(self, report: FlashBatchExecutionReport | None, error: str | None):
        self.flash_batch_prepare_button.configure(state="normal")
        if error:
            self.flash_batch_execute_button.configure(state="normal" if self.last_flash_batch_plan and self.last_flash_batch_plan.ready else "disabled")
            self._set_text(self.flash_batch_result, f"FLASH FRONTY SELHAL\n\n{error}\n\nZkontroluj zařízení a jeho aktuální Fastboot režim.")
            self.status.set("Fastboot Flash Queue: operace selhala.")
            messagebox.showerror("ACID FLASH – Fastboot Flash Queue", error)
            return
        lines = [
            "FLASH FRONTY DOKONČEN" if report.success else "FLASH FRONTY ČÁSTEČNĚ DOKONČEN / ZASTAVEN",
            "=" * 72,
            f"Zařízení: {report.serial}",
            f"Úspěšně zapsáno: {report.completed_count}",
        ]
        for item in report.completed:
            lines += [f"[OK] Krok {item.index}: {item.partition} | {Path(item.image_path).name}"]
            if item.result:
                lines.append("     " + (item.result.stdout.strip() or "Fastboot vrátil úspěšný stav."))
        if report.failed:
            lines += [f"[STOP] Krok {report.failed.index}: {report.failed.partition}", report.failed.error]
        if report.skipped:
            lines += ["", "PŘESKOČENÉ KROKY:"]
            lines.extend(f"[SKIP] Krok {item.index}: {item.partition} – {item.error}" for item in report.skipped)
        lines += ["", "Fastboot potvrdil výsledky příkazů. Před restartem ověř přesný stav zařízení a kompatibilitu firmwaru."]
        self._set_text(self.flash_batch_result, "\n".join(lines))
        self.flash_batch_execute_button.configure(state="normal" if report.failed else "disabled")
        self.status.set(
            f"Fastboot Flash Queue: {report.completed_count} úspěšných"
            + (f", selhal krok {report.failed.index}." if report.failed else " – hotovo.")
        )
        if report.success:
            messagebox.showinfo("ACID FLASH", f"Fastboot potvrdil zápis všech {report.completed_count} oddílů.")
        else:
            messagebox.showwarning("ACID FLASH", f"Fronta se zastavila na kroku {report.failed.index}. Zbývající kroky nebyly spuštěny.")

    def pick_flash_image(self):
        path = filedialog.askopenfilename(
            title="Vybrat Android obraz oddílu",
            filetypes=[("Android images", "*.img *.bin *.mbn *.elf *.sin *.fls *.img_sparse"), ("Všechny soubory", "*.*")],
        )
        if path:
            self.flash_image_path.set(path)
            self.last_flash_plan = None
            if hasattr(self, "flash_copy_button") and self.flash_copy_button.winfo_exists():
                self.flash_copy_button.configure(state="disabled")
            if hasattr(self, "flash_execute_button") and self.flash_execute_button.winfo_exists():
                self.flash_execute_button.configure(state="disabled")

    def _on_flash_partition_changed(self, _event=None):
        partition = self.flash_partition.get()
        if partition in SLOT_AWARE_PARTITIONS:
            self.flash_slot_combo.configure(state="readonly")
            if self.flash_slot.get() not in ("a", "b"):
                self.flash_slot.set("")
        else:
            # Custom partition names may be slot-aware; let the operator choose.
            self.flash_slot_combo.configure(state="readonly")
        self.last_flash_plan = None
        if hasattr(self, "flash_copy_button") and self.flash_copy_button.winfo_exists():
            self.flash_copy_button.configure(state="disabled")
        if hasattr(self, "flash_execute_button") and self.flash_execute_button.winfo_exists():
            self.flash_execute_button.configure(state="disabled")

    def _refresh_flash_targets(self):
        self.refresh_devices()
        if not hasattr(self, "flash_device_combo") or not self.flash_device_combo.winfo_exists():
            return
        fastboot_devices = [d for d in self.devices if d.mode == "Fastboot" and d.state == "connected"]
        values = [f"{device.serial}  [{device.mode} / {device.state}]" for device in fastboot_devices]
        self.flash_device_combo.configure(values=values)
        if values:
            self.flash_device_combo.current(0)
        else:
            self.flash_device_target.set("")
        self.status.set(f"Flash Engine: nalezeno Fastboot zařízení {len(fastboot_devices)}")

    def prepare_flash_preview(self):
        selected = self.flash_device_target.get().strip()
        if not selected:
            messagebox.showinfo("ACID FLASH", "Není vybráno připojené Fastboot zařízení.")
            return
        serial = selected.split("  [", 1)[0]
        device = next((item for item in self.devices if item.serial == serial and item.mode == "Fastboot"), None)
        if not device:
            messagebox.showerror("ACID FLASH", "Vybrané zařízení už není dostupné. Obnov seznam.")
            return
        base_partition = self.flash_partition.get().strip()
        slot = self.flash_slot.get().strip() or None
        target_partition = (
            f"{base_partition}_{slot}" if slot and not base_partition.endswith(("_a", "_b"))
            else base_partition
        )
        try:
            preflight = self.service.fastboot_preflight(serial, target_partition)
            plan = self.flash_planner.prepare(
                fastboot_path=self.service.fastboot,
                serial=serial,
                device_mode=str(preflight.get("mode", "unknown")),
                image_path=self.flash_image_path.get().strip(),
                partition=base_partition,
                slot=slot,
                unlocked=str(preflight.get("unlocked", "unknown")),
                partition_size=preflight.get("partition_size") if isinstance(preflight.get("partition_size"), int) else None,
            )
            self.last_flash_plan = plan
            lines = [
                "ACID FLASH | FLASH ENGINE PREFLIGHT",
                "=" * 68,
                f"Zařízení: {serial}",
                f"Produkt: {preflight.get('product', 'unknown')}",
                f"Režim: {preflight.get('mode', 'unknown')}",
                f"Aktivní slot hlášený zařízením: {preflight.get('current_slot', 'unknown')}",
                f"Bootloader unlocked: {preflight.get('unlocked', 'unknown')}",
                f"Oddíl: {target_partition}",
                f"Velikost oddílu: {preflight.get('partition_size') or 'nepotvrzena'} B",
                f"Soubor: {plan.image_path}",
                f"Velikost IMG: {plan.image_size or 'nezjištěna'} B",
                "",
                "KONTROLY:",
            ]
            lines.extend("[OK] " + item for item in plan.checks)
            if plan.warnings:
                lines += ["", "EXPERTNÍ POZNÁMKY:"]
                lines.extend("[!] " + item for item in plan.warnings)
            if plan.errors:
                lines += ["", "BLOKUJÍCÍ PROBLÉMY:"]
                lines.extend("[STOP] " + item for item in plan.errors)
            if plan.ready:
                lines += ["", "PŘIPRAVENÝ FASTBOOT PŘÍKAZ:", plan.command_preview,
                          f"SHA-256: {plan.image_sha256}",
                          "Po potvrzení operátorem ACID FLASH znovu ověří připojené zařízení a provede flash."]
            else:
                lines += ["", "Flash plán nebyl vytvořen. Oprav uvedené problémy a kontrolu opakuj."]
            lines += ["", "Poznámka: Kontrola velikosti a stavu bootloaderu není zárukou kompatibility obrazu."
                      " Před skutečným flashováním je nutné ověřit původ a přesný model zařízení."]
            self._set_text(self.flash_result, "\n".join(lines))
            self.flash_copy_button.configure(state="normal" if plan.ready else "disabled")
            self.flash_execute_button.configure(state="normal" if plan.ready else "disabled")
            self.status.set(f"Flash Engine: {'plán připraven' if plan.ready else 'kontrola zablokovala plán'} | {serial}")
        except (OSError, RuntimeError, ValueError) as exc:
            self.last_flash_plan = None
            self.flash_copy_button.configure(state="disabled")
            self.flash_execute_button.configure(state="disabled")
            self._set_text(self.flash_result, f"PŘEDLETOVÁ KONTROLA SELHALA\n\n{exc}")
            self.status.set("Flash Engine: kontrolu nebylo možné dokončit.")

    def run_fastboot_control(self, action: str):
        selected = self.flash_device_target.get().strip()
        if not selected:
            messagebox.showinfo("ACID FLASH", "Není vybráno připojené Fastboot zařízení.")
            return
        serial = selected.split("  [", 1)[0]
        warnings = {
            "unlock": "Odemčení bootloaderu obvykle provede tovární reset a smaže všechna uživatelská data. Telefon zobrazí vlastní potvrzovací obrazovku; bez fyzického potvrzení příkaz neuspěje.",
            "lock": "Zamknutí bootloaderu může provést tovární reset. Pokud je v zařízení neoficiální ROM nebo upravený boot image, telefon nemusí nabootovat.",
            "legacy-unlock": "Starší OEM příkaz pro odemčení bootloaderu. Výrobce jej může odmítnout; může následovat tovární reset a fyzické potvrzení na telefonu.",
            "legacy-lock": "Starší OEM příkaz pro zamknutí bootloaderu. Nesprávný firmware může po zamknutí zabránit bootování.",
            "set-active-a": "Změní aktivní bootovací slot na A. Pokud v něm není funkční systém, telefon nemusí nabootovat.",
            "set-active-b": "Změní aktivní bootovací slot na B. Pokud v něm není funkční systém, telefon nemusí nabootovat.",
            "reboot-system": "Restartuje zařízení z Fastboot do systému Android.",
            "reboot-bootloader": "Restartuje zařízení zpět do bootloader Fastboot.",
            "reboot-recovery": "Restartuje zařízení do Recovery.",
            "reboot-fastbootd": "Restartuje zařízení do userspace FastbootD.",
        }
        destructive = action in {"unlock", "lock", "legacy-unlock", "legacy-lock", "set-active-a", "set-active-b"}
        if not messagebox.askyesno(
            "Potvrdit Fastboot operaci",
            f"Operace: {action}\nZařízení: {serial}\n\n{warnings.get(action, '')}\n\nPokračovat?",
            icon="warning" if destructive else "question",
        ):
            return
        self._start_background_task(
            f"Fastboot {action} ({serial})",
            lambda: self.fastboot_access.run(serial, action),
            lambda result, error: self._fastboot_control_completed(action, serial, result, error),
        )

    def _fastboot_control_completed(self, action, serial, result, error):
        if error:
            self.status.set(f"Fastboot {action}: operace selhala.")
            messagebox.showerror("ACID FLASH – Fastboot", error)
            return
        self.status.set(f"Fastboot {action}: příkaz odeslán na {serial}.")
        messagebox.showinfo("ACID FLASH – Fastboot", f"{action}\n{serial}\n\n{result}\n\nOvěř fyzický stav zařízení.")
        if action.startswith("reboot"):
            self.root.after(1200, self.refresh_devices)

    def _selected_fastboot_serial(self) -> str | None:
        selected = self.flash_device_target.get().strip() if hasattr(self, "flash_device_target") else ""
        return selected.split("  [", 1)[0] if selected else None

    def pick_fastboot_boot_image(self):
        path = filedialog.askopenfilename(
            title="Vybrat dočasný boot image",
            filetypes=[("Boot image", "*.img *.bin"), ("Všechny soubory", "*.*")],
        )
        if path:
            self.fastboot_boot_image_var.set(path)

    def run_fastboot_boot_image(self):
        serial = self._selected_fastboot_serial()
        path = self.fastboot_boot_image_var.get().strip()
        if not serial or not path:
            messagebox.showinfo("ACID FLASH", "Vyber Fastboot zařízení a boot image.")
            return
        if not messagebox.askyesno(
            "Potvrdit dočasné spuštění obrazu",
            f"Spustit bez flashování následující obraz na zařízení {serial}?\n\n{path}\n\nObraz se pokusí nabootovat dočasně; kompatibilita závisí na zařízení a bootloaderu. Pokračovat?",
        ):
            return
        self._start_background_task(
            "Fastboot boot image", lambda: self.fastboot_access.boot_image(serial, path),
            lambda result, error: self._fastboot_custom_completed("boot image", serial, result, error),
        )

    def run_fastboot_partition_action(self, action: str):
        serial = self._selected_fastboot_serial()
        partition = self.fastboot_admin_partition.get().strip()
        filesystem = self.fastboot_admin_filesystem.get().strip()
        if not serial or not partition:
            messagebox.showinfo("ACID FLASH", "Vyber Fastboot zařízení a cílový oddíl.")
            return
        if action == "erase":
            warning = "ERASE trvale smaže obsah zvoleného oddílu. Nesprávný oddíl může znefunkčnit systém nebo zařízení."
            task = lambda: self.fastboot_access.erase_partition(serial, partition)
        elif action == "format":
            warning = f"FORMAT vytvoří souborový systém {filesystem} a zničí předchozí obsah oddílu. Nesprávný typ FS nebo oddíl může znefunkčnit zařízení."
            task = lambda: self.fastboot_access.format_partition(serial, partition, filesystem)
        else:
            return
        if not messagebox.askyesno(
            f"Potvrdit Fastboot {action.upper()}",
            f"Operace: {action.upper()}\nZařízení: {serial}\nOddíl: {partition}\n\n{warning}\n\nOddíl FRP je z těchto operací vyřazen. Pokračovat?",
            icon="warning",
        ):
            return
        self._start_background_task(
            f"Fastboot {action} {partition}", task,
            lambda result, error: self._fastboot_custom_completed(action, serial, result, error),
        )

    def _fastboot_custom_completed(self, action, serial, result, error):
        if error:
            self.status.set(f"Fastboot {action}: operace selhala.")
            messagebox.showerror("ACID FLASH – Fastboot", error)
            return
        self.status.set(f"Fastboot {action}: hotovo na {serial}.")
        messagebox.showinfo("ACID FLASH – Fastboot", f"{action}\nZařízení: {serial}\n\n{result}")
        self.refresh_devices()

    def execute_flash_plan(self):
        plan = self.last_flash_plan
        if not plan or not plan.ready:
            messagebox.showinfo("ACID FLASH", "Nejdřív připrav platný Flash plán.")
            return
        warning = (
            "ACID FLASH zapíše obraz do oddílu zařízení. Nesprávný obraz nebo oddíl může způsobit, "
            "že telefon nenaběhne. Během zápisu neodpojuj kabel.\n\n"
            f"Zařízení: {plan.serial}\nRežim: {plan.mode}\nOddíl: {plan.partition}\n"
            f"Soubor: {plan.image_path}\nVelikost: {plan.image_size:,} B\n"
            f"SHA-256: {plan.image_sha256}\n\n"
            "Před zápisem se znovu ověří připojení, odemčení bootloaderu, režim a velikost oddílu.\n\n"
            "Opravdu spustit FASTBOOT FLASH?"
        )
        if not messagebox.askyesno("Potvrdit skutečné flashování", warning, icon="warning"):
            return
        if self.background_busy:
            messagebox.showinfo("ACID FLASH", "Jiná přenosová nebo servisní operace právě běží. Flash nebyl spuštěn.")
            return
        self.flash_execute_button.configure(state="disabled")
        self._start_background_task(
            f"Fastboot flash {plan.partition} na {plan.serial}",
            lambda: self.flash_executor.execute(plan, confirmed=True, timeout=1800),
            self._flash_execution_completed,
        )

    def _flash_execution_completed(self, result, error):
        execute_button = getattr(self, "flash_execute_button", None)
        if execute_button and execute_button.winfo_exists():
            execute_button.configure(state="normal" if self.last_flash_plan and self.last_flash_plan.ready else "disabled")
        result_widget = getattr(self, "flash_result", None)
        if error:
            if result_widget and result_widget.winfo_exists():
                self._set_text(result_widget, f"FLASH SELHAL / NEBYL POTVRZEN\n\n{error}\n\nZařízení zkontroluj ve Fastboot; při timeoutu neodpojuj kabel, dokud není znám aktuální stav.")
            self.status.set("Flash Engine: zápis selhal nebo nebyl potvrzen.")
            messagebox.showerror("ACID FLASH – Fastboot", error)
            return
        lines = [
            "FLASH DOKONČEN – Fastboot vrátil úspěšný stav",
            "=" * 68,
            f"Zařízení: {result.serial}",
            f"Oddíl: {result.partition}",
            f"Soubor: {result.image_path}",
            f"Velikost: {result.image_size:,} B",
            f"SHA-256: {result.image_sha256}",
            "", result.stdout.strip(), result.stderr.strip(),
            "", "Úspěšný návrat Fastboot neověřuje boot systému. Zkontroluj zařízení a teprve poté restartuj.",
        ]
        if result_widget and result_widget.winfo_exists():
            self._set_text(result_widget, "\n".join(line for line in lines if line is not None))
        self.status.set(f"Flash Engine: Fastboot potvrdil zápis {result.partition}.")
        messagebox.showinfo("ACID FLASH", f"Fastboot potvrdil zápis oddílu {result.partition}.")

    def copy_flash_command(self):
        if not self.last_flash_plan or not self.last_flash_plan.ready:
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(self.last_flash_plan.command_preview)
        self.status.set("Fastboot příkaz zkopírován do schránky.")

    def _adb_sideload_page(self):
        self.clear_content()
        self._section_heading(
            "ADB Sideload",
            "Instalace OTA/update ZIP přes Android Recovery. Před spuštěním proběhne kontrola archivu a výslovné potvrzení.",
        )
        package_card = self._card(self.content, "1. Recovery ZIP balíček", "ZIP se pouze kontroluje; aplikace jej nerozbaluje. Kryptografický podpis výrobce se v této verzi neověřuje.")
        package_card.pack(fill="x", pady=(0, 12))
        package_row = tk.Frame(package_card, bg=PANEL)
        package_row.pack(fill="x", padx=14, pady=14)
        tk.Entry(package_row, textvariable=self.sideload_package, bg=PANEL2, fg=TEXT,
                 insertbackground=TEXT, relief="flat", font=("Segoe UI", 10)).pack(
                     side="left", fill="x", expand=True, ipady=9, padx=(0, 8))
        self._button(package_row, "Vybrat ZIP", self.pick_sideload_package).pack(side="left")

        target_card = self._card(self.content, "2. Cílové zařízení", "Zobrazují se pouze zařízení rozpoznaná jako Recovery ADB / sideload. Telefon musí být v Recovery a mít zvolenou možnost Apply update from ADB.")
        target_card.pack(fill="x", pady=(0, 12))
        target_row = tk.Frame(target_card, bg=PANEL)
        target_row.pack(fill="x", padx=14, pady=14)
        self.sideload_target = tk.StringVar()
        self.sideload_combo = ttk.Combobox(target_row, textvariable=self.sideload_target, state="readonly", width=58)
        self.sideload_combo.pack(side="left", padx=(0, 8))
        self._button(target_row, "Obnovit zařízení", self._refresh_sideload_targets).pack(side="left")
        self._refresh_sideload_targets()

        action_row = tk.Frame(self.content, bg=BG)
        action_row.pack(fill="x", pady=(0, 12))
        self.sideload_inspect_button = self._button(action_row, "Zkontrolovat ZIP", self.inspect_sideload_package)
        self.sideload_inspect_button.pack(side="left")
        self.sideload_start_button = self._button(action_row, "Spustit ADB Sideload", self.start_sideload, True)
        self.sideload_start_button.pack(side="left", padx=8)
        self.sideload_progress = ttk.Progressbar(action_row, mode="indeterminate", length=180)
        self.sideload_progress.pack(side="right", padx=6)

        result_card = self._card(self.content, "Kontrola balíčku / výsledek", "Po dokončení přenosu ověř konečný výsledek instalace také na obrazovce Recovery.")
        result_card.pack(fill="both", expand=True)
        self.sideload_output = tk.Text(result_card, height=13, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                       relief="flat", font=("Consolas", 9), wrap="word")
        self.sideload_output.pack(fill="both", expand=True, padx=14, pady=12)
        self.sideload_output.insert("1.0", "1) Vyber OTA/update ZIP.\n2) Přepni telefon do Recovery → Apply update from ADB.\n3) Obnov seznam a zkontroluj balíček před spuštěním.\n\nUpozornění: nesprávný nebo nekompatibilní ZIP může způsobit selhání aktualizace nebo nefunkční systém.")
        self.sideload_output.configure(state="disabled")

    def pick_sideload_package(self):
        path = filedialog.askopenfilename(
            title="Vybrat Recovery OTA ZIP",
            filetypes=[("Android update ZIP", "*.zip"), ("Všechny soubory", "*.*")],
        )
        if path:
            self.sideload_package.set(path)
            self.inspect_sideload_package()

    def _refresh_sideload_targets(self):
        self.refresh_devices()
        recovery_devices = [d for d in self.devices if d.mode == "Recovery ADB" and d.state.casefold() in {"device", "sideload"}]
        values = [f"{d.serial}  [{d.mode} / {d.state}]" for d in recovery_devices]
        if hasattr(self, "sideload_combo") and self.sideload_combo.winfo_exists():
            self.sideload_combo.configure(values=values)
            if values:
                self.sideload_combo.current(0)
            else:
                self.sideload_target.set("")
        if not recovery_devices:
            self.status.set("ADB Sideload: nenalezeno Recovery/sideload zařízení. Zkontroluj Recovery → Apply update from ADB.")

    def inspect_sideload_package(self):
        source = self.sideload_package.get().strip()
        if not source:
            messagebox.showinfo("ACID FLASH", "Nejdřív vyber ZIP balíček.")
            return None
        try:
            report = self.sideload_manager.inspect(source)
            details = [
                "KONTROLA ADB SIDELOAD ZIP",
                f"Soubor: {report.path}",
                f"Typ: {report.package_type}",
                f"Velikost: {self._human_bytes(report.size)}",
                f"Položky: {report.entries}",
                f"payload.bin: {'ano' if report.has_payload else 'ne'}",
                f"Recovery installer: {'ano' if report.has_recovery_installer else 'ne'}",
                f"Android metadata: {'ano' if report.has_android_metadata else 'ne'}",
                "", "POZNÁMKY:", *[f"• {note}" for note in report.notes],
                "", "Tato kontrola nepotvrzuje hardwarovou kompatibilitu ani podpis výrobce.",
            ]
            self._set_text(self.sideload_output, "\n".join(details))
            self.status.set("ADB Sideload: ZIP prošel základní kontrolou struktury.")
            return report
        except (OSError, SideloadError, zipfile.BadZipFile) as exc:
            self._set_text(self.sideload_output, f"KONTROLA SELHALA\n\n{exc}")
            self.status.set("ADB Sideload: balíček neprošel kontrolou.")
            messagebox.showerror("Kontrola OTA ZIP", str(exc))
            return None

    def start_sideload(self):
        if self.sideload_running:
            return
        report = self.inspect_sideload_package()
        if report is None:
            return
        selected = self.sideload_target.get()
        if not selected:
            messagebox.showerror("ADB Sideload", "Není vybráno Recovery/sideload zařízení. Přepni telefon do Recovery → Apply update from ADB a obnov seznam.")
            return
        serial = selected.split("  [", 1)[0]
        device = next((item for item in self.devices if item.serial == serial), None)
        if not device or device.mode != "Recovery ADB" or device.state.casefold() not in {"device", "sideload"}:
            messagebox.showerror("ADB Sideload", "Vybrané zařízení už není v podporovaném Recovery/sideload stavu.")
            return
        if not self.service.adb:
            messagebox.showerror("ADB Sideload", "ADB executable nebyl nalezen. Nastav Platform Tools v Nastavení.")
            return
        warning = (
            f"Cílové zařízení: {serial}\nBalíček: {Path(report.path).name}\nVelikost: {self._human_bytes(report.size)}\n\n"
            "ADB Sideload předá balíček do Recovery a může změnit systém telefonu. "
            "Ověř přesný model, variantu, region a požadavky výrobce. ACID FLASH neověřil podpis ani úplnou kompatibilitu balíčku.\n\n"
            "Spustit přenos?"
        )
        if not messagebox.askyesno("Potvrdit ADB Sideload", warning, icon="warning"):
            return
        self.sideload_running = True
        self.sideload_start_button.configure(state="disabled")
        self.sideload_inspect_button.configure(state="disabled")
        self.sideload_progress.start(12)
        self._set_text(self.sideload_output, f"ADB SIDELOAD PROBÍHÁ\nZařízení: {serial}\nBalíček: {report.path}\n\nNeodpojuj USB kabel ani nevypínej telefon.")
        self.status.set(f"ADB Sideload probíhá: {serial}.")

        def worker():
            try:
                result = self.sideload_manager.sideload(self.service.adb, serial, report.path, timeout=1800)
                self.sideload_queue.put(("result", serial, report.path, result))
            except Exception as exc:
                self.sideload_queue.put(("error", serial, report.path, str(exc)))

        threading.Thread(target=worker, name="ACID-Flash-Sideload", daemon=True).start()

    def _poll_sideload_result(self):
        try:
            while True:
                item = self.sideload_queue.get_nowait()
                self.sideload_running = False
                if hasattr(self, "sideload_progress") and self.sideload_progress.winfo_exists():
                    self.sideload_progress.stop()
                if hasattr(self, "sideload_start_button") and self.sideload_start_button.winfo_exists():
                    self.sideload_start_button.configure(state="normal")
                    self.sideload_inspect_button.configure(state="normal")
                kind, serial, package, payload = item
                if kind == "error":
                    self._set_text_if_exists("sideload_output", f"ADB SIDELOAD SE NEPODAŘIL\nZařízení: {serial}\nChyba: {payload}")
                    self.status.set("ADB Sideload selhal.")
                else:
                    result: SideloadResult = payload
                    if result.timed_out:
                        state = "ČASOVÝ LIMIT VYPRŠEL. Přenos mohl být přerušen; ověř stav telefonu v Recovery."
                    elif result.returncode == 0:
                        state = "ADB proces skončil s kódem 0. Konečný výsledek instalace potvrď na obrazovce Recovery."
                    else:
                        state = f"ADB proces skončil s kódem {result.returncode}. Instalace nebyla potvrzena."
                    self._set_text_if_exists("sideload_output", f"ADB SIDELOAD DOKONČEN\nZařízení: {serial}\nBalíček: {package}\n{state}\n\nVÝSTUP ADB:\n{result.output or '(bez výstupu)'}")
                    self.status.set(f"ADB Sideload ukončen: {serial} | returncode={result.returncode}")
        except queue.Empty:
            pass
        if self.root.winfo_exists():
            self.root.after(250, self._poll_sideload_result)
        self.root.after(250, self._poll_background_task)

    def _set_text_if_exists(self, attribute: str, value: str):
        widget = getattr(self, attribute, None)
        if widget is not None and widget.winfo_exists():
            self._set_text(widget, value)

    def _usb_drivers_page(self):
        self.clear_content()
        self._section_heading(
            "USB zařízení a ovladače",
            "Diagnostika PnP plus správa ovladačů Windows: přidání/instalace INF, export a odebrání balíčku OEM. Změny provádí přímo Windows PnPUtil.",
        )

        admin = self._card(self.content, "Správa úložiště ovladačů Windows", "Pro instalaci, aktualizaci a odebrání je obvykle nutné spustit ACID FLASH jako správce. Windows stále ověřuje podpis balíčku a kompatibilitu zařízení.")
        admin.pack(fill="x", pady=(0, 12))
        row = tk.Frame(admin, bg=PANEL)
        row.pack(fill="x", padx=14, pady=(12, 8))
        self.driver_include_files_var = tk.BooleanVar(value=False)
        admin_text = "SPUŠTĚNO JAKO SPRÁVCE" if self.driver_manager.is_admin() else "BĚŽNÝ REŽIM – pro instalaci/odebrání spusť jako správce"
        tk.Label(row, text=admin_text, bg=PANEL, fg=ACCENT if self.driver_manager.is_admin() else "#ffb36b", font=("Segoe UI", 8, "bold")).pack(side="right", padx=(8, 0))
        self._button(row, "Načíst ovladače", self.enumerate_windows_drivers, True).pack(side="left", padx=(0, 10))
        tk.Checkbutton(row, text="Zobrazit i soubory balíčků (novější Windows)", variable=self.driver_include_files_var,
                       bg=PANEL, fg=TEXT, selectcolor=PANEL2, activebackground=PANEL, activeforeground=TEXT).pack(side="left")

        install_row = tk.Frame(admin, bg=PANEL)
        install_row.pack(fill="x", padx=14, pady=6)
        self.driver_inf_var = tk.StringVar()
        tk.Entry(install_row, textvariable=self.driver_inf_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                 relief="flat", font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 8))
        self._button(install_row, "Vybrat INF…", self.pick_driver_inf).pack(side="left", padx=(0, 8))
        self.driver_install_matching_var = tk.BooleanVar(value=True)
        tk.Checkbutton(install_row, text="Instalovat na odpovídající zařízení", variable=self.driver_install_matching_var,
                       bg=PANEL, fg=TEXT, selectcolor=PANEL2, activebackground=PANEL, activeforeground=TEXT).pack(side="left", padx=(0, 8))
        self._button(install_row, "Přidat / instalovat INF", self.install_selected_driver, True).pack(side="left")

        folder_row = tk.Frame(admin, bg=PANEL)
        folder_row.pack(fill="x", padx=14, pady=6)
        self._button(folder_row, "Instalovat všechny INF ze složky a podsložek…", self.install_driver_folder).pack(side="left")

        remove_row = tk.Frame(admin, bg=PANEL)
        remove_row.pack(fill="x", padx=14, pady=6)
        tk.Label(remove_row, text="Odebrat balíček:", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 8))
        self.driver_remove_name_var = tk.StringVar()
        tk.Entry(remove_row, textvariable=self.driver_remove_name_var, width=18, bg=PANEL2, fg=TEXT,
                 insertbackground=TEXT, relief="flat").pack(side="left", ipady=7, padx=(0, 10))
        self.driver_remove_uninstall_var = tk.BooleanVar(value=True)
        tk.Checkbutton(remove_row, text="Odebrat i ze zařízení", variable=self.driver_remove_uninstall_var,
                       bg=PANEL, fg=TEXT, selectcolor=PANEL2, activebackground=PANEL, activeforeground=TEXT).pack(side="left", padx=(0, 8))
        self.driver_remove_force_var = tk.BooleanVar(value=False)
        tk.Checkbutton(remove_row, text="Vynutit i při používání", variable=self.driver_remove_force_var,
                       bg=PANEL, fg="#ffb36b", selectcolor=PANEL2, activebackground=PANEL, activeforeground="#ffb36b").pack(side="left", padx=(0, 8))
        self._button(remove_row, "Odebrat balíček", self.remove_selected_driver).pack(side="left")

        export_row = tk.Frame(admin, bg=PANEL)
        export_row.pack(fill="x", padx=14, pady=(6, 12))
        self.driver_export_name_var = tk.StringVar(value="*")
        tk.Label(export_row, text="Export (oem42.inf nebo *):", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 8))
        tk.Entry(export_row, textvariable=self.driver_export_name_var, width=20, bg=PANEL2, fg=TEXT,
                 insertbackground=TEXT, relief="flat").pack(side="left", ipady=7, padx=(0, 8))
        self._button(export_row, "Exportovat…", self.export_selected_driver).pack(side="left")

        self.driver_admin_output = tk.Text(admin, height=7, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                                           relief="flat", font=("Consolas", 8), wrap="word")
        self.driver_admin_output.pack(fill="x", padx=14, pady=(0, 14))
        self.driver_admin_output.insert("1.0", "PnPUtil je součástí Windows. Načti seznam nebo vyber INF balíček. Operace přidání/odebrání mohou vyžadovat administrátorská práva.")
        self.driver_admin_output.configure(state="disabled")

        summary = self._card(self.content, "Připojená USB zařízení", "Status OK znamená, že Windows zařízení hlásí jako funkční; samo o sobě to nezaručuje správnou ADB/Fastboot konfiguraci.")
        summary.pack(fill="both", expand=True)
        top = tk.Frame(summary, bg=PANEL)
        top.pack(fill="x", padx=14, pady=14)
        self.usb_summary = tk.Label(top, text="Stiskni Obnovit diagnostiku.", bg=PANEL, fg=TEXT,
                                    font=("Segoe UI", 10), anchor="w", justify="left")
        self.usb_summary.pack(side="left", fill="x", expand=True)
        self._button(top, "Obnovit USB diagnostiku", self.refresh_usb_diagnostics, True).pack(side="right")
        columns = ("name", "mode", "status", "class", "instance")
        self.usb_tree = ttk.Treeview(summary, columns=columns, show="headings", height=8)
        for column, title, width in (("name", "ZAŘÍZENÍ", 220), ("mode", "ODHAD REŽIMU", 180),
                                     ("status", "STAV", 85), ("class", "TŘÍDA", 100),
                                     ("instance", "INSTANCE ID", 330)):
            self.usb_tree.heading(column, text=title)
            self.usb_tree.column(column, width=width, anchor="w")
        self.usb_tree.pack(fill="both", expand=True, padx=14, pady=(0, 8))
        device_actions = tk.Frame(summary, bg=PANEL)
        device_actions.pack(fill="x", padx=14, pady=(0, 8))
        self._button(device_actions, "Znovu načíst PnP", self.scan_windows_devices).pack(side="left", padx=(0, 8))
        self._button(device_actions, "Restartovat vybrané", lambda: self.run_selected_usb_action("restart")).pack(side="left", padx=(0, 8))
        self._button(device_actions, "Povolit vybrané", lambda: self.run_selected_usb_action("enable")).pack(side="left", padx=(0, 8))
        self._button(device_actions, "Zakázat vybrané", lambda: self.run_selected_usb_action("disable")).pack(side="left")
        self.usb_report = tk.Text(summary, height=4, bg=PANEL, fg=MUTED, insertbackground=TEXT,
                                  relief="flat", font=("Consolas", 8), wrap="word")
        self.usb_report.pack(fill="x", padx=14, pady=(0, 12))
        self.usb_visible_devices = []
        self.refresh_usb_diagnostics()

    def run_selected_usb_action(self, action: str):
        selection = self.usb_tree.selection() if hasattr(self, "usb_tree") else ()
        if not selection:
            messagebox.showinfo("ACID FLASH", "Vyber USB zařízení ze seznamu.")
            return
        try:
            index = int(selection[0])
            device = self.usb_visible_devices[index]
        except (ValueError, IndexError, AttributeError):
            messagebox.showerror("ACID FLASH", "Výběr zařízení už není aktuální. Obnov USB diagnostiku.")
            return
        if action not in {"restart", "enable", "disable"}:
            return
        verb = {"restart": "restartovat", "enable": "povolit", "disable": "zakázat"}[action]
        warning = f"Opravdu chceš {verb} toto USB zařízení?\n\n{device.name}\n{device.instance_id}\n\nPři zakázání může přestat fungovat ADB/Fastboot, USB periferie nebo právě používané rozhraní."
        if not messagebox.askyesno("Potvrdit PnP operaci", warning, icon="warning"):
            return
        self._start_background_task(
            f"PnP {verb} zařízení",
            lambda: self.driver_manager.device_action(action, device.instance_id),
            lambda result, error: self._driver_task_done(f"PnP {verb} zařízení", result, error),
        )

    def scan_windows_devices(self):
        if not messagebox.askyesno("Obnovit PnP", "Spustit Windows Plug-and-Play opětovné vyhledání zařízení?"):
            return
        self._start_background_task(
            "PnP scan zařízení", self.driver_manager.scan_devices,
            lambda result, error: self._driver_task_done("PnP scan zařízení", result, error),
        )

    def _driver_task_done(self, label: str, result, error: str | None):
        if error:
            self._set_text_if_exists("driver_admin_output", f"{label}: CHYBA\n{error}")
            self.status.set(f"{label}: operace selhala.")
            if hasattr(self, "driver_admin_output") and self.driver_admin_output.winfo_exists():
                messagebox.showerror("ACID FLASH | Windows ovladače", error)
            return
        output = getattr(result, "output", str(result)) or "Operace dokončena bez textového výstupu."
        command = " ".join(getattr(result, "command", ()))
        self._set_text_if_exists("driver_admin_output", f"{label}\nPŘÍKAZ: {command}\nNÁVRATOVÝ KÓD: {getattr(result, 'returncode', 0)}\n\n{output}")
        self.status.set(f"{label}: hotovo.")
        if label.startswith("Přidání") or label.startswith("Odebrání"):
            self.refresh_usb_diagnostics()

    def enumerate_windows_drivers(self):
        include_files = self.driver_include_files_var.get()
        self._start_background_task(
            "Seznam Windows ovladačů",
            lambda: self.driver_manager.enumerate_drivers(include_files=include_files),
            lambda result, error: self._driver_task_done("Seznam Windows ovladačů", result, error),
        )

    def pick_driver_inf(self):
        path = filedialog.askopenfilename(
            title="Vybrat Windows ovladač INF",
            filetypes=[("Ovladače INF", "*.inf"), ("Všechny soubory", "*.*")],
        )
        if path:
            self.driver_inf_var.set(path)

    def install_selected_driver(self):
        path = self.driver_inf_var.get().strip()
        if not path:
            messagebox.showinfo("ACID FLASH", "Vyber soubor INF.")
            return
        install_matching = self.driver_install_matching_var.get()
        detail = f"INF: {path}\nInstalovat na odpovídající zařízení: {'ano' if install_matching else 'ne'}\n\nWindows ověří podpis a kompatibilitu. Pokračovat?"
        if not messagebox.askyesno("Potvrdit instalaci ovladače", detail):
            return
        self._start_background_task(
            "Přidání/instalace ovladače",
            lambda: self.driver_manager.install_inf(path, install_matching=install_matching),
            lambda result, error: self._driver_task_done("Přidání/instalace ovladače", result, error),
        )

    def install_driver_folder(self):
        directory = filedialog.askdirectory(title="Vybrat složku s INF ovladači")
        if not directory:
            return
        install_matching = self.driver_install_matching_var.get()
        if not messagebox.askyesno("Potvrdit instalaci ovladačů", f"Složka: {directory}\nProhledat všechny podsložky a přidat všechny INF balíčky?\nInstalovat odpovídající ovladače: {'ano' if install_matching else 'ne'}\n\nPokračovat?"):
            return
        self._start_background_task(
            "Hromadná instalace ovladačů",
            lambda: self.driver_manager.install_directory(directory, install_matching=install_matching),
            lambda result, error: self._driver_task_done("Hromadná instalace ovladačů", result, error),
        )

    def remove_selected_driver(self):
        name = self.driver_remove_name_var.get().strip()
        uninstall = self.driver_remove_uninstall_var.get()
        force = self.driver_remove_force_var.get()
        if not name:
            messagebox.showinfo("ACID FLASH", "Zadej publikovaný název balíčku, například oem42.inf.")
            return
        warning = "Odebrat balíček " + name + "?" + ("\nWindows se jej pokusí odebrat i ze zařízení." if uninstall else "")
        if force:
            warning += "\n\nPOZOR: Vynucené odebrání může odpojit právě používané zařízení nebo ovladač."
        warning += "\n\nNepokračuj u síťových, diskových, řadičových nebo systémových ovladačů, pokud přesně nevíš, co odebíráš."
        if not messagebox.askyesno("Potvrdit odebrání ovladače", warning, icon="warning"):
            return
        self._start_background_task(
            "Odebrání ovladače",
            lambda: self.driver_manager.remove_driver(name, uninstall_from_devices=uninstall, force=force),
            lambda result, error: self._driver_task_done("Odebrání ovladače", result, error),
        )

    def export_selected_driver(self):
        name = self.driver_export_name_var.get().strip() or "*"
        destination = filedialog.askdirectory(title="Cílová složka pro export ovladače")
        if not destination:
            return
        self._start_background_task(
            "Export ovladače",
            lambda: self.driver_manager.export_driver(name, destination),
            lambda result, error: self._driver_task_done("Export ovladače", result, error),
        )

    def refresh_usb_diagnostics(self):
        """Schedule the Windows PnP query on the IO worker, never on Tk's UI thread."""
        tree = getattr(self, "usb_tree", None)
        if tree is None or not tree.winfo_exists():
            return
        started = self._start_background_task(
            "USB diagnostika Windows PnP",
            self.usb_diagnostics.scan,
            self._usb_diagnostics_done,
        )
        if started:
            self.usb_summary.configure(text="Probíhá čtení Windows Plug-and-Play zařízení…")
            self._set_text_if_exists(
                "usb_report",
                "ACID FLASH | WINDOWS USB DIAGNOSTICS\nProbíhá dotaz na Windows PnP.\n\n"
                "Diagnostika je pouze pro čtení; ovladače ani stav zařízení se nemění.",
            )

    def _usb_diagnostics_done(self, report, error: str | None):
        """Render a completed background PnP scan; widgets may have been rebuilt meanwhile."""
        tree = getattr(self, "usb_tree", None)
        summary_widget = getattr(self, "usb_summary", None)
        self.usb_visible_devices = [] if error else list(report.devices)

        if tree is not None and tree.winfo_exists():
            tree.delete(*tree.get_children())
            if not error:
                for index, device in enumerate(report.devices):
                    tree.insert(
                        "", "end", iid=str(index),
                        values=(device.name, device.service_mode, device.status,
                                device.device_class, device.instance_id),
                    )

        if error:
            summary = f"USB diagnostika selhala: {error}"
            lines = [
                "ACID FLASH | WINDOWS USB DIAGNOSTICS",
                "CHYBA PnP DOTAZU",
                error,
                "",
                "Zkus diagnostiku spustit znovu. Žádné ovladače ani USB zařízení nebyly změněny.",
            ]
            self.status.set("USB diagnostika: dotaz na Windows PnP selhal.")
        else:
            if not report.supported:
                summary = report.message
            elif report.devices:
                summary = (
                    f"{report.message} Problémové stavy: {report.problem_count}. "
                    "Režim rozhraní je pouze heuristický odhad podle názvu / USB ID."
                )
            else:
                summary = report.message + " Zkontroluj Správce zařízení a USB kabel/port."
            lines = [
                "ACID FLASH | WINDOWS USB DIAGNOSTICS",
                report.message,
                f"Zařízení: {len(report.devices)}",
                f"Problémové stavy: {report.problem_count}",
                "",
                "Poznámka: diagnostika pouze čte Windows PnP stav; neprovádí změny ovladačů.",
            ]
            self.status.set(
                f"USB diagnostika: {len(report.devices)} zařízení, "
                f"{report.problem_count} problémových stavů."
            )

        if summary_widget is not None and summary_widget.winfo_exists():
            summary_widget.configure(text=summary)
        self._set_text_if_exists("usb_report", "\n".join(lines))

    def _android_diagnostics_page(self):
        self.clear_content()
        self._section_heading(
            "Logcat & Bugreport",
            "Jednorázový i živý Logcat, offline analýza pádů/ANR, oprávnění aplikací a vytvoření bugreport ZIP. Diagnostické výstupy mohou obsahovat osobní údaje.",
        )
        card = self._card(self.content, "Cílové zařízení", "Vyber autorizované ADB zařízení.")
        card.pack(fill="x", pady=(0, 12))
        row = tk.Frame(card, bg=PANEL)
        row.pack(fill="x", padx=14, pady=14)
        self.diag_target = tk.StringVar()
        values = [f"{d.serial}  [{d.mode} / {d.state}]" for d in self.devices if d.mode != "Fastboot"]
        self.diag_combo = ttk.Combobox(row, textvariable=self.diag_target, values=values, state="readonly", width=48)
        self.diag_combo.pack(side="left", padx=(0, 10))
        if values:
            current = next((i for i, d in enumerate(self.devices) if self.selected_device and d.serial == self.selected_device.serial and d.mode != "Fastboot"), 0)
            self.diag_combo.current(current)
        self._button(row, "Obnovit zařízení", self._refresh_android_diag_targets).pack(side="left")

        controls = self._card(self.content, "Logcat filtr", "Načte omezený snímek posledních logů. Na telefonu nic nemaže ani nemění.")
        controls.pack(fill="x", pady=(0, 12))
        grid = tk.Frame(controls, bg=PANEL)
        grid.pack(fill="x", padx=14, pady=12)
        tk.Label(grid, text="Počet řádků", bg=PANEL, fg=MUTED).grid(row=0, column=0, sticky="w")
        self.diag_log_lines = tk.StringVar(value="2000")
        ttk.Combobox(grid, textvariable=self.diag_log_lines, values=("200", "500", "1000", "2000", "5000", "10000"), state="readonly", width=10).grid(row=1, column=0, sticky="w", padx=(0, 14))
        tk.Label(grid, text="Minimální úroveň", bg=PANEL, fg=MUTED).grid(row=0, column=1, sticky="w")
        self.diag_log_level = tk.StringVar(value="V")
        ttk.Combobox(grid, textvariable=self.diag_log_level, values=("V", "D", "I", "W", "E", "F"), state="readonly", width=8).grid(row=1, column=1, sticky="w", padx=(0, 14))
        tk.Label(grid, text="Tag obsahuje", bg=PANEL, fg=MUTED).grid(row=0, column=2, sticky="w")
        self.diag_log_tag = tk.StringVar()
        ttk.Entry(grid, textvariable=self.diag_log_tag, width=22).grid(row=1, column=2, sticky="w", padx=(0, 14))
        tk.Label(grid, text="Text obsahuje", bg=PANEL, fg=MUTED).grid(row=0, column=3, sticky="w")
        self.diag_log_text = tk.StringVar()
        ttk.Entry(grid, textvariable=self.diag_log_text, width=24).grid(row=1, column=3, sticky="w")
        actions = tk.Frame(controls, bg=PANEL)
        actions.pack(fill="x", padx=14, pady=(0, 12))
        self._button(actions, "Načíst Logcat", self._load_android_logcat, True).pack(side="left", padx=(0, 8))
        self._button(actions, "Zkontrolovat oprávnění aplikace", self._inspect_android_permissions).pack(side="left", padx=8)
        self._button(actions, "Zkontrolovat AppOps", self._inspect_android_appops).pack(side="left", padx=8)
        self._button(actions, "Stav zabezpečení zařízení", self._inspect_android_device_security).pack(side="left", padx=8)
        self._button(actions, "Vytvořit Bugreport ZIP", self._collect_android_bugreport).pack(side="left", padx=8)
        self._button(actions, "Analyzovat Bugreport ZIP", self._inspect_android_bugreport_zip).pack(side="left", padx=8)
        self._button(actions, "Porovnat 2 Bugreporty", self._compare_android_bugreport_zips).pack(side="left", padx=8)
        self._button(actions, "Pořídit screenshot", self._capture_android_screenshot).pack(side="left", padx=8)
        self._button(actions, "Nahrát obrazovku MP4", self._capture_android_screen_record).pack(side="left", padx=8)
        stream_actions = tk.Frame(controls, bg=PANEL)
        stream_actions.pack(fill="x", padx=14, pady=(0, 12))
        self.logcat_start_button = self._button(stream_actions, "Spustit živý Logcat", self._start_android_logcat_stream, True)
        self.logcat_start_button.pack(side="left", padx=(0, 8))
        self.logcat_stop_button = self._button(stream_actions, "Zastavit sledování", self._stop_android_logcat_stream)
        self.logcat_stop_button.configure(state="disabled")
        self.logcat_stop_button.pack(side="left")
        self.logcat_stream_status = tk.Label(stream_actions, text="Živé sledování je vypnuté.", bg=PANEL, fg=MUTED,
                                             font=("Segoe UI", 8))
        self.logcat_stream_status.pack(side="left", padx=12)

        output = self._card(self.content, "Výstup", "Logy a bugreport mohou obsahovat osobní údaje, názvy účtů, notifikace nebo identifikátory. Před sdílením je zkontroluj.")
        output.pack(fill="both", expand=True)
        self.android_diag_output = tk.Text(output, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat", font=("Consolas", 9), wrap="none")
        self.android_diag_output.pack(fill="both", expand=True, padx=14, pady=12)
        self.android_diag_output.insert("1.0", "Vyber ADB zařízení a načti Logcat, oprávnění aplikace nebo bugreport.")
        self.android_diag_output.configure(state="disabled")
        output_actions = tk.Frame(output, bg=PANEL)
        output_actions.pack(fill="x", padx=14, pady=(0, 12))
        self._button(output_actions, "Analyzovat chyby v Logcat", self._analyze_android_logcat_output, True).pack(side="left")
        self._button(output_actions, "Uložit výstup jako TXT", self._save_android_diag_output).pack(side="right")

    def _refresh_android_diag_targets(self):
        self.refresh_devices()
        if hasattr(self, "diag_combo"):
            values = [f"{d.serial}  [{d.mode} / {d.state}]" for d in self.devices if d.mode != "Fastboot"]
            self.diag_combo.configure(values=values)
            if values:
                self.diag_combo.current(0)
            else:
                self.diag_target.set("")

    def _android_diag_serial(self):
        selected = self.diag_target.get()
        if not selected:
            messagebox.showinfo("ACID FLASH", "Vyber autorizované ADB zařízení.")
            return None
        serial = selected.split("  [", 1)[0]
        device = next((d for d in self.devices if d.serial == serial and d.mode != "Fastboot"), None)
        if not device or device.state != "device":
            messagebox.showerror("ACID FLASH", "Zařízení není dostupné nebo není autorizované přes ADB.")
            return None
        return serial

    def _load_android_logcat(self):
        serial = self._android_diag_serial()
        if not serial:
            return
        try:
            count = int(self.diag_log_lines.get())
        except (TypeError, ValueError):
            messagebox.showerror("Logcat", "Počet řádků musí být celé číslo.")
            return
        priority = self.diag_log_level.get()
        tag_filter = self.diag_log_tag.get()
        text_filter = self.diag_log_text.get()
        self.logcat_pending_serial = serial
        self._start_background_task(
            "Načtení Logcat",
            lambda: self.android_diagnostics.read_logcat(
                serial, count, priority, tag_filter, text_filter
            ),
            self._android_logcat_done,
        )

    def _android_logcat_done(self, result, error):
        if error:
            messagebox.showerror("Logcat", error)
            self.status.set("Načtení Logcat selhalo.")
            return
        serial = self.logcat_pending_serial or "Neznámé zařízení"
        self._set_text(
            self.android_diag_output,
            f"ACID FLASH | LOGCAT SNAPSHOT\nZařízení: {serial}\n{'=' * 68}\n{result}",
        )
        self.status.set(f"Logcat načten: {serial}")

    def _analyze_android_logcat_output(self):
        widget = getattr(self, "android_diag_output", None)
        if widget is None or not widget.winfo_exists():
            messagebox.showinfo("Analýza Logcat", "Nejdřív načti nebo zaznamenej Logcat.")
            return
        raw = widget.get("1.0", "end-1c")
        try:
            report = self.logcat_analyzer.analyze(raw)
        except LogcatAnalysisError as exc:
            messagebox.showerror("Analýza Logcat", str(exc))
            return
        self.logcat_analysis_report = report
        self._show_diagnostic_text_window(
            "ACID FLASH | Analýza Logcat",
            f"Analýza Logcat · {len(report.issues)} známých událostí · {report.error_line_count} řádků Error/Fatal",
            report.render_text(),
        )
        self.status.set(f"Analýza Logcat: {len(report.issues)} rozpoznaných událostí.")

    def _show_diagnostic_text_window(self, title: str, heading: str, content: str):
        window = tk.Toplevel(self.root)
        window.title(title)
        window.geometry("920x640")
        window.minsize(680, 420)
        window.configure(bg=BG)
        tk.Label(window, text=heading, bg=BG, fg=TEXT, font=("Segoe UI", 13, "bold")).pack(
            anchor="w", padx=16, pady=(14, 8)
        )
        body = tk.Frame(window, bg=PANEL)
        body.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        scrollbar = ttk.Scrollbar(body, orient="vertical")
        output = tk.Text(
            body, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat",
            font=("Consolas", 9), wrap="word", yscrollcommand=scrollbar.set,
        )
        scrollbar.configure(command=output.yview)
        scrollbar.pack(side="right", fill="y")
        output.pack(fill="both", expand=True, padx=10, pady=10)
        output.insert("1.0", content)
        output.configure(state="disabled")
        return window

    def _inspect_android_bugreport_zip(self):
        path = filedialog.askopenfilename(
            title="Vybrat Android Bugreport ZIP",
            filetypes=[("Android Bugreport ZIP", "*.zip"), ("Všechny soubory", "*.*")],
        )
        if not path:
            return
        self._start_background_task(
            "Offline analýza Bugreport ZIP",
            lambda: self.bugreport_inspector.inspect(path),
            self._bugreport_inspection_done,
        )

    def _bugreport_inspection_done(self, result: BugreportReport | None, error: str | None):
        if error:
            messagebox.showerror("Analýza Bugreport ZIP", error)
            self.status.set("Offline analýza Bugreport ZIP selhala.")
            return
        if result is None:
            messagebox.showerror("Analýza Bugreport ZIP", "Inspektor nevrátil report.")
            return
        self._show_diagnostic_text_window(
            "ACID FLASH | Bugreport Inspector",
            f"Bugreport · {result.archive_name} · {result.issue_total} heuristických výskytů",
            result.render_text(),
        )
        self.status.set(f"Bugreport analyzován offline: {result.archive_name}")

    def _compare_android_bugreport_zips(self):
        paths = filedialog.askopenfilenames(
            title="Vyber dva Bugreport ZIPy v pořadí před / po",
            filetypes=[("Android Bugreport ZIP", "*.zip"), ("Všechny soubory", "*.*")],
        )
        if not paths:
            return
        if len(paths) != 2:
            messagebox.showinfo("Porovnání Bugreportů", "Vyber přesně dva soubory: nejdřív výchozí stav, potom stav po změně.")
            return

        def inspect_and_compare():
            before = self.bugreport_inspector.inspect(paths[0])
            after = self.bugreport_inspector.inspect(paths[1])
            return compare_bugreports(before, after)

        self._start_background_task(
            "Porovnání Bugreport ZIPů",
            inspect_and_compare,
            self._bugreport_comparison_done,
        )

    def _bugreport_comparison_done(self, result: BugreportComparison | None, error: str | None):
        if error:
            messagebox.showerror("Porovnání Bugreportů", error)
            self.status.set("Porovnání Bugreportů selhalo.")
            return
        if result is None:
            messagebox.showerror("Porovnání Bugreportů", "Porovnávač nevrátil výsledek.")
            return
        self._show_diagnostic_text_window(
            "ACID FLASH | Porovnání Bugreportů",
            f"Před / po · {result.changed_metadata_count} změn metadat · {result.changed_issue_categories} změněných kategorií",
            result.render_text(),
        )
        self.status.set(
            f"Bugreporty porovnány: {result.before_name} → {result.after_name}"
        )

    def _start_android_logcat_stream(self):
        if self.background_busy:
            messagebox.showinfo("ACID FLASH", "Jiná přenosová operace právě běží. Živé sledování spusť až po jejím dokončení.")
            return
        serial = self._android_diag_serial()
        if not serial:
            return
        try:
            command = self.logcat_monitor.start(
                serial,
                self.diag_log_level.get(),
                self.diag_log_tag.get(),
                self.diag_log_text.get(),
            )
        except AndroidLogcatStreamError as exc:
            messagebox.showerror("Živý Logcat", str(exc))
            return
        self.logcat_stream_active = True
        self.logcat_stream_serial = serial
        self.logcat_start_button.configure(state="disabled")
        self.logcat_stop_button.configure(state="normal")
        self.logcat_stream_status.configure(text=f"Sleduje se {serial} · úroveň {self.diag_log_level.get()}", fg=ACCENT)
        self._set_text(
            self.android_diag_output,
            f"ACID FLASH | LIVE LOGCAT\nZařízení: {serial}\nPříkaz: {' '.join(command)}\n{'=' * 68}\n",
        )
        self.status.set(f"Živé sledování Logcat spuštěno: {serial}")
        self._schedule_android_logcat_poll()

    def _schedule_android_logcat_poll(self):
        if not self.logcat_stream_active or self.logcat_stream_after is not None:
            return
        self.logcat_stream_after = self.root.after(125, self._poll_android_logcat_stream)

    def _poll_android_logcat_stream(self):
        self.logcat_stream_after = None
        if not self.logcat_stream_active:
            return
        widget = getattr(self, "android_diag_output", None)
        if widget is None or not widget.winfo_exists():
            self._stop_android_logcat_stream(silent=True)
            return
        rows, dropped = self.logcat_monitor.drain(250)
        if dropped:
            rows.insert(0, f"[ACID FLASH] Přeskočeno {dropped} starších řádků kvůli limitu bufferu.")
        if rows:
            widget.configure(state="normal")
            widget.insert("end", "\n".join(rows) + "\n")
            try:
                line_count = int(widget.index("end-1c").split(".", 1)[0])
                if line_count > 5001:
                    widget.delete("1.0", f"{line_count - 5000}.0")
            except (TypeError, ValueError, tk.TclError):
                pass
            widget.see("end")
            widget.configure(state="disabled")
        if not self.logcat_monitor.running:
            self.logcat_stream_active = False
            self.logcat_start_button.configure(state="normal")
            self.logcat_stop_button.configure(state="disabled")
            error = self.logcat_monitor.last_error
            status = f"Živé sledování ukončeno: {self.logcat_stream_serial}"
            if error:
                status += f" · {error}"
                self.logcat_stream_status.configure(text=error, fg="#ffb36b")
            else:
                self.logcat_stream_status.configure(text="Živé sledování je vypnuté.", fg=MUTED)
            self.status.set(status)
            return
        self._schedule_android_logcat_poll()

    def _stop_android_logcat_stream(self, silent: bool = False):
        was_active = self.logcat_stream_active or self.logcat_monitor.running
        self.logcat_stream_active = False
        try:
            self.logcat_monitor.stop()
        except AndroidLogcatStreamError as exc:
            if not silent:
                messagebox.showerror("Živý Logcat", str(exc))
        after_id = self.logcat_stream_after
        self.logcat_stream_after = None
        if after_id is not None:
            try:
                self.root.after_cancel(after_id)
            except (tk.TclError, AttributeError):
                pass
        if hasattr(self, "logcat_start_button"):
            try:
                self.logcat_start_button.configure(state="normal")
                self.logcat_stop_button.configure(state="disabled")
                self.logcat_stream_status.configure(text="Živé sledování je vypnuté.", fg=MUTED)
            except tk.TclError:
                pass
        if was_active and not silent:
            self.status.set(f"Živé sledování Logcat zastaveno: {self.logcat_stream_serial}")

    def _inspect_android_permissions(self):
        serial = self._android_diag_serial()
        if not serial:
            return
        package = simpledialog.askstring("Oprávnění aplikace", "Zadej package ID, například com.example.app:", parent=self.root)
        if not package:
            return
        try:
            output = self.android_diagnostics.inspect_package_permissions(serial, package.strip())
            self._set_text(self.android_diag_output, f"ACID FLASH | APP PERMISSIONS\nZařízení: {serial}\nBalíček: {package.strip()}\n{'=' * 68}\n{output}")
        except AndroidDiagnosticsError as exc:
            messagebox.showerror("Oprávnění aplikace", str(exc))

    def _inspect_android_appops(self):
        serial = self._android_diag_serial()
        if not serial:
            return
        package = simpledialog.askstring("AppOps aplikace", "Zadej package ID, například com.example.app:", parent=self.root)
        if not package:
            return
        try:
            output = self.android_diagnostics.inspect_package_appops(serial, package.strip())
            self._set_text(self.android_diag_output, f"ACID FLASH | APP OPS (POUZE ČTENÍ)\nZařízení: {serial}\nBalíček: {package.strip()}\n{'=' * 68}\n{output}")
            self.status.set(f"AppOps načteny: {package.strip()}")
        except AndroidDiagnosticsError as exc:
            messagebox.showerror("AppOps", str(exc))

    def _inspect_android_device_security(self):
        serial = self._android_diag_serial()
        if not serial:
            return
        try:
            output = self.android_diagnostics.inspect_device_security(serial)
            self._set_text(self.android_diag_output, f"ACID FLASH | STAV ZABEZPEČENÍ (POUZE ČTENÍ)\nZařízení: {serial}\n{'=' * 68}\n{output}")
            self.status.set(f"Stav zabezpečení načten: {serial}")
        except AndroidDiagnosticsError as exc:
            messagebox.showerror("Stav zabezpečení zařízení", str(exc))

    def _collect_android_bugreport(self):
        serial = self._android_diag_serial()
        if not serial:
            return
        path = filedialog.asksaveasfilename(title="Uložit Android Bugreport", defaultextension=".zip", filetypes=[("Bugreport ZIP", "*.zip")])
        if not path:
            return
        if Path(path).exists():
            messagebox.showerror("Bugreport", "Soubor už existuje. Vyber nový název, aby nedošlo k přepsání.")
            return
        if not messagebox.askyesno("Potvrdit Bugreport", "Android vytvoří diagnostický ZIP. Může obsahovat osobní údaje a systémové logy. Pokračovat?"):
            return
        self._start_background_task(
            "Android Bugreport",
            lambda: self.android_diagnostics.collect_bugreport(serial, path),
            lambda result, error: self._android_bugreport_done(result, error),
        )

    def _android_bugreport_done(self, result, error):
        if error:
            messagebox.showerror("Bugreport", error)
            self.status.set("Vytvoření Bugreportu selhalo.")
        else:
            messagebox.showinfo("Bugreport", f"Diagnostický archiv byl vytvořen:\n{result}")
            self.status.set(f"Bugreport uložen: {result}")

    def _capture_android_screenshot(self):
        serial = self._android_diag_serial()
        if not serial:
            return
        path = filedialog.asksaveasfilename(title="Uložit screenshot Androidu", defaultextension=".png", filetypes=[("PNG obrázek", "*.png")])
        if not path:
            return
        try:
            result = self.android_diagnostics.capture_screenshot(serial, path)
            messagebox.showinfo("Screenshot", f"Snímek obrazovky uložen:\n{result}")
            self.status.set(f"Screenshot uložen: {result}")
        except AndroidDiagnosticsError as exc:
            messagebox.showerror("Screenshot", str(exc))

    def _capture_android_screen_record(self):
        serial = self._android_diag_serial()
        if not serial:
            return
        duration = simpledialog.askinteger("Záznam obrazovky", "Délka záznamu v sekundách (5 až 120):",
                                           parent=self.root, minvalue=5, maxvalue=120, initialvalue=30)
        if duration is None:
            return
        path = filedialog.asksaveasfilename(title="Uložit záznam obrazovky", defaultextension=".mp4",
                                            filetypes=[("MP4 video", "*.mp4")])
        if not path:
            return
        if Path(path).exists():
            messagebox.showerror("Záznam obrazovky", "Soubor už existuje; nebude přepsán.")
            return
        if not messagebox.askyesno("Potvrdit záznam",
                                   f"Nahrávat obrazovku zařízení {serial} po dobu {duration} sekund?\n\n"
                                   "Záznam může zachytit oznámení a citlivý obsah."):
            return
        self._start_background_task(
            "Záznam obrazovky",
            lambda: self.android_diagnostics.capture_screen_record(serial, path, duration),
            self._android_screen_record_done,
        )

    def _android_screen_record_done(self, result, error):
        if error:
            messagebox.showerror("Záznam obrazovky", error)
            self.status.set("Záznam obrazovky selhal.")
        else:
            messagebox.showinfo("Záznam obrazovky", f"Video uloženo:\n{result}")
            self.status.set(f"Záznam obrazovky uložen: {result}")

    def _save_android_diag_output(self):
        if not hasattr(self, "android_diag_output"):
            return
        content = self.android_diag_output.get("1.0", "end-1c")
        path = filedialog.asksaveasfilename(title="Uložit diagnostický výstup", defaultextension=".txt", filetypes=[("Text", "*.txt")])
        if path:
            Path(path).write_text(content, encoding="utf-8")
            self.status.set(f"Diagnostický výstup uložen: {path}")

    def _device_management_page(self):
        self.clear_content()
        self._section_heading(
            "Správa zařízení",
            "Pokročilý servisní přístup: ADB / root, příkazy shellu, oprávnění aplikací, AppOps, správa všech balíčků, procesy, hardware a restartovací režimy.",
        )
        notebook = ttk.Notebook(self.content)
        notebook.pack(fill="both", expand=True)

        wireless_tab = tk.Frame(notebook, bg=BG)
        connection_tab = tk.Frame(notebook, bg=BG)
        process_tab = tk.Frame(notebook, bg=BG)
        control_tab = tk.Frame(notebook, bg=BG)
        health_tab = tk.Frame(notebook, bg=BG)
        network_tab = tk.Frame(notebook, bg=BG)
        storage_tab = tk.Frame(notebook, bg=BG)
        privilege_tab = tk.Frame(notebook, bg=BG)
        permissions_tab = tk.Frame(notebook, bg=BG)
        notebook.add(wireless_tab, text="Bezdrátové ADB")
        notebook.add(connection_tab, text="ADB server & porty")
        notebook.add(process_tab, text="Procesy a aplikace")
        notebook.add(health_tab, text="Hardware")
        notebook.add(network_tab, text="Diagnostika sítě")
        notebook.add(storage_tab, text="Úložiště a oddíly")
        notebook.add(privilege_tab, text="ADB / Root / Shell")
        notebook.add(permissions_tab, text="Oprávnění a aplikace")
        notebook.add(control_tab, text="Restart zařízení")

        # Wireless ADB pairing uses Android's temporary six-digit pairing code.
        self._section_heading_in(wireless_tab, "Wireless debugging", "Na telefonu zapni Možnosti pro vývojáře → Bezdrátové ladění. Párovací a připojovací port jsou obvykle rozdílné.")
        wireless_card = self._card(wireless_tab, "Párování a připojení", "Párovací kód se použije pouze jednou při příkazu adb pair a aplikace ho neukládá.")
        wireless_card.pack(fill="x", pady=(0, 12))
        wgrid = tk.Frame(wireless_card, bg=PANEL)
        wgrid.pack(fill="x", padx=14, pady=14)
        self.wireless_host = tk.StringVar(value="")
        self.wireless_pair_port = tk.StringVar(value="")
        self.wireless_connect_port = tk.StringVar(value="")
        self.wireless_pair_code = tk.StringVar(value="")
        fields = [
            ("IP / host", self.wireless_host, 24),
            ("Párovací port", self.wireless_pair_port, 12),
            ("Připojovací port", self.wireless_connect_port, 12),
        ]
        for col, (label, variable, width) in enumerate(fields):
            tk.Label(wgrid, text=label, bg=PANEL, fg=MUTED).grid(row=0, column=col, sticky="w", padx=(0, 12))
            ttk.Entry(wgrid, textvariable=variable, width=width).grid(row=1, column=col, sticky="w", padx=(0, 12), ipady=5)
        tk.Label(wgrid, text="6místný párovací kód", bg=PANEL, fg=MUTED).grid(row=0, column=3, sticky="w")
        ttk.Entry(wgrid, textvariable=self.wireless_pair_code, width=18, show="•").grid(row=1, column=3, sticky="w", ipady=5)
        wactions = tk.Frame(wireless_card, bg=PANEL)
        wactions.pack(fill="x", padx=14, pady=(0, 14))
        self._button(wactions, "Spárovat", self._wireless_pair, True).pack(side="left", padx=(0, 8))
        self._button(wactions, "Připojit", self._wireless_connect).pack(side="left", padx=8)
        self._button(wactions, "Odpojit", self._wireless_disconnect).pack(side="left", padx=8)
        wireless_out = self._card(wireless_tab, "Výsledek", "Nejprve spáruj zařízení, potom použij připojovací port z obrazovky Bezdrátové ladění.")
        wireless_out.pack(fill="both", expand=True)
        self.wireless_output = tk.Text(wireless_out, height=8, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                       relief="flat", font=("Consolas", 9), wrap="word")
        self.wireless_output.pack(fill="both", expand=True, padx=14, pady=12)
        self._set_text(self.wireless_output, "Wireless ADB zatím nebylo spuštěno.")
        self._build_adb_connection_tab(connection_tab)

        # Process monitor is read-only and always scoped to one authorized serial.
        self._section_heading_in(process_tab, "Procesy a informace o aplikacích", "Čtení `ps`, foreground activity a dumpsys. Force-stop může cílit také systémové balíčky; Android rozhoduje, zda konkrétní službu dovolí zastavit.")
        process_card = self._card(process_tab, "Cílové zařízení", "Vyber odemčené a autorizované ADB zařízení.")
        process_card.pack(fill="x", pady=(0, 12))
        prow = tk.Frame(process_card, bg=PANEL)
        prow.pack(fill="x", padx=14, pady=14)
        self.process_target = tk.StringVar()
        self.process_combo = ttk.Combobox(prow, textvariable=self.process_target, state="readonly", width=48)
        self.process_combo.pack(side="left", padx=(0, 8))
        self._button(prow, "Obnovit zařízení", self._refresh_management_targets).pack(side="left")
        pactions = tk.Frame(process_card, bg=PANEL)
        pactions.pack(fill="x", padx=14, pady=(0, 12))
        self._button(pactions, "Seznam procesů", self._load_process_list, True).pack(side="left", padx=(0, 8))
        self._button(pactions, "Aktivní okno", self._load_foreground_activity).pack(side="left", padx=8)
        pkgrow = tk.Frame(process_card, bg=PANEL)
        pkgrow.pack(fill="x", padx=14, pady=(0, 14))
        tk.Label(pkgrow, text="Package ID", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 8))
        self.process_package = tk.StringVar()
        ttk.Entry(pkgrow, textvariable=self.process_package, width=34).pack(side="left", padx=(0, 8), ipady=5)
        self._button(pkgrow, "Detailní inventář balíčku", self._load_package_details).pack(side="left", padx=6)
        self._button(pactions, "Inventář všech balíčků", self._load_package_inventory).pack(side="left", padx=8)
        self._button(pkgrow, "Využití RAM", self._load_package_memory).pack(side="left", padx=6)
        self._button(pkgrow, "Ukončit aplikaci", self._force_stop_package).pack(side="left", padx=6)
        process_out = self._card(process_tab, "Výstup", "Seznam procesů může obsahovat systémové názvy a UID; výstup ukládej nebo sdílej uvážlivě.")
        process_out.pack(fill="both", expand=True)
        self.process_output = tk.Text(process_out, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                      relief="flat", font=("Consolas", 9), wrap="none")
        self.process_output.pack(fill="both", expand=True, padx=14, pady=12)
        self._set_text(self.process_output, "Vyber zařízení a spusť čtení procesů nebo inventáře balíčků.")
        self._button(process_out, "Export inventáře CSV", self._export_package_inventory).pack(anchor="e", padx=14, pady=(0, 12))

        # Hardware / network health checks are read-only and use fixed ADB commands.
        self._section_heading_in(health_tab, "Hardware a konektivita", "Čte dostupné informace o baterii, teplotách, RAM, úložišti, síťových trasách a Wi-Fi. Výrobci mohou některé údaje omezit.")
        health_card = self._card(health_tab, "Cílové zařízení", "Diagnostika je pouze pro čtení; sama nemění síťová ani systémová nastavení.")
        health_card.pack(fill="x", pady=(0, 12))
        hrow = tk.Frame(health_card, bg=PANEL)
        hrow.pack(fill="x", padx=14, pady=14)
        self.health_target = tk.StringVar()
        self.health_combo = ttk.Combobox(hrow, textvariable=self.health_target, state="readonly", width=48)
        self.health_combo.pack(side="left", padx=(0, 8))
        self._button(hrow, "Obnovit zařízení", self._refresh_management_targets).pack(side="left")
        hactions = tk.Frame(health_card, bg=PANEL)
        hactions.pack(fill="x", padx=14, pady=(0, 14))
        self._button(hactions, "Načíst stav hardware a sítě", self._load_device_health, True).pack(side="left")
        health_out = self._card(health_tab, "Výstup monitoru", "Výstup může obsahovat IP adresy, síťové názvy a stavové údaje zařízení.")
        health_out.pack(fill="both", expand=True)
        self.health_output = tk.Text(health_out, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                     relief="flat", font=("Consolas", 9), wrap="none")
        self.health_output.pack(fill="both", expand=True, padx=14, pady=12)
        self._set_text(self.health_output, "Vyber zařízení a načti diagnostiku hardware a sítě.")

        # Network troubleshooting: fixed read-only commands and bounded ICMP probes.
        self._section_heading_in(network_tab, "Diagnostika síťového připojení", "Čtení IP adres, výchozí trasy, DNS, Wi-Fi a Android Connectivity. Dva krátké ping testy pomáhají rozlišit problém s trasou od problému s DNS.")
        network_card = self._card(network_tab, "Cílové zařízení", "Vyber autorizované ADB zařízení. Testy nic nemění na Wi-Fi, APN ani mobilním připojení.")
        network_card.pack(fill="x", pady=(0, 12))
        nrow = tk.Frame(network_card, bg=PANEL)
        nrow.pack(fill="x", padx=14, pady=14)
        self.network_target = tk.StringVar()
        self.network_combo = ttk.Combobox(nrow, textvariable=self.network_target, state="readonly", width=48)
        self.network_combo.pack(side="left", padx=(0, 8))
        self._button(nrow, "Obnovit zařízení", self._refresh_management_targets).pack(side="left")
        probe_row = tk.Frame(network_card, bg=PANEL)
        probe_row.pack(fill="x", padx=14, pady=(0, 12))
        tk.Label(probe_row, text="Host pro DNS ping", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 8))
        self.network_probe_host = tk.StringVar(value="connectivitycheck.gstatic.com")
        ttk.Entry(probe_row, textvariable=self.network_probe_host, width=34).pack(side="left", padx=(0, 8), ipady=5)
        self._button(probe_row, "Spustit síťovou diagnostiku", self._load_network_diagnostics, True).pack(side="left", padx=8)
        network_out = self._card(network_tab, "Výsledky síťové diagnostiky", "ICMP může být blokované sítí nebo výrobcem. Neúspěšný ping není sám o sobě důkazem, že internet nefunguje.")
        network_out.pack(fill="both", expand=True)
        self.network_output = tk.Text(network_out, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                      relief="flat", font=("Consolas", 9), wrap="none")
        self.network_output.pack(fill="both", expand=True, padx=14, pady=12)
        self._set_text(self.network_output, "Vyber zařízení a spusť síťovou diagnostiku.")

        # Storage and partition map is diagnostic only; no mount or write operations.
        self._section_heading_in(storage_tab, "Úložiště a mapování oddílů", "Přehled volného místa, kernel partition table, připojených souborových systémů a Android storage volumes. Pro další chráněné cesty otevři ADB / Root / Shell.")
        storage_card = self._card(storage_tab, "Cílové zařízení", "Vyber autorizované ADB zařízení. Některé výrobní ROM omezují viditelnost blokových zařízení.")
        storage_card.pack(fill="x", pady=(0, 12))
        srow = tk.Frame(storage_card, bg=PANEL)
        srow.pack(fill="x", padx=14, pady=14)
        self.storage_target = tk.StringVar()
        self.storage_combo = ttk.Combobox(srow, textvariable=self.storage_target, state="readonly", width=48)
        self.storage_combo.pack(side="left", padx=(0, 8))
        self._button(srow, "Obnovit zařízení", self._refresh_management_targets).pack(side="left")
        self._button(srow, "Načíst úložiště a oddíly", self._load_storage_inspection, True).pack(side="left", padx=8)
        storage_out = self._card(storage_tab, "Výsledky inspekce", "Výpis mountů a názvů oddílů může odhalit strukturu zařízení. Systémové oblasti jsou pouze čtené.")
        storage_out.pack(fill="both", expand=True)
        self.storage_output = tk.Text(storage_out, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                      relief="flat", font=("Consolas", 9), wrap="none")
        self.storage_output.pack(fill="both", expand=True, padx=14, pady=12)
        self._set_text(self.storage_output, "Vyber zařízení a spusť inspekci úložiště.")

        # Reboot actions change device state but do not modify user data or partitions.
        self._section_heading_in(control_tab, "Restart do servisních režimů", "Restart může přerušit probíhající práci. Každý režim vyžaduje samostatné potvrzení.")
        control_card = self._card(control_tab, "Cílové zařízení", "Dostupné pouze pro autorizované ADB zařízení ve stavu device.")
        control_card.pack(fill="x", pady=(0, 12))
        crow = tk.Frame(control_card, bg=PANEL)
        crow.pack(fill="x", padx=14, pady=14)
        self.control_target = tk.StringVar()
        self.control_combo = ttk.Combobox(crow, textvariable=self.control_target, state="readonly", width=48)
        self.control_combo.pack(side="left", padx=(0, 8))
        self._button(crow, "Obnovit zařízení", self._refresh_management_targets).pack(side="left")
        reboot_card = self._card(control_tab, "Dostupné cíle", "FastbootD je Android userspace fastboot, nikoliv klasický bootloader Fastboot.")
        reboot_card.pack(fill="x", pady=(0, 12))
        rrow = tk.Frame(reboot_card, bg=PANEL)
        rrow.pack(fill="x", padx=14, pady=14)
        for label, target in (("Restart systému", "System"), ("Recovery", "Recovery"),
                              ("Bootloader", "Bootloader"), ("FastbootD", "FastbootD")):
            self._button(rrow, label, lambda mode=target: self._reboot_device(mode)).pack(side="left", padx=(0, 8))
        control_out = self._card(control_tab, "Stav příkazu", "Odeslání příkazu nepotvrzuje, že zařízení úspěšně nabootovalo do cílového režimu.")
        control_out.pack(fill="both", expand=True)
        self.control_output = tk.Text(control_out, height=8, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                      relief="flat", font=("Consolas", 9), wrap="word")
        self.control_output.pack(fill="both", expand=True, padx=14, pady=12)
        self._set_text(self.control_output, "Vyber zařízení. Restart se provede až po potvrzení.")
        self._build_privilege_tab(privilege_tab)
        self._build_permissions_tab(permissions_tab)
        self._refresh_management_targets()

    @staticmethod
    def _section_heading_in(parent, title: str, subtitle: str):
        tk.Label(parent, text=title, bg=BG, fg=TEXT, font=("Segoe UI", 17, "bold")).pack(anchor="w", pady=(2, 4))
        tk.Label(parent, text=subtitle, bg=BG, fg=MUTED, font=("Segoe UI", 9), wraplength=950, justify="left").pack(anchor="w", pady=(0, 12))


    def _build_adb_connection_tab(self, parent):
        """Build the ADB server, live watch, port mapping and performance workspace."""
        workspace = ttk.Notebook(parent)
        workspace.pack(fill="both", expand=True)
        server_tab = tk.Frame(workspace, bg=BG)
        ports_tab = tk.Frame(workspace, bg=BG)
        performance_tab = tk.Frame(workspace, bg=BG)
        workspace.add(server_tab, text="Server, mDNS & Live Watch")
        workspace.add(ports_tab, text="TCP mapování")
        workspace.add(performance_tab, text="Perfetto & baterie")
        parent = server_tab
        self._section_heading_in(
            parent, "ADB server a síťová spojení",
            "Správa lokálního ADB serveru, vyhledávání zabezpečených Wireless Debugging služeb, QR párování a živé sledování připojených zařízení.",
        )
        server_card = self._card(
            parent, "ADB server",
            "Restart serveru krátce odpojí všechna ADB zařízení a může ovlivnit jiné nástroje používající port 5037.",
        )
        server_card.pack(fill="x", pady=(0, 10))
        server_actions = tk.Frame(server_card, bg=PANEL)
        server_actions.pack(fill="x", padx=14, pady=12)
        self._button(server_actions, "Stav serveru", self._adb_server_status, True).pack(side="left", padx=(0, 8))
        self._button(server_actions, "Spustit", self._adb_server_start).pack(side="left", padx=4)
        self._button(server_actions, "Restartovat", self._adb_server_restart).pack(side="left", padx=4)
        self._button(server_actions, "Znovu připojit offline", self._adb_server_reconnect_offline).pack(side="left", padx=4)
        server_mdns = tk.Frame(server_card, bg=PANEL)
        server_mdns.pack(fill="x", padx=14, pady=(0, 12))
        self._button(server_mdns, "Ověřit mDNS", self._adb_mdns_check).pack(side="left", padx=(0, 8))
        self._button(server_mdns, "Rychlá kontrola zdraví", self._adb_mdns_health_check, True).pack(side="left", padx=4)
        self._button(server_mdns, "Vyhledat ADB služby v síti", self._adb_mdns_services).pack(side="left", padx=4)
        self._button(server_mdns, "Připojit vybranou službu", self._adb_mdns_connect_selected).pack(side="left", padx=4)
        self._button(server_mdns, "QR Wireless Pairing", self._adb_qr_pairing).pack(side="left", padx=4)
        self.adb_mdns_tree = ttk.Treeview(
            server_card, columns=("instance", "service", "endpoint"), show="headings", height=3,
        )
        self.adb_mdns_tree.heading("instance", text="Zařízení / instance")
        self.adb_mdns_tree.heading("service", text="Typ služby")
        self.adb_mdns_tree.heading("endpoint", text="Adresa")
        self.adb_mdns_tree.column("instance", width=190)
        self.adb_mdns_tree.column("service", width=220)
        self.adb_mdns_tree.column("endpoint", width=170)
        self.adb_mdns_tree.pack(fill="x", padx=14, pady=(0, 12))
        self.adb_mdns_rows: dict[str, object] = {}

        watch_card = self._card(
            parent, "Live Device Watch",
            "Živý proud `adb track-devices -l` sleduje připojení, odpojení a změny autorizace bez opakovaného pollingu. Sledování se spustí pouze ručně.",
        )
        watch_card.pack(fill="both", expand=True, pady=(0, 10))
        watch_actions = tk.Frame(watch_card, bg=PANEL)
        watch_actions.pack(fill="x", padx=14, pady=(10, 6))
        self._button(watch_actions, "Spustit sledování", self._adb_device_watch_start, True).pack(side="left", padx=(0, 8))
        self._button(watch_actions, "Zastavit", self._adb_device_watch_stop).pack(side="left", padx=4)
        self.device_watch_state_var = tk.StringVar(value="Sledování je vypnuté.")
        tk.Label(watch_actions, textvariable=self.device_watch_state_var, bg=PANEL, fg=MUTED).pack(side="right", padx=6)
        self.adb_device_watch_tree = ttk.Treeview(
            watch_card, columns=("serial", "state", "details"), show="headings", height=4,
        )
        self.adb_device_watch_tree.heading("serial", text="SERIAL")
        self.adb_device_watch_tree.heading("state", text="STAV")
        self.adb_device_watch_tree.heading("details", text="PODROBNOSTI")
        self.adb_device_watch_tree.column("serial", width=230, stretch=False)
        self.adb_device_watch_tree.column("state", width=110, stretch=False)
        self.adb_device_watch_tree.column("details", width=460)
        self.adb_device_watch_tree.pack(fill="both", expand=True, padx=14, pady=(0, 12))

        parent = ports_tab
        self._section_heading_in(
            parent, "ADB TCP mapování",
            "Forward: port počítače → telefon. Reverse: port telefonu → lokální služba počítače. Mapování je vždy vázáno na vybrané autorizované zařízení.",
        )
        port_card = self._card(
            parent, "TCP přesměrování (forward / reverse)",
            "Forward: port počítače → port telefonu. Reverse: port telefonu → lokální služba počítače. Mapování je vždy vázáno na vybrané autorizované zařízení.",
        )
        port_card.pack(fill="both", expand=True, pady=(0, 10))
        target_row = tk.Frame(port_card, bg=PANEL)
        target_row.pack(fill="x", padx=14, pady=(12, 8))
        tk.Label(target_row, text="Cílové zařízení", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 8))
        self.adb_connection_target = tk.StringVar()
        self.adb_connection_combo = ttk.Combobox(
            target_row, textvariable=self.adb_connection_target, state="readonly", width=42,
        )
        self.adb_connection_combo.pack(side="left", padx=(0, 8))
        self._button(target_row, "Obnovit zařízení", self._refresh_management_targets).pack(side="left")

        map_row = tk.Frame(port_card, bg=PANEL)
        map_row.pack(fill="x", padx=14, pady=(0, 8))
        tk.Label(map_row, text="Směr", bg=PANEL, fg=MUTED).grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.adb_mapping_direction = tk.StringVar(value="forward")
        ttk.Combobox(
            map_row, textvariable=self.adb_mapping_direction, state="readonly", width=18,
            values=("forward", "reverse"),
        ).grid(row=1, column=0, sticky="w", padx=(0, 12))
        tk.Label(map_row, text="Port počítače", bg=PANEL, fg=MUTED).grid(row=0, column=1, sticky="w", padx=(0, 8))
        self.adb_host_port = tk.StringVar(value="6100")
        ttk.Entry(map_row, textvariable=self.adb_host_port, width=12).grid(row=1, column=1, sticky="w", padx=(0, 12), ipady=5)
        tk.Label(map_row, text="Port telefonu", bg=PANEL, fg=MUTED).grid(row=0, column=2, sticky="w", padx=(0, 8))
        self.adb_device_port = tk.StringVar(value="7100")
        ttk.Entry(map_row, textvariable=self.adb_device_port, width=12).grid(row=1, column=2, sticky="w", padx=(0, 12), ipady=5)
        self._button(map_row, "Vytvořit mapování", self._adb_mapping_add, True).grid(row=1, column=3, sticky="w", padx=(4, 0))

        list_actions = tk.Frame(port_card, bg=PANEL)
        list_actions.pack(fill="x", padx=14, pady=(0, 8))
        self._button(list_actions, "Obnovit mapování", self._adb_mapping_refresh).pack(side="left", padx=(0, 8))
        self._button(list_actions, "Odstranit vybrané", self._adb_mapping_remove).pack(side="left", padx=4)

        self.adb_mapping_tree = ttk.Treeview(
            port_card, columns=("direction", "local", "remote"), show="headings", height=7,
        )
        self.adb_mapping_tree.heading("direction", text="Směr")
        self.adb_mapping_tree.heading("local", text="Lokální endpoint")
        self.adb_mapping_tree.heading("remote", text="Vzdálený endpoint")
        self.adb_mapping_tree.column("direction", width=110, stretch=False)
        self.adb_mapping_tree.column("local", width=180)
        self.adb_mapping_tree.column("remote", width=180)
        self.adb_mapping_tree.pack(fill="both", expand=True, padx=14, pady=(0, 8))
        self.adb_mapping_rows: dict[str, ADBPortMapping] = {}

        output_card = self._card(parent, "Výstup a mDNS služby", "Výpis mDNS může obsahovat lokální síťové adresy. Sdílej ho pouze s důvěryhodnými osobami.")
        output_card.pack(fill="both", expand=True)
        self.adb_connection_output = tk.Text(
            output_card, height=7, bg=PANEL, fg=TEXT, insertbackground=TEXT,
            relief="flat", font=("Consolas", 9), wrap="word",
        )
        self.adb_connection_output.pack(fill="both", expand=True, padx=14, pady=12)
        self._set_text(self.adb_connection_output, "Vyber autorizované ADB zařízení pro správu TCP mapování.")

        self._build_performance_diagnostics_tab(performance_tab)

    def _build_performance_diagnostics_tab(self, parent):
        self._section_heading_in(
            parent, "Výkonnostní a energetická diagnostika",
            "Perfetto ukládá systémovou časovou stopu lokálně. Batterystats čte historii spotřeby bez resetu měření nebo změny nastavení telefonu.",
        )
        perfetto_card = self._card(
            parent, "Perfetto System Trace Recorder",
            "Záznam může mírně zatížit zařízení a obsahovat názvy procesů či systémové události. Délka je omezena na 300 sekund.",
        )
        perfetto_card.pack(fill="x", pady=(0, 12))
        row = tk.Frame(perfetto_card, bg=PANEL)
        row.pack(fill="x", padx=14, pady=12)
        tk.Label(row, text="Délka (s)", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 6))
        self.perfetto_duration_var = tk.StringVar(value="15")
        ttk.Entry(row, textvariable=self.perfetto_duration_var, width=7).pack(side="left", padx=(0, 12), ipady=5)
        tk.Label(row, text="Kategorie", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 6))
        self.perfetto_categories_var = tk.StringVar(value="sched,freq,gfx,view,am,wm")
        ttk.Entry(row, textvariable=self.perfetto_categories_var, width=42).pack(side="left", fill="x", expand=True, padx=(0, 8), ipady=5)
        self._button(row, "Zaznamenat stopu…", self._perfetto_record, True).pack(side="left")
        profile_row = tk.Frame(perfetto_card, bg=PANEL)
        profile_row.pack(fill="x", padx=14, pady=(0, 8))
        tk.Label(profile_row, text="Profil", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 8))
        self.perfetto_profile_var = tk.StringVar(value=self.perfetto_profile_library.names()[0])
        ttk.Combobox(
            profile_row, textvariable=self.perfetto_profile_var, state="readonly", width=36,
            values=(*self.perfetto_profile_library.names(), "Vlastní kategorie"),
        ).pack(side="left", padx=(0, 8))
        self._button(profile_row, "Použít profil", self._perfetto_apply_profile).pack(side="left", padx=(0, 8))
        self._button(profile_row, "Ověřit kategorie zařízení", self._perfetto_check_profile, True).pack(side="left")
        perfetto_help = tk.Label(
            perfetto_card, text="Povolené kategorie: sched, freq, gfx, view, am, wm, input, binder_driver, dalvik, power, camera, audio, memory, disk, idle.",
            bg=PANEL, fg=MUTED, wraplength=900, justify="left",
        )
        perfetto_help.pack(anchor="w", padx=14, pady=(0, 8))
        self.perfetto_output = tk.Text(
            perfetto_card, height=4, bg=PANEL, fg=TEXT, insertbackground=TEXT,
            relief="flat", font=("Consolas", 9), wrap="word",
        )
        self.perfetto_output.pack(fill="x", padx=14, pady=(0, 12))
        self._set_text(self.perfetto_output, "Výsledky Perfetto záznamu se zobrazí zde.")

        battery_card = self._card(
            parent, "Batterystats History",
            "Checkin exportuje strojově čitelný CSV výstup. Charged načte souhrn pro jeden balíček. ACID FLASH nikdy nespustí `dumpsys batterystats --reset`.",
        )
        battery_card.pack(fill="both", expand=True, pady=(0, 10))
        battery_row = tk.Frame(battery_card, bg=PANEL)
        battery_row.pack(fill="x", padx=14, pady=(12, 8))
        self.battery_stats_mode_var = tk.StringVar(value="checkin")
        ttk.Combobox(
            battery_row, textvariable=self.battery_stats_mode_var, state="readonly", width=14,
            values=("checkin", "charged"),
        ).pack(side="left", padx=(0, 8))
        self.battery_stats_package_var = tk.StringVar()
        ttk.Entry(battery_row, textvariable=self.battery_stats_package_var, width=34).pack(side="left", padx=(0, 8), ipady=5)
        self._button(battery_row, "Načíst Batterystats", self._battery_stats_capture, True).pack(side="left", padx=(0, 8))
        self._button(battery_row, "Exportovat…", self._battery_stats_export).pack(side="left")
        trend_row = tk.Frame(battery_card, bg=PANEL)
        trend_row.pack(fill="x", padx=14, pady=(0, 8))
        self._button(trend_row, "Uložit časovaný snímek JSON", self._battery_stats_save_snapshot).pack(side="left", padx=(0, 8))
        self._button(trend_row, "Vyhodnotit trend ze snímků…", self._battery_trend_analyze, True).pack(side="left", padx=4)
        self._button(trend_row, "Exportovat trend CSV", self._battery_trend_export).pack(side="left", padx=4)
        self.battery_stats_output = tk.Text(
            battery_card, height=10, bg=PANEL, fg=TEXT, insertbackground=TEXT,
            relief="flat", font=("Consolas", 9), wrap="word",
        )
        self.battery_stats_output.pack(fill="both", expand=True, padx=14, pady=(0, 8))
        self._set_text(self.battery_stats_output, "Vyber autorizované ADB zařízení v hlavní kartě Správa zařízení. Režim charged vyžaduje název balíčku Android.")
        self.battery_trend_output = tk.Text(
            battery_card, height=6, bg=PANEL, fg=TEXT, insertbackground=TEXT,
            relief="flat", font=("Consolas", 9), wrap="word",
        )
        self.battery_trend_output.pack(fill="x", padx=14, pady=(0, 8))
        self._set_text(self.battery_trend_output, "Trend vyžaduje alespoň dva uložené JSON snímky stejného zařízení.")
        self.battery_trend_canvas = tk.Canvas(battery_card, height=120, bg=PANEL, highlightthickness=0)
        self.battery_trend_canvas.pack(fill="x", padx=14, pady=(0, 12))

    def _adb_connection_done(self, result, error, heading="ADB"):
        output = f"{heading}\n{'=' * 68}\n"
        if error:
            output += f"CHYBA: {error}"
            self.status.set(f"{heading}: chyba")
        else:
            output += str(result)
            self.status.set(f"{heading}: dokončeno")
        widget = getattr(self, "adb_connection_output", None)
        if widget and widget.winfo_exists():
            self._set_text(widget, output)
        if error:
            messagebox.showerror(heading, error)

    def _adb_run_background(self, label, task, heading=None):
        return self._start_background_task(
            label, task,
            lambda result, error: self._adb_connection_done(result, error, heading or label),
        )

    def _adb_server_status(self):
        def task():
            status = self.adb_connection_manager.server_status()
            return "\n".join((
                f"Verze ADB: {status.version or 'neznámá / starší Platform-Tools'}",
                f"mDNS zapnuto: {'ano' if status.mdns_enabled is True else 'ne' if status.mdns_enabled is False else 'nezjištěno'}",
                f"mDNS backend: {status.mdns_backend or 'nezjištěn'}",
                "", status.raw_output,
            ))
        self._adb_run_background("Stav ADB serveru", task)

    def _adb_server_start(self):
        self._adb_run_background("Spuštění ADB serveru", self.adb_connection_manager.start_server)

    def _adb_server_restart(self):
        if not messagebox.askyesno(
            "Restart ADB serveru",
            "Restart odpojí všechna aktuálně připojená ADB zařízení. Pokračovat?",
        ):
            return
        self._adb_run_background("Restart ADB serveru", self.adb_connection_manager.restart_server)

    def _adb_server_reconnect_offline(self):
        self._adb_run_background(
            "Opětovné připojení offline zařízení", self.adb_connection_manager.reconnect_offline,
        )

    def _adb_qr_pairing(self):
        if self.background_busy:
            messagebox.showinfo("QR Wireless Pairing", "Jiná přenosová nebo servisní operace právě běží.")
            return
        self._start_background_task(
            "QR Wireless Pairing",
            self.adb_connection_manager.start_qr_pairing,
            self._adb_qr_pairing_done,
        )

    def _adb_qr_pairing_done(self, process, error):
        if error:
            self._adb_connection_done(None, error, "QR Wireless Pairing")
            return
        self._adb_connection_done("Interaktivní ADB QR konzole byla spuštěna.", None, "QR Wireless Pairing")
        messagebox.showinfo(
            "QR Wireless Pairing",
            "V novém okně konzole se zobrazí QR kód.\n\n"
            "Na telefonu otevři Nastavení → Možnosti pro vývojáře → Bezdrátové ladění → Párovat zařízení pomocí QR kódu.\n"
            "QR kód nesdílej ani neukládej jako veřejný obrázek; obsahuje dočasné párovací údaje.\n\n"
            "Po úspěšném spárování vyhledej ADB služby přes mDNS a připoj TLS connect službu.",
        )

    def _adb_device_watch_start(self):
        if self.device_watch_running:
            messagebox.showinfo("Live Device Watch", "Sledování už běží.")
            return
        try:
            started = self.adb_device_watch.start(
                lambda snapshot: self.device_watch_queue.put(("snapshot", snapshot)),
                lambda error: self.device_watch_queue.put(("error", error)),
            )
        except ADBDeviceWatchError as exc:
            messagebox.showerror("Live Device Watch", str(exc))
            return
        if not started:
            messagebox.showinfo("Live Device Watch", "Sledování už běží.")
            return
        self.device_watch_running = True
        if hasattr(self, "device_watch_state_var"):
            self.device_watch_state_var.set("Živé sledování běží…")
        self._adb_device_watch_poll()

    def _adb_device_watch_stop(self):
        try:
            stopped = self.adb_device_watch.stop(timeout=2.0)
        except Exception as exc:
            messagebox.showerror("Live Device Watch", str(exc))
            stopped = False
        self.device_watch_running = False
        if hasattr(self, "device_watch_state_var"):
            self.device_watch_state_var.set("Sledování zastaveno." if stopped else "Ukončování sledování…")
        if self.device_watch_after is not None:
            try:
                self.root.after_cancel(self.device_watch_after)
            except Exception:
                pass
            self.device_watch_after = None

    def _adb_device_watch_poll(self):
        try:
            while True:
                kind, payload = self.device_watch_queue.get_nowait()
                if kind == "error":
                    self.device_watch_running = False
                    if hasattr(self, "device_watch_state_var"):
                        self.device_watch_state_var.set(f"Chyba: {payload}")
                    self.status.set(f"Live Device Watch: {payload}")
                    self.adb_device_watch.stop(timeout=0.5)
                    continue
                if not hasattr(self, "adb_device_watch_tree") or not self.adb_device_watch_tree.winfo_exists():
                    continue
                tree = self.adb_device_watch_tree
                tree.delete(*tree.get_children())
                if not payload:
                    tree.insert("", "end", values=("—", "odpojeno", "Nejsou připojena žádná ADB zařízení."))
                for device in payload:
                    details = "  ".join(f"{key}={value}" for key, value in device.details)
                    tree.insert("", "end", values=(device.serial, device.state, details))
                if hasattr(self, "device_watch_state_var"):
                    self.device_watch_state_var.set(f"Aktuálně: {len(payload)} zařízení")
                self.status.set(f"Live Device Watch: {len(payload)} zařízení")
        except queue.Empty:
            pass
        if self.device_watch_running and self.root.winfo_exists():
            self.device_watch_after = self.root.after(250, self._adb_device_watch_poll)
        else:
            self.device_watch_after = None

    def _perfetto_apply_profile(self):
        name = self.perfetto_profile_var.get().strip()
        if name == "Vlastní kategorie":
            return
        try:
            profile = self.perfetto_profile_library.by_name(name)
        except PerfettoProfileError as exc:
            messagebox.showerror("Perfetto profil", str(exc))
            return
        self.perfetto_categories_var.set(",".join(profile.categories))
        self.status.set(f"Perfetto profil vybrán: {profile.name}")

    def _perfetto_check_profile(self):
        serial = self._management_serial(self.adb_connection_target)
        if not serial:
            return
        name = self.perfetto_profile_var.get().strip()
        if name == "Vlastní kategorie":
            messagebox.showinfo("Perfetto", "Vlastní kategorie se ověřují při ručním záznamu. Vyber jeden z připravených profilů.")
            return
        self._start_background_task(
            "Ověření Perfetto profilu",
            lambda: self.perfetto_profile_library.resolve(
                self.perfetto_profile_library.by_name(name),
                self.perfetto_recorder.available_categories(serial),
            ),
            self._perfetto_profile_check_done,
        )

    def _perfetto_profile_check_done(self, result, error):
        if error:
            self._set_text_if_exists("perfetto_output", f"Ověření profilu selhalo\n\n{error}")
            messagebox.showerror("Perfetto profil", error)
            return
        lines = [
            f"Profil: {result.profile.name}",
            f"Podporované kategorie: {', '.join(result.supported_categories)}",
            f"Nedostupné kategorie: {', '.join(result.unavailable_categories) or 'žádné'}",
            "Kategorie byly zjištěny přímo z cílového zařízení přes atrace.",
        ]
        self._set_text_if_exists("perfetto_output", "\n".join(lines))
        self.perfetto_categories_var.set(",".join(result.supported_categories))
        self.status.set(f"Perfetto profil ověřen: {result.profile.name}")

    def _perfetto_record(self):
        serial = self._management_serial(self.adb_connection_target)
        if not serial:
            return
        try:
            duration = int(self.perfetto_duration_var.get().strip())
        except (ValueError, AttributeError):
            messagebox.showerror("Perfetto", "Délka záznamu musí být celé číslo od 1 do 300 sekund.")
            return
        name = self.perfetto_profile_var.get().strip() if hasattr(self, "perfetto_profile_var") else "Vlastní kategorie"
        custom = name == "Vlastní kategorie"
        if custom:
            categories = tuple(item.strip() for item in self.perfetto_categories_var.get().split(",") if item.strip())
            profile = None
        else:
            try:
                profile = self.perfetto_profile_library.by_name(name)
            except PerfettoProfileError as exc:
                messagebox.showerror("Perfetto", str(exc))
                return
            categories = profile.categories
        path = filedialog.asksaveasfilename(
            title="Uložit Perfetto trace", defaultextension=".pftrace",
            filetypes=[("Perfetto trace", "*.pftrace")],
        )
        if not path:
            return
        if Path(path).exists():
            messagebox.showerror("Perfetto", "Soubor už existuje; nebude přepsán.")
            return
        if not messagebox.askyesno(
            "Potvrdit Perfetto záznam",
            f"Zařízení: {serial}\nDélka: {duration} sekund\nProfil: {name}\nKategorie: {', '.join(categories)}\n\n"
            "U profilu ACID FLASH nejprve ověří dostupné atrace kategorie na zařízení a nepodporované vynechá. "
            "Systémový trace může zachytit názvy procesů a výkonové události a krátce zatížit zařízení. Pokračovat?",
        ):
            return

        def task():
            resolved = None
            selected = categories
            if profile is not None:
                available = self.perfetto_recorder.available_categories(serial)
                resolved = self.perfetto_profile_library.resolve(profile, available)
                selected = resolved.supported_categories
            result = self.perfetto_recorder.record(serial, path, duration, selected)
            return result, resolved

        self._start_background_task("Perfetto System Trace", task, self._perfetto_record_done)

    def _perfetto_record_done(self, payload, error):
        if error:
            messagebox.showerror("Perfetto", error)
            self.status.set("Perfetto záznam selhal.")
            return
        if isinstance(payload, tuple):
            result, resolved = payload
        else:
            result, resolved = payload, None
        text = (
            f"Perfetto záznam uložen\nSoubor: {result.output_path}\nZařízení: {result.serial}\n"
            f"Délka: {result.duration_seconds} s\nKategorie: {', '.join(getattr(result, 'categories', ())) or 'neuvedeny'}\n"
            f"Velikost: {result.size_bytes:,} B\nSHA-256: {result.sha256}"
        )
        if resolved and resolved.unavailable_categories:
            text += f"\nVynechané nepodporované kategorie: {', '.join(resolved.unavailable_categories)}"
        if result.cleanup_warning:
            text += f"\n\nUpozornění: vzdálený dočasný soubor se nepodařilo potvrdit jako odstraněný: {result.cleanup_warning}"
        self._set_text_if_exists("perfetto_output", text)
        self.status.set(f"Perfetto trace uložen: {result.output_path.name}")
        messagebox.showinfo("Perfetto", text)

    def _battery_stats_capture(self):
        serial = self._management_serial(self.adb_connection_target)
        if not serial:
            return
        mode = self.battery_stats_mode_var.get().strip()
        package = self.battery_stats_package_var.get().strip() or None
        if mode == "charged" and not package:
            messagebox.showinfo("Batterystats", "Pro režim charged zadej název balíčku Android.")
            return
        self._start_background_task(
            "Načtení Batterystats",
            lambda: self.battery_stats_manager.capture(serial, mode=mode, package=package),
            self._battery_stats_capture_done,
        )

    def _battery_stats_capture_done(self, report, error):
        if error:
            self._set_text_if_exists("battery_stats_output", f"NAČTENÍ BATTERYSTATS SELHALO\n\n{error}")
            messagebox.showerror("Batterystats", error)
            self.status.set("Batterystats načtení selhalo.")
            return
        self.battery_stats_last_report = report
        self._set_text_if_exists("battery_stats_output", report.render_text())
        self.status.set(f"Batterystats načteno: {report.serial} | {report.mode}")

    def _battery_stats_export(self):
        report = self.battery_stats_last_report
        if report is None:
            messagebox.showinfo("Batterystats", "Nejdřív načti Batterystats.")
            return
        suffix = ".csv" if report.mode == "checkin" else ".txt"
        filetypes = [("CSV Batterystats", "*.csv")] if suffix == ".csv" else [("Textový report", "*.txt")]
        path = filedialog.asksaveasfilename(
            title="Exportovat Batterystats", defaultextension=suffix, filetypes=filetypes,
        )
        if not path:
            return
        self._start_background_task(
            "Export Batterystats",
            lambda: self.battery_stats_manager.export(report, path),
            self._battery_stats_export_done,
        )

    def _battery_stats_export_done(self, saved, error):
        if error:
            messagebox.showerror("Batterystats", error)
            self.status.set("Export Batterystats selhal.")
            return
        self.status.set(f"Batterystats exportován: {saved}")
        messagebox.showinfo("Batterystats", f"Soubor uložen:\n{saved}")

    def _battery_stats_save_snapshot(self):
        report = self.battery_stats_last_report
        if report is None or report.mode != "checkin":
            messagebox.showinfo("Batterystats", "Nejdřív načti Batterystats v režimu checkin.")
            return
        path = filedialog.asksaveasfilename(
            title="Uložit časovaný Batterystats snapshot", defaultextension=".json",
            filetypes=[("Batterystats snapshot JSON", "*.json")],
        )
        if not path:
            return
        if Path(path).exists():
            messagebox.showerror("Batterystats", "Soubor už existuje; nebude přepsán.")
            return
        self._start_background_task(
            "Uložení Batterystats snapshotu",
            lambda: self.battery_trend_analyzer.save_snapshot(report, path),
            self._battery_stats_snapshot_done,
        )

    def _battery_stats_snapshot_done(self, saved, error):
        if error:
            messagebox.showerror("Batterystats snapshot", error)
            return
        self.status.set(f"Batterystats snapshot uložen: {saved}")
        messagebox.showinfo("Batterystats snapshot", f"Snímek uložen:\n{saved}")

    def _battery_trend_analyze(self):
        paths = filedialog.askopenfilenames(
            title="Vyber časované Batterystats snapshoty stejného zařízení",
            filetypes=[("Batterystats snapshot JSON", "*.json"), ("Všechny soubory", "*.*")],
        )
        if not paths:
            return
        self._start_background_task(
            "Analýza trendu baterie",
            lambda: self.battery_trend_analyzer.build_from_files(paths),
            self._battery_trend_analyze_done,
        )

    def _battery_trend_analyze_done(self, trend, error):
        if error:
            self._set_text_if_exists("battery_trend_output", f"ANALÝZA TRENDU SELHALA\n\n{error}")
            messagebox.showerror("Trend baterie", error)
            self.status.set("Analýza trendu baterie selhala.")
            return
        self.battery_trend_last_result = trend
        self._set_text_if_exists("battery_trend_output", trend.render_text())
        self._battery_trend_draw(trend)
        self.status.set(f"Trend baterie: {len(trend.samples)} snímků | {trend.net_change_percentage_points:+d} p. b.")

    def _battery_trend_draw(self, trend):
        canvas = getattr(self, "battery_trend_canvas", None)
        if canvas is None or not canvas.winfo_exists():
            return
        canvas.delete("all")
        width = max(canvas.winfo_width(), 500)
        height = max(canvas.winfo_height(), 120)
        left, right, top, bottom = 44, width - 18, 12, height - 24
        for level in (0, 25, 50, 75, 100):
            y = bottom - (level / 100) * (bottom - top)
            canvas.create_line(left, y, right, y, fill="#344054", dash=(2, 3))
            canvas.create_text(left - 8, y, text=str(level), fill=MUTED, anchor="e", font=("Segoe UI", 8))
        points = trend.samples
        if len(points) == 1:
            x_values = [left]
        else:
            x_values = [left + index * (right - left) / (len(points) - 1) for index in range(len(points))]
        coords = []
        for x, point in zip(x_values, points):
            y = bottom - (point.level_percent / 100) * (bottom - top)
            coords.extend((x, y))
            canvas.create_oval(x - 3, y - 3, x + 3, y + 3, fill=ACCENT, outline="")
        if len(coords) >= 4:
            canvas.create_line(*coords, fill=ACCENT, width=2, smooth=False)
        canvas.create_text(left, height - 8, text=points[0].captured_at.strftime("%m-%d %H:%M"), fill=MUTED, anchor="w", font=("Segoe UI", 8))
        canvas.create_text(right, height - 8, text=points[-1].captured_at.strftime("%m-%d %H:%M"), fill=MUTED, anchor="e", font=("Segoe UI", 8))

    def _battery_trend_export(self):
        trend = self.battery_trend_last_result
        if trend is None:
            messagebox.showinfo("Trend baterie", "Nejdřív vyhodnoť trend z alespoň dvou JSON snímků.")
            return
        path = filedialog.asksaveasfilename(
            title="Exportovat trend baterie", defaultextension=".csv",
            filetypes=[("CSV", "*.csv")],
        )
        if not path:
            return
        self._start_background_task(
            "Export trendu baterie",
            lambda: self.battery_trend_analyzer.export_csv(trend, path),
            lambda saved, error: self._battery_trend_export_done(saved, error),
        )

    def _battery_trend_export_done(self, saved, error):
        if error:
            messagebox.showerror("Trend baterie", error)
            return
        self.status.set(f"Trend baterie exportován: {saved}")

    def _adb_mdns_check(self):
        self._adb_run_background("Kontrola mDNS", self.adb_connection_manager.mdns_check)

    def _adb_mdns_health_check(self):
        self._start_background_task(
            "ADB / mDNS health check",
            self.adb_connection_manager.health_check,
            self._adb_mdns_health_check_done,
        )

    def _adb_mdns_health_check_done(self, report, error):
        if error:
            self._adb_connection_done(None, error, "ADB / mDNS health")
            return
        self._adb_connection_done(report.render_text(), None, "ADB / mDNS health")

    def _adb_mdns_services(self):
        self._start_background_task(
            "Vyhledání mDNS služeb",
            self.adb_connection_manager.mdns_services,
            self._adb_mdns_services_done,
        )

    def _adb_mdns_services_done(self, services, error):
        if error:
            self._adb_connection_done(None, error, "ADB mDNS")
            return
        if self.adb_mdns_tree.winfo_exists():
            self.adb_mdns_tree.delete(*self.adb_mdns_tree.get_children())
            self.adb_mdns_rows.clear()
            for service in services:
                iid = self.adb_mdns_tree.insert(
                    "", "end", values=(service.instance, service.service_type, service.endpoint),
                )
                self.adb_mdns_rows[iid] = service
        summary = (
            "Nebyla nalezena žádná ADB mDNS služba. Ověř Wireless Debugging, stejnou Wi-Fi síť a podporu mDNS v ADB serveru."
            if not services else "\n".join(
                f"{service.instance}  |  {service.service_type}  |  {service.endpoint}"
                for service in services
            )
        )
        self._adb_connection_done(summary, None, f"ADB mDNS ({len(services)} služeb)")

    def _adb_mdns_connect_selected(self):
        selection = self.adb_mdns_tree.selection() if self.adb_mdns_tree.winfo_exists() else ()
        if not selection:
            messagebox.showinfo("ADB mDNS", "Nejprve vyber nalezenou službu.")
            return
        service = self.adb_mdns_rows.get(selection[0])
        if service is None:
            messagebox.showerror("ADB mDNS", "Vybraná služba už není v aktuálním seznamu. Znovu vyhledej mDNS služby.")
            return
        if service.service_type != "_adb-tls-connect._tcp":
            messagebox.showinfo(
                "ADB mDNS",
                "Tato položka je párovací služba. Připojovací TLS službu vyber po dokončení párování v telefonu.",
            )
            return
        self._adb_run_background(
            "Připojení mDNS zařízení",
            lambda: self.adb_connection_manager.connect_mdns_service(service),
            "ADB mDNS připojení",
        )

    def _adb_mapping_refresh(self):
        serial = self._management_serial(self.adb_connection_target)
        if not serial:
            return
        self._start_background_task(
            "Načtení TCP mapování",
            lambda: (self.adb_connection_manager.list_forwards(serial), self.adb_connection_manager.list_reverses(serial)),
            lambda result, error: self._adb_mapping_refresh_done(serial, result, error),
        )

    def _adb_mapping_refresh_done(self, serial, result, error):
        if error:
            self._adb_connection_done(None, error, "TCP mapování")
            return
        if not self.adb_mapping_tree.winfo_exists():
            return
        self.adb_mapping_tree.delete(*self.adb_mapping_tree.get_children())
        self.adb_mapping_rows.clear()
        forwards, reverses = result
        for mapping in [*forwards, *reverses]:
            direction = "Host → Device" if mapping.direction == "forward" else "Device → Host"
            iid = self.adb_mapping_tree.insert("", "end", values=(direction, mapping.local, mapping.remote))
            self.adb_mapping_rows[iid] = mapping
        self._adb_connection_done(
            f"Zařízení: {serial}\nNačteno mapování: {len(forwards)} forward, {len(reverses)} reverse.",
            None, "TCP mapování",
        )

    def _adb_mapping_add(self):
        serial = self._management_serial(self.adb_connection_target)
        if not serial:
            return
        direction = self.adb_mapping_direction.get().strip()
        host_port = self.adb_host_port.get().strip()
        device_port = self.adb_device_port.get().strip()
        if direction == "forward":
            task = lambda: self.adb_connection_manager.add_forward(serial, host_port, device_port)
        elif direction == "reverse":
            task = lambda: self.adb_connection_manager.add_reverse(serial, device_port, host_port)
        else:
            messagebox.showerror("TCP mapování", "Vyber směr forward nebo reverse.")
            return
        self._start_background_task(
            "Vytvoření TCP mapování", task,
            lambda result, error: self._adb_mapping_action_done(result, error, "Vytvoření mapování", serial),
        )

    def _adb_mapping_action_done(self, result, error, heading, serial):
        self._adb_connection_done(result, error, heading)
        if not error and self._serial_from_combo(self.adb_connection_target) == serial:
            self._adb_mapping_refresh()

    def _adb_mapping_remove(self):
        selection = self.adb_mapping_tree.selection() if self.adb_mapping_tree.winfo_exists() else ()
        if not selection:
            messagebox.showinfo("TCP mapování", "Vyber řádek mapování, který chceš odstranit.")
            return
        serial = self._management_serial(self.adb_connection_target)
        if not serial:
            return
        mapping = self.adb_mapping_rows.get(selection[0])
        if mapping is None or mapping.serial != serial:
            messagebox.showerror("TCP mapování", "Vybrané mapování nepatří aktuálně zvolenému zařízení. Obnov seznam.")
            return
        if not messagebox.askyesno("Odstranit TCP mapování", f"Opravdu odstranit {mapping.direction}: {mapping.local} → {mapping.remote}?"):
            return
        if mapping.direction == "forward":
            port = mapping.local.split(":", 1)[1] if mapping.local.startswith("tcp:") else mapping.local
            task = lambda: self.adb_connection_manager.remove_forward(serial, port)
        else:
            port = mapping.remote.split(":", 1)[1] if mapping.remote.startswith("tcp:") else mapping.remote
            task = lambda: self.adb_connection_manager.remove_reverse(serial, port)
        self._start_background_task(
            "Odstranění TCP mapování", task,
            lambda result, error: self._adb_mapping_action_done(result, error, "Odstranění mapování", serial),
        )

    def _build_privilege_tab(self, parent):
        self._section_heading_in(
            parent, "Rozšířený přístup k zařízení",
            "ACID FLASH zobrazí skutečnou identitu shellu, dostupnost su a podporu adb root. Příkazy se spouštějí pouze na vybraném autorizovaném zařízení.",
        )
        target_card = self._card(parent, "Cílové Android zařízení", "ADB authorization je první hranice přístupu. Root se použije pouze tehdy, pokud jej zařízení už nabízí nebo povoluje.")
        target_card.pack(fill="x", pady=(0, 10))
        row = tk.Frame(target_card, bg=PANEL)
        row.pack(fill="x", padx=14, pady=12)
        self.access_target = tk.StringVar()
        self.access_combo = ttk.Combobox(row, textvariable=self.access_target, state="readonly", width=46)
        self.access_combo.pack(side="left", padx=(0, 8))
        self._button(row, "Obnovit", self._refresh_management_targets).pack(side="left", padx=4)
        self._button(row, "Zjistit práva", self._access_check_privileges, True).pack(side="left", padx=4)
        self._button(row, "ADB root", lambda: self._access_adb_root(True)).pack(side="left", padx=4)
        self._button(row, "ADB unroot", lambda: self._access_adb_root(False)).pack(side="left", padx=4)
        self._button(row, "Remount RW", self._access_remount).pack(side="left", padx=4)
        status_card = self._card(parent, "Stav oprávnění", "Rozdíl mezi shell UID, existujícím su a podporou adbd root. Výsledek závisí na ROM, bootloaderu a výrobci.")
        status_card.pack(fill="x", pady=(0, 10))
        self.access_status_output = tk.Text(status_card, height=5, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                            relief="flat", font=("Consolas", 9), wrap="word")
        self.access_status_output.pack(fill="x", padx=14, pady=12)
        self._set_text(self.access_status_output, "Vyber zařízení a klikni na Zjistit práva.")

        shell_card = self._card(parent, "ADB shell / Root shell", "Zadej příkaz pro Android shell. Root režim volá `su -c`; pokud su není dostupné, Android vrátí chybu. Příkazy mohou měnit nebo mazat systémová i uživatelská data.")
        shell_card.pack(fill="both", expand=True)
        self.device_shell_command = tk.Text(shell_card, height=4, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                                            relief="flat", font=("Consolas", 10), wrap="word")
        self.device_shell_command.pack(fill="x", padx=14, pady=(12, 8))
        self.device_shell_command.insert("1.0", "id")
        command_row = tk.Frame(shell_card, bg=PANEL)
        command_row.pack(fill="x", padx=14, pady=(0, 8))
        self.device_shell_root = tk.BooleanVar(value=False)
        ttk.Checkbutton(command_row, text="Spustit jako root (su -c)", variable=self.device_shell_root).pack(side="left")
        self._button(command_row, "Spustit příkaz", self._execute_device_shell, True).pack(side="right")
        self.device_shell_output = tk.Text(shell_card, height=8, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                           relief="flat", font=("Consolas", 9), wrap="word")
        self.device_shell_output.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        self._set_text(self.device_shell_output, "Výstup příkazu se zobrazí zde.")

    def _build_permissions_tab(self, parent):
        self._section_heading_in(
            parent, "Oprávnění, AppOps a správa balíčků",
            "Spravuj oprávnění a systémové/uživatelské aplikace bez ACID FLASH allow-listu. Android může odmítnout signature, privileged, role-protected nebo jinak chráněná oprávnění.",
        )
        target_card = self._card(parent, "Cílové zařízení a balíček", "Zadej package ID přesně tak, jak je uvedené v Android Package Inspectoru.")
        target_card.pack(fill="x", pady=(0, 10))
        row = tk.Frame(target_card, bg=PANEL)
        row.pack(fill="x", padx=14, pady=12)
        self.permissions_target = tk.StringVar()
        self.permissions_combo = ttk.Combobox(row, textvariable=self.permissions_target, state="readonly", width=40)
        self.permissions_combo.pack(side="left", padx=(0, 8))
        self._button(row, "Obnovit zařízení", self._refresh_management_targets).pack(side="left", padx=4)
        tk.Label(row, text="Android user ID", bg=PANEL, fg=MUTED).pack(side="left", padx=(16, 5))
        self.permissions_user = tk.StringVar(value="0")
        self.permissions_user_combo = ttk.Combobox(row, textvariable=self.permissions_user, width=16, state="normal")
        self.permissions_user_combo.pack(side="left")
        self._button(row, "Načíst uživatele", self._load_android_users).pack(side="left", padx=(6, 0))
        package_row = tk.Frame(target_card, bg=PANEL)
        package_row.pack(fill="x", padx=14, pady=(0, 12))
        tk.Label(package_row, text="PACKAGE ID", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 8))
        self.permissions_package = tk.StringVar()
        ttk.Entry(package_row, textvariable=self.permissions_package, width=48).pack(side="left", ipady=5)

        permission_card = self._card(parent, "Runtime permissions", "Grant / revoke používá Package Manager. Běžně lze spravovat runtime oprávnění deklarovaná aplikací v manifestu; systém odmítne nepovolené úrovně ochrany.")
        permission_card.pack(fill="x", pady=(0, 10))
        p_row = tk.Frame(permission_card, bg=PANEL)
        p_row.pack(fill="x", padx=14, pady=12)
        tk.Label(p_row, text="Oprávnění", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 8))
        self.permission_name = tk.StringVar(value="android.permission.CAMERA")
        ttk.Entry(p_row, textvariable=self.permission_name, width=48).pack(side="left", padx=(0, 8), ipady=5)
        self._button(p_row, "Grant", lambda: self._apply_android_permission(True), True).pack(side="left", padx=4)
        self._button(p_row, "Revoke", lambda: self._apply_android_permission(False)).pack(side="left", padx=4)

        appop_card = self._card(parent, "Special App Access / AppOps", "AppOps může řídit zvláštní přístupy jako overlay, zapisování nastavení, přístup ke všem souborům nebo instalaci balíčků. Dostupné operace se liší podle Android/OEM verze.")
        appop_card.pack(fill="x", pady=(0, 10))
        a_row = tk.Frame(appop_card, bg=PANEL)
        a_row.pack(fill="x", padx=14, pady=12)
        tk.Label(a_row, text="AppOp", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 8))
        self.appop_name = tk.StringVar(value="SYSTEM_ALERT_WINDOW")
        ttk.Entry(a_row, textvariable=self.appop_name, width=30).pack(side="left", padx=(0, 8), ipady=5)
        tk.Label(a_row, text="Režim", bg=PANEL, fg=MUTED).pack(side="left", padx=(8, 5))
        self.appop_mode = tk.StringVar(value="allow")
        ttk.Combobox(a_row, textvariable=self.appop_mode, state="readonly", width=14,
                     values=("allow", "ignore", "deny", "default", "foreground", "errored")).pack(side="left", padx=(0, 8))
        self._button(a_row, "Použít AppOp", self._apply_android_appop, True).pack(side="left")

        profile_card = self._card(
            parent, "Šifrované profily oprávnění",
            "Ulož runtime permissions a AppOps konkrétní aplikace pro vybraného Android uživatele do ACID VAULT. Při obnově se nejprve zkontroluje cílový balíček a použijí se jen oprávnění, která cílová verze sama deklaruje.",
        )
        profile_card.pack(fill="x", pady=(0, 10))
        profile_actions = tk.Frame(profile_card, bg=PANEL)
        profile_actions.pack(fill="x", padx=14, pady=(12, 8))
        self._button(profile_actions, "Exportovat šifrovaný profil", self.export_permission_profile, True).pack(side="left", padx=(0, 8))
        self._button(profile_actions, "Načíst ACID VAULT profil", self.load_permission_profile).pack(side="left", padx=8)
        self.permission_profile_restore_button = self._button(
            profile_actions, "Náhled a obnovit profil", self.restore_permission_profile
        )
        self.permission_profile_restore_button.configure(state="disabled")
        self.permission_profile_restore_button.pack(side="left", padx=8)
        self.permission_profile_status = tk.Label(
            profile_card, text="Není načten žádný profil oprávnění.", bg=PANEL, fg=MUTED,
            font=("Segoe UI", 9), anchor="w", justify="left", wraplength=950,
        )
        self.permission_profile_status.pack(fill="x", padx=14, pady=(0, 12))

        admin_card = self._card(parent, "Správa aplikace", "Operace platí i pro systémové balíčky. U předinstalovaných aplikací `uninstall --user` typicky odstraní aplikaci jen pro zvoleného uživatele; systémový obraz zůstává.")
        admin_card.pack(fill="x", pady=(0, 10))
        admin_row = tk.Frame(admin_card, bg=PANEL)
        admin_row.pack(fill="x", padx=14, pady=12)
        self.package_admin_action = tk.StringVar(value="force-stop")
        ttk.Combobox(admin_row, textvariable=self.package_admin_action, state="readonly", width=20,
                     values=("force-stop", "enable", "disable", "install-existing", "suspend", "unsuspend", "clear-data", "uninstall-user")).pack(side="left", padx=(0, 8))
        self.package_keep_data = tk.BooleanVar(value=False)
        ttk.Checkbutton(admin_row, text="Zachovat data při odinstalaci", variable=self.package_keep_data).pack(side="left", padx=8)
        self._button(admin_row, "Provést operaci", self._apply_package_admin_action, True).pack(side="right")

        users_card = self._card(parent, "Správa Android uživatelů a profilů",
                                "Vytvářej běžné účty, hosty, omezené a pracovní profily; přepínej, spouštěj, zastavuj a odebírej vybrané profily.")
        users_card.pack(fill="x", pady=(0, 10))
        create_row = tk.Frame(users_card, bg=PANEL)
        create_row.pack(fill="x", padx=14, pady=(12, 8))
        tk.Label(create_row, text="Název", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 6))
        self.android_user_name = tk.StringVar(value="ACID User")
        ttk.Entry(create_row, textvariable=self.android_user_name, width=22).pack(side="left", ipady=5, padx=(0, 10))
        tk.Label(create_row, text="Typ", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 6))
        self.android_user_type = tk.StringVar(value="standard")
        ttk.Combobox(create_row, textvariable=self.android_user_type, state="readonly", width=14,
                     values=("standard", "guest", "managed", "restricted", "ephemeral")).pack(side="left", padx=(0, 10))
        tk.Label(create_row, text="Parent ID", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 6))
        self.android_user_parent = tk.StringVar(value="0")
        ttk.Entry(create_row, textvariable=self.android_user_parent, width=8).pack(side="left", ipady=5)
        self._button(create_row, "Vytvořit", self._create_android_user, True).pack(side="left", padx=10)
        manage_row = tk.Frame(users_card, bg=PANEL)
        manage_row.pack(fill="x", padx=14, pady=(0, 12))
        self._button(manage_row, "Přepnout na vybraný user", lambda: self._android_user_action("switch")).pack(side="left")
        self._button(manage_row, "Start user", lambda: self._android_user_action("start")).pack(side="left", padx=6)
        self._button(manage_row, "Stop user", lambda: self._android_user_action("stop")).pack(side="left", padx=6)
        self._button(manage_row, "Přejmenovat", self._rename_android_user).pack(side="left", padx=6)
        self._button(manage_row, "Označit hosta k odstranění", lambda: self._android_user_action("mark-guest-for-deletion")).pack(side="left", padx=6)
        self._button(manage_row, "Odebrat user/profil", lambda: self._android_user_action("remove")).pack(side="left", padx=6)
        self._button(manage_row, "Obnovit seznam", self._load_android_users).pack(side="right")

        restriction_row = tk.Frame(users_card, bg=PANEL)
        restriction_row.pack(fill="x", padx=14, pady=(0, 8))
        tk.Label(restriction_row, text="Restriction key", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 6))
        self.android_user_restriction_key = tk.StringVar(value="no_config_wifi")
        ttk.Entry(restriction_row, textvariable=self.android_user_restriction_key, width=28).pack(side="left", ipady=5, padx=(0, 8))
        self._button(restriction_row, "Nastavit restrikci", lambda: self._set_android_user_restriction(True)).pack(side="left", padx=4)
        self._button(restriction_row, "Zrušit restrikci", lambda: self._set_android_user_restriction(False)).pack(side="left", padx=4)
        self._button(restriction_row, "Načíst všechna omezení", lambda: self._android_user_action("get-restriction")).pack(side="left", padx=4)
        info_row = tk.Frame(users_card, bg=PANEL)
        info_row.pack(fill="x", padx=14, pady=(0, 12))
        self.android_user_capacity_output = tk.Label(info_row, text="Kapacita uživatelů nebyla načtena.", bg=PANEL, fg=MUTED, anchor="w")
        self.android_user_capacity_output.pack(side="left", fill="x", expand=True)
        self._button(info_row, "Kapacita / aktivní user", self._load_android_user_capacity).pack(side="right")

        self.permissions_output = tk.Text(parent, height=6, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                          relief="flat", font=("Consolas", 9), wrap="word")
        self.permissions_output.pack(fill="both", expand=True)
        self._set_text(self.permissions_output, "Výsledky grant/revoke, AppOps a správy balíčků se zobrazí zde.")

    @staticmethod
    def _permission_profile_description(profile: PermissionProfile) -> str:
        granted = sum(1 for value in profile.runtime_permissions.values() if value)
        denied = len(profile.runtime_permissions) - granted
        lines = [
            f"Balíček: {profile.package}",
            f"Zdrojové zařízení: {profile.source_model} ({profile.source_serial})",
            f"Android: {profile.android_release} | zdrojový user: {profile.source_user_id}",
            f"Runtime permissions: {len(profile.runtime_permissions)} (grant {granted}, revoke {denied})",
            f"AppOps: {len(profile.app_ops)}",
            f"Vytvořeno: {profile.created_at}",
        ]
        if profile.warnings:
            lines.extend(["", "Upozornění:", *[f"• {warning}" for warning in profile.warnings]])
        return "\n".join(lines)

    def export_permission_profile(self):
        serial = self._permissions_serial()
        package = (self.permissions_package.get() or "").strip()
        user = (self.permissions_user.get() or "").strip()
        if not serial:
            messagebox.showinfo("ACID FLASH", "Vyber autorizované ADB zařízení.", parent=self.root)
            return
        try:
            PermissionProfileManager._validate_package(package)
            PermissionProfileManager._validate_user(user)
        except Exception as exc:
            messagebox.showerror("Profil oprávnění", str(exc), parent=self.root)
            return
        target = filedialog.asksaveasfilename(
            parent=self.root,
            title="Uložit šifrovaný profil oprávnění",
            defaultextension=".acidvault",
            initialfile=f"{package}-permissions-user{user}.acidvault",
            filetypes=[("ACID VAULT", "*.acidvault")],
        )
        if not target:
            return
        password = simpledialog.askstring(
            "ACID VAULT – profil oprávnění",
            "Zadej nové heslo (minimálně 10 znaků):",
            show="*", parent=self.root,
        )
        if password is None:
            return
        confirmation = simpledialog.askstring(
            "ACID VAULT – potvrzení hesla", "Zopakuj heslo:", show="*", parent=self.root,
        )
        if confirmation is None:
            return
        if password != confirmation:
            messagebox.showerror("ACID FLASH", "Hesla se neshodují.", parent=self.root)
            return
        if not messagebox.askyesno(
            "Vytvořit šifrovaný profil",
            f"Načíst oprávnění a AppOps aplikace {package} pro user {user} ze zařízení {serial} a uložit je do šifrovaného ACID VAULT?\n\n"
            "Heslo se neukládá. Profil neobsahuje soukromá data aplikace ani přihlašovací údaje.",
            parent=self.root,
        ):
            return

        def work():
            profile = self.permission_profile_manager.capture(serial, package, user)
            vault_path = self.permission_profile_manager.export_encrypted(profile, target, password)
            return profile, vault_path

        self._start_background_task(
            "Export šifrovaného profilu oprávnění", work, self._permission_profile_export_done
        )

    def _permission_profile_export_done(self, result, error):
        if error:
            output = f"EXPORT PROFILU OPRÁVNĚNÍ SELHAL\n{error}"
        else:
            profile, vault_path = result
            output = "ŠIFROVANÝ PROFIL OPRÁVNĚNÍ ULOŽEN\n" + self._permission_profile_description(profile)
            output += f"\n\nACID VAULT: {vault_path}\nŠifrování: AES-256-GCM | odvození klíče: scrypt"
        self._set_text_if_exists("permissions_output", output)
        self.status.set(output.splitlines()[0])

    def load_permission_profile(self):
        vault = filedialog.askopenfilename(
            parent=self.root,
            title="Načíst šifrovaný profil oprávnění",
            filetypes=[("ACID VAULT", "*.acidvault"), ("Všechny soubory", "*.*")],
        )
        if not vault:
            return
        password = simpledialog.askstring(
            "ACID VAULT – načtení profilu", "Zadej heslo k profilu:", show="*", parent=self.root,
        )
        if password is None:
            return
        self._start_background_task(
            "Načtení šifrovaného profilu oprávnění",
            lambda: self.permission_profile_manager.import_encrypted(vault, password),
            self._permission_profile_import_done,
        )

    def _permission_profile_import_done(self, profile, error):
        if error:
            self.pending_permission_profile = None
            if hasattr(self, "permission_profile_restore_button") and self.permission_profile_restore_button.winfo_exists():
                self.permission_profile_restore_button.configure(state="disabled")
            self._set_text_if_exists("permissions_output", f"NAČTENÍ PROFILU SELHALO\n{error}")
            self.status.set("Načtení profilu oprávnění selhalo.")
            return
        self.pending_permission_profile = profile
        if hasattr(self, "permissions_package"):
            self.permissions_package.set(profile.package)
        if hasattr(self, "permissions_user"):
            self.permissions_user.set(profile.source_user_id)
        if hasattr(self, "permission_profile_restore_button") and self.permission_profile_restore_button.winfo_exists():
            self.permission_profile_restore_button.configure(state="normal")
        summary = self._permission_profile_description(profile)
        if hasattr(self, "permission_profile_status") and self.permission_profile_status.winfo_exists():
            self.permission_profile_status.configure(
                text=f"Načten profil {profile.package}. Před obnovou zkontroluj balíček a user ID.\n{summary}"
            )
        self._set_text_if_exists("permissions_output", "PROFIL NAČTEN – ZAŘÍZENÍ ZATÍM NEBYLO ZMĚNĚNO\n" + summary)
        self.status.set(f"Načten profil oprávnění: {profile.package}")

    def restore_permission_profile(self):
        profile = self.pending_permission_profile
        serial = self._permissions_serial()
        package = (self.permissions_package.get() or "").strip()
        user = (self.permissions_user.get() or "").strip()
        if profile is None:
            messagebox.showinfo("ACID FLASH", "Nejdřív načti šifrovaný profil oprávnění.", parent=self.root)
            return
        if not serial:
            messagebox.showinfo("ACID FLASH", "Vyber autorizované cílové ADB zařízení.", parent=self.root)
            return
        if package != profile.package:
            messagebox.showerror(
                "Nesouhlasí balíček",
                f"Profil patří aplikaci {profile.package}, ale cílové pole obsahuje {package or '(prázdné)'}.\n"
                "Oprava balíčku je nutná před obnovou.", parent=self.root,
            )
            return
        try:
            PermissionProfileManager._validate_user(user)
        except Exception as exc:
            messagebox.showerror("Neplatný Android user ID", str(exc), parent=self.root)
            return
        granted = [name for name, state in profile.runtime_permissions.items() if state]
        revoked = [name for name, state in profile.runtime_permissions.items() if not state]
        detail = (
            f"Cílové zařízení: {serial}\nBalíček: {profile.package}\nAndroid user ID: {user}\n\n"
            f"Runtime permissions: {len(profile.runtime_permissions)} (grant {len(granted)}, revoke {len(revoked)})\n"
            f"AppOps: {len(profile.app_ops)}\n\n"
            "Před akcí se ověří instalace balíčku a deklarace oprávnění cílovou verzí. Nedeklarovaná oprávnění se přeskočí. "
            "Android může chráněné nebo výrobcem omezené operace odmítnout.\n\nPokračovat?"
        )
        if not messagebox.askyesno("Náhled obnovy oprávnění", detail, parent=self.root):
            return
        self._start_background_task(
            "Obnova profilu oprávnění",
            lambda: self.permission_profile_manager.restore(serial, profile, user),
            self._permission_profile_restore_done,
        )

    def _permission_profile_restore_done(self, report, error):
        if error:
            output = f"OBNOVA PROFILU OPRÁVNĚNÍ SELHALA\n{error}"
        else:
            output_lines = [
                "OBNOVA PROFILU OPRÁVNĚNÍ DOKONČENA",
                f"Zařízení: {report.serial}",
                f"Balíček: {report.package}",
                f"Android user ID: {report.user_id}",
                f"Použito: {report.applied} | chyby: {report.failed} | přeskočeno: {report.skipped}",
                "",
            ]
            output_lines.extend(
                f"[{item.status.upper()}] {item.category}: {item.name} → {item.desired} ({item.detail})"
                for item in report.actions
            )
            output = "\n".join(output_lines)
        self._set_text_if_exists("permissions_output", output)
        self.status.set(output.splitlines()[0])

    def _access_serial(self) -> str | None:
        return self._management_serial(self.access_target)

    def _permissions_serial(self) -> str | None:
        return self._management_serial(self.permissions_target)

    def _access_operation_done(self, label, result, error, target="access_status_output"):
        widget = getattr(self, target, None)
        text = f"{label} – CHYBA\n{error}" if error else f"{label} – HOTOVO\n{result}"
        if widget and widget.winfo_exists():
            self._set_text(widget, text)
        self.status.set(text.splitlines()[0])
        if not error and label.startswith("ADB root"):
            self.refresh_devices()

    def _access_check_privileges(self):
        serial = self._access_serial()
        if not serial:
            return
        self._start_background_task(
            "Kontrola identity a root přístupu",
            lambda: self.device_access.privilege_status(serial),
            lambda result, error: self._access_operation_done(
                "Kontrola přístupu", result.__dict__ if result else None, error
            ),
        )

    def _access_adb_root(self, enable: bool):
        serial = self._access_serial()
        if not serial:
            return
        action = "root" if enable else "unroot"
        warning = (
            f"Restartovat adbd jako root na zařízení {serial}?\\n\\nTo je možné pouze na sestaveních, která to podporují (typicky userdebug/eng). Android může příkaz odmítnout."
            if enable else f"Vrátit adbd do režimu shell na zařízení {serial}?"
        )
        if not messagebox.askyesno(f"ADB {action}", warning):
            return
        self._start_background_task(
            f"ADB {action}", lambda: self.device_access.adb_root(serial, enable),
            lambda result, error: self._access_operation_done(f"ADB {action}", result, error),
        )

    def _access_remount(self):
        serial = self._access_serial()
        if not serial:
            return
        if not messagebox.askyesno(
            "Remount systémových oddílů",
            f"Pokusit se připojit podporované systémové oddíly pro zápis na {serial}?\\n\\nAndroid typicky vyžaduje userdebug/eng build, root adbd a podporu OverlayFS. Příkaz může změnit systémový stav; firmware může přestat bootovat.",
        ):
            return
        self._start_background_task(
            "ADB remount", lambda: self.device_access.remount(serial),
            lambda result, error: self._access_operation_done("ADB remount", result, error),
        )

    def _execute_device_shell(self):
        serial = self._access_serial()
        if not serial:
            return
        command = self.device_shell_command.get("1.0", "end-1c").strip()
        as_root = self.device_shell_root.get()
        if not command:
            messagebox.showinfo("ADB shell", "Zadej Android shell příkaz.")
            return
        mode = "ROOT SHELL" if as_root else "ADB SHELL"
        if not messagebox.askyesno(
            "Potvrdit vzdálený příkaz",
            f"Spustit tento příkaz na {serial} jako {mode}?\\n\\n{command[:1800]}\\n\\nPříkaz běží v Android shellu. Může měnit systém nebo data zařízení.",
        ):
            return
        self._start_background_task(
            mode, lambda: self.device_access.execute_shell(serial, command, as_root=as_root),
            lambda result, error: self._access_operation_done(mode, result, error, "device_shell_output"),
        )

    def _permissions_user_id(self) -> str:
        raw = self.permissions_user.get().strip()
        return raw.split(" · ", 1)[0].strip()

    def _load_android_users(self):
        serial = self._permissions_serial()
        if not serial:
            return
        self._start_background_task(
            "Načtení Android uživatelů",
            lambda: self.device_access.list_users(serial),
            self._android_users_loaded,
        )

    def _android_users_loaded(self, users, error):
        if error:
            self._access_operation_done("Načtení Android uživatelů", None, error, "permissions_output")
            return
        values = [f"{item.user_id} · {item.name}" for item in users]
        if hasattr(self, "permissions_user_combo") and self.permissions_user_combo.winfo_exists():
            self.permissions_user_combo.configure(values=values)
        current = self._permissions_user_id()
        if values and current not in {value.split(" · ", 1)[0] for value in values}:
            self.permissions_user.set(values[0])
        elif current and current not in {value.split(" · ", 1)[0] for value in values}:
            self.permissions_user.set(current)
        report = "ANDROID USERS / PROFILES\n" + ("\n".join(values) if values else "Zařízení nevrátilo žádný uživatelský profil.")
        self._set_text_if_exists("permissions_output", report)
        self.status.set(f"Android uživatelé načteni: {len(users)}")

    def _create_android_user(self):
        serial = self._permissions_serial()
        if not serial:
            return
        name = self.android_user_name.get().strip()
        profile_type = self.android_user_type.get().strip()
        parent = self.android_user_parent.get().strip()
        details = f"Vytvořit Android {profile_type} profil '{name}' na zařízení {serial}?"
        if profile_type == "managed":
            details += f"\nRodičovský user ID: {parent}."
        if profile_type in {"guest", "restricted", "managed", "ephemeral"}:
            details += "\nDostupnost a možnosti profilu závisí na Android/OEM buildu."
        if not messagebox.askyesno("Vytvořit Android profil", details):
            return
        self._start_background_task(
            "Vytvoření Android profilu",
            lambda: self.device_access.user_action(
                serial, "create", name=name, profile_type=profile_type, parent_user_id=parent
            ),
            lambda result, error: self._android_user_action_done("Vytvoření profilu", result, error),
        )

    def _android_user_action(self, action: str):
        serial = self._permissions_serial()
        if not serial:
            return
        user = self._permissions_user_id()
        warnings = {
            "switch": f"Přepnout Android na user {user} na zařízení {serial}? Aktivní UI se přepne do tohoto profilu.",
            "start": f"Spustit user {user} na zařízení {serial}?",
            "stop": f"Zastavit user {user} na zařízení {serial}? Aplikace a služby tohoto profilu budou ukončeny.",
            "remove": f"TRVALE ODEBRAT user/profil {user} na zařízení {serial}?\n\nAndroid smaže data tohoto uživatele a operaci nelze vrátit.",
            "mark-guest-for-deletion": f"Označit guest profil {user} na {serial} k odstranění? Android jej smaže po přepnutí nebo restartu, jakmile to dovolí stav profilu.",
            "get-restriction": f"Načíst všechna systémová omezení user {user} na zařízení {serial}?",
        }
        if not messagebox.askyesno(f"Android user: {action}", warnings[action]):
            return
        self._start_background_task(
            f"Android user {action}",
            lambda: self.device_access.user_action(serial, action, user_id=user),
            lambda result, error: self._android_user_action_done(f"Android user {action}", result, error),
        )

    def _rename_android_user(self):
        serial = self._permissions_serial()
        if not serial:
            return
        user = self._permissions_user_id()
        name = simpledialog.askstring("Přejmenovat Android profil", f"Nový název pro user {user}:", parent=self.root)
        if name is None or not name.strip():
            return
        if not messagebox.askyesno("Přejmenovat profil", f"Přejmenovat user {user} na '{name.strip()}'?\n\nZařízení může změnu odmítnout podle typu profilu a své verze Androidu."):
            return
        self._start_background_task(
            "Přejmenování Android profilu",
            lambda: self.device_access.user_action(serial, "rename", user_id=user, name=name),
            lambda result, error: self._android_user_action_done("Přejmenování Android profilu", result, error),
        )

    def _set_android_user_restriction(self, enabled: bool):
        serial = self._permissions_serial()
        if not serial:
            return
        user = self._permissions_user_id()
        key = self.android_user_restriction_key.get().strip()
        action = "nastavit" if enabled else "zrušit"
        if not messagebox.askyesno(
            f"{action.capitalize()} Android restriction",
            f"{action.capitalize()} omezení '{key}' pro user {user} na {serial}?\n\nAndroid může odmítnout změnu omezení spravovaného Device Ownerem, Profile Ownerem nebo OEM politikou.",
        ):
            return
        self._start_background_task(
            f"Android restriction {key} → {enabled}",
            lambda: self.device_access.user_action(
                serial, "set-restriction", user_id=user,
                restriction_key=key, restriction_value=enabled,
            ),
            lambda result, error: self._android_user_action_done(f"Android restriction {key}", result, error),
        )

    def _load_android_user_capacity(self):
        serial = self._permissions_serial()
        if not serial:
            return
        self._start_background_task(
            "Kapacita Android uživatelů",
            lambda: self.device_access.user_capacity(serial),
            self._android_user_capacity_done,
        )

    def _android_user_capacity_done(self, result, error):
        if error:
            self._android_user_action_done("Kapacita Android uživatelů", None, error)
            return
        summary = (
            f"Aktivní user: {result.get('current_user', '?')}  |  maximum users: {result.get('max_users', '?')}  |  maximum současně běžících: {result.get('max_running_users', '?')}"
        )
        if hasattr(self, "android_user_capacity_output") and self.android_user_capacity_output.winfo_exists():
            self.android_user_capacity_output.configure(text=summary)
        self._set_text_if_exists("permissions_output", summary + ("\n" + result['details'] if result.get("details") else ""))
        self.status.set("Informace o Android uživatelích načteny.")

    def _android_user_action_done(self, label: str, result, error):
        self._access_operation_done(label, result, error, "permissions_output")
        if not error and label != "Android user get-restriction":
            self._load_android_users()

    def _apply_android_permission(self, grant: bool):
        serial = self._permissions_serial()
        if not serial:
            return
        package = self.permissions_package.get().strip()
        permission = self.permission_name.get().strip()
        user = self._permissions_user_id()
        action = "udělit" if grant else "odebrat"
        if not messagebox.askyesno(
            f"{action.capitalize()} oprávnění",
            f"Opravdu {action} oprávnění {permission} aplikaci {package} pro Android user {user} na zařízení {serial}?\\n\\nAndroid může odmítnout oprávnění, které aplikace nemá deklarované nebo které je chráněné úrovní signature/privileged/role.",
        ):
            return
        self._start_background_task(
            f"{action.capitalize()} oprávnění",
            lambda: self.device_access.permission_action(serial, package, permission, grant, user),
            lambda result, error: self._access_operation_done(
                f"{action.capitalize()} oprávnění", result, error, "permissions_output"
            ),
        )

    def _apply_android_appop(self):
        serial = self._permissions_serial()
        if not serial:
            return
        package = self.permissions_package.get().strip()
        operation = self.appop_name.get().strip()
        mode = self.appop_mode.get().strip()
        user = self._permissions_user_id()
        if not messagebox.askyesno(
            "Potvrdit AppOp",
            f"Nastavit AppOp {operation} na `{mode}` pro {package}, user {user}, zařízení {serial}?",
        ):
            return
        self._start_background_task(
            "Nastavení AppOps",
            lambda: self.device_access.appop_action(serial, package, operation, mode, user),
            lambda result, error: self._access_operation_done("AppOps", result, error, "permissions_output"),
        )

    def _apply_package_admin_action(self):
        serial = self._permissions_serial()
        if not serial:
            return
        package = self.permissions_package.get().strip()
        action = self.package_admin_action.get().strip()
        user = self._permissions_user_id()
        keep_data = self.package_keep_data.get()
        warnings = {
            "force-stop": "Ukončení může přerušit systémovou službu nebo zahodit neuloženou práci.",
            "enable": "Povolí balíček pro zvoleného uživatele, pokud to Android dovolí.",
            "disable": "Zakáže balíček pro zvoleného uživatele. U systémových komponent může dojít k nestabilitě nebo ztrátě funkcí.",
            "install-existing": "Zpřístupní již přítomný systémový balíček zvolenému Android uživateli.",
            "suspend": "Pozastaví balíček pro zvoleného uživatele; Android může omezit jeho spouštění a oznámení.",
            "unsuspend": "Zruší pozastavení balíčku pro zvoleného uživatele.",
            "clear-data": "SMAŽE data aplikace, nastavení, přihlášení a lokální databáze.",
            "uninstall-user": "Odebere aplikaci pro zvoleného uživatele. U předinstalované aplikace zůstane balíček v systémovém obrazu.",
        }
        if not messagebox.askyesno(
            f"Potvrdit {action}",
            f"Provést {action} pro {package} (user {user}) na {serial}?\\n\\n{warnings.get(action, '')}\\n\\nTuto operaci může Android odmítnout, pokud je balíček chráněný systémem nebo zásadami správce zařízení.",
        ):
            return
        self._start_background_task(
            f"Správa balíčku: {action}",
            lambda: self.device_access.package_action(serial, package, action, user, keep_data),
            lambda result, error: self._access_operation_done(
                f"Správa balíčku {action}", result, error, "permissions_output"
            ),
        )

    def _refresh_management_targets(self):
        self.refresh_devices()
        eligible = [d for d in self.devices if d.mode == "ADB" and d.state == "device"]
        values = [f"{d.serial}  [{d.mode} / {d.state}]" for d in eligible]
        for combo_name in ("adb_connection_combo", "process_combo", "control_combo", "health_combo", "network_combo", "storage_combo", "access_combo", "permissions_combo"):
            combo = getattr(self, combo_name, None)
            if combo and combo.winfo_exists():
                current = combo.get()
                combo.configure(values=values)
                if current in values:
                    combo.set(current)
                elif values:
                    combo.current(0)
                else:
                    combo.set("")

    @staticmethod
    def _serial_from_combo(variable: tk.StringVar) -> str | None:
        value = variable.get().strip()
        return value.split("  [", 1)[0] if value else None

    def _wireless_pair(self):
        try:
            host = self.wireless_host.get().strip()
            output = self.wireless_adb.pair(host, self.wireless_pair_port.get(), self.wireless_pair_code.get())
            self.wireless_pair_code.set("")
            self._set_text(self.wireless_output, f"PÁROVÁNÍ\nCíl: {host}:{self.wireless_pair_port.get()}\n{'=' * 60}\n{output}")
            self.status.set("Wireless ADB párování dokončeno.")
        except WirelessADBError as exc:
            self.wireless_pair_code.set("")
            messagebox.showerror("Wireless ADB", str(exc))

    def _wireless_connect(self):
        try:
            host = self.wireless_host.get().strip()
            output = self.wireless_adb.connect(host, self.wireless_connect_port.get())
            self._set_text(self.wireless_output, f"PŘIPOJENÍ\nCíl: {host}:{self.wireless_connect_port.get()}\n{'=' * 60}\n{output}")
            self.status.set("Wireless ADB připojení dokončeno.")
            self.refresh_devices()
        except WirelessADBError as exc:
            messagebox.showerror("Wireless ADB", str(exc))

    def _wireless_disconnect(self):
        try:
            host = self.wireless_host.get().strip()
            output = self.wireless_adb.disconnect(host, self.wireless_connect_port.get())
            self._set_text(self.wireless_output, f"ODPOJENÍ\nCíl: {host}:{self.wireless_connect_port.get()}\n{'=' * 60}\n{output}")
            self.status.set("Wireless ADB odpojení dokončeno.")
            self.refresh_devices()
        except WirelessADBError as exc:
            messagebox.showerror("Wireless ADB", str(exc))

    def _management_serial(self, variable: tk.StringVar) -> str | None:
        serial = self._serial_from_combo(variable)
        device = next((d for d in self.devices if d.serial == serial and d.mode == "ADB" and d.state == "device"), None)
        if not device:
            messagebox.showinfo("ACID FLASH", "Vyber připojené a autorizované ADB zařízení.")
            return None
        return serial

    def _load_process_list(self):
        serial = self._management_serial(self.process_target)
        if not serial:
            return
        try:
            processes = self.process_monitor.list_processes(serial, limit=500)
            foreground = self.process_monitor.foreground_activity(serial)
            lines = ["ACID FLASH | PROCESY", f"Zařízení: {serial}", f"Počet procesů: {len(processes)}", "=" * 90,
                     f"{'USER':<18} {'PID':>8} {'PPID':>8}  NAME", "-" * 90]
            lines.extend(f"{item.user:<18.18} {item.pid:>8} {item.ppid:>8}  {item.name}" for item in processes)
            lines.extend(["", "AKTIVNÍ AKTIVITA:", foreground])
            self._set_text(self.process_output, "\n".join(lines))
            self.status.set(f"Načteno {len(processes)} procesů: {serial}")
        except ProcessMonitorError as exc:
            messagebox.showerror("Procesy", str(exc))

    def _load_foreground_activity(self):
        serial = self._management_serial(self.process_target)
        if not serial:
            return
        try:
            output = self.process_monitor.foreground_activity(serial)
            self._set_text(self.process_output, f"ACID FLASH | AKTIVNÍ AKTIVITA\nZařízení: {serial}\n{'=' * 68}\n{output}")
        except ProcessMonitorError as exc:
            messagebox.showerror("Aktivní aktivita", str(exc))

    def _load_package_details(self):
        serial = self._management_serial(self.process_target)
        package = self.process_package.get().strip()
        if not serial:
            return
        self._start_background_task(
            "Detailní inventář balíčku",
            lambda: self.package_inspector.inspect(serial, package),
            lambda result, error: self._package_details_done(serial, package, result, error),
        )

    def _package_details_done(self, serial, package, record, error):
        if error:
            messagebox.showerror("Inventář balíčku", error)
            self.status.set("Detailní inventář balíčku selhal.")
            return
        lines = [
            "ACID FLASH | DETAILNÍ INVENTÁŘ BALÍČKU",
            f"Zařízení: {serial}",
            f"Balíček: {record.package}",
            "=" * 68,
            f"Typ: {record.package_type}",
            f"Verze: {record.version_name} (code {record.version_code})",
            f"Min SDK: {record.min_sdk}",
            f"Target SDK: {record.target_sdk}",
            f"Instalační zdroj: {record.installer}",
            f"UID: {record.uid}",
            f"Nainstalováno: {record.installed}",
            f"Povolení: {record.enabled_state}",
            f"Data directory: {record.data_dir}",
            f"APK cesta: {record.apk_path}",
            "",
            f"Požadovaná oprávnění ({len(record.requested_permissions)}):",
        ]
        lines.extend("  " + item for item in record.requested_permissions)
        lines.extend(["", f"Výslovně označená udělená oprávnění ({len(record.granted_permissions)}):"])
        lines.extend("  " + item for item in record.granted_permissions)
        lines.extend(["", "Poznámka: oprávnění jsou čtena z výpisu Package Manageru. OEM / Android verze mohou některé údaje skrýt nebo uvádět jinak."])
        self._set_text(self.process_output, "\n".join(lines))
        self.status.set(f"Detail balíčku načten: {package}")

    def _load_package_inventory(self):
        serial = self._management_serial(self.process_target)
        if not serial:
            return
        self._start_background_task(
            "Inventář nainstalovaných balíčků",
            lambda: self.package_inspector.inventory(serial),
            lambda result, error: self._package_inventory_done(serial, result, error),
        )

    def _package_inventory_done(self, serial, records, error):
        if error:
            messagebox.showerror("Inventář balíčků", error)
            self.status.set("Inventář balíčků selhal.")
            return
        self.package_inventory_records = list(records)
        lines = ["ACID FLASH | ANDROID PACKAGE INVENTORY", f"Zařízení: {serial}",
                 f"Počet balíčků: {len(records)}", "=" * 110,
                 f"{'TYP':<22} {'UID':>8}  {'PACKAGE':<48}  APK PATH", "-" * 110]
        for item in records:
            lines.append(f"{item.package_type:<22.22} {item.uid:>8.8}  {item.package:<48.48}  {item.apk_path}")
        lines.extend(["", "Inventář je pouze pro čtení. Správcovské operace nad balíčky jsou v kartě Oprávnění a aplikace."])
        self._set_text(self.process_output, "\n".join(lines))
        self.status.set(f"Inventář načten: {len(records)} balíčků | {serial}")

    def _export_package_inventory(self):
        if not self.package_inventory_records:
            messagebox.showinfo("Inventář balíčků", "Nejdřív načti inventář všech balíčků.")
            return
        path = filedialog.asksaveasfilename(title="Exportovat Android package inventory",
                                            defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                                            initialfile="acid-android-packages.csv")
        if not path:
            return
        try:
            with Path(path).open("w", newline="", encoding="utf-8-sig") as handle:
                writer = csv.writer(handle)
                writer.writerow(["package", "apk_path", "uid", "package_type"])
                for item in self.package_inventory_records:
                    writer.writerow([item.package, item.apk_path, item.uid, item.package_type])
            self.status.set(f"Inventář balíčků exportován: {path}")
        except OSError as exc:
            messagebox.showerror("Inventář balíčků", str(exc))

    def _force_stop_package(self):
        serial = self._management_serial(self.process_target)
        package = self.process_package.get().strip()
        if not serial:
            return
        if not messagebox.askyesno(
            "Ukončit aplikaci",
            f"Opravdu ukončit {package}?\n\nOperace může být provedena i nad systémovým balíčkem. Neuložená práce může být ztracena a zastavení systémové komponenty může dočasně ovlivnit Android UI.",
        ):
            return
        try:
            output = self.process_monitor.force_stop_package(serial, package)
            self._set_text(self.process_output, f"ACID FLASH | FORCE-STOP\nZařízení: {serial}\nBalíček: {package}\n{'=' * 68}\n{output}")
            self.status.set(f"Force-stop odeslán: {package}")
        except ProcessMonitorError as exc:
            messagebox.showerror("Ukončení aplikace", str(exc))

    def _load_package_memory(self):
        serial = self._management_serial(self.process_target)
        package = self.process_package.get().strip()
        if not serial:
            return
        try:
            output = self.process_monitor.package_memory(serial, package)
            self._set_text(self.process_output, f"ACID FLASH | VYUŽITÍ PAMĚTI\nZařízení: {serial}\nBalíček: {package}\n{'=' * 68}\n{output}")
        except ProcessMonitorError as exc:
            messagebox.showerror("Využití RAM", str(exc))

    def _load_device_health(self):
        serial = self._management_serial(self.health_target)
        if not serial:
            return
        self._start_background_task(
            "Diagnostika hardware a sítě",
            lambda: self.device_health.collect(serial),
            lambda result, error: self._device_health_done(serial, result, error),
        )

    def _device_health_done(self, serial, result, error):
        if error:
            messagebox.showerror("Diagnostika hardware", error)
            return
        report = "\n\n".join(f"{section}:\n{content}" for section, content in result.items())
        self._set_text(self.health_output, f"ACID FLASH | HARDWARE A SÍŤ\nZařízení: {serial}\n{'=' * 68}\n{report}")
        self.status.set(f"Hardware a síť načteny: {serial}")

    def _load_network_diagnostics(self):
        serial = self._management_serial(self.network_target)
        if not serial:
            return
        host = self.network_probe_host.get().strip()
        self._start_background_task(
            "Diagnostika síťového připojení",
            lambda: self.network_diagnostics.collect(serial, host),
            lambda result, error: self._network_diagnostics_done(serial, host, result, error),
        )

    def _network_diagnostics_done(self, serial, host, result, error):
        if error:
            messagebox.showerror("Diagnostika sítě", str(error))
            self.status.set("Síťová diagnostika selhala.")
            return
        report = "\n\n".join(f"{section}:\n{content}" for section, content in result.items())
        self._set_text_if_exists("network_output", f"ACID FLASH | SÍŤOVÁ DIAGNOSTIKA\nZařízení: {serial}\nHost: {host}\n{'=' * 72}\n{report}")
        self.status.set(f"Síťová diagnostika dokončena: {serial}")

    def _load_storage_inspection(self):
        serial = self._management_serial(self.storage_target)
        if not serial:
            return
        self._start_background_task(
            "Inspekce úložiště a oddílů",
            lambda: self.storage_inspector.collect(serial),
            lambda result, error: self._storage_inspection_done(serial, result, error),
        )

    def _storage_inspection_done(self, serial, result, error):
        if error:
            messagebox.showerror("Inspekce úložiště", str(error))
            self.status.set("Inspekce úložiště selhala.")
            return
        report = "\n\n".join(f"{section}:\n{content}" for section, content in result.items())
        self._set_text_if_exists("storage_output", f"ACID FLASH | ÚLOŽIŠTĚ A ODDÍLY\nZařízení: {serial}\n{'=' * 72}\n{report}")
        self.status.set(f"Inspekce úložiště dokončena: {serial}")

    def _reboot_device(self, target: str):
        serial = self._management_serial(self.control_target)
        if not serial:
            return
        descriptions = {
            "System": "restartovat do běžného systému Android",
            "Recovery": "restartovat do Recovery",
            "Bootloader": "restartovat do Bootloaderu",
            "FastbootD": "restartovat do FastbootD (userspace fastboot)",
        }
        if not messagebox.askyesno("Potvrdit restart zařízení",
                                   f"Opravdu chceš zařízení {serial} {descriptions[target]}?\n\nProbíhající práce může být přerušena."):
            return
        try:
            output = self.device_control.reboot(serial, target)
            self._set_text(self.control_output, f"ACID FLASH | RESTART\nZařízení: {serial}\nCíl: {target}\n{'=' * 68}\n{output}")
            self.status.set(f"Příkaz restartu odeslán: {serial} → {target}")
        except DeviceControlError as exc:
            messagebox.showerror("Restart zařízení", str(exc))

    def _boot_image_page(self):
        self.clear_content()
        self._section_heading(
            "Boot Image / AVB Inspector",
            "Rozbalení Android boot, recovery a vendor_boot obrazů a kontrola metadat Android Verified Boot pomocí AOSP nástrojů.",
        )
        tools = self._card(self.content, "AOSP nástroje", "Nastav Python 3, unpack_bootimg.py z system/tools/mkbootimg a avbtool.py z platform/external/avb.")
        tools.pack(fill="x", pady=(0, 10))
        self.boot_python_var = tk.StringVar(value=self.boot_image_inspector.python_path or "")
        self.boot_unpack_var = tk.StringVar(value=self.boot_image_inspector.unpack_bootimg_path or "")
        self.boot_avbtool_var = tk.StringVar(value=self.boot_image_inspector.avbtool_path or "")
        for label, variable, kind in (
            ("python.exe", self.boot_python_var, "python"),
            ("unpack_bootimg.py", self.boot_unpack_var, "script"),
            ("avbtool.py", self.boot_avbtool_var, "script"),
        ):
            row = tk.Frame(tools, bg=PANEL)
            row.pack(fill="x", padx=14, pady=5)
            tk.Label(row, text=label, width=16, anchor="w", bg=PANEL, fg=TEXT).pack(side="left")
            tk.Entry(row, textvariable=variable, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                     relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=8)
            self._button(row, "Vybrat", lambda v=variable, k=kind: self._browse_boot_tool(v, k)).pack(side="left")
        self._button(tools, "Uložit nástroje", self._save_boot_tools, True).pack(anchor="e", padx=14, pady=8)

        boot_card = self._card(self.content, "Boot / Recovery / Vendor Boot", "Podporuje hlavičky ANDROID! a VNDRBOOT. Rozbalí kernel, ramdisk, DTB, recovery DTBO, vendor ramdisk fragmenty a bootconfig podle toho, co obsahuje obraz.")
        boot_card.pack(fill="x", pady=(0, 10))
        self.boot_image_var = tk.StringVar()
        row = tk.Frame(boot_card, bg=PANEL)
        row.pack(fill="x", padx=14, pady=(12, 4))
        tk.Entry(row, textvariable=self.boot_image_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                 relief="flat").pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 8))
        self._button(row, "Vybrat boot/vendor_boot", self._pick_boot_image).pack(side="left")
        actions = tk.Frame(boot_card, bg=PANEL)
        actions.pack(fill="x", padx=14, pady=(4, 12))
        self._button(actions, "Analyzovat obraz", self._inspect_boot_image, True).pack(side="left")
        self._button(actions, "Rozbalit do nové složky", self._unpack_boot_image).pack(side="left", padx=8)

        avb_card = self._card(self.content, "Android Verified Boot (AVB)", "Načte vbmeta/footer metadata, ověří AVB descriptor/signatury a vypočítá vbmeta digest. Verify může potřebovat sousední partition IMG soubory a očekávané klíče pro chained partitions.")
        avb_card.pack(fill="x", pady=(0, 10))
        self.avb_image_var = tk.StringVar()
        self.avb_key_var = tk.StringVar()
        self.avb_chain_var = tk.StringVar()
        avb_row = tk.Frame(avb_card, bg=PANEL)
        avb_row.pack(fill="x", padx=14, pady=(12, 4))
        tk.Entry(avb_row, textvariable=self.avb_image_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                 relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
        self._button(avb_row, "Vybrat vbmeta / IMG", self._pick_avb_image).pack(side="left")
        key_row = tk.Frame(avb_card, bg=PANEL)
        key_row.pack(fill="x", padx=14, pady=4)
        tk.Label(key_row, text="Očekávaný veřejný klíč (volitelně)", width=28, anchor="w", bg=PANEL, fg=MUTED).pack(side="left")
        tk.Entry(key_row, textvariable=self.avb_key_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                 relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=8)
        self._button(key_row, "Vybrat PEM", self._pick_avb_key).pack(side="left")
        chain_row = tk.Frame(avb_card, bg=PANEL)
        chain_row.pack(fill="x", padx=14, pady=4)
        tk.Label(chain_row, text="Chained partition (volitelně)", width=28, anchor="w", bg=PANEL, fg=MUTED).pack(side="left")
        tk.Entry(chain_row, textvariable=self.avb_chain_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                 relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=8)
        tk.Label(avb_card, text="Formát záznamu: název:rollback_index:cesta_ke_klíči; více záznamů odděl středníkem.",
                 bg=PANEL, fg=MUTED, font=("Segoe UI", 8)).pack(anchor="w", padx=14, pady=(0, 4))
        avb_actions = tk.Frame(avb_card, bg=PANEL)
        avb_actions.pack(fill="x", padx=14, pady=(4, 12))
        self._button(avb_actions, "Načíst AVB metadata", self._inspect_avb_image, True).pack(side="left")
        self._button(avb_actions, "Ověřit AVB", self._verify_avb_image).pack(side="left", padx=8)
        self._button(avb_actions, "Vypočítat SHA-256 digest", self._calculate_avb_digest).pack(side="left")

        output = self._card(self.content, "Výstup a protokol", "Výstup AOSP nástrojů se ukládá beze změny zdrojového obrazu.")
        output.pack(fill="both", expand=True)
        self.boot_output_text = tk.Text(output, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                        relief="flat", font=("Consolas", 9), wrap="word")
        self.boot_output_text.pack(fill="both", expand=True, padx=14, pady=12)
        self.boot_output_text.insert("1.0", "Nastav AOSP nástroje a vyber boot.img, vendor_boot.img nebo vbmeta.img.")
        self.boot_output_text.configure(state="disabled")
        self._button(output, "Uložit report", self._save_boot_report).pack(anchor="e", padx=14, pady=(0, 12))

    def _browse_boot_tool(self, variable, kind):
        if kind == "python":
            filetypes = [("Python executable", "*.exe"), ("Všechny soubory", "*.*")]
            title = "Vybrat Python 3"
        else:
            filetypes = [("Python script", "*.py"), ("Všechny soubory", "*.*")]
            title = "Vybrat AOSP Python script"
        path = filedialog.askopenfilename(title=title, filetypes=filetypes)
        if path:
            variable.set(path)

    def _save_boot_tools(self):
        values = {
            "python_path": self.boot_python_var.get().strip(),
            "unpack_bootimg_path": self.boot_unpack_var.get().strip(),
            "avbtool_path": self.boot_avbtool_var.get().strip(),
        }
        for label, value in values.items():
            if value and not Path(value).is_file():
                messagebox.showerror("Boot / AVB Tools", f"{label} nebyl nalezen:\n{value}")
                return
        self.boot_image_inspector.python_path = values["python_path"] or None
        self.boot_image_inspector.unpack_bootimg_path = values["unpack_bootimg_path"] or None
        self.boot_image_inspector.avbtool_path = values["avbtool_path"] or None
        self.settings_store.save({key: value or None for key, value in values.items()})
        self.status.set("Cesty k AOSP Boot / AVB nástrojům byly uloženy.")

    def _pick_boot_image(self):
        path = filedialog.askopenfilename(
            title="Vybrat Android boot / recovery / vendor_boot",
            filetypes=[("Android boot images", "*.img *.bin"), ("Všechny soubory", "*.*")],
        )
        if path:
            self.boot_image_var.set(path)

    def _pick_avb_image(self):
        path = filedialog.askopenfilename(
            title="Vybrat vbmeta nebo AVB image",
            filetypes=[("Android images", "*.img *.bin"), ("Všechny soubory", "*.*")],
        )
        if path:
            self.avb_image_var.set(path)

    def _pick_avb_key(self):
        path = filedialog.askopenfilename(
            title="Vybrat AVB veřejný PEM klíč",
            filetypes=[("PEM key", "*.pem"), ("Všechny soubory", "*.*")],
        )
        if path:
            self.avb_key_var.set(path)

    def _boot_image_done(self, result, error, title):
        if not hasattr(self, "boot_output_text") or not self.boot_output_text.winfo_exists():
            self.status.set(f"{title} dokončeno; obrazovka modulu už není otevřená.")
            return
        if error:
            self._set_text(self.boot_output_text, f"{title} selhalo:\n{error}")
            self.status.set(f"{title} selhalo.")
            return
        if isinstance(result, BootImageReport):
            text = (
                f"Typ: {result.image_type}\nSoubor: {result.image_path}\n"
                + (f"Rozbaleno do: {result.output_directory}\n" if result.output_directory else "")
                + f"Extrahované soubory ({len(result.extracted_files)}):\n"
                + "\n".join(result.extracted_files)
                + f"\n\nPříkaz: {' '.join(result.command)}\n\n{result.output}"
            )
        elif isinstance(result, AvbImageReport):
            status = "ÚSPĚCH" if result.success else "NEÚSPĚCH / NEÚPLNÉ OVĚŘENÍ"
            text = (
                f"Operace: {result.operation}\nVýsledek: {status}\nSoubor: {result.image_path}\n"
                f"Příkaz: {' '.join(result.command)}\n\n{result.output or 'Nástroj nevrátil textový výstup.'}"
            )
        else:
            text = str(result)
        self._set_text(self.boot_output_text, text)
        self.status.set(f"{title} dokončeno.")

    def _inspect_boot_image(self):
        image = self.boot_image_var.get().strip()
        if not image:
            messagebox.showinfo("Boot Image", "Vyber boot.img nebo vendor_boot.img.")
            return
        self._start_background_task(
            "Analýza Boot Image",
            lambda: self.boot_image_inspector.inspect_boot_image(image),
            lambda result, error: self._boot_image_done(result, error, "Analýza boot image"),
        )

    def _unpack_boot_image(self):
        image = self.boot_image_var.get().strip()
        if not image:
            messagebox.showinfo("Boot Image", "Vyber boot.img nebo vendor_boot.img.")
            return
        parent = filedialog.askdirectory(title="Vybrat rodičovskou složku pro extrahované soubory")
        if not parent:
            return
        target = Path(parent) / f"{Path(image).stem}-unpacked"
        self._start_background_task(
            "Rozbalení Boot Image",
            lambda: self.boot_image_inspector.unpack_boot_image(image, target),
            lambda result, error: self._boot_image_done(result, error, "Rozbalení boot image"),
        )

    def _inspect_avb_image(self):
        image = self.avb_image_var.get().strip()
        if not image:
            messagebox.showinfo("AVB", "Vyber vbmeta nebo AVB image.")
            return
        self._start_background_task(
            "Načtení AVB metadat",
            lambda: self.boot_image_inspector.inspect_avb_image(image),
            lambda result, error: self._boot_image_done(result, error, "AVB metadata"),
        )

    def _verify_avb_image(self):
        image = self.avb_image_var.get().strip()
        if not image:
            messagebox.showinfo("AVB", "Vyber vbmeta nebo AVB image.")
            return
        key = self.avb_key_var.get().strip() or None
        chain = [item.strip() for item in self.avb_chain_var.get().split(";") if item.strip()]
        if not messagebox.askyesno(
            "Ověření Android Verified Boot",
            "Spustit kryptografickou kontrolu AVB metadat a všech dostupných descriptorů?\n"
            "Výsledek závisí na přítomnosti referenčních partition image a případných chained partition klíčů.",
        ):
            return
        self._start_background_task(
            "Ověření AVB image",
            lambda: self.boot_image_inspector.verify_avb_image(image, key, chain),
            lambda result, error: self._boot_image_done(result, error, "AVB verify"),
        )

    def _calculate_avb_digest(self):
        image = self.avb_image_var.get().strip()
        if not image:
            messagebox.showinfo("AVB", "Vyber vbmeta nebo AVB image.")
            return
        self._start_background_task(
            "Výpočet vbmeta digest",
            lambda: self.boot_image_inspector.calculate_vbmeta_digest(image, "sha256"),
            lambda result, error: self._boot_image_done(result, error, "AVB digest"),
        )

    def _save_boot_report(self):
        if not hasattr(self, "boot_output_text") or not self.boot_output_text.winfo_exists():
            return
        value = self.boot_output_text.get("1.0", "end-1c")
        if not value.strip():
            return
        path = filedialog.asksaveasfilename(
            title="Uložit Boot / AVB report", defaultextension=".txt",
            filetypes=[("Textový report", "*.txt"), ("Všechny soubory", "*.*")],
        )
        if path:
            Path(path).write_text(value, encoding="utf-8")
            self.status.set(f"Boot / AVB report uložen: {path}")

    def _dynamic_partition_page(self):
        self.clear_content()
        self._section_heading(
            "Dynamické oddíly / super.img",
            "Načtení metadat super, zjištění slotů zařízení a extrakce logických oddílů pomocí AOSP lpdump/lpunpack.",
        )
        tools = self._card(self.content, "AOSP Partition Tools", "Nastav lpdump.exe, lpunpack.exe, simg2img.exe, lpmake.exe a lpadd.exe z Android Open Source Project. Nástroje jsou volitelné a nejsou součástí Platform Tools.")
        tools.pack(fill="x", pady=(0, 10))
        self.dynamic_lpdump_var = tk.StringVar(value=self.dynamic_partition_inspector.lpdump_path or "")
        self.dynamic_lpunpack_var = tk.StringVar(value=self.dynamic_partition_inspector.lpunpack_path or "")
        self.dynamic_simg2img_var = tk.StringVar(value=self.dynamic_partition_inspector.simg2img_path or "")
        self.dynamic_lpmake_var = tk.StringVar(value=self.dynamic_partition_builder.lpmake_path or "")
        self.dynamic_lpadd_var = tk.StringVar(value=self.dynamic_partition_editor.lpadd_path or "")
        for label, variable in (("lpdump", self.dynamic_lpdump_var), ("lpunpack", self.dynamic_lpunpack_var),
                                ("simg2img", self.dynamic_simg2img_var), ("lpmake", self.dynamic_lpmake_var),
                                ("lpadd", self.dynamic_lpadd_var)):
            row = tk.Frame(tools, bg=PANEL)
            row.pack(fill="x", padx=14, pady=5)
            tk.Label(row, text=label, width=10, anchor="w", bg=PANEL, fg=TEXT).pack(side="left")
            tk.Entry(row, textvariable=variable, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                     relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=8)
            self._button(row, "Vybrat", lambda v=variable: self._browse_partition_tool(v)).pack(side="left")
        self._button(tools, "Uložit nástroje", self._save_dynamic_tools, True).pack(anchor="e", padx=14, pady=8)

        image_card = self._card(self.content, "Offline super.img", "Metadata lze prohlížet bez telefonu. Sparse super.img se před extrakcí automaticky převede pomocí simg2img. Extrakce nevykonává flash ani zápis do zařízení.")
        image_card.pack(fill="x", pady=(0, 10))
        self.dynamic_image_var = tk.StringVar()
        self.dynamic_slot_var = tk.StringVar(value="0")
        self.dynamic_partitions_var = tk.StringVar()
        self.dynamic_output_var = tk.StringVar()
        self.dynamic_additional_images: list[str] = []
        self.dynamic_additional_images_var = tk.StringVar(value="Žádné")
        image_row = tk.Frame(image_card, bg=PANEL)
        image_row.pack(fill="x", padx=14, pady=(12, 4))
        tk.Label(image_row, text="super.img", width=10, anchor="w", bg=PANEL, fg=TEXT).pack(side="left")
        tk.Entry(image_row, textvariable=self.dynamic_image_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                 relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=8)
        self._button(image_row, "Vybrat soubor", self._pick_dynamic_image).pack(side="left")
        extra_row = tk.Frame(image_card, bg=PANEL)
        extra_row.pack(fill="x", padx=14, pady=4)
        tk.Label(extra_row, text="Další super části", width=12, anchor="w", bg=PANEL, fg=TEXT).pack(side="left")
        tk.Entry(extra_row, textvariable=self.dynamic_additional_images_var, bg=PANEL2, fg=TEXT,
                 insertbackground=TEXT, relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=8)
        self._button(extra_row, "Vybrat více souborů", self._pick_dynamic_additional_images).pack(side="left")
        options = tk.Frame(image_card, bg=PANEL)
        options.pack(fill="x", padx=14, pady=4)
        tk.Label(options, text="Slot", bg=PANEL, fg=MUTED).pack(side="left")
        ttk.Combobox(options, textvariable=self.dynamic_slot_var, values=("0", "1", "2", "3"), width=5, state="readonly").pack(side="left", padx=(6, 18))
        tk.Label(options, text="Oddíly (volitelně, oddělit čárkou)", bg=PANEL, fg=MUTED).pack(side="left")
        tk.Entry(options, textvariable=self.dynamic_partitions_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                 relief="flat", width=42).pack(side="left", fill="x", expand=True, ipady=6, padx=8)
        out_row = tk.Frame(image_card, bg=PANEL)
        out_row.pack(fill="x", padx=14, pady=(4, 12))
        tk.Label(out_row, text="Výstupní složka", width=12, anchor="w", bg=PANEL, fg=TEXT).pack(side="left")
        tk.Entry(out_row, textvariable=self.dynamic_output_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                 relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=8)
        self._button(out_row, "Vybrat rodičovskou složku", self._pick_dynamic_output).pack(side="left")
        actions = tk.Frame(image_card, bg=PANEL)
        actions.pack(fill="x", padx=14, pady=(0, 12))
        self._button(actions, "Načíst metadata (lpdump)", self._inspect_dynamic_image, True).pack(side="left")
        self._button(actions, "Extrahovat oddíly (lpunpack)", self._extract_dynamic_image).pack(side="left", padx=8)

        builder_card = self._card(
            self.content, "Sestavení nového super.img (lpmake)",
            "Vytvoří lokální super obraz ze zvolených partition IMG. Nastav přesnou velikost super podle cílového zařízení, nebo použij auto pro minimální testovací obraz. Nic se neflashuje.",
        )
        builder_card.pack(fill="x", pady=(0, 10))
        self.super_build_device_size = tk.StringVar(value="auto")
        self.super_build_metadata_size = tk.StringVar(value="65536")
        self.super_build_metadata_slots = tk.StringVar(value="2")
        self.super_build_alignment = tk.StringVar(value="1048576")
        self.super_build_block_size = tk.StringVar(value="4096")
        self.super_build_super_name = tk.StringVar(value="super")
        self.super_build_groups = tk.StringVar(value="")
        self.super_build_sparse = tk.BooleanVar(value=True)
        self.super_build_force_full = tk.BooleanVar(value=True)
        self.super_build_auto_slots = tk.BooleanVar(value=False)
        self.super_build_virtual_ab = tk.BooleanVar(value=False)
        config = tk.Frame(builder_card, bg=PANEL)
        config.pack(fill="x", padx=14, pady=(12, 4))
        config_rows = (
            ("Velikost super (B / auto)", self.super_build_device_size),
            ("Metadata size (B)", self.super_build_metadata_size),
            ("Metadata slots", self.super_build_metadata_slots),
            ("Alignment (B)", self.super_build_alignment),
            ("Block size (B)", self.super_build_block_size),
            ("Název super", self.super_build_super_name),
            ("Skupiny name:size (B; odděl ;) ", self.super_build_groups),
        )
        for index, (label, variable) in enumerate(config_rows):
            row, column = divmod(index, 2)
            cell = tk.Frame(config, bg=PANEL)
            cell.grid(row=row, column=column, sticky="ew", padx=(0, 14), pady=4)
            tk.Label(cell, text=label, width=28, anchor="w", bg=PANEL, fg=MUTED).pack(side="left")
            tk.Entry(cell, textvariable=variable, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                     relief="flat").pack(side="left", fill="x", expand=True, ipady=6)
        config.columnconfigure(0, weight=1)
        config.columnconfigure(1, weight=1)
        flags = tk.Frame(builder_card, bg=PANEL)
        flags.pack(fill="x", padx=14, pady=4)
        for label, variable in (
            ("Sparse výstup pro Fastboot", self.super_build_sparse),
            ("Force full image", self.super_build_force_full),
            ("Auto slot suffixing", self.super_build_auto_slots),
            ("Virtual A/B metadata", self.super_build_virtual_ab),
        ):
            tk.Checkbutton(flags, text=label, variable=variable, bg=PANEL, fg=TEXT,
                           activebackground=PANEL, selectcolor=PANEL2).pack(side="left", padx=(0, 14))
        table_label = tk.Label(builder_card, text="Logické oddíly", bg=PANEL, fg=TEXT,
                               font=("Segoe UI", 9, "bold"))
        table_label.pack(anchor="w", padx=14, pady=(8, 2))
        headers = tk.Frame(builder_card, bg=PANEL)
        headers.pack(fill="x", padx=14, pady=(0, 2))
        for label, width in (("Název", 14), ("Velikost (B)", 14), ("Skupina", 14), ("Atributy", 10), ("Partition IMG", 30)):
            tk.Label(headers, text=label, width=width, anchor="w", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 4))
        self.super_build_rows_frame = tk.Frame(builder_card, bg=PANEL)
        self.super_build_rows_frame.pack(fill="x", padx=14)
        self.super_build_rows = []
        self._add_super_build_partition_row()
        row_actions = tk.Frame(builder_card, bg=PANEL)
        row_actions.pack(fill="x", padx=14, pady=6)
        self._button(row_actions, "Přidat oddíl", self._add_super_build_partition_row).pack(side="left")
        self._button(row_actions, "Sestavit super.img", self._build_super_image, True).pack(side="right")

        editor_card = self._card(
            self.content, "Úprava existujícího super.img (lpadd)",
            "Přidá nový logický oddíl nebo nahradí obsah existujícího. Pracuje vždy s pracovní kopií a ověří výstup přes lpdump. Zdrojový super.img zůstává beze změny."
        )
        editor_card.pack(fill="x", pady=(0, 10))
        self.lpadd_partition_var = tk.StringVar(value="")
        self.lpadd_group_var = tk.StringVar(value="")
        self.lpadd_image_var = tk.StringVar(value="")
        self.lpadd_replace_var = tk.BooleanVar(value=False)
        self.lpadd_readonly_var = tk.BooleanVar(value=False)
        edit_rows = (
            ("Název oddílu", self.lpadd_partition_var),
            ("Cílová skupina", self.lpadd_group_var),
        )
        for label, variable in edit_rows:
            row = tk.Frame(editor_card, bg=PANEL)
            row.pack(fill="x", padx=14, pady=4)
            tk.Label(row, text=label, width=18, anchor="w", bg=PANEL, fg=MUTED).pack(side="left")
            tk.Entry(row, textvariable=variable, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                     relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=8)
        image_row = tk.Frame(editor_card, bg=PANEL)
        image_row.pack(fill="x", padx=14, pady=4)
        tk.Label(image_row, text="Partition IMG", width=18, anchor="w", bg=PANEL, fg=MUTED).pack(side="left")
        tk.Entry(image_row, textvariable=self.lpadd_image_var, bg=PANEL2, fg=TEXT,
                 insertbackground=TEXT, relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=8)
        self._button(image_row, "Vybrat IMG…", self._pick_lpadd_image).pack(side="left")
        edit_flags = tk.Frame(editor_card, bg=PANEL)
        edit_flags.pack(fill="x", padx=14, pady=5)
        tk.Checkbutton(edit_flags, text="Nahradit existující oddíl (--replace)", variable=self.lpadd_replace_var,
                       bg=PANEL, fg=TEXT, activebackground=PANEL, selectcolor=PANEL2).pack(side="left", padx=(0, 18))
        tk.Checkbutton(edit_flags, text="Read-only oddíl (--readonly)", variable=self.lpadd_readonly_var,
                       bg=PANEL, fg=TEXT, activebackground=PANEL, selectcolor=PANEL2).pack(side="left")
        self._button(editor_card, "Přidat / nahradit oddíl v nové kopii", self._run_lpadd, True).pack(
            anchor="e", padx=14, pady=(4, 12)
        )

        compare_card = self._card(
            self.content, "Porovnání dvou super obrazů",
            "Porovná metadata obou super.img: přidané, odebrané a změněné oddíly, velikosti, skupiny, atributy, extent layout, group limity a metadata sloty. Obrazy se nemění."
        )
        compare_card.pack(fill="x", pady=(0, 10))
        self.super_compare_first_var = self.dynamic_image_var
        self.super_compare_second_var = tk.StringVar(value="")
        self.super_compare_first_slot_var = tk.StringVar(value="0")
        self.super_compare_second_slot_var = tk.StringVar(value="0")
        self.super_compare_result: SuperImageComparison | None = None
        for label, variable, picker in (
            ("První super.img", self.super_compare_first_var, False),
            ("Druhý super.img", self.super_compare_second_var, True),
        ):
            row = tk.Frame(compare_card, bg=PANEL)
            row.pack(fill="x", padx=14, pady=4)
            tk.Label(row, text=label, width=18, anchor="w", bg=PANEL, fg=MUTED).pack(side="left")
            tk.Entry(row, textvariable=variable, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                     relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=8)
            self._button(row, "Vybrat…", lambda v=variable: self._pick_super_compare_image(v)).pack(side="left")
        compare_options = tk.Frame(compare_card, bg=PANEL)
        compare_options.pack(fill="x", padx=14, pady=5)
        tk.Label(compare_options, text="Slot prvního", bg=PANEL, fg=MUTED).pack(side="left")
        ttk.Combobox(compare_options, textvariable=self.super_compare_first_slot_var,
                     values=("0", "1", "2", "3"), width=5, state="readonly").pack(side="left", padx=(6, 18))
        tk.Label(compare_options, text="Slot druhého", bg=PANEL, fg=MUTED).pack(side="left")
        ttk.Combobox(compare_options, textvariable=self.super_compare_second_slot_var,
                     values=("0", "1", "2", "3"), width=5, state="readonly").pack(side="left", padx=6)
        compare_actions = tk.Frame(compare_card, bg=PANEL)
        compare_actions.pack(fill="x", padx=14, pady=(4, 12))
        self._button(compare_actions, "Porovnat super.img", self._run_super_compare, True).pack(side="left")
        self._button(compare_actions, "Exportovat rozdíly CSV", self._save_super_compare_csv).pack(side="right")

        device_card = self._card(self.content, "Připojené Android zařízení", "Read-only dotazy na sloty, super odkazy, mapper a dostupnost lpdump. Přístup k blokovému zařízení závisí na shell/root oprávněních telefonu.")
        device_card.pack(fill="x", pady=(0, 10))
        device_row = tk.Frame(device_card, bg=PANEL)
        device_row.pack(fill="x", padx=14, pady=12)
        self.dynamic_device_var = tk.StringVar()
        self.dynamic_device_combo = ttk.Combobox(device_row, textvariable=self.dynamic_device_var, width=48, state="readonly")
        self.dynamic_device_combo.pack(side="left", padx=(0, 8))
        self._button(device_row, "Obnovit", self._refresh_dynamic_devices).pack(side="left")
        self._button(device_row, "Prozkoumat zařízení", self._inspect_dynamic_device, True).pack(side="left", padx=8)

        output = self._card(self.content, "Výstup", "Metadata, výpis oddílů a průběh extrakce.")
        output.pack(fill="both", expand=True)
        self.dynamic_output_text = tk.Text(output, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                            relief="flat", font=("Consolas", 9), wrap="word")
        self.dynamic_output_text.pack(fill="both", expand=True, padx=14, pady=12)
        self.dynamic_output_text.insert("1.0", "Vyber super.img a načti jeho metadata, nebo zvol připojené ADB zařízení.")
        self.dynamic_output_text.configure(state="disabled")
        self._button(output, "Uložit report", self._save_dynamic_report).pack(anchor="e", padx=14, pady=(0, 12))
        self._refresh_dynamic_devices()

    def _add_super_build_partition_row(self):
        row_frame = tk.Frame(self.super_build_rows_frame, bg=PANEL)
        row_frame.pack(fill="x", pady=2)
        row = {"frame": row_frame}
        for key, width, default in (
            ("name", 14, ""), ("size", 14, ""), ("group", 14, "default"),
        ):
            variable = tk.StringVar(value=default)
            row[key] = variable
            tk.Entry(row_frame, textvariable=variable, width=width, bg=PANEL2, fg=TEXT,
                     insertbackground=TEXT, relief="flat").pack(side="left", padx=(0, 4), ipady=5)
        row["attributes"] = tk.StringVar(value="none")
        ttk.Combobox(row_frame, textvariable=row["attributes"], values=("none", "readonly"),
                     state="readonly", width=9).pack(side="left", padx=(0, 4))
        row["image"] = tk.StringVar(value="")
        tk.Entry(row_frame, textvariable=row["image"], bg=PANEL2, fg=TEXT,
                 insertbackground=TEXT, relief="flat").pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 4))
        self._button(row_frame, "IMG…", lambda r=row: self._pick_super_build_image(r)).pack(side="left", padx=(0, 4))
        self._button(row_frame, "×", lambda r=row: self._remove_super_build_partition_row(r)).pack(side="left")
        self.super_build_rows.append(row)

    def _remove_super_build_partition_row(self, row):
        if row in self.super_build_rows:
            self.super_build_rows.remove(row)
            row["frame"].destroy()

    def _pick_super_build_image(self, row):
        path = filedialog.askopenfilename(
            title="Vybrat image pro logický oddíl",
            filetypes=[("Partition images", "*.img *.bin"), ("Všechny soubory", "*.*")],
        )
        if path:
            row["image"].set(path)

    def _build_super_image(self):
        partitions = []
        for row in self.super_build_rows:
            name = row["name"].get().strip()
            size = row["size"].get().strip()
            if not name and not size and not row["image"].get().strip():
                continue
            if not name or not size:
                messagebox.showerror("lpmake", "Každý vyplněný řádek musí mít název i velikost oddílu.")
                return
            partitions.append(PartitionInput(
                name=name, size=size, attributes=row["attributes"].get(),
                group=row["group"].get().strip() or "default",
                image_path=row["image"].get().strip() or None,
            ))
        groups = []
        for item in self.super_build_groups.get().split(";"):
            item = item.strip()
            if not item:
                continue
            if ":" not in item:
                messagebox.showerror("lpmake", f"Neplatná skupina {item!r}; použij name:size.")
                return
            name, size = item.rsplit(":", 1)
            groups.append(GroupInput(name.strip(), size.strip()))
        if not partitions:
            messagebox.showinfo("lpmake", "Přidej alespoň jeden logický oddíl.")
            return
        output = filedialog.asksaveasfilename(
            title="Uložit nové super.img", defaultextension=".img",
            initialfile="super.img", filetypes=[("Android image", "*.img"), ("Všechny soubory", "*.*")],
        )
        if not output:
            return
        options = {
            "device_size": self.super_build_device_size.get().strip() or "auto",
            "metadata_size": self.super_build_metadata_size.get().strip() or "65536",
            "metadata_slots": self.super_build_metadata_slots.get().strip() or "2",
            "partitions": partitions,
            "groups": groups,
            "sparse": self.super_build_sparse.get(),
            "block_size": self.super_build_block_size.get().strip() or "4096",
            "alignment": self.super_build_alignment.get().strip() or "1048576",
            "super_name": self.super_build_super_name.get().strip() or None,
            "force_full_image": self.super_build_force_full.get(),
            "auto_slot_suffixing": self.super_build_auto_slots.get(),
            "virtual_ab": self.super_build_virtual_ab.get(),
        }
        if not messagebox.askyesno(
            "Potvrdit sestavení super.img",
            "Vytvořit nový lokální obraz super.img s uvedenými oddíly?\n\n"
            "Operace nemění připojený telefon ani původní image soubory.",
        ):
            return
        self._start_background_task(
            "Sestavení super.img pomocí lpmake",
            lambda: self.dynamic_partition_builder.build(output, **options),
            self._super_build_done,
        )

    def _super_build_done(self, result, error):
        if not hasattr(self, "dynamic_output_text") or not self.dynamic_output_text.winfo_exists():
            self.status.set("Sestavení super.img dokončeno; obrazovka modulu už není otevřená.")
            return
        if error:
            self._set_text(self.dynamic_output_text, f"Sestavení super.img selhalo:\n{error}")
            self.status.set("Sestavení super.img selhalo.")
            return
        text = (
            f"SUPER IMAGE VYTVOŘEN\nVýstup: {result.output_path}\n"
            f"Velikost: {self._human_bytes(result.file_size)}\nSparse: {'ano' if result.sparse else 'ne'}\n"
            f"Oddíly: {', '.join(result.partitions)}\nSkupiny: {', '.join(result.groups) or 'default'}\n"
            f"SHA-256: {result.sha256}\n\nPříkaz: {' '.join(result.command)}\n\n{result.output}"
        )
        self._set_text(self.dynamic_output_text, text)
        self.status.set("Nový super.img byl sestaven a ověřen.")

    def _pick_lpadd_image(self):
        path = filedialog.askopenfilename(
            title="Vybrat image pro nový / nahrazovaný logický oddíl",
            filetypes=[("Partition images", "*.img *.bin"), ("Všechny soubory", "*.*")],
        )
        if path:
            self.lpadd_image_var.set(path)

    def _run_lpadd(self):
        source = self.dynamic_image_var.get().strip()
        partition = self.lpadd_partition_var.get().strip()
        group = self.lpadd_group_var.get().strip()
        image = self.lpadd_image_var.get().strip() or None
        if not source or not partition or not group:
            messagebox.showinfo("lpadd", "Vyber zdrojový super.img a vyplň název oddílu i existující cílovou skupinu.")
            return
        source_path = Path(source)
        if not source_path.is_file():
            messagebox.showerror("lpadd", f"Zdrojový super.img nebyl nalezen:\n{source}")
            return
        output = filedialog.asksaveasfilename(
            title="Uložit upravenou kopii super.img", defaultextension=".img",
            initialfile=f"{source_path.stem}-edited.img",
            filetypes=[("Android image", "*.img"), ("Všechny soubory", "*.*")],
        )
        if not output:
            return
        replacing = self.lpadd_replace_var.get()
        operation = "nahradit obsah" if replacing else "přidat nový"
        if not messagebox.askyesno(
            "Potvrdit lpadd",
            f"Opravdu chceš {operation} oddíl {partition} ve skupině {group}?\n\n"
            "Výstup vznikne jako nová kopie. Původní super.img se nemění. "
            "U sparse super obrazů může lpadd dočasně potřebovat velké množství místa na disku.",
        ):
            return
        self._start_background_task(
            "Úprava super.img pomocí lpadd",
            lambda: self.dynamic_partition_editor.edit(
                source, output, partition, group, image,
                replace=replacing, readonly=self.lpadd_readonly_var.get(),
            ),
            self._dynamic_partition_edit_done,
        )

    def _dynamic_partition_edit_done(self, result, error):
        if not hasattr(self, "dynamic_output_text") or not self.dynamic_output_text.winfo_exists():
            self.status.set("Úprava super.img skončila; pracovní obrazovka modulu už není otevřená.")
            return
        if error:
            self._set_text(self.dynamic_output_text, f"Úprava super.img selhala:\n{error}")
            self.status.set("Úprava super.img selhala.")
            return
        text = (
            f"SUPER IMAGE UPRAVEN\nZdroj: {result.source_path}\nVýstup: {result.output_path}\n"
            f"Operace: {result.operation}\nOddíl: {result.partition_name}\nSkupina: {result.group_name}\n"
            f"Partition IMG: {result.image_path or 'žádný, metadata-only oddíl'}\n"
            f"Read-only: {'ano' if result.readonly else 'ne'}\nVelikost: {self._human_bytes(result.file_size)}\n"
            f"SHA-256 výstupu: {result.sha256}\nSHA-256 zdroje: {result.source_sha256}\n\n"
            f"lpadd: {' '.join(result.command)}\n"
            f"lpdump ověření: {' '.join(result.verify_command)}\n\n{result.output}\n\n"
            f"OVĚŘENÁ METADATA\n{result.metadata_output}"
        )
        self._set_text(self.dynamic_output_text, text)
        self.status.set("Nová kopie super.img byla upravena, ověřena lpdump a opatřena SHA-256.")

    def _pick_super_compare_image(self, variable):
        path = filedialog.askopenfilename(
            title="Vybrat super image pro porovnání",
            filetypes=[("Super image", "*.img *.bin"), ("Všechny soubory", "*.*")],
        )
        if path:
            variable.set(path)

    def _run_super_compare(self):
        first = self.super_compare_first_var.get().strip()
        second = self.super_compare_second_var.get().strip()
        if not first or not second:
            messagebox.showinfo("Porovnání super.img", "Vyber první i druhý super obraz.")
            return
        self._start_background_task(
            "Porovnání super obrazů",
            lambda: self.dynamic_partition_comparator.compare(
                first, second, self.super_compare_first_slot_var.get(), self.super_compare_second_slot_var.get()
            ),
            self._super_compare_done,
        )

    def _super_compare_done(self, result, error):
        if error:
            self.super_compare_result = None
            if not hasattr(self, "dynamic_output_text") or not self.dynamic_output_text.winfo_exists():
                self.status.set(f"Porovnání super obrazů selhalo: {error}")
                return
            self._set_text(self.dynamic_output_text, f"Porovnání super obrazů selhalo:\n{error}")
            self.status.set("Porovnání super obrazů selhalo.")
            return
        self.super_compare_result = result
        if not hasattr(self, "dynamic_output_text") or not self.dynamic_output_text.winfo_exists():
            self.status.set("Porovnání super obrazů dokončeno; obrazovka modulu už není otevřená.")
            return
        lines = [
            "POROVNÁNÍ SUPER OBRÁZŮ",
            f"První: {result.first_image} (slot {result.first_slot})",
            f"Druhý: {result.second_image} (slot {result.second_slot})",
            f"Počet oddílů: {result.first_partition_count} → {result.second_partition_count}",
            f"Beze změny: {result.unchanged_partition_count}",
            f"Rozdíly: {len(result.changes)}",
            "",
        ]
        if result.metadata_changes:
            lines.append("ZMĚNY METADAT")
            lines.extend(f"• {item}" for item in result.metadata_changes)
            lines.append("")
        if result.changes:
            lines.append("ZMĚNY ODDÍLŮ A SKUPIN")
            for item in result.changes:
                lines.append(f"[{item.category}] {item.name}")
                lines.append(f"  Před: {item.before}")
                lines.append(f"  Po:   {item.after}")
                lines.append(f"  Rozdíl: {item.details}")
        else:
            lines.append("V metadatech nebyly nalezeny rozdíly.")
        self._set_text(self.dynamic_output_text, "\n".join(lines))
        self.status.set("Porovnání super obrazů dokončeno. Rozdíly lze exportovat do CSV.")

    def _save_super_compare_csv(self):
        if not self.super_compare_result:
            messagebox.showinfo("Porovnání super.img", "Nejdřív spusť porovnání dvou super obrazů.")
            return
        path = filedialog.asksaveasfilename(
            title="Exportovat rozdíly super.img", defaultextension=".csv",
            initialfile="super-image-diff.csv", filetypes=[("CSV", "*.csv"), ("Všechny soubory", "*.*")],
        )
        if path:
            Path(path).write_text(self.super_compare_result.csv_text, encoding="utf-8-sig", newline="")
            self.status.set(f"Porovnání super.img uloženo: {path}")

    def _browse_partition_tool(self, variable):
        path = filedialog.askopenfilename(
            title="Vybrat AOSP partition tool",
            filetypes=[("Windows aplikace", "*.exe"), ("Všechny soubory", "*.*")],
        )
        if path:
            variable.set(path)

    def _save_dynamic_tools(self):
        lpdump = self.dynamic_lpdump_var.get().strip()
        lpunpack = self.dynamic_lpunpack_var.get().strip()
        simg2img = self.dynamic_simg2img_var.get().strip()
        lpmake = self.dynamic_lpmake_var.get().strip()
        lpadd = self.dynamic_lpadd_var.get().strip()
        for label, value in (("lpdump", lpdump), ("lpunpack", lpunpack), ("simg2img", simg2img),
                             ("lpmake", lpmake), ("lpadd", lpadd)):
            if value and not Path(value).is_file():
                messagebox.showerror("Partition Tools", f"{label} nebyl nalezen:\n{value}")
                return
        self.dynamic_partition_inspector.lpdump_path = lpdump or None
        self.dynamic_partition_inspector.lpunpack_path = lpunpack or None
        self.dynamic_partition_inspector.simg2img_path = simg2img or None
        self.dynamic_partition_builder.lpmake_path = lpmake or None
        self.dynamic_partition_editor.lpadd_path = lpadd or None
        self.dynamic_partition_editor.lpdump_path = lpdump or None
        self.dynamic_partition_editor.simg2img_path = simg2img or None
        self.settings_store.save({"lpdump_path": lpdump or None, "lpunpack_path": lpunpack or None,
                                  "simg2img_path": simg2img or None, "lpmake_path": lpmake or None,
                                  "lpadd_path": lpadd or None})
        self.status.set("Cesty k AOSP partition tools byly uloženy.")

    def _pick_dynamic_image(self):
        path = filedialog.askopenfilename(
            title="Vybrat super image",
            filetypes=[("Super image", "*.img *.bin"), ("Všechny soubory", "*.*")],
        )
        if path:
            self.dynamic_image_var.set(path)

    def _pick_dynamic_additional_images(self):
        paths = filedialog.askopenfilenames(
            title="Vybrat další části super obrazu",
            filetypes=[("Super image části", "*.img *.bin"), ("Všechny soubory", "*.*")],
        )
        if paths:
            self.dynamic_additional_images = list(paths)
            self.dynamic_additional_images_var.set("; ".join(Path(path).name for path in paths))

    def _pick_dynamic_output(self):
        parent = filedialog.askdirectory(title="Vybrat rodičovskou složku pro extrakci")
        if parent:
            base = Path(self.dynamic_image_var.get()).stem or "super"
            self.dynamic_output_var.set(str(Path(parent) / f"{base}-unpacked"))

    def _dynamic_done(self, result, error, title):
        if not hasattr(self, "dynamic_output_text") or not self.dynamic_output_text.winfo_exists():
            self.status.set(f"{title} dokončeno; obrazovka modulu už není otevřená.")
            return
        if error:
            self._set_text(self.dynamic_output_text, f"{title} selhalo:\n{error}")
            self.status.set(f"{title} selhalo.")
            return
        if hasattr(result, "partition_names"):
            text = (
                f"Soubor: {result.image_path}\nSlot: {result.slot}\n"
                f"Oddíly: {', '.join(result.partition_names) or 'Parser názvů nenašel položky'}\n\n"
                f"Příkaz: {' '.join(result.command)}\n"
                + ("\nPřípravné příkazy:\n" + "\n".join(" ".join(command) for command in result.preprocessing_commands) + "\n"
                   if result.preprocessing_commands else "")
                + f"\n{result.output}"
            )
        elif hasattr(result, "extracted_files"):
            converted = "\n".join(" ".join(command) for command in result.preprocessing_commands)
            text = (
                f"Extrahováno do: {result.output_directory}\nSlot: {result.slot}\n"
                f"Soubory ({len(result.extracted_files)}):\n" + "\n".join(result.extracted_files)
                + (f"\n\nsimg2img příkazy:\n{converted}" if converted else "")
            )
        else:
            text = "\n\n".join(f"{key}:\n{value}" for key, value in result.items())
        self._set_text(self.dynamic_output_text, text)
        self.status.set(f"{title} dokončeno.")

    def _save_dynamic_report(self):
        if not hasattr(self, "dynamic_output_text") or not self.dynamic_output_text.winfo_exists():
            return
        value = self.dynamic_output_text.get("1.0", "end-1c")
        if not value.strip():
            return
        path = filedialog.asksaveasfilename(
            title="Uložit report dynamických oddílů",
            defaultextension=".txt",
            filetypes=[("Textový report", "*.txt"), ("Všechny soubory", "*.*")],
        )
        if path:
            Path(path).write_text(value, encoding="utf-8")
            self.status.set(f"Report uložen: {path}")

    def _inspect_dynamic_image(self):
        image = self.dynamic_image_var.get().strip()
        if not image:
            messagebox.showinfo("Dynamické oddíly", "Vyber soubor super.img.")
            return
        slot = self.dynamic_slot_var.get().strip() or "0"
        self._start_background_task(
            "Načítání super.img metadata",
            lambda: self.dynamic_partition_inspector.inspect_super_image(image, slot),
            lambda result, error: self._dynamic_done(result, error, "lpdump"),
        )

    def _extract_dynamic_image(self):
        image = self.dynamic_image_var.get().strip()
        target = self.dynamic_output_var.get().strip()
        if not image or not target:
            messagebox.showinfo("Dynamické oddíly", "Vyber super.img a novou výstupní složku.")
            return
        partitions = [name.strip() for name in self.dynamic_partitions_var.get().split(",") if name.strip()]
        slot = self.dynamic_slot_var.get().strip() or "0"
        self._start_background_task(
            "Extrakce dynamických oddílů",
            lambda: self.dynamic_partition_inspector.extract_super_image(
                image, target, slot, partitions, self.dynamic_additional_images
            ),
            lambda result, error: self._dynamic_done(result, error, "lpunpack"),
        )

    def _refresh_dynamic_devices(self):
        if not hasattr(self, "dynamic_device_combo") or not self.dynamic_device_combo.winfo_exists():
            return
        devices, _ = self.service.scan()
        values = [f"{device.serial}  [{device.mode} / {device.state}]" for device in devices
                  if device.mode == "ADB" and device.state == "connected"]
        self.dynamic_device_combo.configure(values=values)
        if values:
            self.dynamic_device_combo.current(0)
        else:
            self.dynamic_device_var.set("")

    def _inspect_dynamic_device(self):
        selected = self.dynamic_device_var.get().strip()
        if not selected:
            messagebox.showinfo("Dynamické oddíly", "Není vybráno připojené ADB zařízení.")
            return
        serial = selected.split("  [", 1)[0]
        devices, _ = self.service.scan()
        if not any(device.serial == serial and device.mode == "ADB" and device.state == "connected"
                   for device in devices):
            messagebox.showerror("Dynamické oddíly", "Vybrané zařízení už není připojené. Obnov seznam.")
            return
        self._start_background_task(
            "Android super diagnostika",
            lambda: self.dynamic_partition_inspector.inspect_device(serial),
            lambda result, error: self._dynamic_done(result, error, "ADB super diagnostika"),
        )

    def _fastboot_diagnostics_page(self):
        self.clear_content()
        self._section_heading(
            "Fastboot Diagnostika",
            "Read-only kontrola bootloader proměnných a vybraných velikostí oddílů. Nepoužívá flash, erase, unlock ani změnu slotu.",
        )
        target = self._card(self.content, "Cílové Fastboot zařízení", "Připoj telefon do klasického Fastboot nebo FastbootD a vyber jeho sériové číslo.")
        target.pack(fill="x", pady=(0, 12))
        row = tk.Frame(target, bg=PANEL)
        row.pack(fill="x", padx=14, pady=14)
        self.fastboot_diag_target = tk.StringVar()
        self.fastboot_diag_combo = ttk.Combobox(row, textvariable=self.fastboot_diag_target,
                                                state="readonly", width=48)
        self.fastboot_diag_combo.pack(side="left", padx=(0, 8))
        self._button(row, "Obnovit zařízení", self._refresh_fastboot_diag_targets).pack(side="left")
        self._button(row, "Spustit Fastboot report", self._run_fastboot_diagnostics, True).pack(side="left", padx=8)
        custom_row = tk.Frame(target, bg=PANEL)
        custom_row.pack(fill="x", padx=14, pady=(0, 14))
        tk.Label(custom_row, text="Vlastní getvar", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 8))
        self.fastboot_custom_var = tk.StringVar(value="all")
        ttk.Entry(custom_row, textvariable=self.fastboot_custom_var, width=30).pack(side="left", ipady=5, padx=(0, 8))
        self._button(custom_row, "Spustit vlastní getvar", self._run_fastboot_custom_getvar).pack(side="left")
        output = self._card(self.content, "Bootloader report", "Souhrnný report používá běžné proměnné. Vlastní getvar / all umožňuje načíst také vendor-specific údaje; příkaz je pouze pro čtení.")
        output.pack(fill="both", expand=True)
        self.fastboot_diag_output = tk.Text(output, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                            relief="flat", font=("Consolas", 9), wrap="word")
        self.fastboot_diag_output.pack(fill="both", expand=True, padx=14, pady=12)
        self.fastboot_diag_output.insert("1.0", "Vyber připojené Fastboot zařízení a spusť read-only kontrolu.")
        self.fastboot_diag_output.configure(state="disabled")
        self._button(output, "Uložit report", self._save_fastboot_diagnostics).pack(anchor="e", padx=14, pady=(0, 12))
        self._refresh_fastboot_diag_targets()

    def _refresh_fastboot_diag_targets(self):
        self.refresh_devices()
        if not hasattr(self, "fastboot_diag_combo") or not self.fastboot_diag_combo.winfo_exists():
            return
        devices = [d for d in self.devices if d.mode == "Fastboot" and d.state == "connected"]
        values = [f"{d.serial}  [{d.mode} / {d.state}]" for d in devices]
        self.fastboot_diag_combo.configure(values=values)
        if values:
            self.fastboot_diag_combo.current(0)
        else:
            self.fastboot_diag_target.set("")

    def _run_fastboot_diagnostics(self):
        selected = self.fastboot_diag_target.get().strip()
        if not selected:
            messagebox.showinfo("ACID FLASH", "Není vybráno připojené Fastboot zařízení.")
            return
        serial = selected.split("  [", 1)[0]
        if not any(d.serial == serial and d.mode == "Fastboot" and d.state == "connected" for d in self.devices):
            messagebox.showerror("Fastboot Diagnostika", "Zařízení už není dostupné. Obnov seznam.")
            return
        self._start_background_task(
            "Fastboot diagnostika",
            lambda: self.fastboot_diagnostics.collect(serial),
            lambda result, error: self._fastboot_diagnostics_done(serial, result, error),
        )

    def _run_fastboot_custom_getvar(self):
        selected = self.fastboot_diag_target.get().strip()
        if not selected:
            messagebox.showinfo("ACID FLASH", "Není vybráno připojené Fastboot zařízení.")
            return
        serial = selected.split("  [", 1)[0]
        if not any(d.serial == serial and d.mode == "Fastboot" and d.state == "connected" for d in self.devices):
            messagebox.showerror("Fastboot Diagnostika", "Zařízení už není dostupné. Obnov seznam.")
            return
        variable = self.fastboot_custom_var.get().strip()
        if not variable:
            messagebox.showinfo("Fastboot getvar", "Zadej proměnnou nebo all.")
            return
        self._start_background_task(
            f"Fastboot getvar {variable}",
            lambda: self.fastboot_diagnostics.custom_getvar(serial, variable),
            lambda result, error: self._fastboot_custom_getvar_done(result, error),
        )

    def _fastboot_custom_getvar_done(self, result, error):
        self._set_text(self.fastboot_diag_output, result if not error else f"Fastboot getvar selhal:\n{error}")
        self.status.set("Vlastní Fastboot getvar dokončen." if not error else "Fastboot getvar selhal.")

    def _fastboot_diagnostics_done(self, serial, result, error):
        if error:
            self._set_text(self.fastboot_diag_output, f"Fastboot diagnostika selhala: {error}")
            self.status.set("Fastboot diagnostika selhala.")
            return
        lines = ["ACID FLASH | FASTBOOT READ-ONLY REPORT", f"Zařízení: {serial}", "=" * 68]
        lines.extend(f"{key}: {value}" for key, value in result.items())
        self._set_text(self.fastboot_diag_output, "\n".join(lines))
        self.status.set(f"Fastboot report dokončen: {serial}")

    def _save_fastboot_diagnostics(self):
        if not hasattr(self, "fastboot_diag_output"):
            return
        content = self.fastboot_diag_output.get("1.0", "end-1c")
        path = filedialog.asksaveasfilename(title="Uložit Fastboot report", defaultextension=".txt",
                                            filetypes=[("Textový report", "*.txt")])
        if path:
            try:
                Path(path).write_text(content, encoding="utf-8")
                self.status.set(f"Fastboot report uložen: {path}")
            except OSError as exc:
                messagebox.showerror("Fastboot report", str(exc))

    def _tools_page(self):
        self.clear_content()
        self._section_heading("Diagnostické nástroje", "Rychlé přednastavené kontroly. Pro vlastní příkazy včetně zápisu použij Správa zařízení → ADB / Root / Shell.")
        card = self._card(self.content, "Cílové zařízení", "Vyber připojené zařízení pro diagnostiku.")
        card.pack(fill="x", pady=(0, 12))
        row = tk.Frame(card, bg=PANEL)
        row.pack(fill="x", padx=14, pady=14)
        self.tool_target = tk.StringVar()
        values = [f"{d.serial}  [{d.mode} / {d.state}]" for d in self.devices]
        self.tool_combo = ttk.Combobox(row, textvariable=self.tool_target, values=values, state="readonly", width=45)
        self.tool_combo.pack(side="left", padx=(0, 10))
        if values:
            current = next((i for i, d in enumerate(self.devices) if self.selected_device and d.serial == self.selected_device.serial), 0)
            self.tool_combo.current(current)
        self._button(row, "Obnovit", self._refresh_tool_targets).pack(side="left")
        actions = tk.Frame(card, bg=PANEL)
        actions.pack(fill="x", padx=14, pady=(0, 14))
        self._button(actions, "Vlastnosti systému", lambda: self.run_tool("Vlastnosti systému")).pack(side="left", padx=(0, 6))
        self._button(actions, "Baterie", lambda: self.run_tool("Baterie")).pack(side="left", padx=6)
        self._button(actions, "Úložiště", lambda: self.run_tool("Úložiště")).pack(side="left", padx=6)
        self._button(actions, "Seznam aplikací", lambda: self.run_tool("Seznam balíčků")).pack(side="left", padx=6)
        self._button(actions, "Rozšířený přehled", lambda: self.run_tool("Rozšířený přehled")).pack(side="left", padx=6)
        self._button(actions, "Fastboot proměnné", lambda: self.run_tool("Informace o zařízení")).pack(side="left", padx=6)

        output = self._card(self.content, "Výstup diagnostiky", "Výstup můžeš uložit jako textový protokol.")
        output.pack(fill="both", expand=True)
        self.tool_output = tk.Text(output, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat",
                                   font=("Consolas", 9), wrap="none")
        self.tool_output.pack(fill="both", expand=True, padx=14, pady=12)
        self.tool_output.insert("1.0", "Vyber zařízení a spusť některou z kontrol.")
        self.tool_output.configure(state="disabled")
        self._button(output, "Uložit protokol", self.save_diagnostic).pack(anchor="e", padx=14, pady=(0, 12))

    def _artifact_inspector_page(self):
        self.clear_content()
        self._section_heading(
            "Kontrola souborů a servisních nástrojů",
            "Statická kontrola APK, ZIP, EXE, RAR, 7z a skriptů. Nic se neinstaluje, nerozbaluje na disk ani nespouští.",
        )
        card = self._card(
            self.content, "1. Vyber soubor",
            "Kontrola vypíše SHA-256, metadata APK, oprávnění, vnořené payloady, rizikové příkazy a dostupné podpisové metadata.",
        )
        card.pack(fill="x", pady=(0, 10))
        row = tk.Frame(card, bg=PANEL)
        row.pack(fill="x", padx=14, pady=14)
        self.artifact_path_var = tk.StringVar()
        tk.Entry(row, textvariable=self.artifact_path_var, bg=PANEL2, fg=TEXT,
                 insertbackground=TEXT, relief="flat", font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 8))
        self._button(row, "Procházet…", self._artifact_choose_file).pack(side="left", padx=(0, 8))
        self._button(row, "Analyzovat", self._artifact_start_inspection, True).pack(side="left")

        output = self._card(
            self.content, "2. Výsledek statické kontroly",
            "Nálezy jsou indicie k ručnímu ověření, nikoli antivirový verdikt. Podpisová metadata nejsou automaticky považována za platný podpis.",
        )
        output.pack(fill="both", expand=True)
        self.artifact_output = tk.Text(output, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                       relief="flat", font=("Consolas", 9), wrap="word")
        self.artifact_output.pack(fill="both", expand=True, padx=14, pady=12)
        self.artifact_output.insert("1.0", "Vyber APK, ZIP, EXE, RAR, 7z nebo instalační skript a spusť statickou kontrolu.\n\nSoubor nebude spuštěn ani nainstalován.")
        self.artifact_output.configure(state="disabled")
        actions = tk.Frame(output, bg=PANEL)
        actions.pack(fill="x", padx=14, pady=(0, 12))
        self._button(actions, "Uložit report", self._artifact_save_report).pack(side="right")

    def _artifact_choose_file(self):
        path = filedialog.askopenfilename(
            title="Vybrat soubor ke statické kontrole",
            filetypes=[("Podporované soubory", "*.apk *.zip *.exe *.msi *.rar *.7z *.sh *.bat *.cmd *.ps1 *.py"),
                       ("Všechny soubory", "*.*")],
        )
        if path:
            self.artifact_path_var.set(path)

    def _artifact_start_inspection(self):
        path = self.artifact_path_var.get().strip()
        if not path:
            messagebox.showinfo("Kontrola souborů", "Nejdřív vyber soubor.")
            return
        self._start_background_task(
            "Statická kontrola souboru",
            lambda: self.artifact_inspector.inspect(path),
            self._artifact_inspection_done,
        )

    def _artifact_inspection_done(self, result: ArtifactReport | None, error: str | None):
        if error:
            self._set_text(self.artifact_output, f"Kontrola selhala: {error}")
            self.status.set("Statická kontrola souboru selhala.")
            return
        self.artifact_last_report = result
        self._set_text(self.artifact_output, self.artifact_inspector.format_report(result))
        self.status.set(f"Statická kontrola dokončena: {result.filename}")

    def _artifact_save_report(self):
        report = getattr(self, "artifact_last_report", None)
        if not report:
            messagebox.showinfo("Kontrola souborů", "Nejdřív spusť kontrolu souboru.")
            return
        path = filedialog.asksaveasfilename(
            title="Uložit statický audit", defaultextension=".txt",
            filetypes=[("Textový report", "*.txt")],
        )
        if not path:
            return
        try:
            Path(path).write_text(self.artifact_inspector.format_report(report), encoding="utf-8")
            self.status.set(f"Report uložen: {path}")
        except OSError as exc:
            messagebox.showerror("Kontrola souborů", str(exc))

    def _destructive_actions_page(self):
        self.clear_content()
        self._section_heading(
            "Pokročilé servisní mazání",
            "Destruktivní akce pro autorizované zařízení. Mazání dat neodstraňuje FRP, Google účet, Activation Lock, MDM ani jiné vlastnické ochrany.",
        )
        warning = self._card(
            self.content, "Než budeš pokračovat",
            "Zálohuj data. Zkontroluj sériové číslo. Vymazání aplikace odstraní její lokální data; Fastboot -w smaže uživatelská data a cache, pokud je zařízení podporuje.",
        )
        warning.pack(fill="x", pady=(0, 10))
        tk.Label(warning, text="Tyto akce nelze vrátit zpět. ACID FLASH vyžaduje přesnou potvrzovací frázi a znovu ověří cílové zařízení těsně před provedením.",
                 bg=PANEL, fg=ACCENT, font=("Segoe UI", 9, "bold"), wraplength=950, justify="left").pack(anchor="w", padx=14, pady=(0, 12))
        notebook = ttk.Notebook(self.content)
        notebook.pack(fill="both", expand=True)
        app_tab = tk.Frame(notebook, bg=BG)
        wipe_tab = tk.Frame(notebook, bg=BG)
        notebook.add(app_tab, text="  DATA JEDNÉ APLIKACE  ")
        notebook.add(wipe_tab, text="  KOMPLETNÍ FASTBOOT WIPE  ")

        app_card = self._card(app_tab, "Vymazat data konkrétní aplikace", "Používá pouze `adb shell pm clear` pro zadaný package ID a explicitně vybrané autorizované ADB zařízení.")
        app_card.pack(fill="x", pady=(10, 10))
        row = tk.Frame(app_card, bg=PANEL)
        row.pack(fill="x", padx=14, pady=12)
        self.erase_app_target = tk.StringVar()
        self.erase_app_combo = ttk.Combobox(row, textvariable=self.erase_app_target, state="readonly", width=46)
        self.erase_app_combo.pack(side="left", padx=(0, 8))
        self._button(row, "Obnovit ADB zařízení", self._refresh_destructive_targets).pack(side="left")
        package_row = tk.Frame(app_card, bg=PANEL)
        package_row.pack(fill="x", padx=14, pady=(0, 12))
        tk.Label(package_row, text="Package ID", bg=PANEL, fg=TEXT).pack(side="left", padx=(0, 8))
        self.erase_app_package = tk.StringVar()
        ttk.Entry(package_row, textvariable=self.erase_app_package, width=38).pack(side="left", ipady=5, padx=(0, 8))
        self._button(package_row, "VYMAZAT DATA APLIKACE", self._destructive_clear_app_data, True).pack(side="left")

        wipe_card = self._card(wipe_tab, "Vymazat userdata a cache", "Příkaz `fastboot -s SERIAL -w`. Je dostupný pouze pokud Fastboot zařízení hlásí `unlocked=yes`.")
        wipe_card.pack(fill="x", pady=(10, 10))
        wipe_row = tk.Frame(wipe_card, bg=PANEL)
        wipe_row.pack(fill="x", padx=14, pady=12)
        self.erase_fastboot_target = tk.StringVar()
        self.erase_fastboot_combo = ttk.Combobox(wipe_row, textvariable=self.erase_fastboot_target, state="readonly", width=46)
        self.erase_fastboot_combo.pack(side="left", padx=(0, 8))
        self._button(wipe_row, "Obnovit Fastboot zařízení", self._refresh_destructive_targets).pack(side="left", padx=(0, 8))
        self._button(wipe_row, "Prověřit předpoklady", self._destructive_prepare_fastboot_wipe, True).pack(side="left")
        self._button(wipe_row, "ERASE vybraného oddílu", self._destructive_erase_partition, True).pack(side="left", padx=8)
        service_card = self._card(self.content, "Restart a správa účtů Android", "Otevře systémové nastavení účtů nebo restartuje vybrané autorizované zařízení. Účty se mění pouze v oficiálním systémovém UI.")
        service_card.pack(fill="x", pady=(10, 8))
        service_row = tk.Frame(service_card, bg=PANEL)
        service_row.pack(fill="x", padx=14, pady=10)
        self.service_adb_target = tk.StringVar()
        self.service_adb_combo = ttk.Combobox(service_row, textvariable=self.service_adb_target, state="readonly", width=38)
        self.service_adb_combo.pack(side="left", padx=(0, 8))
        self._button(service_row, "Obnovit ADB", self._refresh_destructive_targets).pack(side="left", padx=(0, 8))
        self._button(service_row, "Nastavení účtů", self._destructive_open_accounts).pack(side="left", padx=(0, 8))
        self._button(service_row, "Restart systému", lambda: self._destructive_reboot("system")).pack(side="left", padx=(0, 8))
        self._button(service_row, "Recovery", lambda: self._destructive_reboot("recovery")).pack(side="left", padx=(0, 8))
        self._button(service_row, "Bootloader", lambda: self._destructive_reboot("bootloader")).pack(side="left")

        self.destructive_output = tk.Text(self.content, height=10, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                          relief="flat", font=("Consolas", 9), wrap="word")
        self.destructive_output.pack(fill="both", expand=True, pady=(0, 8))
        self._set_text(self.destructive_output, "Vyber cílové zařízení. Nejprve se provede kontrola režimu a oprávnění; žádné mazání se nespustí bez přesné potvrzovací fráze.")
        self._refresh_destructive_targets()

    def _destructive_open_accounts(self):
        selected = self.service_adb_target.get().strip()
        if not selected:
            messagebox.showinfo("Nastavení účtů", "Vyber autorizované ADB zařízení.", parent=self.root); return
        serial = selected.split("  [", 1)[0]
        phrase = simpledialog.askstring("Potvrzení", "Pro otevření systémového nastavení napiš: OTEVRIT NASTAVENI UCTU", parent=self.root)
        if phrase is None: return
        self._start_background_task("Nastavení účtů Android", lambda: self._destructive_manager().open_android_account_settings(serial, confirmation_phrase=phrase), self._destructive_action_done)

    def _destructive_reboot(self, target: str):
        selected = self.service_adb_target.get().strip()
        if not selected:
            messagebox.showinfo("Restart zařízení", "Vyber autorizované ADB zařízení.", parent=self.root); return
        serial = selected.split("  [", 1)[0]
        if not messagebox.askyesno("Restart zařízení", f"Odeslat restart zařízení {serial} do režimu {target}?", parent=self.root): return
        self._start_background_task("Restart Android", lambda: self._destructive_manager().reboot_android(serial, target), self._destructive_action_done)

    def _destructive_manager(self):
        return DestructiveActionManager(self.service.adb, self.service.fastboot)

    def _refresh_destructive_targets(self):
        self.refresh_devices()
        if hasattr(self, "erase_app_combo") and self.erase_app_combo.winfo_exists():
            devices = [d for d in self.devices if d.mode == "ADB" and d.state == "device"]
            values = [f"{d.serial}  [{d.mode} / {d.state}]" for d in devices]
            self.erase_app_combo.configure(values=values)
            if values:
                self.erase_app_combo.current(0)
            else:
                self.erase_app_target.set("")
        if hasattr(self, "service_adb_combo") and self.service_adb_combo.winfo_exists():
            devices = [d for d in self.devices if d.mode == "ADB" and d.state == "device"]
            values = [f"{d.serial}  [{d.mode} / {d.state}]" for d in devices]
            self.service_adb_combo.configure(values=values)
            if values: self.service_adb_combo.current(0)
            else: self.service_adb_target.set("")
        if hasattr(self, "erase_fastboot_combo") and self.erase_fastboot_combo.winfo_exists():
            devices = [d for d in self.devices if d.mode == "Fastboot" and d.state == "connected"]
            values = [f"{d.serial}  [{d.mode} / {d.state}]" for d in devices]
            self.erase_fastboot_combo.configure(values=values)
            if values:
                self.erase_fastboot_combo.current(0)
            else:
                self.erase_fastboot_target.set("")

    def _destructive_clear_app_data(self):
        selected = self.erase_app_target.get().strip()
        package = self.erase_app_package.get().strip()
        if not selected or not package:
            messagebox.showinfo("Vymazání dat aplikace", "Vyber autorizované ADB zařízení a zadej package ID.")
            return
        serial = selected.split("  [", 1)[0]
        messagebox.showwarning("Nevratná akce", f"Budou odstraněna lokální data aplikace {package} na zařízení {serial}. APK se neodinstaluje.")
        phrase = simpledialog.askstring("Potvrzení vymazání", "Pro potvrzení napiš přesně: VYMAZAT DATA APLIKACE")
        if phrase is None:
            return
        self._start_background_task(
            "Vymazání dat aplikace",
            lambda: self._destructive_manager().clear_app_data(serial, package, confirmation_phrase=phrase),
            self._destructive_action_done,
        )

    def _destructive_erase_partition(self):
        selected = self.erase_fastboot_target.get().strip()
        if not selected:
            messagebox.showinfo("Fastboot erase", "Vyber připojené Fastboot zařízení.", parent=self.root); return
        serial = selected.split("  [", 1)[0]
        partition = simpledialog.askstring("Fastboot erase", "Zadej podporovaný oddíl (cache, userdata, metadata, misc, vendor_boot, boot, recovery):", parent=self.root)
        if not partition: return
        if not messagebox.askyesno("Nevratné vymazání oddílu", f"Opravdu vymazat oddíl {partition} na {serial}? Chybný oddíl může zařízení znefunkčnit.", parent=self.root): return
        phrase = simpledialog.askstring("Potvrzení erase", "Pro potvrzení napiš přesně: VYMAZAT ODDIL", parent=self.root)
        if phrase is None: return
        self._start_background_task("Fastboot erase", lambda: self._destructive_manager().erase_fastboot_partition(serial, partition, confirmation_phrase=phrase), self._destructive_action_done)

    def _destructive_prepare_fastboot_wipe(self):
        selected = self.erase_fastboot_target.get().strip()
        if not selected:
            messagebox.showinfo("Fastboot wipe", "Vyber připojené Fastboot zařízení.")
            return
        serial = selected.split("  [", 1)[0]
        self._start_background_task(
            "Kontrola Fastboot wipe",
            lambda: self._destructive_manager().prepare_fastboot_wipe(serial),
            self._destructive_fastboot_preflight_done,
        )

    def _destructive_fastboot_preflight_done(self, plan: FastbootWipePlan | None, error: str | None):
        if error:
            self._set_text(self.destructive_output, f"Předběžná kontrola selhala:\n{error}")
            return
        details = "\n".join(f"• {item}" for item in plan.checks)
        self._set_text(self.destructive_output, f"PŘIPRAVENÝ FASTBOOT WIPE\nZařízení: {plan.serial}\nPříkaz: {' '.join(plan.command_args)}\n\n{details}")
        messagebox.showwarning("Nevratné smazání", f"Fastboot wipe smaže uživatelská data zařízení {plan.serial}. FRP a účtové zámky zůstanou aktivní. Pokračuj jen po ověření zálohy a vlastnictví.")
        phrase = simpledialog.askstring("Potvrzení Fastboot wipe", "Pro potvrzení napiš přesně: SMAZAT VSECHNA DATA")
        if phrase is None:
            return
        self._start_background_task(
            "Fastboot wipe userdata",
            lambda: self._destructive_manager().execute_fastboot_wipe(plan, confirmation_phrase=phrase),
            self._destructive_action_done,
        )

    def _destructive_action_done(self, result, error):
        self._set_text(self.destructive_output, result if not error else f"Destruktivní operace selhala:\n{error}")
        self.status.set("Destruktivní operace dokončena." if not error else "Destruktivní operace selhala.")
        if not error:
            self._refresh_destructive_targets()

    def _refresh_tool_targets(self):
        self.refresh_devices()
        if hasattr(self, "tool_combo"):
            values = [f"{d.serial}  [{d.mode} / {d.state}]" for d in self.devices]
            self.tool_combo.configure(values=values)
            if values:
                self.tool_combo.current(0)
            else:
                self.tool_target.set("")

    def run_tool(self, action: str):
        selected = self.tool_target.get()
        if not selected:
            messagebox.showinfo("ACID FLASH", "Není vybráno žádné zařízení.")
            return
        serial = selected.split("  [", 1)[0]
        device = next((d for d in self.devices if d.serial == serial), None)
        if not device:
            messagebox.showerror("ACID FLASH", "Zařízení už není v seznamu. Obnov připojení.")
            return
        actual_action = action
        if action == "Informace o zařízení" and device.mode != "Fastboot":
            self._set_text(self.tool_output, "Fastboot proměnné jsou dostupné pouze po přepnutí zařízení do režimu Fastboot.")
            return
        if action == "Rozšířený přehled":
            if device.mode == "Fastboot":
                self._set_text(self.tool_output, "Rozšířená Android diagnostika vyžaduje režim ADB. Fastboot nabízí pouze omezené bootloader proměnné.")
                return
            try:
                report = self.service.extended_diagnostics(device.serial)
                output = "\n\n".join(f"{key}:\n{value}" for key, value in report.items())
            except (OSError, RuntimeError, ValueError) as exc:
                output = f"Diagnostiku se nepodařilo dokončit: {exc}"
        else:
            if device.mode == "Fastboot" and action not in ("Informace o zařízení", "Produkt", "Aktivní slot"):
                self._set_text(self.tool_output, "Tato kontrola je dostupná pouze v režimu ADB.")
                return
            output = self.service.run_diagnostic(device.serial, device.mode, actual_action)
        self._set_text(self.tool_output, f"ACID FLASH DIAGNOSTICS\nZařízení: {device.serial}\nRežim: {device.mode}\nAkce: {action}\n{'=' * 68}\n{output}")
        self.status.set(f"Diagnostika dokončena: {action} | {device.serial}")

    def save_diagnostic(self):
        if not hasattr(self, "tool_output"):
            return
        text = self.tool_output.get("1.0", "end-1c")
        path = filedialog.asksaveasfilename(title="Uložit diagnostický protokol", defaultextension=".txt",
                                            filetypes=[("Textový protokol", "*.txt")])
        if path:
            try:
                Path(path).write_text(text, encoding="utf-8")
                self.status.set(f"Protokol uložen: {path}")
            except OSError as exc:
                messagebox.showerror("Chyba ukládání", str(exc))

    def _selected_adb_serial(self, variable: tk.StringVar) -> str | None:
        selected = variable.get().strip()
        if not selected:
            return None
        serial = selected.split("  [", 1)[0]
        device = next((item for item in self.devices if item.serial == serial), None)
        if not device or device.mode not in ("ADB", "Recovery ADB") or device.state != "device":
            return None
        return serial

    def _refresh_adb_target_combo(self, combo, variable):
        self.refresh_devices()
        eligible = [d for d in self.devices if d.mode == "ADB" and d.state == "device"]
        values = [f"{d.serial}  [{d.mode} / {d.state}]" for d in eligible]
        combo.configure(values=values)
        if values:
            current = variable.get()
            if current in values:
                combo.set(current)
            else:
                combo.current(0)
        else:
            variable.set("")
        return eligible

    def _file_manager_page(self):
        self.clear_content()
        self._section_heading(
            "Správce souborů",
            "Procházení libovolných cest dostupných ADB shellu; volitelně přes existující su/root. Oprávnění cíle určuje Android a zvolená identita shellu.",
        )
        target = self._card(self.content, "1. Android zařízení", "Telefon musí být autorizovaný v ADB a v běžícím Androidu.")
        target.pack(fill="x", pady=(0, 10))
        row = tk.Frame(target, bg=PANEL)
        row.pack(fill="x", padx=14, pady=12)
        self.file_target = tk.StringVar()
        self.file_target_combo = ttk.Combobox(row, textvariable=self.file_target, state="readonly", width=48)
        self.file_target_combo.pack(side="left", padx=(0, 8))
        self._button(row, "Obnovit zařízení", lambda: self._refresh_adb_target_combo(self.file_target_combo, self.file_target)).pack(side="left")

        browser = self._card(self.content, "2. Android souborový systém", "Dvojklikem otevři libovolnou dostupnou složku. Root režim používá pouze již dostupné su; pro systémové cesty může být nutné root oprávnění.")
        browser.pack(fill="both", expand=True, pady=(0, 10))
        path_row = tk.Frame(browser, bg=PANEL)
        path_row.pack(fill="x", padx=14, pady=(12, 6))
        self.file_remote_path = tk.StringVar(value="/sdcard")
        tk.Entry(path_row, textvariable=self.file_remote_path, bg=PANEL2, fg=TEXT,
                 insertbackground=TEXT, relief="flat", font=("Consolas", 9)).pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 8))
        self._button(path_row, "Přejít / Obnovit", self.refresh_file_listing, True).pack(side="left")
        self._button(path_row, "O úroveň výš", self.file_go_up).pack(side="left", padx=6)
        self.file_root_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(path_row, text="Root / su", variable=self.file_root_var).pack(side="left", padx=8)

        columns = ("name", "kind", "size", "modified")
        self.file_tree = ttk.Treeview(browser, columns=columns, show="headings", height=12)
        for col, title, width in (("name", "NÁZEV", 350), ("kind", "TYP", 100), ("size", "VELIKOST", 110), ("modified", "ZMĚNĚNO", 190)):
            self.file_tree.heading(col, text=title)
            self.file_tree.column(col, width=width, anchor="w")
        self.file_tree.pack(fill="both", expand=True, padx=14, pady=8)
        self.file_tree.bind("<Double-1>", self._on_file_double_click)
        self.remote_entries: dict[str, object] = {}

        actions = tk.Frame(browser, bg=PANEL)
        actions.pack(fill="x", padx=14, pady=(0, 12))
        self.file_pull_button = self._button(actions, "Stáhnout vybrané", self.pull_selected_file, True)
        self.file_pull_button.pack(side="left")
        self.file_push_button = self._button(actions, "Nahrát soubor do telefonu", self.push_file_to_device)
        self.file_push_button.pack(side="left", padx=8)
        self.file_mkdir_button = self._button(actions, "Nová složka", self.create_remote_directory)
        self.file_mkdir_button.pack(side="left", padx=8)
        self._button(actions, "Přejmenovat / přesunout", self.rename_remote_entry).pack(side="left", padx=4)
        self._button(actions, "Smazat", self.delete_remote_entry).pack(side="left", padx=4)
        self.file_overwrite_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(actions, text="Povolit přepsání cíle", variable=self.file_overwrite_var).pack(side="right", padx=8)

        self.file_output = tk.Text(browser, height=3, bg=PANEL, fg=MUTED, insertbackground=TEXT,
                                   relief="flat", font=("Consolas", 8), wrap="word")
        self.file_output.pack(fill="x", padx=14, pady=(0, 10))
        self.file_output.insert("1.0", "Vyber autorizované ADB zařízení a načti /sdcard.")
        self.file_output.configure(state="disabled")
        self._refresh_adb_target_combo(self.file_target_combo, self.file_target)
        if self.file_target.get():
            self.refresh_file_listing()

    def refresh_file_listing(self):
        if not hasattr(self, "file_tree") or not self.file_tree.winfo_exists():
            return
        serial = self._selected_adb_serial(self.file_target)
        if not serial:
            self._set_text(self.file_output, "Není vybráno autorizované ADB zařízení ve stavu device.")
            return
        try:
            path = self.file_manager.normalize_remote_path(self.file_remote_path.get())
            entries = self.file_manager.list_directory(serial, path, root=self.file_root_var.get())
            self.file_remote_path.set(path)
            self.file_tree.delete(*self.file_tree.get_children())
            self.remote_entries = {}
            for index, entry in enumerate(entries):
                iid = str(index)
                self.remote_entries[iid] = entry
                kind = "Složka" if entry.is_dir else "Soubor"
                size = "—" if entry.is_dir or entry.size is None else self._human_bytes(entry.size)
                self.file_tree.insert("", "end", iid=iid, values=(entry.name, kind, size, entry.modified))
            self._set_text(self.file_output, f"{path} | položek: {len(entries)} | Zařízení: {serial}")
            self.status.set(f"Správce souborů: načteno {len(entries)} položek z {path}.")
        except (ADBFileError, OSError, ValueError) as exc:
            self._set_text(self.file_output, f"Chyba načítání: {exc}")
            self.status.set("Správce souborů: načtení selhalo.")

    def file_go_up(self):
        try:
            current = self.file_manager.normalize_remote_path(self.file_remote_path.get())
            from pathlib import PurePosixPath
            path = PurePosixPath(current)
            self.file_remote_path.set(str(path.parent if path.parent != path else path))
            self.refresh_file_listing()
        except ADBFileError as exc:
            self._set_text(self.file_output, str(exc))

    def _on_file_double_click(self, _event=None):
        selection = self.file_tree.selection()
        if not selection:
            return
        entry = self.remote_entries.get(selection[0])
        if not entry:
            return
        if entry.is_dir:
            self.file_remote_path.set(entry.path)
            self.refresh_file_listing()
        else:
            self.pull_selected_file()

    def _start_background_task(self, label: str, task, on_done) -> bool:
        """Start one IO task without blocking Tk and report whether it was accepted."""
        if self.background_busy:
            messagebox.showinfo("ACID FLASH", "Jiná přenosová operace právě běží.")
            return False
        self.background_busy = True
        self.status.set(f"Probíhá: {label}…")

        def worker():
            try:
                result = task()
                self.background_queue.put((label, result, None, on_done))
            except Exception as exc:
                self.background_queue.put((label, None, str(exc), on_done))

        try:
            threading.Thread(target=worker, daemon=True, name="AcidFlash-IO").start()
        except Exception:
            self.background_busy = False
            raise
        return True

    def _poll_background_task(self):
        try:
            label, result, error, callback = self.background_queue.get_nowait()
            self.background_busy = False
            try:
                callback(result, error)
            except Exception as exc:
                self.status.set(f"{label}: dokončení selhalo: {exc}")
        except queue.Empty:
            pass
        if self.root.winfo_exists():
            self.root.after(250, self._poll_background_task)

    def pull_selected_file(self):
        serial = self._selected_adb_serial(self.file_target)
        selection = self.file_tree.selection() if hasattr(self, "file_tree") else ()
        if not serial or not selection:
            messagebox.showinfo("ACID FLASH", "Vyber zařízení a soubor nebo složku.")
            return
        entry = self.remote_entries.get(selection[0])
        if not entry:
            return
        destination = filedialog.askdirectory(title="Vybrat cílovou složku v počítači")
        if not destination:
            return
        if not messagebox.askyesno("Potvrdit stažení", f"Stáhnout z telefonu?\n\n{entry.path}\n\nDo počítače:\n{destination}"):
            return
        self._start_background_task(
            "ADB pull",
            lambda: self.file_manager.pull(serial, entry.path, destination,
                                           root=self.file_root_var.get(), overwrite=self.file_overwrite_var.get()),
            lambda result, error: self._file_task_done("ADB pull", result, error),
        )

    def push_file_to_device(self):
        serial = self._selected_adb_serial(self.file_target)
        if not serial:
            messagebox.showinfo("ACID FLASH", "Vyber autorizované ADB zařízení.")
            return
        local_file = filedialog.askopenfilename(title="Vybrat soubor z počítače")
        if not local_file:
            return
        try:
            remote_dir = self.file_manager.normalize_remote_path(self.file_remote_path.get())
        except ADBFileError as exc:
            messagebox.showerror("Neplatná cesta", str(exc))
            return
        overwrite = self.file_overwrite_var.get()
        root_mode = self.file_root_var.get()
        if not messagebox.askyesno("Potvrdit nahrání", f"Nahrát tento soubor do telefonu?\n\n{local_file}\n\nCíl: {remote_dir}\n\nRoot/su: {'ANO' if root_mode else 'NE'}\nPřepsat existující soubor: {'ANO' if overwrite else 'NE'}"):
            return
        self._start_background_task(
            "ADB push",
            lambda: self.file_manager.push(serial, local_file, remote_dir, root=root_mode, overwrite=overwrite),
            lambda result, error: self._file_task_done("ADB push", result, error),
        )

    def create_remote_directory(self):
        serial = self._selected_adb_serial(self.file_target)
        if not serial:
            messagebox.showinfo("ACID FLASH", "Vyber autorizované ADB zařízení.")
            return
        name = simpledialog.askstring("Nová složka", "Název nové složky:", parent=self.root)
        if name is None:
            return
        if not name or name in (".", "..") or "/" in name or "\\" in name or "\x00" in name:
            messagebox.showerror("ACID FLASH", "Název složky není platný.")
            return
        from pathlib import PurePosixPath
        target = str(PurePosixPath(self.file_remote_path.get()) / name)
        if not messagebox.askyesno("Potvrdit vytvoření", f"Vytvořit složku?\n\n{target}"):
            return
        self._start_background_task(
            "Vytvoření složky",
            lambda: self.file_manager.make_directory(serial, target, root=self.file_root_var.get()),
            lambda result, error: self._file_task_done("Vytvoření složky", result, error),
        )

    def delete_remote_entry(self):
        serial = self._selected_adb_serial(self.file_target)
        selection = self.file_tree.selection() if hasattr(self, "file_tree") else ()
        if not serial or not selection:
            messagebox.showinfo("Správce souborů", "Vyber soubor nebo složku, kterou chceš odstranit.")
            return
        entry = self.remote_entries.get(selection[0])
        if not entry:
            return
        root_mode = self.file_root_var.get()
        if not messagebox.askyesno(
            "Potvrdit odstranění",
            f"Opravdu odstranit {'celou složku včetně obsahu' if entry.is_dir else 'soubor'}?\n\n{entry.path}\nZařízení: {serial}\nRoot/su: {'ANO' if root_mode else 'NE'}\n\nOperaci nelze vrátit zpět.",
        ):
            return
        self._start_background_task(
            "Odstranění položky",
            lambda: self.file_manager.delete(serial, entry.path, recursive=entry.is_dir, root=root_mode),
            lambda result, error: self._file_task_done("Odstranění položky", result, error),
        )

    def rename_remote_entry(self):
        serial = self._selected_adb_serial(self.file_target)
        selection = self.file_tree.selection() if hasattr(self, "file_tree") else ()
        if not serial or not selection:
            messagebox.showinfo("Správce souborů", "Vyber soubor nebo složku, kterou chceš přejmenovat nebo přesunout.")
            return
        entry = self.remote_entries.get(selection[0])
        if not entry:
            return
        new_name = simpledialog.askstring(
            "Přejmenovat / přesunout", "Nový název nebo absolutní cílová cesta:",
            initialvalue=entry.name, parent=self.root,
        )
        if new_name is None:
            return
        from pathlib import PurePosixPath
        target = new_name.strip() if new_name.strip().startswith("/") else str(PurePosixPath(self.file_remote_path.get()) / new_name.strip())
        root_mode = self.file_root_var.get()
        overwrite = self.file_overwrite_var.get()
        if not messagebox.askyesno(
            "Potvrdit přesun", f"Přesunout / přejmenovat?\n\n{entry.path}\n→ {target}\nRoot/su: {'ANO' if root_mode else 'NE'}\nPřepsání cíle: {'ANO' if overwrite else 'NE'}",
        ):
            return
        self._start_background_task(
            "Přejmenování / přesun",
            lambda: self.file_manager.rename(serial, entry.path, target, root=root_mode, overwrite=overwrite),
            lambda result, error: self._file_task_done("Přejmenování / přesun", result, error),
        )

    def _file_task_done(self, label: str, result, error):
        text = f"{label}: chyba: {error}" if error else f"{label}: dokončeno.\n{result}"
        if hasattr(self, "file_output") and self.file_output.winfo_exists():
            self._set_text(self.file_output, text)
        self.status.set(text.splitlines()[0])
        if not error and label in ("ADB push", "Vytvoření složky", "Odstranění položky", "Přejmenování / přesun"):
            self.refresh_file_listing()

    def _app_backup_page(self):
        self.clear_content()
        self._section_heading(
            "Záloha APK a seznam aplikací",
            "Export seznamu balíčků a záloha APK souborů přes ADB. Soukromá data aplikací ani přihlašovací údaje se nekopírují.",
        )
        target = self._card(self.content, "1. Cílové zařízení", "Vyžaduje autorizované ADB připojení. Recovery a Fastboot režim nejsou podporovány.")
        target.pack(fill="x", pady=(0, 10))
        row = tk.Frame(target, bg=PANEL)
        row.pack(fill="x", padx=14, pady=12)
        self.backup_target = tk.StringVar()
        self.backup_target_combo = ttk.Combobox(row, textvariable=self.backup_target, state="readonly", width=52)
        self.backup_target_combo.pack(side="left", padx=(0, 8))
        self._button(row, "Obnovit zařízení", lambda: self._refresh_adb_target_combo(self.backup_target_combo, self.backup_target)).pack(side="left")
        self.backup_third_party = tk.BooleanVar(value=True)
        tk.Checkbutton(target, text="Pouze uživatelské aplikace (doporučeno)", variable=self.backup_third_party,
                       bg=PANEL, fg=TEXT, activebackground=PANEL, activeforeground=TEXT,
                       selectcolor=PANEL2, font=("Segoe UI", 9)).pack(anchor="w", padx=14, pady=(0, 12))

        actions = tk.Frame(self.content, bg=BG)
        actions.pack(fill="x", pady=(0, 10))
        self._button(actions, "Exportovat seznam aplikací CSV", self.export_app_list, True).pack(side="left")
        self._button(actions, "Zálohovat APK soubory", self.backup_apks).pack(side="left", padx=8)

        result = self._card(self.content, "Výsledek", "APK záloha může obsahovat více souborů pro jednu aplikaci (base.apk a split APK). Některé systémové / chráněné APK nemusí být čitelné.")
        result.pack(fill="both", expand=True)
        self.backup_output = tk.Text(result, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                     relief="flat", font=("Consolas", 9), wrap="word")
        self.backup_output.pack(fill="both", expand=True, padx=14, pady=12)
        self.backup_output.insert("1.0", "Vyber zařízení. Export seznamu vytvoří CSV; záloha APK vytvoří složku pro každou aplikaci a backup-manifest.csv.")
        self.backup_output.configure(state="disabled")
        self._refresh_adb_target_combo(self.backup_target_combo, self.backup_target)

    def export_app_list(self):
        serial = self._selected_adb_serial(self.backup_target)
        if not serial:
            messagebox.showinfo("ACID FLASH", "Vyber autorizované ADB zařízení.")
            return
        target = filedialog.asksaveasfilename(title="Exportovat seznam aplikací", defaultextension=".csv",
                                              filetypes=[("CSV soubor", "*.csv")], initialfile="android-app-list.csv")
        if not target:
            return
        third_party = self.backup_third_party.get()
        self._start_background_task(
            "Export seznamu aplikací",
            lambda: self.app_backup_manager.export_package_list(serial, target, third_party_only=third_party),
            lambda result, error: self._backup_task_done("Export seznamu aplikací", result, error, target),
        )

    def backup_apks(self):
        serial = self._selected_adb_serial(self.backup_target)
        if not serial:
            messagebox.showinfo("ACID FLASH", "Vyber autorizované ADB zařízení.")
            return
        destination = filedialog.askdirectory(title="Vybrat cílovou složku pro APK zálohu")
        if not destination:
            return
        third_party = self.backup_third_party.get()
        category = "pouze uživatelské aplikace" if third_party else "všechny aplikace"
        if not messagebox.askyesno("Potvrdit APK zálohu", f"Spustit zálohu APK ({category})?\n\nCíl: {destination}\n\nNezálohují se soukromá data aplikací."):
            return
        self._start_background_task(
            "Záloha APK",
            lambda: self.app_backup_manager.backup_apks(serial, destination, third_party_only=third_party),
            lambda result, error: self._backup_task_done("Záloha APK", result, error, destination),
        )

    def _backup_task_done(self, label: str, result, error, destination: str):
        if error:
            output = f"{label} selhal:\n{error}"
        elif label.startswith("Export"):
            output = f"Export dokončen.\nZařízení: {self.backup_target.get()}\nPočet balíčků: {len(result)}\nSoubor: {destination}"
        else:
            successes = sum(1 for item in result if item.status == "ok")
            failures = len(result) - successes
            lines = ["APK ZÁLOHA DOKONČENA", f"Položky: {len(result)}", f"Úspěšné: {successes}", f"Neúspěšné / nedostupné: {failures}", f"Cíl: {destination}", ""]
            lines.extend(f"{item.package} | {item.status} | {item.remote_path or item.detail}" for item in result[:100])
            lines.append("\nManifest: backup-manifest.csv")
            output = "\n".join(lines)
        if hasattr(self, "backup_output") and self.backup_output.winfo_exists():
            self._set_text(self.backup_output, output)
        self.status.set(output.splitlines()[0])

    def _device_data_backup_page(self):
        self.clear_content()
        self._section_heading(
            "Záloha a obnova dat",
            "Bezpečná kopie běžných souborů ze sdíleného úložiště Androidu. Nejde o obnovu smazaných dat ani o kopii soukromých dat aplikací.",
        )
        target = self._card(self.content, "1. Cílové zařízení", "Vyžaduje autorizované ADB připojení. Telefon musí být odemčený a musí povolit přístup k USB ladění.")
        target.pack(fill="x", pady=(0, 10))
        row = tk.Frame(target, bg=PANEL)
        row.pack(fill="x", padx=14, pady=12)
        self.data_backup_target = tk.StringVar()
        self.data_backup_target_combo = ttk.Combobox(row, textvariable=self.data_backup_target, state="readonly", width=52)
        self.data_backup_target_combo.pack(side="left", padx=(0, 8))
        self._button(row, "Obnovit zařízení", lambda: self._refresh_adb_target_combo(self.data_backup_target_combo, self.data_backup_target)).pack(side="left")

        folders = self._card(self.content, "2. Co zálohovat", "Výchozí volba pokrývá obvyklé uživatelské složky. Nedostupné nebo neexistující složky budou označeny samostatně.")
        folders.pack(fill="x", pady=(0, 10))
        optional_media_profiles = {name for name in BACKUP_FOLDERS if name.startswith("WhatsApp ")}
        self.data_backup_folder_vars = {
            name: tk.BooleanVar(value=name not in optional_media_profiles) for name in BACKUP_FOLDERS
        }
        folder_grid = tk.Frame(folders, bg=PANEL)
        folder_grid.pack(fill="x", padx=14, pady=12)
        for index, name in enumerate(BACKUP_FOLDERS):
            tk.Checkbutton(
                folder_grid, text=name, variable=self.data_backup_folder_vars[name],
                bg=PANEL, fg=TEXT, activebackground=PANEL, activeforeground=TEXT,
                selectcolor=PANEL2, font=("Segoe UI", 9),
            ).grid(row=index // 4, column=index % 4, sticky="w", padx=(0, 18), pady=3)

        actions = tk.Frame(self.content, bg=BG)
        actions.pack(fill="x", pady=(0, 10))
        self._button(actions, "Vytvořit zálohu", self.create_shared_data_backup, True).pack(side="left")
        self._button(actions, "Obnovit ze zálohy", self.restore_shared_data_backup).pack(side="left", padx=8)
        encrypted_actions = tk.Frame(self.content, bg=BG)
        encrypted_actions.pack(fill="x", pady=(0, 10))
        self._button(encrypted_actions, "Vytvořit ŠIFROVANOU zálohu", self.create_encrypted_shared_data_backup, True).pack(side="left")
        self._button(encrypted_actions, "Obnovit z .acidvault", self.restore_encrypted_shared_data_backup).pack(side="left", padx=8)

        transfer = self._card(
            self.content,
            "Přenos mezi dvěma Android zařízeními",
            "Oba telefony musí být současně autorizované v ADB. Data se nejprve zkopírují do počítače jako kontrolovaná ACID FLASH záloha a potom do druhého telefonu. Mezikopie zůstane uložená.",
        )
        transfer.pack(fill="x", pady=(0, 10))
        transfer_row = tk.Frame(transfer, bg=PANEL)
        transfer_row.pack(fill="x", padx=14, pady=12)
        tk.Label(transfer_row, text="Zdroj", bg=PANEL, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 6))
        self.data_transfer_source = tk.StringVar()
        self.data_transfer_source_combo = ttk.Combobox(
            transfer_row, textvariable=self.data_transfer_source, state="readonly", width=31
        )
        self.data_transfer_source_combo.pack(side="left", padx=(0, 12))
        tk.Label(transfer_row, text="Cíl", bg=PANEL, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 6))
        self.data_transfer_target = tk.StringVar()
        self.data_transfer_target_combo = ttk.Combobox(
            transfer_row, textvariable=self.data_transfer_target, state="readonly", width=31
        )
        self.data_transfer_target_combo.pack(side="left", padx=(0, 8))
        self._button(transfer_row, "Načíst telefony", self._refresh_device_transfer_combos).pack(side="left", padx=(0, 8))
        self._button(transfer_row, "Přenést data", self.transfer_shared_data_between_devices, True).pack(side="left", padx=(0, 8))
        self._button(transfer_row, "Přenést ŠIFROVANĚ", self.transfer_encrypted_shared_data_between_devices).pack(side="left")

        result = self._card(self.content, "3. Výsledek a omezení", "Zálohy obsahují manifest JSON se SHA-256 každého souboru. Obnova kontroluje integritu a nikdy nepřepisuje existující soubory v telefonu.")
        result.pack(fill="both", expand=True)
        self.data_backup_output = tk.Text(result, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                          relief="flat", font=("Consolas", 9), wrap="word")
        self.data_backup_output.pack(fill="both", expand=True, padx=14, pady=12)
        self.data_backup_output.insert(
            "1.0",
            "Záloha kopíruje pouze přístupné soubory ze sdíleného úložiště /sdcard. Volitelné profily WhatsApp zahrnují jen veřejná média, nikoli zprávy nebo soukromé databáze aplikace.\n"
            "Obnova neobnovuje smazané soubory a existující soubory nepřepíše.\n"
            "Vyber ADB zařízení a složky, které chceš zazálohovat."
        )
        self.data_backup_output.configure(state="disabled")
        self._refresh_adb_target_combo(self.data_backup_target_combo, self.data_backup_target)
        self._refresh_device_transfer_combos()

    def _refresh_device_transfer_combos(self):
        self.refresh_devices()
        eligible = [d for d in self.devices if d.mode == "ADB" and d.state == "device"]
        values = [f"{d.serial}  [{d.mode} / {d.state}]" for d in eligible]
        for combo, variable in (
            (self.data_transfer_source_combo, self.data_transfer_source),
            (self.data_transfer_target_combo, self.data_transfer_target),
        ):
            combo.configure(values=values)
            if variable.get() in values:
                combo.set(variable.get())
            elif values:
                combo.current(0)
            else:
                variable.set("")
        source = self._selected_adb_serial(self.data_transfer_source)
        target = self._selected_adb_serial(self.data_transfer_target)
        if len(values) > 1 and source == target:
            source_index = next((index for index, device in enumerate(eligible) if device.serial == source), 0)
            self.data_transfer_target_combo.current(1 if source_index == 0 else 0)
        return eligible

    def create_shared_data_backup(self):
        serial = self._selected_adb_serial(self.data_backup_target)
        if not serial:
            messagebox.showinfo("ACID FLASH", "Vyber autorizované ADB zařízení.")
            return
        folders = [name for name, variable in self.data_backup_folder_vars.items() if variable.get()]
        if not folders:
            messagebox.showinfo("ACID FLASH", "Vyber alespoň jednu složku.")
            return
        destination = filedialog.askdirectory(title="Vybrat cílovou složku pro zálohu Android dat")
        if not destination:
            return
        names = ", ".join(folders)
        if not messagebox.askyesno(
            "Potvrdit zálohu",
            f"Zkopírovat vybrané složky ze zařízení {serial}?\n\n{names}\n\n"
            f"Cíl: {destination}\n\nKopírují se jen přístupné soubory ve sdíleném úložišti. Profily WhatsApp zahrnují pouze média, nikoli zprávy, databáze ani soukromá data aplikací. Smazané soubory nejsou součástí zálohy.",
        ):
            return
        self._start_background_task(
            "Záloha uživatelských dat",
            lambda: self.device_data_backup.backup_shared_data(serial, destination, folders),
            self._shared_data_backup_done,
        )

    def create_encrypted_shared_data_backup(self):
        serial = self._selected_adb_serial(self.data_backup_target)
        if not serial:
            messagebox.showinfo("ACID FLASH", "Vyber autorizované ADB zařízení.")
            return
        folders = [name for name, variable in self.data_backup_folder_vars.items() if variable.get()]
        if not folders:
            messagebox.showinfo("ACID FLASH", "Vyber alespoň jednu složku.")
            return
        target = filedialog.asksaveasfilename(
            title="Uložit šifrovanou Android zálohu", defaultextension=".acidvault",
            filetypes=[("ACID VAULT", "*.acidvault")], initialfile=f"android-{serial}.acidvault",
        )
        if not target:
            return
        password = simpledialog.askstring("Šifrovaná Android záloha", "Zadej nové heslo (minimálně 10 znaků):", show="*", parent=self.root)
        if password is None:
            return
        confirmation = simpledialog.askstring("Šifrovaná Android záloha", "Zopakuj heslo:", show="*", parent=self.root)
        if confirmation is None:
            return
        if password != confirmation:
            messagebox.showerror("ACID FLASH", "Hesla se neshodují.")
            return
        if not messagebox.askyesno(
            "Potvrdit šifrovanou zálohu",
            f"Zálohovat {len(folders)} vybraných složek ze zařízení {serial} do šifrovaného ACID VAULT?\n\n"
            "Do cílové složky se uloží pouze šifrovaný soubor. Pracovní kopie je během zálohy dočasně uložena v počítači a po dokončení odstraněna; bezpečné přepsání SSD není zaručeno.",
        ):
            return
        self._start_background_task(
            "Vytvoření šifrované Android zálohy",
            lambda: self.device_data_backup.backup_shared_data_encrypted(serial, target, folders, password),
            self._encrypted_shared_data_backup_done,
        )

    def _encrypted_shared_data_backup_done(self, result, error):
        if error:
            output = f"ŠIFROVANÁ ZÁLOHA SELHALA\n{error}"
        else:
            output = "\n".join([
                "ŠIFROVANÁ ANDROID ZÁLOHA DOKONČENA",
                f"Zařízení: {result.source_serial}",
                f"ACID VAULT: {result.vault_file}",
                f"Souborů: {result.files}",
                f"Velikost dat: {self._human_bytes(result.bytes)}",
                "Data jsou uložena šifrovaně pomocí AES-256-GCM. Heslo není uloženo.",
                "Poznámka: dočasná pracovní data nejsou na SSD bezpečně přepisována.",
            ])
        self._set_text_if_exists("data_backup_output", output)
        self.status.set(output.splitlines()[0])

    def restore_encrypted_shared_data_backup(self):
        serial = self._selected_adb_serial(self.data_backup_target)
        if not serial:
            messagebox.showinfo("ACID FLASH", "Vyber autorizované ADB zařízení.")
            return
        vault = filedialog.askopenfilename(
            title="Vybrat šifrovanou Android zálohu",
            filetypes=[("ACID VAULT", "*.acidvault"), ("Všechny soubory", "*.*")],
        )
        if not vault:
            return
        password = simpledialog.askstring("Obnova Android zálohy", "Zadej heslo k ACID VAULT:", show="*", parent=self.root)
        if password is None:
            return
        if not messagebox.askyesno(
            "Potvrdit obnovu šifrované zálohy",
            f"Ověřit heslo, rozšifrovat zálohu {Path(vault).name} v dočasné pracovní složce a obnovit data do zařízení {serial}?\n\n"
            "SHA-256 se ověřuje pro každý soubor. Existující soubory se nepřepíšou.",
        ):
            return
        self._start_background_task(
            "Obnova šifrované Android zálohy",
            lambda: self.device_data_backup.restore_shared_data_encrypted(serial, vault, password),
            self._encrypted_shared_data_restore_done,
        )

    def _encrypted_shared_data_restore_done(self, result, error):
        if error:
            output = f"OBNOVA ŠIFROVANÉ ZÁLOHY SELHALA\n{error}"
        else:
            output = "\n".join([
                "OBNOVA ZE ŠIFROVANÉ ZÁLOHY DOKONČENA",
                f"Původní zařízení: {result.original_serial}",
                f"Cílové zařízení: {result.target_serial}",
                f"ACID VAULT: {result.vault_file}",
                f"Obnoveno: {result.restored} | Přeskočeno: {result.skipped} | Chyby: {result.failed}",
                "Heslo není uloženo; dočasná dešifrovaná pracovní kopie byla odstraněna.",
            ])
        self._set_text_if_exists("data_backup_output", output)
        self.status.set(output.splitlines()[0])

    def transfer_encrypted_shared_data_between_devices(self):
        source = self._selected_adb_serial(self.data_transfer_source)
        target = self._selected_adb_serial(self.data_transfer_target)
        if not source or not target or source == target:
            messagebox.showinfo("ACID FLASH", "Vyber dvě různá autorizovaná ADB zařízení.")
            return
        folders = [name for name, variable in self.data_backup_folder_vars.items() if variable.get()]
        if not folders:
            messagebox.showinfo("ACID FLASH", "Vyber alespoň jednu složku k přenosu.")
            return
        output = filedialog.asksaveasfilename(
            title="Uložit šifrovanou mezizálohu přenosu", defaultextension=".acidvault",
            filetypes=[("ACID VAULT", "*.acidvault")], initialfile=f"transfer-{source}-to-{target}.acidvault",
        )
        if not output:
            return
        password = simpledialog.askstring("Šifrovaný přenos", "Zadej nové heslo (minimálně 10 znaků):", show="*", parent=self.root)
        if password is None:
            return
        confirmation = simpledialog.askstring("Šifrovaný přenos", "Zopakuj heslo:", show="*", parent=self.root)
        if confirmation is None:
            return
        if password != confirmation:
            messagebox.showerror("ACID FLASH", "Hesla se neshodují.")
            return
        if not messagebox.askyesno(
            "Potvrdit šifrovaný přenos",
            f"Zdroj: {source}\nCíl: {target}\nSložek: {len(folders)}\n\n"
            "Mezikopie na disku bude uložena jako AES-256-GCM ACID VAULT. Pro samotnou obnovu se data dočasně rozšifrují v počítači; bezpečné přepsání SSD není zaručeno.",
        ):
            return
        self._start_background_task(
            "Šifrovaný přenos mezi Android zařízeními",
            lambda: self.device_data_backup.transfer_shared_data_encrypted(source, target, output, folders, password),
            self._encrypted_shared_data_transfer_done,
        )

    def _encrypted_shared_data_transfer_done(self, result, error):
        if error:
            output = f"ŠIFROVANÝ PŘENOS SELHAL\n{error}"
        else:
            output = "\n".join([
                "ŠIFROVANÝ PŘENOS DOKONČEN",
                f"Zdroj: {result.source_serial}",
                f"Cíl: {result.target_serial}",
                f"Přeneseno: {result.transferred} | Přeskočeno: {result.skipped} | Chyby: {result.failed}",
                f"Šifrovaná mezizáloha: {result.vault_file}",
                f"Zálohováno: {result.files} souborů / {self._human_bytes(result.bytes)}",
                "Trvalá mezikopie zůstala zašifrovaná. Dočasná pracovní data byla odstraněna.",
            ])
        self._set_text_if_exists("data_backup_output", output)
        self.status.set(output.splitlines()[0])

    def transfer_shared_data_between_devices(self):
        source = self._selected_adb_serial(self.data_transfer_source)
        target = self._selected_adb_serial(self.data_transfer_target)
        if not source or not target:
            messagebox.showinfo("ACID FLASH", "Vyber dvě autorizovaná ADB zařízení.")
            return
        if source == target:
            messagebox.showinfo("ACID FLASH", "Zdroj a cíl musí být dvě různá zařízení.")
            return
        folders = [name for name, variable in self.data_backup_folder_vars.items() if variable.get()]
        if not folders:
            messagebox.showinfo("ACID FLASH", "Vyber alespoň jednu složku k přenosu.")
            return
        staging = filedialog.askdirectory(title="Vybrat složku pro mezizálohu v počítači")
        if not staging:
            return
        names = ", ".join(folders)
        if not messagebox.askyesno(
            "Potvrdit přenos mezi telefony",
            f"Zdroj: {source}\nCíl: {target}\n\nPřenášené složky:\n{names}\n\n"
            f"Mezizáloha v počítači: {staging}\n\n"
            "Přenášejí se jen přístupné soubory ve sdíleném úložišti. WhatsApp profily obsahují pouze veřejná média, nikoli zprávy, databáze nebo přihlašovací údaje."
            " Cílové existující soubory se nepřepíšou. Mezikopie zůstane v počítači.",
        ):
            return
        self._start_background_task(
            "Přenos mezi Android zařízeními",
            lambda: self.device_data_backup.transfer_shared_data(source, target, staging, folders),
            self._shared_data_transfer_done,
        )

    def _shared_data_transfer_done(self, result, error):
        if error:
            output = f"PŘENOS SELHAL\n{error}"
        else:
            output = "\n".join([
                "PŘENOS DOKONČEN",
                f"Zdroj: {result.source_serial}",
                f"Cíl: {result.target_serial}",
                f"Přeneseno: {result.transferred}",
                f"Přeskočeno (již existuje): {result.skipped}",
                f"Chyby: {result.failed}",
                f"Mezizáloha: {result.backup.backup_directory}",
                f"Manifest: {result.backup.manifest_path}",
                f"Velikost zálohy: {self._human_bytes(result.backup.bytes)}",
                "",
                "Přenos zahrnuje pouze veřejné sdílené soubory. Soukromá data aplikací a účty zůstaly nedotčené.",
            ])
        self._set_text_if_exists("data_backup_output", output)
        self.status.set(output.splitlines()[0])

    def restore_shared_data_backup(self):
        serial = self._selected_adb_serial(self.data_backup_target)
        if not serial:
            messagebox.showinfo("ACID FLASH", "Vyber autorizované ADB zařízení.")
            return
        manifest = filedialog.askopenfilename(
            title="Vybrat ACID FLASH zálohu",
            filetypes=[("ACID FLASH záloha", "acid-flash-data-backup.json"), ("JSON", "*.json")],
        )
        if not manifest:
            return
        try:
            data = self.device_data_backup.inspect_manifest(manifest)
            entry_count = len(data.get("entries", []))
            original_serial = str((data.get("device") or {}).get("serial") or "Neznámé")
        except DeviceDataBackupError as exc:
            messagebox.showerror("Neplatná záloha", str(exc))
            return
        if not messagebox.askyesno(
            "Potvrdit obnovu",
            f"Obnovit {entry_count} souborů do zařízení {serial}?\n\nPůvodní zařízení: {original_serial}\n\n"
            "Kontrola SHA-256 proběhne před každým přenosem. Existující soubory se přeskočí, nepřepíší.",
        ):
            return
        self._start_background_task(
            "Obnova sdílených dat",
            lambda: self.device_data_backup.restore_shared_data(serial, manifest),
            self._shared_data_restore_done,
        )

    def _shared_data_backup_done(self, result, error):
        if error:
            output = f"ZÁLOHA SELHALA\n{error}"
        else:
            lines = [
                "ZÁLOHA DOKONČENA",
                f"Složka: {result.backup_directory}",
                f"Manifest: {result.manifest_path}",
                f"Souborů: {result.files}",
                f"Velikost: {self._human_bytes(result.bytes)}",
                "",
                "PŘEHLED SLOŽEK:",
            ]
            lines.extend(
                f"{item.name}: {item.status} | {item.files} souborů | {self._human_bytes(item.bytes)}"
                + (f" | {item.detail}" if item.detail else "")
                for item in result.folders
            )
            output = "\n".join(lines)
        self._set_text_if_exists("data_backup_output", output)
        self.status.set(output.splitlines()[0])

    def _shared_data_restore_done(self, result, error):
        if error:
            output = f"OBNOVA SELHALA\n{error}"
        else:
            output = "\n".join([
                "OBNOVA DOKONČENA",
                f"Původní zařízení: {result.original_serial}",
                f"Cílové zařízení: {result.target_serial}",
                f"Obnoveno: {result.restored}",
                f"Přeskočeno: {result.skipped}",
                f"Chyby: {result.failed}",
                f"Manifest: {result.manifest_path}",
                "",
                *[f"{item.status}: {item.remote_path} {item.detail}" for item in result.results[:100]],
            ])
        self._set_text_if_exists("data_backup_output", output)
        self.status.set(output.splitlines()[0])

    def _encrypted_data_page(self):
        self.clear_content()
        self._section_heading(
            "Šifrovaná data",
            "Vytvářej vlastní šifrované servisní zálohy ACID VAULT a otevírej chráněné ZIP archivy s platným heslem.",
        )
        vault = self._card(
            self.content,
            "1. ACID VAULT – šifrovaná záloha",
            "AES-256-GCM + scrypt. Názvy souborů jsou uvnitř šifrovaného obsahu. Heslo se neukládá a bez něj nelze data obnovit.",
        )
        vault.pack(fill="x", pady=(0, 10))
        self.vault_source_var = tk.StringVar()
        self.vault_file_var = tk.StringVar()
        row = tk.Frame(vault, bg=PANEL)
        row.pack(fill="x", padx=14, pady=(12, 5))
        tk.Label(row, text="Zdrojová složka", bg=PANEL, fg=MUTED, width=16, anchor="w").pack(side="left")
        tk.Entry(row, textvariable=self.vault_source_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                 relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=8)
        self._button(row, "Vybrat složku", self.pick_vault_source).pack(side="left")
        row2 = tk.Frame(vault, bg=PANEL)
        row2.pack(fill="x", padx=14, pady=5)
        tk.Label(row2, text="Soubor vault", bg=PANEL, fg=MUTED, width=16, anchor="w").pack(side="left")
        tk.Entry(row2, textvariable=self.vault_file_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                 relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=8)
        self._button(row2, "Vybrat .acidvault", self.pick_vault_file).pack(side="left")
        actions = tk.Frame(vault, bg=PANEL)
        actions.pack(fill="x", padx=14, pady=(6, 12))
        self._button(actions, "Vytvořit šifrovanou zálohu", self.create_vault, True).pack(side="left", padx=(0, 8))
        self._button(actions, "Obnovit do nové složky", self.restore_vault).pack(side="left")

        zip_card = self._card(
            self.content,
            "2. Chráněné ZIP / 7z archivy",
            "Podporuje běžné ZIP/ZipCrypto, WinZip AES (pyzipper) a 7z AES (py7zr), včetně šifrovaných hlaviček 7z. Rozbalování blokuje nebezpečné cesty, odkazy, speciální položky a přepis souborů.",
        )
        zip_card.pack(fill="x", pady=(0, 10))
        self.encrypted_zip_var = tk.StringVar()
        self.encrypted_zip_password = tk.StringVar()
        zip_row = tk.Frame(zip_card, bg=PANEL)
        zip_row.pack(fill="x", padx=14, pady=(12, 5))
        tk.Entry(zip_row, textvariable=self.encrypted_zip_var, bg=PANEL2, fg=TEXT,
                 insertbackground=TEXT, relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
        self._button(zip_row, "Vybrat ZIP / 7z", self.pick_encrypted_zip).pack(side="left", padx=(0, 8))
        self._button(zip_row, "Zkontrolovat archiv", self.inspect_encrypted_zip).pack(side="left", padx=(0, 8))
        self._button(zip_row, "Vytvořit šifrovaný 7z", self.create_encrypted_7z).pack(side="left")
        zip_row2 = tk.Frame(zip_card, bg=PANEL)
        zip_row2.pack(fill="x", padx=14, pady=(4, 12))
        tk.Label(zip_row2, text="Heslo ZIP", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 8))
        tk.Entry(zip_row2, textvariable=self.encrypted_zip_password, show="*", bg=PANEL2, fg=TEXT,
                 insertbackground=TEXT, relief="flat", width=32).pack(side="left", ipady=7, padx=(0, 8))
        self._button(zip_row2, "Rozbalit do nové složky", self.extract_encrypted_zip, True).pack(side="left")

        note = tk.Label(
            self.content,
            text="DŮLEŽITÉ: ACID VAULT používá vlastní formát. Neumí odemknout BitLocker, FileVault, Android Credential Encrypted storage ani iPhone Data Protection jen zkopírováním souborů. Pro taková data musí být zařízení odemčené nebo musíš mít příslušné heslo/klíč a podporovaný formát.",
            bg=BG, fg=MUTED, font=("Segoe UI", 9), justify="left", wraplength=850,
        )
        note.pack(fill="x", pady=(0, 8))
        self.encrypted_data_output = tk.Label(
            self.content, text="Připraveno. Vyber složku, ZIP nebo šifrovaný 7z archiv.",
            bg=PANEL, fg=TEXT, font=("Segoe UI", 9), justify="left", anchor="w", wraplength=850,
        )
        self.encrypted_data_output.pack(fill="x", pady=(4, 0), padx=2)

    def _encrypted_output(self, message: str):
        widget = getattr(self, "encrypted_data_output", None)
        if widget is not None and widget.winfo_exists():
            widget.configure(text=message)
        self.status.set(message.splitlines()[0])

    def pick_vault_source(self):
        folder = filedialog.askdirectory(title="Vybrat složku k zašifrování")
        if folder:
            self.vault_source_var.set(folder)

    def pick_vault_file(self):
        filename = filedialog.askopenfilename(
            title="Vybrat ACID VAULT", filetypes=[("ACID VAULT", "*.acidvault"), ("Všechny soubory", "*.*")]
        )
        if filename:
            self.vault_file_var.set(filename)

    def create_vault(self):
        source = self.vault_source_var.get().strip()
        if not source:
            messagebox.showinfo("ACID VAULT", "Nejdřív vyber zdrojovou složku.")
            return
        target = filedialog.asksaveasfilename(
            title="Uložit šifrovaný ACID VAULT", defaultextension=".acidvault",
            filetypes=[("ACID VAULT", "*.acidvault")], initialfile="service-backup.acidvault",
        )
        if not target:
            return
        password = simpledialog.askstring("ACID VAULT", "Zadej nové heslo (minimálně 10 znaků):", show="*", parent=self.root)
        if password is None:
            return
        confirmation = simpledialog.askstring("ACID VAULT", "Zopakuj heslo:", show="*", parent=self.root)
        if confirmation is None:
            return
        if password != confirmation:
            messagebox.showerror("ACID VAULT", "Hesla se neshodují.")
            return
        self._start_background_task(
            "Vytvoření šifrované zálohy",
            lambda: self.vault_manager.create_vault(source, target, password),
            self._vault_created,
        )

    def _vault_created(self, result, error):
        if error:
            self._encrypted_output(f"Vytvoření ACID VAULT selhalo: {error}")
            return
        self.vault_file_var.set(result.path)
        self._encrypted_output(
            f"ŠIFROVANÁ ZÁLOHA VYTVOŘENA\nSoubor: {result.path}\nSouborů: {result.files} | Data: {self._human_bytes(result.total_bytes)}\nŠifrování: {result.cipher} | KDF: {result.kdf}. Heslo není uloženo."
        )

    def restore_vault(self):
        vault = self.vault_file_var.get().strip()
        if not vault:
            vault = filedialog.askopenfilename(
                title="Vybrat ACID VAULT", filetypes=[("ACID VAULT", "*.acidvault"), ("Všechny soubory", "*.*")]
            )
            if not vault:
                return
            self.vault_file_var.set(vault)
        parent = filedialog.askdirectory(title="Vybrat cílovou složku pro obnovení")
        if not parent:
            return
        target = Path(parent) / (Path(vault).stem + "_restored")
        if target.exists():
            messagebox.showerror("ACID VAULT", f"Cílová složka již existuje: {target}")
            return
        password = simpledialog.askstring("ACID VAULT", "Zadej heslo k záloze:", show="*", parent=self.root)
        if password is None:
            return
        self._start_background_task(
            "Obnova ACID VAULT",
            lambda: self.vault_manager.extract_vault(vault, target, password),
            self._vault_restored,
        )

    def _vault_restored(self, result, error):
        if error:
            self._encrypted_output(f"Obnova ACID VAULT selhala: {error}")
            return
        self._encrypted_output(
            f"OBNOVA DOKONČENA\nSložka: {result.path}\nSouborů: {result.files} | Data: {self._human_bytes(result.total_bytes)}"
        )

    def create_encrypted_7z(self):
        source = filedialog.askdirectory(title="Vybrat složku k zašifrování do 7z")
        if not source:
            return
        target = filedialog.asksaveasfilename(
            title="Uložit šifrovaný 7z archiv", defaultextension=".7z",
            filetypes=[("7z AES archiv", "*.7z")], initialfile=f"{Path(source).name}-encrypted.7z",
        )
        if not target:
            return
        password = simpledialog.askstring("7z AES", "Zadej nové heslo (minimálně 10 znaků):", show="*", parent=self.root)
        if password is None:
            return
        confirmation = simpledialog.askstring("7z AES", "Zopakuj heslo:", show="*", parent=self.root)
        if confirmation is None:
            return
        if password != confirmation:
            messagebox.showerror("7z AES", "Hesla se neshodují.")
            return
        self._start_background_task(
            "Vytvoření šifrovaného 7z archivu",
            lambda: self.encrypted_archive_manager.create_7z(source, target, password),
            self._encrypted_7z_created,
        )

    def _encrypted_7z_created(self, result, error):
        if error:
            self._encrypted_output(f"Vytvoření 7z AES selhalo: {error}")
            return
        self.encrypted_zip_var.set(result.path)
        self._encrypted_output(
            f"ŠIFROVANÝ 7z ARCHIV VYTVOŘEN\nSoubor: {result.path}\nPoložky: {result.entries}\nData: {self._human_bytes(result.total_uncompressed_bytes)}\nŠifrování: AES-256 s šifrovanou hlavičkou. Heslo není uloženo."
        )

    def pick_encrypted_zip(self):
        filename = filedialog.askopenfilename(
            title="Vybrat ZIP nebo 7z archiv",
            filetypes=[("ZIP a 7z archivy", "*.zip *.7z"), ("ZIP archiv", "*.zip"), ("7z archiv", "*.7z"), ("Všechny soubory", "*.*")]
        )
        if filename:
            self.encrypted_zip_var.set(filename)

    def inspect_encrypted_zip(self):
        archive = self.encrypted_zip_var.get().strip()
        if not archive:
            messagebox.showinfo("Archiv", "Nejdřív vyber ZIP nebo 7z archiv.")
            return
        password = self.encrypted_zip_password.get() or None
        is_7z = Path(archive).suffix.lower() == ".7z"
        self._start_background_task(
            "Kontrola archivu",
            lambda: (self.encrypted_archive_manager.inspect_7z(archive, password)
                     if is_7z else self.encrypted_archive_manager.inspect_zip(archive, password)),
            self._encrypted_zip_inspected,
        )

    def _encrypted_zip_inspected(self, result, error):
        if error:
            self._encrypted_output(f"Kontrola ZIP selhala: {error}")
            return
        self._encrypted_output(
            f"ARCHIV ZKONTROLOVÁN\nFormát: {result.format}\nPoložky: {result.entries}\nŠifrované položky: {result.encrypted_entries}\nPo rozbalení: {self._human_bytes(result.total_uncompressed_bytes)}"
        )

    def extract_encrypted_zip(self):
        archive = self.encrypted_zip_var.get().strip()
        if not archive:
            messagebox.showinfo("Archiv", "Nejdřív vyber ZIP nebo 7z archiv.")
            return
        parent = filedialog.askdirectory(title="Vybrat cílovou složku archivu")
        if not parent:
            return
        target = Path(parent) / (Path(archive).stem + "_extracted")
        if target.exists():
            messagebox.showerror("ZIP archiv", f"Cílová složka již existuje: {target}")
            return
        password = self.encrypted_zip_password.get() or None
        is_7z = Path(archive).suffix.lower() == ".7z"
        self._start_background_task(
            "Rozbalení archivu",
            lambda: (self.encrypted_archive_manager.extract_7z(archive, target, password)
                     if is_7z else self.encrypted_archive_manager.extract_zip(archive, target, password)),
            self._encrypted_zip_extracted,
        )

    def _encrypted_zip_extracted(self, result, error):
        if error:
            self._encrypted_output(f"Rozbalení ZIP selhalo: {error}")
            return
        self._encrypted_output(
            f"ARCHIV ROZBALEN\nSložka: {result.path}\nPoložky: {result.entries} | Šifrované: {result.encrypted_entries}\nData: {self._human_bytes(result.total_uncompressed_bytes)}"
        )

    def _ios_backup_page(self):
        self.clear_content()
        self._section_heading(
            "iOS Backup Inspector",
            "Lokální prohlížeč existujících iPhone/iPad záloh z iTunes nebo Apple Devices. Zdrojová záloha se otevírá pouze pro čtení.",
        )
        source = self._card(self.content, "1. Složka zálohy", "Vyber konkrétní adresář zařízení, který obsahuje Info.plist a Manifest.plist.")
        source.pack(fill="x", pady=(0, 10))
        row = tk.Frame(source, bg=PANEL)
        row.pack(fill="x", padx=14, pady=12)
        self.ios_backup_directory = tk.StringVar()
        tk.Entry(row, textvariable=self.ios_backup_directory, bg=PANEL2, fg=TEXT,
                 insertbackground=TEXT, relief="flat", font=("Segoe UI", 9)).pack(
                     side="left", fill="x", expand=True, ipady=8, padx=(0, 8))
        self._button(row, "Najít zálohy automaticky", self.find_ios_backups).pack(side="left", padx=(0, 8))
        self._button(row, "Vybrat složku", self.pick_ios_backup_folder).pack(side="left", padx=(0, 8))
        self._button(row, "Načíst zálohu", self.load_ios_backup, True).pack(side="left")

        summary = self._card(self.content, "2. Informace o záloze", "Šifrované zálohy lze rozbalit se správným heslem a volitelným modulem pyiosbackup. Heslo se neukládá.")
        summary.pack(fill="x", pady=(0, 10))
        self.ios_backup_summary = tk.Label(
            summary, text="Zatím nebyla načtena žádná záloha.", bg=PANEL, fg=TEXT,
            font=("Segoe UI", 9), justify="left", anchor="w", wraplength=850,
        )
        self.ios_backup_summary.pack(fill="x", padx=14, pady=(12, 4))
        self._button(summary, "Dešifrovat šifrovanou zálohu", self.decrypt_ios_backup).pack(anchor="w", padx=14, pady=(0, 12))

        files = self._card(self.content, "3. Index souborů", "Zobrazuje soubory zaznamenané v Manifest.db. Některé zálohy nemusí obsahovat všechna data zařízení.")
        files.pack(fill="both", expand=True, pady=(0, 10))
        controls = tk.Frame(files, bg=PANEL)
        controls.pack(fill="x", padx=14, pady=(12, 4))
        self.ios_backup_filter = tk.StringVar()
        tk.Entry(controls, textvariable=self.ios_backup_filter, bg=PANEL2, fg=TEXT,
                 insertbackground=TEXT, relief="flat", font=("Segoe UI", 9), width=35).pack(side="left", ipady=7)
        self.ios_backup_filter.trace_add("write", lambda *_: self.filter_ios_backup_files())
        self._button(controls, "Exportovat index CSV", self.export_ios_backup_index).pack(side="left", padx=8)
        self._button(controls, "Exportovat vybraný soubor", self.export_selected_ios_backup_file, True).pack(side="left")

        columns = ("domain", "path", "size", "file_id")
        self.ios_backup_tree = ttk.Treeview(files, columns=columns, show="headings", height=12)
        for col, label, width in (("domain", "DOMÉNA", 220), ("path", "RELATIVNÍ CESTA", 390),
                                  ("size", "VELIKOST", 90), ("file_id", "FILE ID", 180)):
            self.ios_backup_tree.heading(col, text=label)
            self.ios_backup_tree.column(col, width=width, anchor="w")
        self.ios_backup_tree.pack(fill="both", expand=True, padx=14, pady=(4, 12))
        self.ios_backup_output = tk.Label(files, text="Vyber zálohu a načti její index.",
                                           bg=PANEL, fg=MUTED, font=("Segoe UI", 8), anchor="w")
        self.ios_backup_output.pack(fill="x", padx=14, pady=(0, 12))

    def find_ios_backups(self):
        self._start_background_task(
            "Vyhledání místních iPhone/iPad záloh",
            self.ios_backup_manager.discover_backups,
            self._ios_backups_discovered,
        )

    def _ios_backups_discovered(self, result, error):
        if error:
            message = f"Vyhledání iOS záloh selhalo: {error}"
            self._set_text_if_exists("ios_backup_output", message)
            self.status.set(message)
            return
        if not result:
            message = "Nebyly nalezeny platné zálohy v běžných složkách iTunes / Apple Devices. Můžeš vybrat složku ručně."
            self._set_text_if_exists("ios_backup_output", message)
            self.status.set("Žádné lokální iOS zálohy nebyly nalezeny.")
            return
        selected = result[0]
        self.ios_backup_directory.set(selected.path)
        message = (
            f"Nalezeno záloh: {len(result)}. Vybraná nejnověji změněná složka: "
            f"{selected.device_name} | {selected.product_type} | {selected.product_version}. "
            "Stiskni Načíst zálohu; ostatní složky můžeš zvolit ručně."
        )
        self._set_text_if_exists("ios_backup_output", message)
        if hasattr(self, "ios_backup_summary") and self.ios_backup_summary.winfo_exists():
            self.ios_backup_summary.configure(text=message)
        self.status.set(f"Nalezeno lokálních iOS záloh: {len(result)}")

    def pick_ios_backup_folder(self):
        initial = self.ios_backup_directory.get().strip() or None
        folder = filedialog.askdirectory(title="Vybrat iPhone/iPad zálohu", initialdir=initial)
        if folder:
            self.ios_backup_directory.set(folder)

    def load_ios_backup(self):
        folder = self.ios_backup_directory.get().strip()
        if not folder:
            messagebox.showinfo("iOS Backup Inspector", "Nejdřív vyber složku zálohy.")
            return

        def inspect():
            metadata = self.ios_backup_manager.inspect_backup(folder)
            records = [] if metadata.encrypted else self.ios_backup_manager.list_files(folder)
            return metadata, records

        self._start_background_task("Načtení iOS zálohy", inspect, self._ios_backup_loaded)

    def _ios_backup_loaded(self, result, error):
        if error:
            self.ios_backup_metadata = None
            self.ios_backup_records = []
            if getattr(self, "ios_backup_summary", None) is not None and self.ios_backup_summary.winfo_exists():
                self.ios_backup_summary.configure(text=f"Zálohu se nepodařilo načíst: {error}")
            if getattr(self, "ios_backup_output", None) is not None and self.ios_backup_output.winfo_exists():
                self.ios_backup_output.configure(text="Kontrola selhala.")
            tree = getattr(self, "ios_backup_tree", None)
            if tree is not None and tree.winfo_exists():
                tree.delete(*tree.get_children())
            self.status.set("iOS Backup Inspector: chyba při načítání.")
            return
        self.ios_backup_metadata, self.ios_backup_records = result
        if getattr(self, "ios_backup_summary", None) is None or not self.ios_backup_summary.winfo_exists():
            return
        meta = self.ios_backup_metadata
        encryption = "ŠIFROVANÁ" if meta.encrypted else "NEŠIFROVANÁ"
        count = "nedostupný" if meta.file_count is None else str(meta.file_count)
        self.ios_backup_summary.configure(text=(
            f"Stav: {encryption}\nZařízení: {meta.device_name} | {meta.product_type}\n"
            f"iOS/iPadOS: {meta.product_version}\nDatum zálohy: {meta.last_backup_date}\n"
            f"Počet souborů v indexu: {count}\n{meta.message}"
        ))
        self.filter_ios_backup_files()
        self.status.set(f"iOS záloha načtena: {meta.device_name}")

    def filter_ios_backup_files(self):
        tree = getattr(self, "ios_backup_tree", None)
        if tree is None or not tree.winfo_exists():
            return
        query = self.ios_backup_filter.get().strip().casefold()
        visible = [item for item in self.ios_backup_records
                   if not query or query in item.domain.casefold() or query in item.relative_path.casefold()]
        tree.delete(*tree.get_children())
        for item in visible:
            size = "—" if item.size is None else self._human_bytes(item.size)
            tree.insert("", "end", iid=item.file_id,
                        values=(item.domain, item.relative_path, size, item.file_id))
        if self.ios_backup_metadata and self.ios_backup_metadata.encrypted:
            message = "Šifrovaná záloha: index souborů není dostupný bez řádného dešifrování."
        else:
            message = f"Zobrazeno {len(visible)} z {len(self.ios_backup_records)} položek."
        self.ios_backup_output.configure(text=message)

    def decrypt_ios_backup(self):
        if not self.ios_backup_metadata or not self.ios_backup_metadata.encrypted:
            messagebox.showinfo("iOS Backup Inspector", "Nejdřív načti šifrovanou zálohu.")
            return
        password = simpledialog.askstring(
            "iOS Backup Inspector", "Zadej správné heslo šifrované zálohy iTunes / Apple Devices:",
            show="*", parent=self.root,
        )
        if password is None:
            return
        parent = filedialog.askdirectory(title="Vybrat cílovou složku pro dešifrovaná data")
        if not parent:
            return
        source = Path(self.ios_backup_directory.get().strip())
        target = Path(parent) / (source.name + "_decrypted")
        if target.exists():
            messagebox.showerror("iOS Backup Inspector", f"Cílová složka již existuje: {target}")
            return
        self._start_background_task(
            "Dešifrování iOS zálohy",
            lambda: self.ios_backup_manager.decrypt_encrypted_backup(source, password, target),
            self._ios_backup_decrypted_done,
        )

    def _ios_backup_decrypted_done(self, result, error):
        if error:
            message = f"Dešifrování iOS zálohy selhalo: {error}"
        else:
            message = (
                f"DEŠIFROVÁNÍ DOKONČENO\nVýstup: {result}\n"
                "Původní záloha zůstala nedotčená. Otevři vytvořenou složku a ověř exportovaná data."
            )
        self._set_text_if_exists("ios_backup_output", message)
        self.status.set(message.splitlines()[0])

    def export_ios_backup_index(self):
        if not self.ios_backup_metadata or self.ios_backup_metadata.encrypted:
            messagebox.showinfo("iOS Backup Inspector", "CSV index je dostupný jen pro načtenou nešifrovanou zálohu.")
            return
        target = filedialog.asksaveasfilename(
            title="Exportovat index iOS zálohy", defaultextension=".csv",
            filetypes=[("CSV", "*.csv")], initialfile="ios-backup-index.csv",
        )
        if not target:
            return
        folder = self.ios_backup_directory.get().strip()
        self._start_background_task(
            "Export iOS indexu",
            lambda: self.ios_backup_manager.export_index_csv(folder, target, self.ios_backup_records),
            self._ios_backup_csv_done,
        )

    def _ios_backup_csv_done(self, result, error):
        text = f"Export selhal: {error}" if error else f"Export indexu dokončen. Počet záznamů: {result}."
        output = getattr(self, "ios_backup_output", None)
        if output is not None and output.winfo_exists():
            output.configure(text=text)
        self.status.set(text)

    def export_selected_ios_backup_file(self):
        if not self.ios_backup_metadata or self.ios_backup_metadata.encrypted:
            messagebox.showinfo("iOS Backup Inspector", "Export souborů je dostupný jen pro nešifrované zálohy.")
            return
        selected = self.ios_backup_tree.selection()
        if not selected:
            messagebox.showinfo("iOS Backup Inspector", "Vyber soubor v indexu.")
            return
        record = next((item for item in self.ios_backup_records if item.file_id == selected[0]), None)
        if record is None:
            return
        from pathlib import PurePosixPath
        filename = PurePosixPath(record.relative_path).name or record.file_id
        target = filedialog.asksaveasfilename(title="Exportovat soubor ze zálohy", initialfile=filename)
        if not target:
            return
        folder = self.ios_backup_directory.get().strip()
        self._start_background_task(
            "Export souboru z iOS zálohy",
            lambda: self.ios_backup_manager.export_file(folder, record, target),
            self._ios_backup_file_done,
        )

    def _ios_backup_file_done(self, result, error):
        if error:
            text = f"Export souboru selhal: {error}"
        else:
            path, size, digest = result
            text = f"Export dokončen: {path} | {self._human_bytes(size)} | SHA-256: {digest}"
        output = getattr(self, "ios_backup_output", None)
        if output is not None and output.winfo_exists():
            output.configure(text=text)
        self.status.set(text.splitlines()[0])

    def _apk_manager_page(self):
        self.clear_content()
        self._section_heading(
            f"APK Manager  |  {__version__}",
            "Správa aplikací přes autorizované ADB: instalace APK/split/XAPK, spouštění, metadata a odinstalace balíčků. Android Package Manager rozhoduje o systémových, zásadami chráněných a uživatelsky omezených balíčcích.",
        )
        target = self._card(self.content, "1. Cílové zařízení", "Pouze online a autorizované ADB zařízení. Recovery a Fastboot nejsou podporovány.")
        target.pack(fill="x", pady=(0, 10))
        row = tk.Frame(target, bg=PANEL)
        row.pack(fill="x", padx=14, pady=12)
        self.apk_target = tk.StringVar()
        self.apk_target_combo = ttk.Combobox(row, textvariable=self.apk_target, state="readonly", width=48)
        self.apk_target_combo.pack(side="left", padx=(0, 8))
        self._button(row, "Obnovit zařízení", lambda: self._refresh_adb_target_combo(self.apk_target_combo, self.apk_target)).pack(side="left")
        self.apk_third_party_only = tk.BooleanVar(value=True)
        tk.Checkbutton(
            target, text="Zobrazit pouze uživatelské aplikace (doporučeno)",
            variable=self.apk_third_party_only, bg=PANEL, fg=TEXT,
            activebackground=PANEL, activeforeground=TEXT, selectcolor=PANEL2,
            font=("Segoe UI", 9),
        ).pack(anchor="w", padx=14, pady=(0, 12))

        apps = self._card(self.content, "2. Nainstalované aplikace", "Dvojklik nebo tlačítko zobrazí metadata vybraného balíčku.")
        apps.pack(fill="both", expand=True, pady=(0, 10))
        self.apk_tree = ttk.Treeview(apps, columns=("package",), show="headings", height=10)
        self.apk_tree.heading("package", text="NÁZEV BALÍČKU")
        self.apk_tree.column("package", width=720, anchor="w")
        self.apk_tree.pack(fill="both", expand=True, padx=14, pady=12)
        self.apk_tree.bind("<Double-1>", lambda _event: self.show_selected_apk_details())

        actions = tk.Frame(apps, bg=PANEL)
        actions.pack(fill="x", padx=14, pady=(0, 12))
        self._button(actions, "Načíst aplikace", self.refresh_apk_packages, True).pack(side="left")
        self._button(actions, "Kontrola APK souboru", self.inspect_apk_file).pack(side="left", padx=8)
        self._button(actions, "Instalovat / aktualizovat APK", self.install_apk_file).pack(side="left", padx=8)
        self._button(actions, "Instalovat split APK sadu", self.install_apk_set_files).pack(side="left", padx=8)
        self._button(actions, "Instalovat XAPK", self.install_xapk_file).pack(side="left", padx=8)
        self._button(actions, "Instalovat .APKS (Bundletool)", self.install_apks_archive).pack(side="left", padx=8)
        self._button(actions, "Spustit vybranou aplikaci", self.launch_selected_apk).pack(side="left", padx=8)
        self._button(actions, "Informace", self.show_selected_apk_details).pack(side="left", padx=8)
        self._button(actions, "Odinstalovat balíček", self.uninstall_selected_apk).pack(side="left", padx=8)

        install_options = tk.Frame(apps, bg=PANEL)
        install_options.pack(fill="x", padx=14, pady=(0, 12))
        tk.Label(install_options, text="Cílový user ID", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 6))
        self.apk_install_user = tk.StringVar(value="all")
        ttk.Entry(install_options, textvariable=self.apk_install_user, width=8).pack(side="left", ipady=4, padx=(0, 12))
        self.apk_replace = tk.BooleanVar(value=True)
        ttk.Checkbutton(install_options, text="Nahradit existující (-r)", variable=self.apk_replace).pack(side="left", padx=5)
        self.apk_allow_downgrade = tk.BooleanVar(value=False)
        ttk.Checkbutton(install_options, text="Povolit downgrade (-d)", variable=self.apk_allow_downgrade).pack(side="left", padx=5)
        self.apk_grant_permissions = tk.BooleanVar(value=False)
        ttk.Checkbutton(install_options, text="Udělit runtime oprávnění (-g)", variable=self.apk_grant_permissions).pack(side="left", padx=5)
        self.apk_allow_test = tk.BooleanVar(value=False)
        ttk.Checkbutton(install_options, text="Test APK (-t)", variable=self.apk_allow_test).pack(side="left", padx=5)

        batch = self._card(
            self.content,
            "3. Hromadná instalace na více telefonů",
            "Vyber maximálně 16 online a autorizovaných ADB zařízení. ACID FLASH nejprve ověří všechna vybraná zařízení a až potom začne instalovat. Výsledek každého telefonu se zobrazí samostatně.",
        )
        batch.pack(fill="x", pady=(0, 10))
        batch_row = tk.Frame(batch, bg=PANEL)
        batch_row.pack(fill="x", padx=14, pady=10)
        batch_list_frame = tk.Frame(batch_row, bg=PANEL)
        batch_list_frame.pack(side="left", fill="x", expand=True)
        self.apk_batch_target_list = tk.Listbox(
            batch_list_frame, selectmode=tk.EXTENDED, height=4,
            bg=PANEL2, fg=TEXT, selectbackground=ACCENT, selectforeground="white",
            relief="flat", exportselection=False, font=("Segoe UI", 9),
        )
        batch_scroll = ttk.Scrollbar(batch_list_frame, orient="vertical", command=self.apk_batch_target_list.yview)
        self.apk_batch_target_list.configure(yscrollcommand=batch_scroll.set)
        self.apk_batch_target_list.pack(side="left", fill="both", expand=True)
        batch_scroll.pack(side="right", fill="y")
        batch_actions = tk.Frame(batch_row, bg=PANEL)
        batch_actions.pack(side="left", fill="y", padx=(12, 0))
        self._button(batch_actions, "Obnovit ADB cíle", self._refresh_apk_batch_targets).pack(fill="x", pady=3)
        self._button(batch_actions, "Vybrat všechna", self._select_all_apk_batch_targets).pack(fill="x", pady=3)
        self._button(batch_actions, "Instalovat APK", self.install_apk_batch_file, True).pack(fill="x", pady=3)
        self._button(batch_actions, "Instalovat split APK", self.install_apk_set_batch_files).pack(fill="x", pady=3)

        result = self._card(self.content, "Výsledek", "Volba user ID umožňuje instalaci pro konkrétní profil. 'all' ponechá výchozí chování ADB. Volby -d, -g a -t se předávají Android Package Manageru.")
        result.pack(fill="x")
        self.apk_output = tk.Text(result, height=6, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                  relief="flat", font=("Consolas", 9), wrap="word")
        self.apk_output.pack(fill="both", expand=True, padx=14, pady=12)
        self.apk_output.insert("1.0", "Vyber ADB zařízení a načti seznam aplikací.")
        self.apk_output.configure(state="disabled")
        self._refresh_adb_target_combo(self.apk_target_combo, self.apk_target)
        self._refresh_apk_batch_targets()

    def _refresh_apk_batch_targets(self):
        if not hasattr(self, "apk_batch_target_list") or not self.apk_batch_target_list.winfo_exists():
            return
        self.refresh_devices()
        targets = [d for d in self.devices if d.mode == "ADB" and d.state == "device"]
        self.apk_batch_target_list.delete(0, tk.END)
        for device in targets[:16]:
            self.apk_batch_target_list.insert(tk.END, f"{device.serial}  [{device.mode} / {device.state}]")
        self.status.set(f"Hromadná instalace: připraveno {min(len(targets), 16)} ADB zařízení.")

    def _select_all_apk_batch_targets(self):
        if hasattr(self, "apk_batch_target_list") and self.apk_batch_target_list.winfo_exists():
            self.apk_batch_target_list.selection_set(0, tk.END)

    def _selected_apk_batch_serials(self):
        if not hasattr(self, "apk_batch_target_list") or not self.apk_batch_target_list.winfo_exists():
            return ()
        return tuple(
            self.apk_batch_target_list.get(index).split("  [", 1)[0]
            for index in self.apk_batch_target_list.curselection()
        )

    def install_apk_batch_file(self):
        serials = self._selected_apk_batch_serials()
        if not serials:
            messagebox.showinfo("Hromadná instalace", "Vyber alespoň jedno online ADB zařízení.")
            return
        source = filedialog.askopenfilename(
            title="Vybrat APK pro hromadnou instalaci",
            filetypes=[("Android aplikace", "*.apk"), ("Všechny soubory", "*.*")],
        )
        if not source:
            return
        path = Path(source)
        if not path.is_file() or path.suffix.casefold() != ".apk":
            messagebox.showerror("Hromadná instalace", "Vybraný soubor není APK.")
            return
        user_id = self.apk_install_user.get().strip() or "all"
        downgrade = self.apk_allow_downgrade.get()
        grant_permissions = self.apk_grant_permissions.get()
        allow_test = self.apk_allow_test.get()
        replace_existing = self.apk_replace.get()
        if not messagebox.askyesno(
            "Potvrdit hromadnou instalaci APK",
            f"Nainstalovat {path.name} na {len(serials)} vybraných zařízení?\n\n"
            + "\n".join(serials)
            + f"\n\nAndroid user: {user_id}. Nahradit: {replace_existing}; downgrade: {downgrade}; \
"
              f"udělit manifestová runtime oprávnění: {grant_permissions}; test APK: {allow_test}.\n\n"
              "Všechna zařízení se nejprve ověří. Pokud některé předběžnou kontrolou neprojde, instalace se nespustí.",
            parent=self.root,
        ):
            return
        self._start_background_task(
            "Hromadná instalace APK",
            lambda: self.apk_manager.install_apk_batch(
                serials, source, user_id=user_id, allow_downgrade=downgrade,
                grant_permissions=grant_permissions, allow_test=allow_test, replace=replace_existing,
            ),
            lambda result, error: self._apk_batch_install_done("Hromadná instalace APK", result, error),
        )

    def install_apk_set_batch_files(self):
        serials = self._selected_apk_batch_serials()
        if not serials:
            messagebox.showinfo("Hromadná instalace", "Vyber alespoň jedno online ADB zařízení.")
            return
        sources = filedialog.askopenfilenames(
            title="Vybrat base.apk a split APK části pro více zařízení",
            filetypes=[("Android APK soubory", "*.apk"), ("Všechny soubory", "*.*")],
        )
        if not sources:
            return
        if len(sources) < 2:
            messagebox.showinfo("Hromadná instalace", "Split sada musí obsahovat base.apk a alespoň jednu split část.")
            return
        try:
            inspection = self.apk_manager.inspect_apk_set(tuple(sources))
        except APKManagerError as exc:
            messagebox.showerror("Hromadná instalace split APK", str(exc))
            return
        if not messagebox.askyesno(
            "Potvrdit hromadnou instalaci split APK",
            f"Balíček: {inspection.package}\nPočet APK: {len(inspection.files)}\nVelikost: {self._human_bytes(inspection.total_size)}\n"
            f"Cílová zařízení ({len(serials)}):\n" + "\n".join(serials)
            + "\n\nNejprve se ověří všechna zařízení a potom proběhne instalace po jednom telefonu.",
            parent=self.root,
        ):
            return
        self._start_background_task(
            "Hromadná instalace split APK",
            lambda: self.apk_manager.install_apk_set_batch(serials, tuple(sources)),
            lambda result, error: self._apk_batch_install_done("Hromadná instalace split APK", result, error),
        )

    def _apk_batch_install_done(self, label, results, error):
        if error:
            self._set_text_if_exists("apk_output", f"{label} nebyla spuštěna / selhala při předběžné kontrole:\n{error}")
            self.status.set(f"{label}: chyba")
            return
        succeeded = sum(1 for item in results if item.success)
        failed = len(results) - succeeded
        lines = [f"ACID FLASH | {label.upper()}", f"Výsledek: {succeeded} úspěšně / {failed} selhalo", ""]
        for item in results:
            lines.append(f"[{ 'OK' if item.success else 'CHYBA' }] {item.serial}")
            if item.message:
                lines.append(item.message)
            lines.append("")
        self._set_text_if_exists("apk_output", "\n".join(lines))
        self.status.set(f"{label}: {succeeded} OK, {failed} chyb")
        self._refresh_apk_batch_targets()

    def refresh_apk_packages(self):
        serial = self._selected_adb_serial(self.apk_target)
        if not serial:
            messagebox.showinfo("ACID FLASH", "Vyber autorizované ADB zařízení.")
            return
        third_party = self.apk_third_party_only.get()
        self._start_background_task(
            "Načtení aplikací",
            lambda: self.apk_manager.list_packages(serial, third_party_only=third_party),
            self._apk_list_done,
        )

    def _apk_list_done(self, result, error):
        if error:
            self._set_text_if_exists("apk_output", f"Seznam aplikací se nepodařilo načíst:\n{error}")
            self.status.set("Načtení aplikací selhalo.")
            return
        if hasattr(self, "apk_tree") and self.apk_tree.winfo_exists():
            self.apk_tree.delete(*self.apk_tree.get_children())
            for package in result:
                self.apk_tree.insert("", "end", values=(package,))
        self._set_text_if_exists("apk_output", f"Načteno balíčků: {len(result)}\nFiltr: {'pouze uživatelské aplikace' if self.apk_third_party_only.get() else 'všechny aplikace'}")
        self.status.set(f"Načteno aplikací: {len(result)}")

    def _selected_apk_package(self) -> str | None:
        if not hasattr(self, "apk_tree") or not self.apk_tree.winfo_exists():
            return None
        selection = self.apk_tree.selection()
        if not selection:
            return None
        values = self.apk_tree.item(selection[0], "values")
        return str(values[0]) if values else None

    def inspect_apk_file(self):
        source = filedialog.askopenfilename(
            title="Vybrat APK pro kontrolu", filetypes=[("Android aplikace", "*.apk"), ("Všechny soubory", "*.*")]
        )
        if not source:
            return
        self._start_background_task(
            "Kontrola APK souboru",
            lambda: self.apk_manager.inspect_apk(source),
            lambda result, error: self._apk_action_done("Kontrola APK souboru", result, error),
        )

    def install_apk_file(self):
        serial = self._selected_adb_serial(self.apk_target)
        if not serial:
            messagebox.showinfo("ACID FLASH", "Vyber autorizované ADB zařízení.")
            return
        source = filedialog.askopenfilename(
            title="Vybrat Android APK", filetypes=[("Android aplikace", "*.apk"), ("Všechny soubory", "*.*")]
        )
        if not source:
            return
        path = Path(source)
        if not path.is_file() or path.suffix.casefold() != ".apk":
            messagebox.showerror("APK Manager", "Vybraný soubor není platný APK soubor.")
            return
        user_id = self.apk_install_user.get().strip() or "all"
        downgrade = self.apk_allow_downgrade.get()
        grant_permissions = self.apk_grant_permissions.get()
        allow_test = self.apk_allow_test.get()
        replace_existing = self.apk_replace.get()
        options = []
        if replace_existing:
            options.append("nahradit existující instalaci")
        if downgrade:
            options.append("downgrade verze")
        if grant_permissions:
            options.append("udělení runtime oprávnění uvedených v manifestu")
        if allow_test:
            options.append("testovací APK")
        if not messagebox.askyesno(
            "Potvrdit instalaci APK",
            f"Nainstalovat {path.name} na {serial} pro user {user_id}?\n\nVolby: {', '.join(options) if options else 'standardní instalace / aktualizace'}\n\nAndroid může některé volby odmítnout podle podpisu, debuggable stavu nebo politik zařízení.",
        ):
            return
        self._start_background_task(
            "Instalace APK",
            lambda: self.apk_manager.install_apk(
                serial, source, user_id=user_id, allow_downgrade=downgrade,
                grant_permissions=grant_permissions, allow_test=allow_test,
                replace=replace_existing,
            ),
            lambda result, error: self._apk_action_done("Instalace APK", result, error, refresh=True),
        )

    def install_xapk_file(self):
        serial = self._selected_adb_serial(self.apk_target)
        if not serial:
            messagebox.showinfo("ACID FLASH", "Vyber autorizované ADB zařízení.")
            return
        source = filedialog.askopenfilename(
            title="Vybrat XAPK balíček",
            filetypes=[("XAPK balíček", "*.xapk"), ("Všechny soubory", "*.*")],
        )
        if not source:
            return
        path = Path(source)
        if not path.is_file() or path.suffix.casefold() != ".xapk":
            messagebox.showerror("APK Manager", "Vybraný soubor není XAPK.")
            return
        if not messagebox.askyesno(
            "Potvrdit instalaci XAPK",
            f"Nainstalovat XAPK do vybraného zařízení?\n\n{path.name}\nVelikost: {path.stat().st_size:,} B\n\n"
            "ACID FLASH ověří APK manifesty, nainstaluje base/split APK a přenese přiložené OBB soubory.",
        ):
            return
        self._start_background_task(
            "Instalace XAPK",
            lambda: self.apk_manager.install_xapk(serial, source),
            lambda result, error: self._apk_action_done("Instalace XAPK", result, error, refresh=True),
        )

    def install_apks_archive(self):
        serial = self._selected_adb_serial(self.apk_target)
        if not serial:
            messagebox.showinfo("ACID FLASH", "Vyber autorizované ADB zařízení.")
            return
        source = filedialog.askopenfilename(
            title="Vybrat APK set vytvořený bundletool",
            filetypes=[("Android APK set", "*.apks"), ("Všechny soubory", "*.*")],
        )
        if not source:
            return
        archive = Path(source)
        if not archive.is_file() or archive.suffix.casefold() != ".apks":
            messagebox.showerror("APK Manager", "Vybraný soubor není .apks APK set.")
            return
        jar = Path(self.bundletool_jar_path).expanduser() if self.bundletool_jar_path else None
        if not jar or not jar.is_file():
            selected_jar = filedialog.askopenfilename(
                title="Vybrat Google bundletool-all.jar",
                filetypes=[("Java archive", "*.jar"), ("Všechny soubory", "*.*")],
            )
            if not selected_jar:
                return
            jar = Path(selected_jar)
            self.bundletool_jar_path = str(jar.resolve())
            self.settings_store.save({"bundletool_jar": self.bundletool_jar_path})
        java = self.java_path or shutil.which("java") or ""
        if not java or not Path(java).is_file():
            selected_java = filedialog.askopenfilename(
                title="Vybrat Java executable",
                filetypes=[("Java executable", "java.exe"), ("Všechny soubory", "*.*")],
            )
            if not selected_java:
                return
            java = selected_java
            self.java_path = str(Path(java).resolve())
            self.settings_store.save({"java_path": self.java_path})
        self._start_background_task(
            "Kontrola APK setu",
            lambda: self.apk_manager.inspect_apks_archive(archive),
            lambda result, error: self._apks_preflight_done(serial, archive, jar, java, result, error),
        )

    def _apks_preflight_done(self, serial, archive, jar, java, result, error):
        if error:
            self._apk_action_done("Kontrola APK setu", None, error)
            return
        size_text = self._human_bytes(result["size"])
        details = (
            f"Soubor: {archive.name}\nVelikost: {size_text}\n"
            f"APK položek: {result['apk_entries']}\n"
            f"Zařízení: {serial}\n\n"
            "Google bundletool vybere APK varianty kompatibilní s tímto zařízením. "
            "Nainstalovat nebo aktualizovat balíček?"
        )
        if not messagebox.askyesno("Potvrdit instalaci APK setu", details):
            return
        self._start_background_task(
            "Instalace .APKS přes bundletool",
            lambda: self.apk_manager.install_apks_archive(serial, archive, jar, java_path=java),
            lambda output, install_error: self._apk_action_done(
                "Instalace .APKS", output, install_error, refresh=True
            ),
        )

    def install_apk_set_files(self):
        serial = self._selected_adb_serial(self.apk_target)
        if not serial:
            messagebox.showinfo("ACID FLASH", "Vyber autorizované ADB zařízení.")
            return
        sources = filedialog.askopenfilenames(
            title="Vybrat base.apk a všechny split APK části",
            filetypes=[("Android APK soubory", "*.apk"), ("Všechny soubory", "*.*")],
        )
        if not sources:
            return
        if len(sources) < 2:
            messagebox.showinfo("APK Manager", "Split instalace vyžaduje base.apk a alespoň jednu split část.")
            return
        self._start_background_task(
            "Kontrola split APK sady",
            lambda: self.apk_manager.inspect_apk_set(tuple(sources)),
            lambda result, error: self._split_apk_preflight_done(serial, tuple(sources), result, error),
        )

    def _split_apk_preflight_done(self, serial, sources, result, error):
        if error:
            self._apk_action_done("Kontrola split APK sady", None, error)
            return
        size_text = self._human_bytes(result.total_size)
        split_text = "\n".join(result.split_names)
        details = (
            f"Balíček: {result.package}\nPočet souborů: {len(result.files)}\n"
            f"Velikost: {size_text}\nSplit části:\n{split_text}\n\n"
            "Android Package Manager zkontroluje podpisy, kompatibilitu a úplnost sady. "
            "Nainstalovat nebo aktualizovat tuto aplikaci?"
        )
        if not messagebox.askyesno("Potvrdit instalaci split APK", details):
            self._set_text_if_exists("apk_output", "Instalace split APK sady byla zrušena.")
            return
        self._start_background_task(
            "Instalace split APK sady",
            lambda: self.apk_manager.install_apk_set(serial, sources),
            lambda installed, install_error: self._apk_action_done(
                "Instalace split APK sady", installed, install_error, refresh=True
            ),
        )

    def launch_selected_apk(self):
        serial = self._selected_adb_serial(self.apk_target)
        package = self._selected_apk_package()
        if not serial or not package:
            messagebox.showinfo("ACID FLASH", "Vyber autorizované ADB zařízení a nainstalovanou aplikaci.")
            return
        self._start_background_task(
            "Spuštění aplikace",
            lambda: self.apk_manager.launch_app(serial, package),
            lambda result, error: self._apk_action_done("Spuštění aplikace", result, error),
        )

    def uninstall_selected_apk(self):
        serial = self._selected_adb_serial(self.apk_target)
        package = self._selected_apk_package()
        if not serial or not package:
            messagebox.showinfo("ACID FLASH", "Vyber autorizované ADB zařízení a nainstalovaný balíček.")
            return
        if not messagebox.askyesno(
            "Potvrdit odinstalaci",
            f"Odebrat aplikaci {package} pro Android user 0?\n\nU systémové aplikace to obvykle odebere pouze balíček pro aktuálního uživatele; systémový obraz zůstane. U běžné aplikace může dojít k odinstalaci. Data aplikace mohou být odstraněna. Android může chráněné komponenty odmítnout.",
        ):
            return
        self._start_background_task(
            "Odinstalace aplikace",
            lambda: self.apk_manager.uninstall_package(serial, package, user_id=0),
            lambda result, error: self._apk_action_done("Odinstalace aplikace", result, error, refresh=True),
        )

    def show_selected_apk_details(self):
        serial = self._selected_adb_serial(self.apk_target)
        package = self._selected_apk_package()
        if not serial or not package:
            messagebox.showinfo("ACID FLASH", "Vyber zařízení a aplikaci ze seznamu.")
            return
        self._start_background_task(
            "Informace o aplikaci",
            lambda: self.apk_manager.package_info(serial, package),
            lambda result, error: self._apk_action_done("Informace o aplikaci", result, error),
        )

    def _apk_action_done(self, label: str, result, error, refresh: bool = False):
        if error:
            output = f"{label} selhala:\n{error}"
        elif hasattr(result, "__dataclass_fields__"):
            output = "INFORMACE O APLIKACI\n" + "\n".join(
                f"{key}: {value}" for key, value in result.__dict__.items()
            )
        else:
            output = f"{label} dokončena.\n{result}"
        self._set_text_if_exists("apk_output", output)
        self.status.set(output.splitlines()[0])
        if refresh and not error and hasattr(self, "apk_tree") and self.apk_tree.winfo_exists():
            self.refresh_apk_packages()

    def _debloater_page(self):
        self.clear_content()
        self._section_heading(
            f"Android Debloater  |  {__version__}",
            "Správa předinstalovaných aplikací bez rootu přes autorizované ADB. Operace mění stav pouze pro vybraný Android profil; systémový APK soubor zůstává v ROM.",
        )

        intro = self._card(
            self.content,
            "Jak to funguje",
            "Používá Android Package Manager: uninstall -k --user, disable-user a install-existing. Root ani odemčený bootloader nejsou potřeba.",
        )
        intro.pack(fill="x", pady=(0, 10))
        tk.Label(
            intro,
            text=(
                "UAD-NG doporučení jsou komunitní a závisejí na výrobci, ROM a verzi Androidu. "
                "ACID FLASH proto neoznačuje neznámý balíček za bezpečný. Google Play Services, "
                "telefonní služby, Nastavení a další základní součásti jsou chráněné. "
                "Neodstraňují se aplikace jiného uživatele ani aplikace třetích stran tímto modulem."
            ),
            bg=PANEL, fg=MUTED, font=("Segoe UI", 9), wraplength=950, justify="left",
        ).pack(anchor="w", padx=16, pady=(4, 14))

        target = self._card(self.content, "1. Zařízení a Android profil", "Vyber online autorizované ADB zařízení a profil, ve kterém se má stav aplikací změnit.")
        target.pack(fill="x", pady=(0, 10))
        target_row = tk.Frame(target, bg=PANEL)
        target_row.pack(fill="x", padx=14, pady=12)
        self.debloater_device_var = tk.StringVar()
        self.debloater_device_combo = ttk.Combobox(target_row, textvariable=self.debloater_device_var, state="readonly", width=37)
        self.debloater_device_combo.pack(side="left", padx=(0, 8))
        self._button(target_row, "Obnovit zařízení", self._refresh_debloater_devices).pack(side="left", padx=(0, 16))
        tk.Label(target_row, text="Android user ID", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 7))
        self.debloater_user_var = tk.StringVar(value="0  [Owner]")
        self.debloater_user_combo = ttk.Combobox(target_row, textvariable=self.debloater_user_var, state="readonly", width=25, values=["0  [Owner]"])
        self.debloater_user_combo.pack(side="left", padx=(0, 8))
        self._button(target_row, "Načíst profily", self._refresh_debloater_users).pack(side="left")

        catalog = self._card(self.content, "2. Komunitní databáze UAD-NG", "Databáze obsahuje popisy, výrobce/zdroj, závislosti a úroveň rizika. Síťové stahování proběhne pouze po stisku tlačítka.")
        catalog.pack(fill="x", pady=(0, 10))
        catalog_row = tk.Frame(catalog, bg=PANEL)
        catalog_row.pack(fill="x", padx=14, pady=12)
        self.debloater_catalog_status = tk.StringVar(value="Databáze zatím nebyla načtena; aplikace může zobrazit balíčky i bez ní.")
        tk.Label(catalog_row, textvariable=self.debloater_catalog_status, bg=PANEL, fg=MUTED, font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True)
        self._button(catalog_row, "Stáhnout / aktualizovat databázi", self._update_debloater_catalog, True).pack(side="right")

        listing = self._card(self.content, "3. Aplikace v zařízení", "Výchozí filtr ukazuje pouze systémové balíčky. Vyber jeden nebo více řádků; detail a doporučení se zobrazí níže.")
        listing.pack(fill="both", expand=True, pady=(0, 10))
        filter_row = tk.Frame(listing, bg=PANEL)
        filter_row.pack(fill="x", padx=14, pady=(12, 6))
        self.debloater_search_var = tk.StringVar()
        search = tk.Entry(filter_row, textvariable=self.debloater_search_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                          relief="flat", font=("Segoe UI", 9), highlightthickness=1, highlightbackground=BORDER,
                          highlightcolor=ACCENT, width=28)
        search.pack(side="left", padx=(0, 8), ipady=6)
        self.debloater_risk_var = tk.StringVar(value="Všechny úrovně")
        ttk.Combobox(filter_row, textvariable=self.debloater_risk_var, state="readonly", width=18,
                     values=["Všechny úrovně", "Recommended", "Advanced", "Expert", "Unsafe", "Unknown"]).pack(side="left", padx=(0, 8))
        self.debloater_source_var = tk.StringVar(value="Všechny zdroje")
        self.debloater_source_combo = ttk.Combobox(filter_row, textvariable=self.debloater_source_var, state="readonly", width=15,
                                                   values=["Všechny zdroje"])
        self.debloater_source_combo.pack(side="left", padx=(0, 8))
        self.debloater_state_var = tk.StringVar(value="Všechny stavy")
        ttk.Combobox(filter_row, textvariable=self.debloater_state_var, state="readonly", width=15,
                     values=["Všechny stavy", "Povoleno", "Zakázáno"]).pack(side="left", padx=(0, 8))
        self.debloater_include_third_party = tk.BooleanVar(value=False)
        ttk.Checkbutton(filter_row, text="Zobrazit i uživatelské aplikace (jen náhled)", variable=self.debloater_include_third_party,
                        command=self._refresh_debloater_packages).pack(side="left", padx=(8, 0))

        table_frame = tk.Frame(listing, bg=PANEL)
        table_frame.pack(fill="both", expand=True, padx=14, pady=6)
        self.debloater_tree = ttk.Treeview(
            table_frame, columns=("package", "risk", "source", "state"), show="headings", height=11, selectmode="extended"
        )
        for col, title, width in (("package", "BALÍČEK", 330), ("risk", "DOPORUČENÍ", 112), ("source", "ZDROJ", 100), ("state", "STAV", 100)):
            self.debloater_tree.heading(col, text=title)
            self.debloater_tree.column(col, width=width, anchor="w")
        tree_scroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.debloater_tree.yview)
        self.debloater_tree.configure(yscrollcommand=tree_scroll.set)
        self.debloater_tree.pack(side="left", fill="both", expand=True)
        tree_scroll.pack(side="right", fill="y")
        self.debloater_tree.bind("<<TreeviewSelect>>", lambda _event: self._debloater_show_details())
        self.debloater_tree.bind("<Double-1>", lambda _event: self._debloater_show_details())

        filters_actions = tk.Frame(listing, bg=PANEL)
        filters_actions.pack(fill="x", padx=14, pady=(0, 8))
        self._button(filters_actions, "Načíst aplikace", self._refresh_debloater_packages, True).pack(side="left")
        self._button(filters_actions, "Vybrat doporučené", self._debloater_select_recommended).pack(side="left", padx=7)
        self._button(filters_actions, "Export výběru", self._debloater_export_selection).pack(side="left", padx=7)
        self._button(filters_actions, "Uložit snapshot", self._debloater_save_snapshot).pack(side="left", padx=7)
        self._button(filters_actions, "Obnovit snapshot", self._debloater_apply_snapshot).pack(side="left", padx=7)
        self.debloater_allow_risky = tk.BooleanVar(value=False)
        ttk.Checkbutton(filters_actions, text="Povolit Expert / Unsafe / neznámé balíčky", variable=self.debloater_allow_risky).pack(side="left", padx=(12, 0))

        detail = self._card(self.content, "4. Detail a operace", "Odebírání a vypínání probíhá po potvrzení a pouze pro vybraný user ID. Obnova používá install-existing / enable.")
        detail.pack(fill="x", pady=(0, 10))
        self.debloater_details = tk.Text(detail, height=6, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                                         relief="flat", font=("Segoe UI", 9), wrap="word")
        self.debloater_details.pack(fill="x", padx=14, pady=10)
        self.debloater_details.insert("1.0", "Načti aplikace nebo vyber balíček pro zobrazení popisu, závislostí a úrovně rizika.")
        self.debloater_details.configure(state="disabled")
        action_row = tk.Frame(detail, bg=PANEL)
        action_row.pack(fill="x", padx=14, pady=(0, 12))
        self._button(action_row, "Odebrat pro tento profil", lambda: self._debloater_execute("uninstall"), True).pack(side="left")
        self._button(action_row, "Vypnout vybrané", lambda: self._debloater_execute("disable")).pack(side="left", padx=7)
        self._button(action_row, "Povolit vybrané", lambda: self._debloater_execute("enable")).pack(side="left", padx=7)
        self._button(action_row, "Obnovit systémový balíček…", self._debloater_restore_manual).pack(side="left", padx=7)

        result = self._card(self.content, "Protokol", "Výsledek každého balíčku je zaznamenán samostatně. Pokud Android/OEM zásah odmítne, ACID FLASH zobrazí odpověď Package Manageru.")
        result.pack(fill="x")
        self.debloater_output = tk.Text(result, height=5, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                        relief="flat", font=("Consolas", 9), wrap="word")
        self.debloater_output.pack(fill="both", expand=True, padx=14, pady=12)
        self.debloater_output.insert("1.0", "Připoj autorizované zařízení přes ADB. Pro bezdrátové připojení použij stávající modul Bezdrátové ADB.")
        self.debloater_output.configure(state="disabled")

        self.debloater_records = []
        self.debloater_record_map = {}
        self._debloater_trace_ids = [
            self.debloater_search_var.trace_add("write", lambda *_: self._debloater_render_records()),
            self.debloater_risk_var.trace_add("write", lambda *_: self._debloater_render_records()),
            self.debloater_source_var.trace_add("write", lambda *_: self._debloater_render_records()),
            self.debloater_state_var.trace_add("write", lambda *_: self._debloater_render_records()),
        ]
        self._refresh_debloater_devices()

    def _debloater_write_output(self, text: str):
        widget = getattr(self, "debloater_output", None)
        if widget is not None and widget.winfo_exists():
            widget.configure(state="normal")
            widget.delete("1.0", "end")
            widget.insert("1.0", text)
            widget.configure(state="disabled")
        self.status.set(text.splitlines()[0] if text else "Debloater")

    def _debloater_selected_serial(self):
        return self._selected_adb_serial(self.debloater_device_var) if hasattr(self, "debloater_device_var") else None

    def _debloater_selected_user(self):
        value = self.debloater_user_var.get().strip() if hasattr(self, "debloater_user_var") else "0"
        try:
            return int(value.split("[", 1)[0].strip())
        except ValueError:
            return 0

    def _refresh_debloater_devices(self):
        if not hasattr(self, "debloater_device_combo") or not self.debloater_device_combo.winfo_exists():
            return
        self._refresh_adb_target_combo(self.debloater_device_combo, self.debloater_device_var)
        if self._debloater_selected_serial():
            self._refresh_debloater_users()

    def _refresh_debloater_users(self):
        serial = self._debloater_selected_serial()
        if not serial:
            self._debloater_write_output("Vyber online autorizované ADB zařízení.")
            return
        self._start_background_task(
            "Načtení Android profilů",
            lambda: self.debloater_manager.list_users(serial),
            self._debloater_users_done,
        )

    def _debloater_users_done(self, users, error):
        if error:
            self._debloater_write_output(f"Seznam profilů se nepodařilo načíst:\n{error}")
            return
        values = [f"{item.user_id}  [{item.name}]" for item in users]
        if not values:
            values = ["0  [Owner]"]
        self.debloater_user_combo.configure(values=values)
        current_user = next((item for item in users if item.current), None)
        current = next((value for value in values if current_user and value.startswith(f"{current_user.user_id} ")), values[0])
        self.debloater_user_var.set(current)
        self._debloater_write_output("Dostupné Android profily:\n" + "\n".join(values))

    def _update_debloater_catalog(self):
        if not messagebox.askyesno(
            "Aktualizovat UAD-NG databázi",
            "Stáhnout komunitní JSON seznam z veřejného projektu Universal Android Debloater Next Generation?\n\n"
            "ACID FLASH odešle pouze požadavek GET na oficiální raw soubor. Identifikátory zařízení ani seznam nainstalovaných aplikací se neodesílají.",
            parent=self.root,
        ):
            return
        self._start_background_task(
            "Aktualizace UAD-NG databáze",
            lambda: self.debloater_manager.load_catalog(force_refresh=True),
            self._debloater_catalog_done,
        )

    def _debloater_catalog_done(self, result, error):
        if error:
            self.debloater_catalog_status.set(f"Aktualizace selhala: {error}")
            self._debloater_write_output(f"UAD-NG databáze se nepodařila aktualizovat:\n{error}")
            return
        self.debloater_catalog_status.set(f"Načteno {len(result)} záznamů z UAD-NG; aktualizováno na vyžádání.")
        self._debloater_write_output(f"Komunitní databáze UAD-NG aktualizována. Počet záznamů: {len(result)}.")
        self._refresh_debloater_packages()

    def _refresh_debloater_packages(self):
        serial = self._debloater_selected_serial()
        if not serial:
            self._debloater_write_output("Vyber online autorizované ADB zařízení.")
            return
        user_id = self._debloater_selected_user()
        include_third = bool(self.debloater_include_third_party.get())
        self._start_background_task(
            "Načtení aplikací pro Debloater",
            lambda: self.debloater_manager.list_packages(serial, user_id, include_third_party=include_third),
            self._debloater_packages_done,
        )

    def _debloater_packages_done(self, records, error):
        if error:
            self._debloater_write_output(f"Seznam balíčků se nepodařilo načíst:\n{error}")
            return
        self.debloater_records = list(records)
        self.debloater_record_map = {item.package: item for item in records}
        sources = ["Všechny zdroje"] + sorted({item.catalog.source for item in records if item.catalog.source != "Unknown"})
        self.debloater_source_combo.configure(values=sources)
        if self.debloater_source_var.get() not in sources:
            self.debloater_source_var.set("Všechny zdroje")
        self._debloater_render_records()
        systems = sum(1 for item in records if item.is_system)
        self._debloater_write_output(
            f"Načteno {len(records)} aplikací pro profil {self._debloater_selected_user()}; systémové: {systems}; "
            f"s databázovým doporučením: {sum(1 for item in records if item.catalog.removal != 'Unknown')}."
        )

    def _debloater_render_records(self):
        if not hasattr(self, "debloater_tree") or not self.debloater_tree.winfo_exists():
            return
        query = self.debloater_search_var.get().strip().casefold()
        risk = self.debloater_risk_var.get()
        source = self.debloater_source_var.get()
        state = self.debloater_state_var.get()
        self.debloater_tree.delete(*self.debloater_tree.get_children())
        shown = []
        for item in getattr(self, "debloater_records", []):
            if query and query not in (item.package + " " + item.catalog.description).casefold():
                continue
            if risk != "Všechny úrovně" and item.catalog.removal != risk:
                continue
            if source != "Všechny zdroje" and item.catalog.source != source:
                continue
            if state != "Všechny stavy" and item.state != state:
                continue
            shown.append(item)
            self.debloater_tree.insert(
                "", "end", iid=item.package,
                values=(item.package, item.catalog.localized_removal, item.catalog.source, item.state),
            )
        self.status.set(f"Debloater: zobrazeno {len(shown)} / {len(getattr(self, 'debloater_records', []))} balíčků.")

    def _debloater_selected_records(self):
        if not hasattr(self, "debloater_tree") or not self.debloater_tree.winfo_exists():
            return []
        return [self.debloater_record_map[item] for item in self.debloater_tree.selection() if item in self.debloater_record_map]

    def _debloater_show_details(self):
        selected = self._debloater_selected_records()
        if not selected or not hasattr(self, "debloater_details") or not self.debloater_details.winfo_exists():
            return
        item = selected[0]
        text = (
            f"Balíček: {item.package}\nStav profilu {item.user_id}: {item.state}\nTyp: {'Systémový' if item.is_system else 'Uživatelský'}\n"
            f"Zdroj databáze: {item.catalog.source}\nÚroveň odstranění: {item.catalog.localized_removal} ({item.catalog.removal})\n\n"
            f"Popis: {item.catalog.description}\n\nZávislosti: {', '.join(item.catalog.dependencies) or 'neuvedeny'}\n"
            f"Používají tento balíček: {', '.join(item.catalog.needed_by) or 'neuvedeno'}\n"
            f"Štítky: {', '.join(item.catalog.labels) or 'žádné'}\n\n"
            + ("Tento balíček je chráněná základní součást Androidu." if item.package in {
                "android", "com.android.systemui", "com.android.settings", "com.android.phone",
                "com.android.server.telecom", "com.android.providers.telephony", "com.android.providers.settings",
                "com.android.permissioncontroller", "com.google.android.permissioncontroller", "com.google.android.gms",
                "com.google.android.gsf", "com.android.vending",
            } else "Před změnou zkontroluj, zda máš náhradní aplikaci a rozumíš uvedeným závislostem.")
        )
        self.debloater_details.configure(state="normal")
        self.debloater_details.delete("1.0", "end")
        self.debloater_details.insert("1.0", text)
        self.debloater_details.configure(state="disabled")

    def _debloater_select_recommended(self):
        if not hasattr(self, "debloater_tree"):
            return
        self.debloater_tree.selection_remove(self.debloater_tree.selection())
        installed = set(self.debloater_record_map)
        chosen = [
            item.package for item in self.debloater_records
            if item.can_recommend_removal
            and not (set(item.catalog.needed_by) & installed)
            and self.debloater_tree.exists(item.package)
        ]
        for package in chosen:
            self.debloater_tree.selection_add(package)
        if chosen:
            self.debloater_tree.focus(chosen[0])
            self.debloater_tree.see(chosen[0])
        self._debloater_show_details()
        self._debloater_write_output(f"Vybráno {len(chosen)} balíčků s úrovní Recommended. Výběr před odebráním zkontroluj.")

    def _debloater_export_selection(self):
        selected = self._debloater_selected_records()
        if not selected:
            messagebox.showinfo("Debloater", "Nejdřív vyber balíčky v seznamu.", parent=self.root)
            return
        path = filedialog.asksaveasfilename(title="Export vybraných balíčků", defaultextension=".csv",
                                            filetypes=[("CSV", "*.csv"), ("Všechny soubory", "*.*")])
        if not path:
            return
        try:
            self.debloater_manager.export_selection(path, [item.package for item in selected])
            self._debloater_write_output(f"Exportováno {len(selected)} balíčků:\n{path}")
        except DebloaterError as exc:
            messagebox.showerror("Debloater – export", str(exc), parent=self.root)

    def _debloater_save_snapshot(self):
        serial = self._debloater_selected_serial()
        if not serial or not self.debloater_records:
            messagebox.showinfo("Debloater", "Nejdřív vyber zařízení a načti jeho balíčky.", parent=self.root)
            return
        path = filedialog.asksaveasfilename(title="Uložit snapshot stavů aplikací", defaultextension=".json",
                                            filetypes=[("ACID FLASH snapshot", "*.json")])
        if not path:
            return
        try:
            snapshot = self.debloater_manager.create_snapshot(serial, self._debloater_selected_user(), self.debloater_records)
            self.debloater_manager.save_snapshot(path, snapshot)
            self._debloater_write_output(f"Snapshot uložen. Zaznamenáno systémových balíčků: {len(snapshot.states)}.\n{path}")
        except DebloaterError as exc:
            messagebox.showerror("Debloater – snapshot", str(exc), parent=self.root)

    def _debloater_apply_snapshot(self):
        serial = self._debloater_selected_serial()
        if not serial:
            messagebox.showinfo("Debloater", "Vyber online autorizované ADB zařízení.", parent=self.root)
            return
        path = filedialog.askopenfilename(title="Vybrat ACID FLASH snapshot", filetypes=[("JSON snapshot", "*.json")])
        if not path:
            return
        try:
            snapshot = self.debloater_manager.load_snapshot(path)
        except DebloaterError as exc:
            messagebox.showerror("Debloater – snapshot", str(exc), parent=self.root)
            return
        if snapshot.serial != serial or snapshot.user_id != self._debloater_selected_user():
            messagebox.showerror("Debloater – snapshot", "Snapshot patří jinému zařízení nebo Android profilu.", parent=self.root)
            return
        if not messagebox.askyesno(
            "Obnovit stav balíčků",
            f"Použít snapshot z {snapshot.created_at}?\nZařízení: {snapshot.serial}\nProfil: {snapshot.user_id}\nBalíčky: {len(snapshot.states)}\n\n"
            "ACID FLASH může znovu povolit nebo obnovit systémové balíčky a znovu vypnout ty, které byly ve snapshotu zakázané.",
            parent=self.root,
        ):
            return
        current_records = tuple(self.debloater_records)
        user_id = self._debloater_selected_user()
        self._start_background_task(
            "Obnovení snapshotu Debloateru",
            lambda: self.debloater_manager.apply_snapshot(serial, user_id, snapshot, current_records),
            self._debloater_actions_done,
        )

    def _debloater_execute(self, action: str):
        selected = self._debloater_selected_records()
        serial = self._debloater_selected_serial()
        if not serial or not selected:
            messagebox.showinfo("Debloater", "Vyber ADB zařízení a alespoň jeden balíček.", parent=self.root)
            return
        user_id = self._debloater_selected_user()
        allow_risky = bool(self.debloater_allow_risky.get())
        risky = [item for item in selected if item.catalog.removal in {"Expert", "Unsafe", "Unknown"}]
        if risky and allow_risky and action in {"uninstall", "disable"}:
            expected = "RIZIKO"
            typed = simpledialog.askstring(
                "Expertní zásah",
                f"Výběr obsahuje {len(risky)} expertních/neznámých balíčků.\n\n"
                + "\n".join(item.package for item in risky[:12])
                + f"\n\nPokračování může narušit funkce telefonu. Napiš {expected} pro potvrzení:",
                parent=self.root,
            )
            if typed != expected:
                return
        action_label = {"uninstall": "odebrat pouze pro vybraný profil", "disable": "vypnout", "enable": "povolit"}.get(action, action)
        package_lines = "\n".join(f"• {item.package} — {item.catalog.localized_removal}" for item in selected[:20])
        if len(selected) > 20:
            package_lines += f"\n… a dalších {len(selected) - 20} balíčků"
        if not messagebox.askyesno(
            "Zkontrolovat výběr",
            f"Operace: {action_label}\nZařízení: {serial}\nAndroid user ID: {user_id}\nPočet balíčků: {len(selected)}\n\n{package_lines}\n\n"
            "Při odebrání systémový APK soubor zůstane v ROM; data se zachovají přes -k. Některé OEM balíčky mohou být chráněné a Android operaci odmítne.",
            parent=self.root,
        ):
            return
        records = tuple(self.debloater_records)
        packages = tuple(item.package for item in selected)
        self._start_background_task(
            "Debloater – " + action_label,
            lambda: self.debloater_manager.batch_change(serial, user_id, packages, action, records, allow_risky=allow_risky),
            self._debloater_actions_done,
        )

    def _debloater_restore_manual(self):
        serial = self._debloater_selected_serial()
        if not serial:
            messagebox.showinfo("Debloater", "Vyber online autorizované ADB zařízení.", parent=self.root)
            return
        package = simpledialog.askstring("Obnovit systémový balíček", "Zadej přesný identifikátor systémového balíčku:", parent=self.root)
        if not package:
            return
        try:
            self.debloater_manager._validate_package(package.strip())
        except DebloaterError as exc:
            messagebox.showerror("Debloater", str(exc), parent=self.root)
            return
        package = package.strip()
        if not messagebox.askyesno("Obnovit balíček", f"Pokusit se obnovit {package} pro profil {self._debloater_selected_user()}?", parent=self.root):
            return
        uid = self._debloater_selected_user()
        self._start_background_task(
            "Obnova systémového balíčku",
            lambda: self.debloater_manager.change_package_state(serial, uid, package, "restore", tuple(self.debloater_records)),
            self._debloater_single_restore_done,
        )

    def _debloater_single_restore_done(self, result, error):
        if error:
            self._debloater_write_output(f"Obnova selhala:\n{error}")
        else:
            self._debloater_write_output(f"[{ 'OK' if result.success else 'CHYBA' }] {result.package}\n{result.message}")
        self._refresh_debloater_packages()

    def _debloater_actions_done(self, results, error):
        if error:
            self._debloater_write_output(f"Operace nebyla provedena:\n{error}")
            return
        succeeded = sum(1 for item in results if item.success)
        lines = [f"Debloater: {succeeded}/{len(results)} operací úspěšných", ""]
        for item in results:
            lines.append(f"[{'OK' if item.success else 'CHYBA'}] {item.package} | {item.action}")
            if item.message:
                lines.append(item.message)
            lines.append("")
        self._debloater_write_output("\n".join(lines))
        self._refresh_debloater_packages()

    def _android_runtime_page(self):
        self.clear_content()
        self._section_heading(
            "Android SDK & Emulátor",
            "Správa oficiálního Android SDK, vytvoření virtuálních telefonů (AVD), spuštění Android Emulatoru a instalace/spuštění APK na fyzickém i virtuálním zařízení.",
        )

        sdk = self._card(
            self.content,
            "1. Android SDK",
            "Používá oficiální Android SDK Command-line Tools / Android CLI. SDK komponenty stahuje Google; licence se přijímají jen po potvrzení operátorem.",
        )
        sdk.pack(fill="x", pady=(0, 10))
        self.android_sdk_root_var = tk.StringVar(value=str(self.android_sdk_manager.sdk_root))
        sdk_path_row = tk.Frame(sdk, bg=PANEL)
        sdk_path_row.pack(fill="x", padx=14, pady=(12, 8))
        tk.Label(sdk_path_row, text="SDK root", bg=PANEL, fg=TEXT, width=12, anchor="w").pack(side="left")
        tk.Entry(
            sdk_path_row, textvariable=self.android_sdk_root_var, bg=PANEL2, fg=TEXT,
            insertbackground=TEXT, relief="flat", font=("Segoe UI", 9),
        ).pack(side="left", fill="x", expand=True, ipady=7, padx=8)
        self._button(sdk_path_row, "Vybrat složku", self._android_sdk_pick_root).pack(side="left")
        sdk_actions = tk.Frame(sdk, bg=PANEL)
        sdk_actions.pack(fill="x", padx=14, pady=(0, 10))
        self._button(sdk_actions, "Zkontrolovat SDK", self._android_sdk_refresh, True).pack(side="left")
        self.android_sdk_licenses_button = self._button(
            sdk_actions, "Přijmout licence SDK", self._android_sdk_accept_licenses
        )
        self.android_sdk_licenses_button.pack(side="left", padx=8)
        self._button(sdk_actions, "Aktualizovat SDK", self._android_sdk_update).pack(side="left", padx=8)
        self._button(sdk_actions, "Android Studio", lambda: webbrowser.open(ANDROID_STUDIO_URL)).pack(side="left", padx=8)
        self._button(sdk_actions, "Command-line tools", lambda: webbrowser.open(ANDROID_CMDLINE_TOOLS_URL)).pack(side="left", padx=8)
        self._button(sdk_actions, "Android CLI", lambda: webbrowser.open(ANDROID_CLI_URL)).pack(side="left", padx=8)
        self.android_sdk_status = tk.Text(sdk, height=5, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                          relief="flat", font=("Consolas", 9), wrap="word")
        self.android_sdk_status.pack(fill="x", padx=14, pady=(0, 12))
        self.android_sdk_status.insert("1.0", "Načítám stav Android SDK…")
        self.android_sdk_status.configure(state="disabled")
        cli_audit_row = tk.Frame(sdk, bg=PANEL)
        cli_audit_row.pack(fill="x", padx=14, pady=(0, 8))
        self._button(cli_audit_row, "Audit verzí a schopností CLI nástrojů", self._android_cli_audit, True).pack(side="left")
        tk.Label(
            cli_audit_row, text="Pouze verze a nápověda; žádné servisní příkazy se nespouštějí.",
            bg=PANEL, fg=MUTED,
        ).pack(side="left", padx=10)
        self.android_cli_audit_output = tk.Text(
            sdk, height=8, bg=PANEL, fg=TEXT, insertbackground=TEXT,
            relief="flat", font=("Consolas", 9), wrap="word",
        )
        self.android_cli_audit_output.pack(fill="x", padx=14, pady=(0, 12))
        self._set_text(self.android_cli_audit_output, "Spusť audit, aby se porovnaly lokálně dostupné verze a příkazy ADB, Fastboot, Android CLI, Emulatoru a servisních nástrojů.")

        packages = self._card(
            self.content,
            "2. SDK komponenty pro emulaci",
            "Doporučená sada: Platform-Tools (ADB/Fastboot), Android Emulator, Android platforma a x86_64 system image s Google APIs. Balíčky se neinstalují automaticky při otevření stránky.",
        )
        packages.pack(fill="x", pady=(0, 10))
        package_row = tk.Frame(packages, bg=PANEL)
        package_row.pack(fill="x", padx=14, pady=12)
        tk.Label(package_row, text="API Level", bg=PANEL, fg=TEXT).pack(side="left", padx=(0, 7))
        self.android_sdk_api_var = tk.StringVar(value="37")
        ttk.Entry(package_row, textvariable=self.android_sdk_api_var, width=7).pack(side="left", ipady=5, padx=(0, 14))
        tk.Label(package_row, text="System image", bg=PANEL, fg=TEXT).pack(side="left", padx=(0, 7))
        self.android_sdk_image_var = tk.StringVar(value="google_apis")
        ttk.Combobox(
            package_row, textvariable=self.android_sdk_image_var, state="readonly", width=22,
            values=("google_apis", "google_apis_playstore", "default"),
        ).pack(side="left", padx=(0, 14))
        self._button(package_row, "Instalovat doporučenou sadu", self._android_sdk_install_recommended, True).pack(side="left")
        self._button(package_row, "Otevřít oficiální návod", lambda: webbrowser.open(ANDROID_EMULATOR_URL)).pack(side="left", padx=8)

        avd = self._card(
            self.content,
            "3. Virtuální zařízení (AVD)",
            "Android běží v samostatném virtuálním zařízení. Při prvním startu se stáhnutý image může inicializovat několik minut; výkon závisí na CPU virtualizaci, RAM a grafickém ovladači.",
        )
        avd.pack(fill="x", pady=(0, 10))
        avd_row = tk.Frame(avd, bg=PANEL)
        avd_row.pack(fill="x", padx=14, pady=(12, 8))
        tk.Label(avd_row, text="Název AVD", bg=PANEL, fg=TEXT).pack(side="left", padx=(0, 7))
        self.android_avd_name_var = tk.StringVar(value="ACID-Android-37")
        ttk.Entry(avd_row, textvariable=self.android_avd_name_var, width=18).pack(side="left", ipady=5, padx=(0, 14))
        tk.Label(avd_row, text="Profil", bg=PANEL, fg=TEXT).pack(side="left", padx=(0, 7))
        self.android_avd_profile_var = tk.StringVar(value="pixel_6")
        ttk.Combobox(
            avd_row, textvariable=self.android_avd_profile_var, state="readonly", width=18,
            values=("pixel_6", "pixel_7", "pixel_8", "pixel_2", "pixel", "Nexus 5X", "Nexus 6P"),
        ).pack(side="left", padx=(0, 14))
        self._button(avd_row, "Vytvořit AVD", self._android_avd_create, True).pack(side="left")
        avd_control_row = tk.Frame(avd, bg=PANEL)
        avd_control_row.pack(fill="x", padx=14, pady=(0, 9))
        tk.Label(avd_control_row, text="Virtuální telefon", bg=PANEL, fg=TEXT).pack(side="left", padx=(0, 7))
        self.android_avd_choice_var = tk.StringVar()
        self.android_avd_combo = ttk.Combobox(avd_control_row, textvariable=self.android_avd_choice_var,
                                               state="readonly", width=30)
        self.android_avd_combo.pack(side="left", padx=(0, 8))
        self._button(avd_control_row, "Obnovit AVD", self._android_avd_refresh).pack(side="left")
        self.android_avd_cold_boot = tk.BooleanVar(value=False)
        self.android_avd_wipe_data = tk.BooleanVar(value=False)
        ttk.Checkbutton(avd_control_row, text="Cold boot", variable=self.android_avd_cold_boot).pack(side="left", padx=8)
        ttk.Checkbutton(avd_control_row, text="Vymazat data AVD", variable=self.android_avd_wipe_data).pack(side="left", padx=8)
        avd_actions = tk.Frame(avd, bg=PANEL)
        avd_actions.pack(fill="x", padx=14, pady=(0, 12))
        self._button(avd_actions, "Spustit Android Emulator", self._android_avd_start, True).pack(side="left")
        self._button(avd_actions, "Vypnout vybraný emulátor", self._android_avd_stop).pack(side="left", padx=8)
        self._button(avd_actions, "Kontrola hardwarové akcelerace", self._android_acceleration_check).pack(side="left", padx=8)

        apk = self._card(
            self.content,
            "4. Instalace a spuštění APK",
            "Vyber připojený telefon nebo běžící emulátor. Instalace probíhá přes ADB a Android Package Manager; stav zařízení musí být 'device' (autorizováno).",
        )
        apk.pack(fill="x", pady=(0, 10))
        target_row = tk.Frame(apk, bg=PANEL)
        target_row.pack(fill="x", padx=14, pady=(12, 8))
        tk.Label(target_row, text="Cílové zařízení", bg=PANEL, fg=TEXT).pack(side="left", padx=(0, 7))
        self.android_runtime_target_var = tk.StringVar()
        self.android_runtime_target_combo = ttk.Combobox(
            target_row, textvariable=self.android_runtime_target_var, state="readonly", width=52,
        )
        self.android_runtime_target_combo.pack(side="left", padx=(0, 8))
        self._button(target_row, "Obnovit ADB zařízení", self._android_runtime_refresh_targets).pack(side="left")
        file_row = tk.Frame(apk, bg=PANEL)
        file_row.pack(fill="x", padx=14, pady=8)
        tk.Label(file_row, text="APK soubor", bg=PANEL, fg=TEXT, width=12, anchor="w").pack(side="left")
        self.android_runtime_apk_var = tk.StringVar()
        tk.Entry(file_row, textvariable=self.android_runtime_apk_var, bg=PANEL2, fg=TEXT,
                 insertbackground=TEXT, relief="flat", font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, ipady=7, padx=8)
        self._button(file_row, "Procházet", self._android_runtime_pick_apk).pack(side="left")
        package_row = tk.Frame(apk, bg=PANEL)
        package_row.pack(fill="x", padx=14, pady=(0, 8))
        tk.Label(package_row, text="Package ID", bg=PANEL, fg=TEXT, width=12, anchor="w").pack(side="left")
        self.android_runtime_package_var = tk.StringVar()
        ttk.Entry(package_row, textvariable=self.android_runtime_package_var, width=48).pack(side="left", ipady=5, padx=8)
        self.android_runtime_allow_test_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(package_row, text="Povolit testovací APK (-t)", variable=self.android_runtime_allow_test_var).pack(side="left", padx=8)
        self.android_runtime_use_cli_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            package_row, text="Použít Android CLI (delta instalace)",
            variable=self.android_runtime_use_cli_var,
        ).pack(side="left", padx=8)
        apk_actions = tk.Frame(apk, bg=PANEL)
        apk_actions.pack(fill="x", padx=14, pady=(0, 12))
        self._button(apk_actions, "Kontrola APK", self._android_runtime_inspect_apk).pack(side="left")
        self._button(apk_actions, "Kompatibilita + podpis", self._android_runtime_check_compatibility).pack(side="left", padx=8)
        self._button(apk_actions, "Instalovat / aktualizovat APK", self._android_runtime_install_apk, True).pack(side="left", padx=8)
        self._button(apk_actions, "Spustit aplikaci", self._android_runtime_launch_apk).pack(side="left", padx=8)
        self._button(apk_actions, "Smoke test (15 s)", self._android_runtime_smoke_test).pack(side="left", padx=8)
        self.android_runtime_output = tk.Text(apk, height=7, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                              relief="flat", font=("Consolas", 9), wrap="word")
        self.android_runtime_output.pack(fill="x", padx=14, pady=(0, 12))
        self.android_runtime_output.insert("1.0", "Připraveno. Vyber APK a cílové ADB zařízení.")
        self.android_runtime_output.configure(state="disabled")

        aab = self._card(
            self.content,
            "5. Android App Bundle (.aab) → APK set → zařízení",
            "Vytvoří APK set přizpůsobený přesně vybranému telefonu/emulátoru pomocí oficiálního bundletool a následně ho nainstaluje. Bez keystore použije bundletool debug signing; takto podepsaný balík není náhradou produkčního podpisu a nemusí aktualizovat aplikaci podepsanou jiným klíčem.",
        )
        aab.pack(fill="x", pady=(0, 10))
        aab_file_row = tk.Frame(aab, bg=PANEL)
        aab_file_row.pack(fill="x", padx=14, pady=(12, 8))
        tk.Label(aab_file_row, text="AAB soubor", bg=PANEL, fg=TEXT, width=12, anchor="w").pack(side="left")
        self.android_runtime_aab_var = tk.StringVar()
        tk.Entry(aab_file_row, textvariable=self.android_runtime_aab_var, bg=PANEL2, fg=TEXT,
                 insertbackground=TEXT, relief="flat", font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, ipady=7, padx=8)
        self._button(aab_file_row, "Procházet", self._android_runtime_pick_aab).pack(side="left")
        jar_row = tk.Frame(aab, bg=PANEL)
        jar_row.pack(fill="x", padx=14, pady=(0, 8))
        tk.Label(jar_row, text="bundletool JAR", bg=PANEL, fg=TEXT, width=12, anchor="w").pack(side="left")
        self.android_runtime_bundletool_var = tk.StringVar(value=self.bundletool_jar_path)
        tk.Entry(jar_row, textvariable=self.android_runtime_bundletool_var, bg=PANEL2, fg=TEXT,
                 insertbackground=TEXT, relief="flat", font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, ipady=7, padx=8)
        self._button(jar_row, "Vybrat JAR", self._android_runtime_pick_bundletool).pack(side="left")
        aab_actions = tk.Frame(aab, bg=PANEL)
        aab_actions.pack(fill="x", padx=14, pady=(0, 12))
        self._button(aab_actions, "Vytvořit cílené APKs a instalovat", self._android_runtime_build_install_aab, True).pack(side="left")
        self._button(aab_actions, "Stáhnout bundletool", lambda: webbrowser.open("https://github.com/google/bundletool/releases")).pack(side="left", padx=8)

        self._android_sdk_refresh()
        self._android_avd_refresh(silent=True)
        self._android_runtime_refresh_targets(silent=True)

    def _android_runtime_set_text(self, widget_name: str, text: str):
        widget = getattr(self, widget_name, None)
        if widget is None:
            return
        try:
            if not widget.winfo_exists():
                return
            widget.configure(state="normal")
            widget.delete("1.0", "end")
            widget.insert("1.0", text)
            widget.configure(state="disabled")
        except tk.TclError:
            return

    def _android_sdk_pick_root(self):
        path = filedialog.askdirectory(title="Vybrat kořenovou složku Android SDK", mustexist=True)
        if not path:
            return
        self.android_sdk_root_var.set(path)
        self._android_sdk_apply_root(show_errors=True)

    def _android_sdk_apply_root(self, show_errors: bool = True) -> bool:
        value = self.android_sdk_root_var.get().strip() if hasattr(self, "android_sdk_root_var") else str(self.android_sdk_manager.sdk_root)
        try:
            self.android_sdk_manager.set_sdk_root(value)
            self.settings_store.save({"android_sdk_root": str(self.android_sdk_manager.sdk_root)})
            sdk_adb = self.android_sdk_manager.status().adb_path
            runtime_adb = sdk_adb or self.service.adb
            self.android_runtime_apk_manager.adb_path = runtime_adb
            self.apk_compatibility_analyzer.adb_path = runtime_adb
            self.apk_compatibility_analyzer.sdk_root = self.android_sdk_manager.sdk_root
            self.app_bundle_manager.adb_path = runtime_adb
            self.android_app_smoke_tester.adb_path = runtime_adb
            self.app_bundle_manager.java_path = self.java_path or None
            return True
        except (AndroidRuntimeError, OSError) as exc:
            if show_errors:
                messagebox.showerror("Android SDK", str(exc), parent=self.root)
            return False

    def _android_sdk_refresh(self):
        if not self._android_sdk_apply_root(show_errors=False):
            self._android_runtime_set_text("android_sdk_status", "Neplatná nebo neexistující složka SDK. Vyber Android SDK root, například %LOCALAPPDATA%\\Android\\Sdk.")
            return
        try:
            status = self.android_sdk_manager.status()
            lines = [
                f"SDK root: {status.sdk_root}",
                f"ADB: {status.adb_path or 'NENALEZENO'}",
                f"Fastboot: {status.fastboot_path or 'NENALEZENO'}",
                f"Android CLI: {status.android_cli_path or 'nenalezeno'} | sdkmanager: {status.sdkmanager_path or 'nenalezeno'}",
                f"Emulator: {status.emulator_path or 'NENALEZENO'} | avdmanager: {status.avdmanager_path or 'nenalezeno'}",
                f"Platformy: {', '.join(status.installed_platforms) or 'žádné'}",
                f"System images: {', '.join(status.installed_system_images) or 'žádné'}",
                f"Build-tools: {', '.join(status.installed_build_tools) or 'žádné'}",
            ]
            if hasattr(self, "android_sdk_licenses_button") and self.android_sdk_licenses_button.winfo_exists():
                # The standalone --licenses command belongs to sdkmanager.
                # Modern Android CLI handles licence consent during install.
                self.android_sdk_licenses_button.configure(
                    state="normal" if status.sdkmanager_path else "disabled"
                )
            lines.append(
                "Licence: sdkmanager --licenses dostupné" if status.sdkmanager_path
                else "Licence: moderní Android CLI je řeší v průběhu instalace balíčků"
            )
            self._android_runtime_set_text("android_sdk_status", "\n".join(lines))
        except Exception as exc:
            self._android_runtime_set_text("android_sdk_status", f"Kontrola SDK selhala: {exc}")

    def _android_cli_audit(self):
        try:
            sdk = self.android_sdk_manager.status()
        except Exception as exc:
            messagebox.showerror("Android CLI audit", str(exc))
            return
        paths = {
            "adb": sdk.adb_path or self.service.adb,
            "fastboot": sdk.fastboot_path or self.service.fastboot,
            "android_cli": sdk.android_cli_path,
            "sdkmanager": sdk.sdkmanager_path,
            "emulator": sdk.emulator_path,
            "scrcpy": self.scrcpy_manager.executable,
            "idevicerestore": shutil.which("idevicerestore"),
            "payload_dumper_go": self.saved_settings.get("payload_dumper_go_path") or shutil.which("payload-dumper-go"),
        }
        self._start_background_task(
            "Audit lokálních CLI nástrojů",
            lambda: self.cli_capability_auditor.inspect(paths),
            self._android_cli_audit_done,
        )

    def _android_cli_audit_done(self, report, error):
        if error:
            self._android_runtime_set_text("android_cli_audit_output", f"Audit CLI selhal:\n{error}")
            self.status.set("Audit CLI selhal.")
            return
        self._android_runtime_set_text("android_cli_audit_output", report.render_text())
        self.status.set(f"Audit CLI dokončen: {report.detected_count} nástrojů nalezeno")

    def _android_sdk_accept_licenses(self):
        if not self._android_sdk_apply_root():
            return
        if not messagebox.askyesno(
            "Licence Android SDK",
            "Spustit oficiální sdkmanager --licenses a přijmout dostupné licence Android SDK?\n\n"
            "Přijetí licencí je právní souhlas s podmínkami Googlu. Pokračuj jen tehdy, pokud s nimi souhlasíš.",
            parent=self.root,
        ):
            return
        self._start_background_task(
            "Přijetí licencí Android SDK",
            self.android_sdk_manager.accept_sdk_licenses,
            self._android_sdk_task_done,
        )

    def _android_sdk_install_recommended(self):
        if not self._android_sdk_apply_root():
            return
        api = self.android_sdk_api_var.get().strip()
        image_variant = self.android_sdk_image_var.get().strip()
        if not re.fullmatch(r"[0-9]{2,3}", api):
            messagebox.showerror("Android SDK", "API Level musí být číslo, například 37 (Android 17).", parent=self.root)
            return
        packages = [
            "platform-tools",
            "emulator",
            f"platforms;android-{api}",
            f"system-images;android-{api};{image_variant};x86_64",
        ]
        if not messagebox.askyesno(
            "Instalace Android SDK",
            "Nainstalovat tyto oficiální SDK balíčky a souhlasit s jejich licenčními dialogy?\n\n"
            + "\n".join(packages)
            + "\n\nStažení může zabrat několik GB. Pokračuj pouze při souhlasu s licencemi Googlu.",
            parent=self.root,
        ):
            return
        self._start_background_task(
            "Instalace komponent Android SDK",
            lambda: self.android_sdk_manager.install_packages(packages, accept_licenses=True, timeout=3600),
            self._android_sdk_install_done,
        )

    def _android_sdk_update(self):
        if not self._android_sdk_apply_root():
            return
        if not messagebox.askyesno(
            "Aktualizace Android SDK",
            "Aktualizovat oficiální Android SDK balíčky? Při instalaci mohou být vyžadovány nové licence.",
            parent=self.root,
        ):
            return
        self._start_background_task(
            "Aktualizace Android SDK",
            lambda: self.android_sdk_manager.update_packages(accept_licenses=True, timeout=3600),
            self._android_sdk_install_done,
        )

    def _android_sdk_task_done(self, result, error):
        text = f"Přijetí licencí selhalo:\n{error}" if error else f"LICENČNÍ KONTROLA DOKONČENA\n{result}"
        self._android_runtime_set_text("android_sdk_status", text)
        self.status.set(text.splitlines()[0])

    def _android_sdk_install_done(self, result, error):
        self._android_sdk_refresh()
        self._android_avd_refresh(silent=True)
        if error:
            text = f"Instalace / aktualizace SDK selhala:\n{error}"
        else:
            text = f"SDK operace dokončena.\n{result}"
        self._android_runtime_set_text("android_sdk_status", text)
        self.status.set(text.splitlines()[0])

    def _android_avd_refresh(self, silent: bool = False):
        try:
            avds = self.android_sdk_manager.list_avds()
            if hasattr(self, "android_avd_combo") and self.android_avd_combo.winfo_exists():
                self.android_avd_combo.configure(values=avds)
                current = self.android_avd_choice_var.get()
                if current in avds:
                    self.android_avd_choice_var.set(current)
                elif avds:
                    self.android_avd_choice_var.set(avds[0])
                else:
                    self.android_avd_choice_var.set("")
            if not silent:
                self.status.set(f"Nalezeno AVD: {len(avds)}")
            return avds
        except AndroidRuntimeError as exc:
            if hasattr(self, "android_avd_combo") and self.android_avd_combo.winfo_exists():
                self.android_avd_combo.configure(values=[])
                self.android_avd_choice_var.set("")
            if not silent:
                self._android_runtime_set_text("android_runtime_output", str(exc))
                self.status.set("Android Emulator není připraven.")
            return []

    def _android_avd_create(self):
        if not self._android_sdk_apply_root():
            return
        name = self.android_avd_name_var.get().strip()
        api = self.android_sdk_api_var.get().strip()
        profile = self.android_avd_profile_var.get().strip()
        image = self.android_sdk_image_var.get().strip()
        confirm = messagebox.askyesno(
            "Vytvořit virtuální Android zařízení",
            f"Vytvořit AVD {name}?\n\nAPI: {api}\nImage: {image}; x86_64\nProfil: {profile}\n\nVytvoření vyžaduje předem stažený system image.",
            parent=self.root,
        )
        if not confirm:
            return
        self._start_background_task(
            "Vytvoření Android AVD",
            lambda: self.android_sdk_manager.create_avd(name, api, image, profile),
            self._android_avd_created,
        )

    def _android_avd_created(self, result, error):
        self._android_avd_refresh(silent=True)
        text = f"Vytvoření AVD selhalo:\n{error}" if error else f"AVD VYTVOŘENO\n{result}"
        self._android_runtime_set_text("android_runtime_output", text)
        self.status.set(text.splitlines()[0])

    def _android_avd_start(self):
        if not self._android_sdk_apply_root():
            return
        name = self.android_avd_choice_var.get().strip()
        if not name:
            messagebox.showinfo("Android Emulator", "Nejdřív vytvoř nebo vyber AVD.", parent=self.root)
            return
        wipe = self.android_avd_wipe_data.get()
        warning = "\n\nPOZOR: volba Vymazat data odstraní data a nastavení tohoto virtuálního telefonu." if wipe else ""
        if not messagebox.askyesno(
            "Spustit Android Emulator",
            f"Spustit virtuální zařízení {name}?{warning}\n\nCold boot: {'ano' if self.android_avd_cold_boot.get() else 'ne'}",
            parent=self.root,
        ):
            return
        cold = self.android_avd_cold_boot.get()
        self._start_background_task(
            "Spuštění Android Emulatoru",
            lambda: self._android_start_and_wait(name, cold, wipe),
            self._android_emulator_started,
        )

    def _android_start_and_wait(self, name: str, cold: bool, wipe: bool):
        launch_message = self.android_sdk_manager.start_emulator(name, cold_boot=cold, wipe_data=wipe)
        serial = self.android_sdk_manager.wait_for_emulator(timeout=300)
        return f"{launch_message}\nEmulátor je spuštěn a Android nabootoval: {serial}"

    def _android_emulator_started(self, result, error):
        self._android_runtime_refresh_targets(silent=True)
        text = f"Spuštění emulátoru selhalo:\n{error}" if error else f"ANDROID EMULATOR PŘIPRAVEN\n{result}"
        self._android_runtime_set_text("android_runtime_output", text)
        self.status.set(text.splitlines()[0])

    def _android_avd_stop(self):
        if not self._android_sdk_apply_root():
            return
        target = self.android_runtime_target_var.get().strip().split("  [", 1)[0]
        if not target:
            messagebox.showinfo("Android Emulator", "Vyber běžící emulátor v seznamu ADB zařízení.", parent=self.root)
            return
        if not target.startswith("emulator-"):
            messagebox.showwarning("Android Emulator", "Vybrané zařízení není emulátor. Tato akce nevypíná fyzické telefony.", parent=self.root)
            return
        if not messagebox.askyesno("Vypnout virtuální zařízení", f"Odeslat emulátoru {target} příkaz k vypnutí?", parent=self.root):
            return
        self._start_background_task(
            "Vypnutí Android Emulatoru",
            lambda: self.android_sdk_manager.stop_emulator(target),
            self._android_runtime_simple_done,
        )

    def _android_acceleration_check(self):
        self._start_background_task(
            "Kontrola akcelerace Android Emulatoru",
            self.android_sdk_manager.acceleration_check,
            self._android_runtime_simple_done,
        )

    def _android_runtime_simple_done(self, result, error):
        text = f"Operace selhala:\n{error}" if error else str(result)
        self._android_runtime_set_text("android_runtime_output", text)
        self._android_runtime_refresh_targets(silent=True)
        self.status.set(text.splitlines()[0])

    def _android_runtime_refresh_targets(self, silent: bool = False):
        if not self._android_sdk_apply_root(show_errors=False):
            return []
        try:
            targets = self.android_sdk_manager.list_adb_targets()
            values = [f"{item.serial}  [{item.state}]" for item in targets]
            if hasattr(self, "android_runtime_target_combo") and self.android_runtime_target_combo.winfo_exists():
                self.android_runtime_target_combo.configure(values=values)
                current = self.android_runtime_target_var.get()
                if current in values:
                    self.android_runtime_target_var.set(current)
                elif values:
                    self.android_runtime_target_var.set(values[0])
                else:
                    self.android_runtime_target_var.set("")
            if not silent:
                self.status.set(f"ADB zařízení: {len(targets)}")
            return targets
        except AndroidRuntimeError as exc:
            if not silent:
                self._android_runtime_set_text("android_runtime_output", str(exc))
            return []

    def _android_runtime_target_serial(self, require_ready: bool = True) -> str | None:
        selected = self.android_runtime_target_var.get().strip()
        serial = selected.split("  [", 1)[0]
        if not serial:
            messagebox.showinfo("Android APK", "Vyber cílové Android zařízení.", parent=self.root)
            return None
        try:
            current = {item.serial: item for item in self.android_sdk_manager.list_adb_targets()}
        except AndroidRuntimeError as exc:
            messagebox.showerror("Android APK", str(exc), parent=self.root)
            return None
        target = current.get(serial)
        if not target or (require_ready and target.state != "device"):
            messagebox.showwarning("Android APK", "Zařízení není připojené a autorizované v ADB. Zkontroluj USB debugging a potvrď RSA dialog na telefonu.", parent=self.root)
            return None
        return serial

    def _android_runtime_pick_apk(self):
        path = filedialog.askopenfilename(
            title="Vybrat APK pro instalaci do Androidu",
            filetypes=(("Android APK", "*.apk"), ("Všechny soubory", "*.*")),
        )
        if path:
            self.android_runtime_apk_var.set(path)
            self._android_runtime_inspect_apk()

    def _android_runtime_inspect_apk(self):
        path = self.android_runtime_apk_var.get().strip()
        if not path:
            messagebox.showinfo("Android APK", "Vyber APK soubor.", parent=self.root)
            return
        self._start_background_task(
            "Kontrola APK",
            lambda: (self.android_runtime_apk_manager.inspect_apk(path),
                     self.android_runtime_apk_manager.read_apk_manifest(path)),
            self._android_runtime_apk_inspected,
        )

    def _android_runtime_apk_inspected(self, result, error):
        if error:
            self._android_runtime_set_text("android_runtime_output", f"Kontrola APK selhala:\n{error}")
            self.status.set("Kontrola APK selhala.")
            return
        inspection, manifest = result
        self.android_runtime_package_var.set(manifest.package)
        self._android_runtime_set_text(
            "android_runtime_output",
            f"APK JE ČITELNÉ\nSoubor: {Path(inspection.path).name}\nPackage: {manifest.package}\n"
            f"Split: {manifest.split or 'base / samostatný APK'}\nVelikost: {inspection.size:,} B\nSHA-256: {inspection.sha256}\n"
            "Poznámka: validní ZIP a manifest neznamenají, že je APK kompatibilní s konkrétním Androidem nebo emulátorem.",
        )
        self.status.set(f"APK zkontrolováno: {manifest.package}")

    def _android_runtime_check_compatibility(self):
        serial = self._android_runtime_target_serial()
        if not serial:
            return
        path = self.android_runtime_apk_var.get().strip()
        if not path:
            messagebox.showinfo("APK kompatibilita", "Vyber APK soubor.", parent=self.root)
            return
        if not self._android_sdk_apply_root():
            return
        self._start_background_task(
            "Kontrola kompatibility APK a podpisu",
            lambda: self.apk_compatibility_analyzer.analyze(serial, path),
            self._android_runtime_compatibility_done,
        )

    def _android_runtime_compatibility_done(self, report, error):
        text = f"APK PREFLIGHT SELHAL\n{error}" if error else report.to_text()
        self._android_runtime_set_text("android_runtime_output", text)
        self.status.set(text.splitlines()[0])

    def _android_runtime_smoke_test(self):
        serial = self._android_runtime_target_serial()
        package = self.android_runtime_package_var.get().strip()
        if not serial:
            return
        if not package:
            messagebox.showinfo("APK smoke test", "Nejdřív zkontroluj APK nebo zadej package ID již nainstalované aplikace.", parent=self.root)
            return
        if not messagebox.askyesno(
            "Spustit APK smoke test",
            f"Spustit aplikaci {package} na zařízení {serial} a po dobu 15 sekund sledovat nové logcat záznamy?\n\nTest aplikaci pouze spustí a čte logy. Nevymaže aplikaci ani logcat buffer.",
            parent=self.root,
        ):
            return
        self._start_background_task(
            "Android APK smoke test",
            lambda: self.android_app_smoke_tester.run(serial, package, duration_seconds=15),
            self._android_runtime_smoke_test_done,
        )

    def _android_runtime_smoke_test_done(self, report, error):
        text = f"APK SMOKE TEST SELHAL\n{error}" if error else report.to_text()
        self._android_runtime_set_text("android_runtime_output", text)
        self.status.set(text.splitlines()[0])

    def _android_runtime_pick_aab(self):
        path = filedialog.askopenfilename(
            title="Vybrat Android App Bundle",
            filetypes=(("Android App Bundle", "*.aab"), ("Všechny soubory", "*.*")),
        )
        if path:
            self.android_runtime_aab_var.set(path)

    def _android_runtime_pick_bundletool(self):
        path = filedialog.askopenfilename(
            title="Vybrat bundletool-all.jar",
            filetypes=(("Java JAR", "*.jar"), ("Všechny soubory", "*.*")),
        )
        if path:
            self.android_runtime_bundletool_var.set(path)
            self.bundletool_jar_path = path
            self.settings_store.save({"bundletool_jar": path})

    def _android_runtime_build_install_aab(self):
        serial = self._android_runtime_target_serial()
        if not serial:
            return
        aab = self.android_runtime_aab_var.get().strip()
        jar = self.android_runtime_bundletool_var.get().strip()
        if not aab or not jar:
            messagebox.showinfo("Android App Bundle", "Vyber AAB soubor i bundletool-all.jar.", parent=self.root)
            return
        if not self._android_sdk_apply_root():
            return
        source = Path(aab).expanduser()
        if not source.is_file():
            messagebox.showerror("Android App Bundle", "AAB soubor neexistuje.", parent=self.root)
            return
        safe_serial = re.sub(r"[^A-Za-z0-9._-]", "_", serial)
        default_output = source.with_name(f"{source.stem}-{safe_serial}.apks")
        output = filedialog.asksaveasfilename(
            title="Uložit cílený APK set",
            initialdir=str(default_output.parent),
            initialfile=default_output.name,
            defaultextension=".apks",
            filetypes=(("Android APK set", "*.apks"),),
        )
        if not output:
            return
        overwrite = Path(output).exists()
        if overwrite and not messagebox.askyesno(
            "Přepsat APK set", f"Soubor už existuje:\n{output}\n\nPřepsat jej?", parent=self.root
        ):
            return
        if not messagebox.askyesno(
            "Vytvořit a nainstalovat APK set",
            f"Cílové zařízení: {serial}\nAAB: {source.name}\nVýstup: {Path(output).name}\n\nBez předaného produkčního keystore bundletool použije debug podpis. Takový APK set je vhodný pro testování; nemusí aktualizovat již nainstalovanou verzi podepsanou jiným klíčem. ACID FLASH nic automaticky neodinstaluje a nemaže data. Pokračovat?",
            parent=self.root,
        ):
            return
        self.app_bundle_manager.java_path = self.java_path or None
        self.app_bundle_manager.adb_path = self.android_sdk_manager.status().adb_path or self.service.adb
        self.android_runtime_apk_manager.adb_path = self.android_sdk_manager.status().adb_path or self.service.adb
        def build_and_install():
            apk_set = self.app_bundle_manager.build_for_device(
                serial, aab, output, jar, overwrite=overwrite,
            )
            install_result = self.android_runtime_apk_manager.install_apks_archive(
                serial, apk_set, jar, java_path=self.java_path or None,
            )
            return f"APK set vytvořen: {apk_set}\n\n{install_result}"
        self._start_background_task(
            "Vytvoření cíleného APK setu a instalace",
            build_and_install,
            self._android_runtime_simple_done,
        )

    def _android_runtime_install_apk(self):
        serial = self._android_runtime_target_serial()
        if not serial:
            return
        path = self.android_runtime_apk_var.get().strip()
        if not path:
            messagebox.showinfo("Android APK", "Vyber APK soubor.", parent=self.root)
            return
        try:
            inspection = self.android_runtime_apk_manager.inspect_apk(path)
            manifest = self.android_runtime_apk_manager.read_apk_manifest(path)
        except APKManagerError as exc:
            messagebox.showerror("Android APK", str(exc), parent=self.root)
            return
        if manifest.split:
            messagebox.showwarning("Android APK", "Vybraný soubor je split APK, nikoli samostatný base APK. Použij instalaci split APK sady v APK Manageru.", parent=self.root)
            return
        if not messagebox.askyesno(
            "Potvrdit instalaci APK",
            f"Nainstalovat / aktualizovat APK?\n\nZařízení: {serial}\nPackage: {manifest.package}\nSoubor: {Path(path).name}\nVelikost: {inspection.size:,} B\n\nAndroid může při nekompatibilním podpisu, ABI nebo SDK instalaci odmítnout.",
            parent=self.root,
        ):
            return
        allow_test = self.android_runtime_allow_test_var.get()
        android_cli_requested = self.android_runtime_use_cli_var.get() and not allow_test
        android_cli_available = bool(self.android_sdk_manager.discover_tools()["android_cli"])
        use_android_cli = android_cli_requested and android_cli_available
        fallback_reason = (
            "Testovací APK používá ADB kvůli přepínači -t." if allow_test
            else "Android CLI nebylo nalezeno; byla použita ADB instalace."
            if android_cli_requested and not android_cli_available else None
        )
        self._start_background_task(
            "Instalace APK do Androidu",
            lambda: (
                self.android_sdk_manager.install_apk_with_android_cli(
                    serial, path, replace=True, delta_install=True
                ) if use_android_cli else
                self.android_runtime_apk_manager.install_apk(serial, path, allow_test=allow_test)
            ),
            lambda result, error: self._android_runtime_apk_install_done(
                serial, manifest.package, result, error,
                method="Android CLI (delta install)" if use_android_cli else "ADB",
                fallback_reason=fallback_reason,
            ),
        )

    def _android_runtime_apk_install_done(
        self, serial: str, package: str, result, error,
        method: str = "ADB", fallback_reason: str | None = None,
    ):
        if error:
            text = f"INSTALACE APK SELHALA\nZařízení: {serial}\nPackage: {package}\n{error}"
        else:
            self.android_runtime_package_var.set(package)
            fallback = f"\nPoznámka: {fallback_reason}" if fallback_reason else ""
            text = (
                f"INSTALACE APK DOKONČENA\nZařízení: {serial}\nPackage: {package}\n"
                f"Metoda: {method}\n{result}{fallback}\n\n"
                "Aplikaci můžeš spustit tlačítkem Spustit aplikaci."
            )
        self._android_runtime_set_text("android_runtime_output", text)
        self.status.set(text.splitlines()[0])

    def _android_runtime_launch_apk(self):
        serial = self._android_runtime_target_serial()
        package = self.android_runtime_package_var.get().strip()
        if not serial:
            return
        if not package:
            messagebox.showinfo("Android APK", "Nejdřív zkontroluj APK nebo zadej package ID již nainstalované aplikace.", parent=self.root)
            return
        self._start_background_task(
            "Spuštění Android aplikace",
            lambda: self.android_runtime_apk_manager.launch_app(serial, package),
            self._android_runtime_simple_done,
        )

    def _firmware_manager_page(self):
        self.clear_content()
        self._section_heading(
            "Firmware Manager",
            "Lokální katalog firmware: vyhledá ZIP / 7Z / TAR / IMG / payload.bin, vypočítá SHA-256 a umožní otevřít soubor v příslušném analyzátoru. Soubory nepřesouvá ani nemění.",
        )
        source = self._card(self.content, "1. Zdrojová složka", "Vyber složku, ve které má ACID FLASH vyhledat firmware soubory.")
        source.pack(fill="x", pady=(0, 10))
        row = tk.Frame(source, bg=PANEL)
        row.pack(fill="x", padx=14, pady=14)
        self.firmware_folder_var = tk.StringVar()
        tk.Entry(row, textvariable=self.firmware_folder_var, bg=PANEL2, fg=TEXT,
                 insertbackground=TEXT, relief="flat", font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 8))
        self._button(row, "Vybrat složku", self.pick_firmware_folder).pack(side="left")
        self._button(row, "Prohledat", self.scan_firmware_folder, True).pack(side="left", padx=(8, 0))

        catalog = self._card(self.content, "2. Katalog firmware", "SHA-256 je počítán po blocích. Katalog je lokální a nic automaticky nestahuje z neznámých zdrojů.")
        catalog.pack(fill="both", expand=True, pady=(0, 10))
        columns = ("name", "type", "size", "sha", "path")
        self.firmware_tree = ttk.Treeview(catalog, columns=columns, show="headings", height=10)
        for col, title, width in (("name", "SOUBOR", 170), ("type", "TYP", 175), ("size", "VELIKOST", 100),
                                  ("sha", "SHA-256", 150), ("path", "CESTA", 250)):
            self.firmware_tree.heading(col, text=title)
            self.firmware_tree.column(col, width=width, anchor="w")
        self.firmware_tree.pack(fill="both", expand=True, padx=14, pady=12)
        self.firmware_tree.bind("<Double-1>", lambda _event: self.inspect_selected_firmware())
        actions = tk.Frame(catalog, bg=PANEL)
        actions.pack(fill="x", padx=14, pady=(0, 12))
        self._button(actions, "Otevřít v analyzátoru", self.inspect_selected_firmware, True).pack(side="left")
        self._button(actions, "Exportovat katalog CSV", self.export_firmware_catalog).pack(side="left", padx=8)
        self.firmware_status = tk.StringVar(value="Zatím nebyl vytvořen žádný katalog.")
        tk.Label(catalog, textvariable=self.firmware_status, bg=PANEL, fg=MUTED,
                 font=("Segoe UI", 9)).pack(anchor="w", padx=14, pady=(0, 12))

    def pick_firmware_folder(self):
        folder = filedialog.askdirectory(title="Vybrat složku s firmware")
        if folder:
            self.firmware_folder_var.set(folder)

    def scan_firmware_folder(self):
        folder = self.firmware_folder_var.get().strip()
        if not folder:
            messagebox.showinfo("Firmware Manager", "Nejdřív vyber zdrojovou složku.")
            return
        self._start_background_task(
            "Skenování firmware katalogu",
            lambda: self.firmware_library.scan(folder),
            self._firmware_scan_done,
        )

    def _firmware_scan_done(self, result, error):
        if error:
            self.firmware_status.set(f"Skenování selhalo: {error}")
            self.status.set("Firmware katalog se nepodařilo načíst.")
            return
        records, skipped = result
        self.firmware_records = records
        if hasattr(self, "firmware_tree") and self.firmware_tree.winfo_exists():
            self.firmware_tree.delete(*self.firmware_tree.get_children())
            for index, record in enumerate(records):
                self.firmware_tree.insert("", "end", iid=str(index), values=(
                    record.name, record.file_type, self._human_bytes(record.size),
                    record.sha256[:20] + "…", record.path,
                ))
        self.firmware_status.set(f"Nalezeno {len(records)} souborů firmware; přeskočeno kvůli chybě přístupu: {skipped}.")
        self.status.set(f"Firmware katalog: {len(records)} souborů.")

    def _selected_firmware_record(self) -> FirmwareRecord | None:
        if not hasattr(self, "firmware_tree") or not self.firmware_tree.winfo_exists():
            return None
        selection = self.firmware_tree.selection()
        if not selection:
            return None
        try:
            return self.firmware_records[int(selection[0])]
        except (ValueError, IndexError):
            return None

    def inspect_selected_firmware(self):
        record = self._selected_firmware_record()
        if not record:
            messagebox.showinfo("Firmware Manager", "Vyber soubor z katalogu.")
            return
        path = Path(record.path)
        name = path.name.casefold()
        suffix = path.suffix.casefold()
        if name == "payload.bin":
            self.payload_path.set(str(path))
            self.select_section("Payload Dumper")
            self.inspect_payload()
        elif suffix == ".img":
            self.img_analysis_path.set(str(path))
            self.select_section("Oddíly IMG")
            self.inspect_img()
        elif suffix in (".zip", ".7z", ".tar", ".tgz") or name.endswith(".tar.gz"):
            self.rom_path.set(str(path))
            self.select_section("Flash ROM")
            self.inspect_rom()
        else:
            messagebox.showinfo("Firmware Manager", "Pro tento soubor není dostupný přímý analyzátor.")

    def export_firmware_catalog(self):
        if not self.firmware_records:
            messagebox.showinfo("Firmware Manager", "Nejdřív vytvoř katalog.")
            return
        target = filedialog.asksaveasfilename(
            title="Exportovat firmware katalog", defaultextension=".csv",
            filetypes=[("CSV katalog", "*.csv")], initialfile="acid-firmware-catalog.csv",
        )
        if not target:
            return
        try:
            saved = self.firmware_library.export_csv(self.firmware_records, target)
            self.firmware_status.set(f"Katalog exportován: {saved}")
            self.status.set("Firmware katalog exportován do CSV.")
        except (OSError, FirmwareLibraryError) as exc:
            messagebox.showerror("Firmware Manager", str(exc))

    def _ios_device_diagnostics_page(self):
        self.clear_content()
        self._section_heading(
            "iOS Diagnostika a servis",
            "Diagnostika, párování, správa aplikací, Developer Mode, Developer Disk Image a ovládání zařízení přes libimobiledevice.",
        )
        diag_tools = self.ios_device_diagnostics.available_tools()
        service_tools = self.ios_service_tools.available_tools()
        tools = {**diag_tools, **service_tools}
        status = " | ".join(f"{name}: {'OK' if present else 'nenalezeno'}" for name, present in tools.items())
        card = self._card(self.content, "Dostupnost nástrojů", status)
        card.pack(fill="x", pady=(0, 12))

        target = self._card(self.content, "Připojený iPhone / iPad", "Vyber konkrétní UDID. Při prvním připojení odemkni zařízení a potvrď dialog Důvěřovat tomuto počítači.")
        target.pack(fill="x", pady=(0, 12))
        trow = tk.Frame(target, bg=PANEL)
        trow.pack(fill="x", padx=14, pady=14)
        self.ios_diag_target = tk.StringVar()
        self.ios_diag_combo = ttk.Combobox(trow, textvariable=self.ios_diag_target, state="readonly", width=38)
        self.ios_diag_combo.pack(side="left", padx=(0, 8))
        self._button(trow, "Obnovit zařízení", self._refresh_ios_diag_devices).pack(side="left")
        self._button(trow, "Načíst informace", self._inspect_selected_ios_device, True).pack(side="left", padx=8)
        self._button(trow, "Recovery / DFU detekce", self._inspect_ios_recovery).pack(side="left")

        pairing = self._card(self.content, "Důvěra a párování počítače", "Pair/validate/unpair přes Lockdown. Pair vyžaduje potvrzení na iPhonu; unpair odstraní párovací vztah tohoto počítače.")
        pairing.pack(fill="x", pady=(0, 12))
        prow = tk.Frame(pairing, bg=PANEL)
        prow.pack(fill="x", padx=14, pady=12)
        self._button(prow, "Ověřit párování", lambda: self._ios_pairing_action("validate")).pack(side="left")
        self._button(prow, "Spárovat / požádat o důvěru", lambda: self._ios_pairing_action("pair"), True).pack(side="left", padx=8)
        self._button(prow, "Zrušit párování", lambda: self._ios_pairing_action("unpair")).pack(side="left")

        apps = self._card(self.content, "Správce iOS aplikací", "Seznam uživatelských, systémových nebo všech balíčků. Instalace IPA stále podléhá podpisu, provisioning profilu a kompatibilitě iOS.")
        apps.pack(fill="x", pady=(0, 12))
        arow = tk.Frame(apps, bg=PANEL)
        arow.pack(fill="x", padx=14, pady=(12, 6))
        self.ios_app_scope = tk.StringVar(value="all")
        ttk.Combobox(arow, textvariable=self.ios_app_scope, values=("all", "user", "system"), state="readonly", width=12).pack(side="left")
        self._button(arow, "Načíst aplikace", self._ios_list_apps, True).pack(side="left", padx=8)
        self._button(arow, "Instalovat IPA…", self._ios_install_ipa).pack(side="left")
        urow = tk.Frame(apps, bg=PANEL)
        urow.pack(fill="x", padx=14, pady=(4, 12))
        self.ios_bundle_id = tk.StringVar()
        ttk.Entry(urow, textvariable=self.ios_bundle_id, width=48).pack(side="left", ipady=7)
        self._button(urow, "Odinstalovat Bundle ID", self._ios_uninstall_app).pack(side="left", padx=8)

        control = self._card(self.content, "Ovládání zařízení", "Restart, spánek, vypnutí a přechod do standardního Recovery režimu. Každá akce cílí na vybrané UDID.")
        control.pack(fill="x", pady=(0, 12))
        crow = tk.Frame(control, bg=PANEL)
        crow.pack(fill="x", padx=14, pady=12)
        for label, action in (("Restartovat", "restart"), ("Uspat", "sleep"), ("Vypnout", "shutdown")):
            self._button(crow, label, lambda a=action: self._ios_device_action(a)).pack(side="left", padx=(0, 8))
        self._button(crow, "Přejít do Recovery", self._ios_enter_recovery, True).pack(side="left")
        srow = tk.Frame(control, bg=PANEL)
        srow.pack(fill="x", padx=14, pady=(0, 12))
        self._button(srow, "Screenshot TIFF…", self._ios_capture_screenshot).pack(side="left")
        self._button(srow, "Plná diagnostika", self._ios_full_diagnostics).pack(side="left", padx=8)

        restore = self._card(
            self.content, "iOS – úplná obnova / vymazání dat",
            "Používá oficiální open-source idevicerestore s lokálním IPSW. Vyžaduje zařízení v běžném režimu a potvrzené UDID. Apple stále ověřuje podpis firmware; Activation Lock zůstává aktivní.",
        )
        restore.pack(fill="x", pady=(0, 12))
        restore_row = tk.Frame(restore, bg=PANEL)
        restore_row.pack(fill="x", padx=14, pady=12)
        self.ios_restore_ipsw = tk.StringVar()
        ttk.Entry(restore_row, textvariable=self.ios_restore_ipsw).pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
        self._button(restore_row, "Vybrat IPSW…", self._ios_restore_choose_ipsw).pack(side="left", padx=(0, 8))
        self._button(restore_row, "ERASE & RESTORE iOS", self._ios_erase_restore, True).pack(side="left")

        readiness = self._card(self.content, "iOS Recovery Readiness", "Read-only kontrola lokálního IPSW, BuildManifest, DeviceClass a dostupnosti idevicerestore. Neověřuje živý Apple signing ani Activation Lock.")
        readiness.pack(fill="x", pady=(0, 12))
        rrow = tk.Frame(readiness, bg=PANEL)
        rrow.pack(fill="x", padx=14, pady=12)
        self.ios_readiness_ipsw = tk.StringVar()
        self.ios_readiness_product = tk.StringVar()
        ttk.Entry(rrow, textvariable=self.ios_readiness_ipsw).pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
        self._button(rrow, "Vybrat IPSW", self._ios_readiness_choose).pack(side="left", padx=(0, 8))
        ttk.Entry(rrow, textvariable=self.ios_readiness_product, width=18).pack(side="left", padx=(0, 8))
        self._button(rrow, "Prověřit kompatibilitu", self._ios_readiness_inspect, True).pack(side="left")
        self.ios_readiness_output = tk.Text(readiness, bg=PANEL2, fg=TEXT, height=5, wrap="word", relief="flat")
        self.ios_readiness_output.pack(fill="x", padx=14, pady=(0, 12))
        self.ios_readiness_output.insert("1.0", "Vyber lokální IPSW a zadej ProductType, například iPad5,3.")
        self.ios_readiness_output.configure(state="disabled")

        devmode = self._card(self.content, "Developer Mode (iOS 16+)", "Zobrazení a oficiální aktivace vývojářského režimu. iOS může vyžadovat kód, potvrzení na zařízení a restart.")
        devmode.pack(fill="x", pady=(0, 12))
        drow = tk.Frame(devmode, bg=PANEL)
        drow.pack(fill="x", padx=14, pady=12)
        for label, action in (("Stav", "list"), ("Zobrazit nabídku", "reveal"), ("Enable", "enable"), ("Arm", "arm"), ("Confirm", "confirm")):
            self._button(drow, label, lambda a=action: self._ios_developer_mode_action(a)).pack(side="left", padx=(0, 8))

        image = self._card(self.content, "Developer Disk Image", "Zobraz, připoj nebo odpoj oficiální Developer Disk Image. Na iOS 17+ se obvykle vybírá složka s DMG, BuildManifest.plist a Firmware.")
        image.pack(fill="x", pady=(0, 12))
        irow = tk.Frame(image, bg=PANEL)
        irow.pack(fill="x", padx=14, pady=12)
        self.ios_developer_image_path = tk.StringVar()
        ttk.Entry(irow, textvariable=self.ios_developer_image_path).pack(side="left", fill="x", expand=True, ipady=7)
        self._button(irow, "Vybrat…", self._choose_ios_developer_image).pack(side="left", padx=8)
        self._button(irow, "Seznam", lambda: self._ios_developer_image_action("list")).pack(side="left")
        self._button(irow, "Připojit", lambda: self._ios_developer_image_action("mount"), True).pack(side="left", padx=8)
        self._button(irow, "Odpojit", lambda: self._ios_developer_image_action("unmount")).pack(side="left")
        self._button(irow, "Developer Mode status", lambda: self._ios_developer_image_action("devmodestatus")).pack(side="left", padx=8)

        logs = self._card(self.content, "Crash reporty a systémový log", "Export crash reportů z telefonu a časově omezený živý syslog. Logy mohou obsahovat osobní údaje, názvy účtů a identifikátory aplikací.")
        logs.pack(fill="x", pady=(0, 12))
        lrow = tk.Frame(logs, bg=PANEL)
        lrow.pack(fill="x", padx=14, pady=(12, 6))
        self.ios_crash_keep_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(lrow, text="Ponechat crash reporty v zařízení (kopírovat)", variable=self.ios_crash_keep_var).pack(side="left")
        self._button(lrow, "Exportovat crash reporty…", self._ios_export_crash_reports, True).pack(side="left", padx=8)
        frow = tk.Frame(logs, bg=PANEL)
        frow.pack(fill="x", padx=14, pady=(4, 12))
        self.ios_crash_filter = tk.StringVar()
        ttk.Entry(frow, textvariable=self.ios_crash_filter, width=28).pack(side="left", ipady=7)
        tk.Label(frow, text="volitelný filtr názvu", bg=PANEL, fg=MUTED).pack(side="left", padx=8)
        self._button(frow, "Nahrát syslog…", self._ios_capture_syslog).pack(side="left", padx=8)

        recovery = self._card(self.content, "Recovery / DFU diagnostika", "irecovery -q čte informace z iBoot/Recovery přes USB. ECID a IMEI se do reportu nepřenášejí.")
        recovery.pack(fill="x", pady=(0, 12))
        rrow = tk.Frame(recovery, bg=PANEL)
        rrow.pack(fill="x", padx=14, pady=12)
        self._button(rrow, "Detekovat Recovery / DFU", self._inspect_ios_recovery).pack(side="left")
        output = self._card(self.content, "Výstup a servisní log", "Výstupy příkazů se zobrazují celé, aby šlo diagnostikovat i chybové hlášky nástrojů.")
        output.pack(fill="both", expand=True)
        self.ios_diag_output = tk.Text(output, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                       relief="flat", font=("Consolas", 9), wrap="word", height=16)
        self.ios_diag_output.pack(fill="both", expand=True, padx=14, pady=12)
        self.ios_diag_output.insert("1.0", "Připoj iPhone/iPad, obnov seznam zařízení a vyber cílové UDID.")
        self.ios_diag_output.configure(state="disabled")
        self._button(output, "Uložit report", self._save_ios_diag_report).pack(anchor="e", padx=14, pady=(0, 12))
        self._refresh_ios_diag_devices()

    def _refresh_ios_diag_devices(self):
        if not hasattr(self, "ios_diag_combo") or not self.ios_diag_combo.winfo_exists():
            return
        try:
            devices = self.ios_device_diagnostics.list_devices()
        except IOSDeviceDiagnosticsError as exc:
            self.ios_diag_combo.configure(values=[])
            self.ios_diag_target.set("")
            self.ios_device_map = {}
            self._set_text(self.ios_diag_output, str(exc))
            return
        self.ios_device_map = {}
        values = []
        for index, device in enumerate(devices, start=1):
            label = f"iOS zařízení {index} | {device.udid[:8]}…"
            values.append(label)
            self.ios_device_map[label] = device.udid
        self.ios_diag_combo.configure(values=values)
        if values:
            self.ios_diag_combo.current(0)
        else:
            self.ios_diag_target.set("")
            self._set_text(self.ios_diag_output, "Nebyla nalezena žádná zařízení v běžném režimu. Zkus kontrolu Recovery/DFU.")
        self.status.set(f"iOS USB diagnostika: nalezeno {len(devices)} zařízení.")

    def _ios_restore_choose_ipsw(self):
        path = filedialog.askopenfilename(
            title="Vybrat Apple IPSW firmware",
            filetypes=[("iOS / iPadOS firmware", "*.ipsw"), ("Všechny soubory", "*.*")],
        )
        if path:
            self.ios_restore_ipsw.set(path)

    def _ios_erase_restore(self):
        udid = self._selected_ios_udid()
        if not udid:
            return
        ipsw = self.ios_restore_ipsw.get().strip()
        if not ipsw:
            messagebox.showinfo("iOS Restore", "Vyber lokální IPSW firmware.")
            return
        messagebox.showwarning(
            "Úplné smazání iOS zařízení",
            f"Operace smaže uživatelská data na zařízení {udid[:8]}… a znovu nainstaluje firmware.\n\n"
            "Apple musí firmware stále podepisovat. Activation Lock / Apple ID zůstane aktivní a může být vyžadováno po obnově.\n\n"
            "Pokračuj pouze u vlastního nebo výslovně autorizovaného zařízení po záloze dat.",
        )
        phrase = simpledialog.askstring("Potvrzení iOS erase restore", "Pro potvrzení napiš přesně: ERASE AND RESTORE IOS")
        if phrase is None:
            return
        self._start_background_task(
            "iOS úplná obnova a smazání",
            lambda: self.ios_service_tools.erase_restore(udid, ipsw, confirmation_phrase=phrase),
            self._ios_restore_done,
        )

    def _ios_restore_done(self, result, error):
        self._set_text(self.ios_diag_output, result if not error else f"iOS erase/restore selhal:\n{error}")
        self.status.set("iOS erase/restore dokončen." if not error else "iOS erase/restore selhal.")

    def _inspect_selected_ios_device(self):
        label = self.ios_diag_target.get().strip()
        udid = self.ios_device_map.get(label)
        if not udid:
            messagebox.showinfo("iOS Diagnostika", "Nejdřív připoj a vyber iPhone nebo iPad.")
            return
        self._start_background_task(
            "iOS informace o zařízení",
            lambda: self.ios_device_diagnostics.inspect_device(udid),
            lambda result, error: self._ios_diag_done("iOS DEVICE INFO", result, error),
        )

    def _inspect_ios_recovery(self):
        self._start_background_task(
            "iOS Recovery / DFU detekce",
            self.ios_device_diagnostics.inspect_recovery,
            lambda result, error: self._ios_diag_done("iOS RECOVERY / DFU", result, error),
        )

    def _ios_diag_done(self, title, result, error):
        if error:
            self._set_text(self.ios_diag_output, f"{title}\n{error}")
            self.status.set("iOS diagnostika selhala.")
            return
        lines = [f"ACID FLASH | {title}", "=" * 68]
        lines.extend(f"{key}: {value}" for key, value in result.items())
        self._set_text(self.ios_diag_output, "\n".join(lines))
        self.status.set("iOS diagnostický report načten.")

    def _selected_ios_udid(self):
        label = self.ios_diag_target.get().strip() if hasattr(self, "ios_diag_target") else ""
        udid = self.ios_device_map.get(label)
        if not udid:
            messagebox.showinfo("iOS servis", "Nejdřív obnov seznam a vyber připojený iPhone nebo iPad.")
            return None
        return udid

    def _ios_service_run(self, title, worker, confirm=None):
        udid = self._selected_ios_udid()
        if not udid:
            return
        if confirm and not messagebox.askyesno(title, confirm):
            return
        self._start_background_task(
            title, worker,
            lambda result, error: self._ios_service_done(title, result, error),
        )

    def _ios_service_done(self, title, result, error):
        if error:
            self._ios_diag_done(title, {"Chyba": str(error)}, None)
            self.status.set(f"iOS servisní operace selhala: {title}.")
            return
        self._ios_diag_done(title, {"Výsledek": str(result)}, None)
        self.status.set(f"iOS servisní operace dokončena: {title}.")

    def _ios_pairing_action(self, action):
        udid = self._selected_ios_udid()
        if not udid:
            return
        prompts = {
            "pair": "Počítač požádá iPhone/iPad o důvěru. Odemkni zařízení a potvrď dialog Důvěřovat tomuto počítači.",
            "unpair": "Opravdu odstranit párovací vztah tohoto počítače s vybraným zařízením? Další přístup bude vyžadovat nové potvrzení důvěry.",
        }
        confirm = prompts.get(action)
        self._ios_service_run(f"iOS Pairing: {action}", lambda: self.ios_service_tools.pairing(udid, action), confirm)

    def _ios_list_apps(self):
        udid = self._selected_ios_udid()
        if not udid:
            return
        scope = self.ios_app_scope.get().strip() or "all"
        self._ios_service_run("Seznam iOS aplikací", lambda: self.ios_service_tools.list_apps(udid, scope))

    def _ios_install_ipa(self):
        udid = self._selected_ios_udid()
        if not udid:
            return
        path = filedialog.askopenfilename(title="Vybrat IPA balíček", filetypes=[("iOS aplikace", "*.ipa"), ("Všechny soubory", "*.*")])
        if not path:
            return
        confirm = (f"Nainstalovat aplikaci z tohoto IPA?\n\n{path}\n\nInstalace závisí na podpisu, provisioning profilu, verzi iOS a oprávnění zařízení.")
        self._ios_service_run("Instalace iOS aplikace", lambda: self.ios_service_tools.install_ipa(udid, path), confirm)

    def _ios_uninstall_app(self):
        udid = self._selected_ios_udid()
        if not udid:
            return
        bundle_id = self.ios_bundle_id.get().strip()
        confirm = f"Odinstalovat aplikaci {bundle_id} z vybraného zařízení? Její lokální data mohou být odstraněna."
        self._ios_service_run("Odinstalace iOS aplikace", lambda: self.ios_service_tools.uninstall_app(udid, bundle_id), confirm)

    def _ios_device_action(self, action):
        udid = self._selected_ios_udid()
        if not udid:
            return
        prompts = {
            "restart": "Restartovat vybraný iPhone/iPad?",
            "sleep": "Uspat vybraný iPhone/iPad? USB spojení se může ukončit.",
            "shutdown": "Vypnout vybraný iPhone/iPad?",
        }
        self._ios_service_run(f"iOS {action}", lambda: self.ios_service_tools.device_action(udid, action), prompts[action])

    def _ios_enter_recovery(self):
        udid = self._selected_ios_udid()
        if not udid:
            return
        confirm = "Přepnout vybraný iPhone/iPad do standardního Recovery režimu? Zařízení se odpojí od běžného režimu. Nejde o DFU."
        self._ios_service_run("iOS Recovery", lambda: self.ios_service_tools.enter_recovery(udid), confirm)

    def _ios_capture_screenshot(self):
        udid = self._selected_ios_udid()
        if not udid:
            return
        path = filedialog.asksaveasfilename(title="Uložit iOS screenshot", defaultextension=".tiff", filetypes=[("TIFF obrázek", "*.tiff")])
        if not path:
            return
        overwrite = Path(path).exists()
        if overwrite and not messagebox.askyesno("Přepsat screenshot", f"Soubor už existuje:\n{path}\nPřepsat ho?"):
            return
        self._ios_service_run("iOS screenshot", lambda: self.ios_service_tools.screenshot(udid, path, overwrite))

    def _ios_full_diagnostics(self):
        udid = self._selected_ios_udid()
        if not udid:
            return
        self._ios_service_run(
            "iOS diagnostika zařízení",
            lambda: self.ios_service_tools._run("idevicediagnostics", ["-u", udid, "diagnostics", "All"], timeout=180),
        )

    def _ios_developer_mode_action(self, action):
        udid = self._selected_ios_udid()
        if not udid:
            return
        prompts = {
            "enable": "Požádat iOS o zapnutí Developer Mode? Zařízení může vyžadovat přístupový kód, potvrzení po restartu a fyzickou interakci.",
            "arm": "Spustit přípravu Developer Mode? iPhone/iPad se může restartovat.",
            "confirm": "Potvrdit Developer Mode po restartu? Pokud iOS vyžaduje potvrzení na zařízení, musí ho uživatel dokončit tam.",
        }
        self._ios_service_run(f"Developer Mode: {action}", lambda: self.ios_service_tools.developer_mode(udid, action), prompts.get(action))

    def _choose_ios_developer_image(self):
        path = filedialog.askopenfilename(
            title="Vybrat Developer Disk Image (.dmg)",
            filetypes=[("Developer Disk Image", "*.dmg"), ("Všechny soubory", "*.*")],
        )
        if path:
            self.ios_developer_image_path.set(path)
            return
        folder = filedialog.askdirectory(title="Nebo vybrat složku Developer Disk Image (iOS 17+)")
        if folder:
            self.ios_developer_image_path.set(folder)

    def _ios_developer_image_action(self, action):
        udid = self._selected_ios_udid()
        if not udid:
            return
        path = self.ios_developer_image_path.get().strip() or None
        prompts = {
            "mount": "Připojit vybraný Developer Disk Image? iOS ověří kompatibilitu obrazu a zařízení.",
            "unmount": "Odpojit Developer Disk Image z vybraného zařízení?",
        }
        self._ios_service_run(
            f"Developer Disk Image: {action}",
            lambda: self.ios_service_tools.developer_image(udid, action, path),
            prompts.get(action),
        )

    def _ios_export_crash_reports(self):
        udid = self._selected_ios_udid()
        if not udid:
            return
        folder = filedialog.askdirectory(title="Složka pro export iOS crash reportů")
        if not folder:
            return
        keep = bool(self.ios_crash_keep_var.get())
        if not keep and not messagebox.askyesno(
            "Přesunout crash reporty",
            "Crash reporty budou po úspěšném exportu odebrány ze zařízení. Pokračovat?",
        ):
            return
        filter_name = self.ios_crash_filter.get().strip() or None
        self._ios_service_run(
            "Export iOS crash reportů",
            lambda: self.ios_service_tools.export_crash_reports(
                udid, folder, keep_on_device=keep, extract=True, filter_name=filter_name
            ),
        )

    def _ios_list_processes(self):
        udid = self._selected_ios_udid()
        if not udid:
            return
        self._ios_service_run(
            "Seznam iOS procesů", lambda: self.ios_service_tools.list_processes(udid)
        )

    def _ios_capture_syslog(self):
        udid = self._selected_ios_udid()
        if not udid:
            return
        duration = simpledialog.askinteger(
            "iOS syslog", "Délka záznamu v sekundách (5–600):", initialvalue=30, minvalue=5, maxvalue=600,
            parent=self.root,
        )
        if duration is None:
            return
        path = filedialog.asksaveasfilename(
            title="Uložit iOS syslog", defaultextension=".log",
            filetypes=[("Log soubor", "*.log"), ("Text", "*.txt")],
        )
        if not path:
            return
        overwrite = Path(path).exists()
        if overwrite and not messagebox.askyesno("Přepsat syslog", f"Soubor už existuje:\n{path}\nPřepsat ho?"):
            return
        self._ios_service_run(
            "iOS syslog capture",
            lambda: self.ios_service_tools.capture_syslog(udid, path, duration, overwrite=overwrite),
        )

    def _save_ios_diag_report(self):
        if not hasattr(self, "ios_diag_output"):
            return
        content = self.ios_diag_output.get("1.0", "end-1c")
        path = filedialog.asksaveasfilename(title="Uložit iOS report", defaultextension=".txt",
                                            filetypes=[("Textový report", "*.txt")])
        if path:
            try:
                Path(path).write_text(content, encoding="utf-8")
                self.status.set(f"iOS report uložen: {path}")
            except OSError as exc:
                messagebox.showerror("iOS report", str(exc))

    def choose_ios_tools_folder(self):
        folder = filedialog.askdirectory(title="Vybrat složku libimobiledevice / libirecovery")
        if folder:
            self.ios_tools_dir_var.set(folder)
            self.ios_device_diagnostics.set_tool_directory(folder)
            self.ios_service_tools.set_tool_directory(folder)
            status = {**self.ios_device_diagnostics.available_tools(), **self.ios_service_tools.available_tools()}
            self.status.set("iOS Tools: " + ", ".join(f"{key}={'OK' if value else 'chybí'}" for key, value in status.items()))

    # ------------------------------------------------------------------
    # Licensed third-party servicing tools (provider-owned execution)
    # ------------------------------------------------------------------
    def _provider_catalog_page(self):
        self.clear_content()
        self._section_heading(
            "Servisní poskytovatelé",
            "Přehled profesionálních servisních programů a rychlé spuštění jejich lokální instalace. Každý poskytovatel sám ověřuje model, licenci, režim a podporu operace.",
        )

        selected = self.selected_device
        if selected:
            summary_parts = [
                f"USB: {selected.mode} / {selected.state}",
                f"Sériové číslo: {selected.serial}",
            ]
            if selected.details:
                summary_parts.append(selected.details)
            summary_text = "  |  ".join(summary_parts)
        else:
            summary_text = "Není vybrané zařízení. Katalog lze procházet i bez telefonu; dostupnost konkrétního servisu ověřuje aplikace poskytovatele."
        device_card = self._card(self.content, "Aktuálně vybrané zařízení", summary_text)
        device_card.pack(fill="x", pady=(0, 10))

        search_row = tk.Frame(self.content, bg=BG)
        search_row.pack(fill="x", pady=(0, 10))
        tk.Label(search_row, text="Hledat nástroj nebo režim", bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(side="left", padx=(2, 8))
        search_entry = tk.Entry(search_row, textvariable=self.provider_search_var, bg=PANEL2, fg=TEXT,
                                insertbackground=TEXT, relief="flat", font=("Segoe UI", 10))
        search_entry.pack(side="left", fill="x", expand=True, ipady=7)
        self._button(search_row, "Filtrovat", self._provider_refresh_cards, True).pack(side="left", padx=8)
        self._button(search_row, "Vymazat", lambda: (self.provider_search_var.set(""), self._provider_refresh_cards())).pack(side="left")

        self.provider_cards_host = tk.Frame(self.content, bg=BG)
        self.provider_cards_host.pack(fill="both", expand=True)
        self._provider_refresh_cards()

        note = self._card(
            self.content,
            "Jak funguje integrace",
            "ACID FLASH zatím nemá veřejně doložené API/SDK těchto poskytovatelů. Proto bezpečně spouští jejich vlastní EXE bez vymyšlených CLI parametrů a nepředstírá, že jejich serverové operace umí volat přímo. Licenci, přesnou kompatibilitu a oprávnění ověřuje vždy program poskytovatele.",
        )
        note.pack(fill="x", pady=(10, 0))

    def _provider_refresh_cards(self):
        if not hasattr(self, "provider_cards_host") or not self.provider_cards_host.winfo_exists():
            return
        for child in self.provider_cards_host.winfo_children():
            child.destroy()
        providers = self.provider_catalog.list_providers(self.provider_search_var.get())
        if not providers:
            tk.Label(self.provider_cards_host, text="Žádný poskytovatel neodpovídá hledání.",
                     bg=BG, fg=MUTED, font=("Segoe UI", 10)).pack(anchor="w", padx=8, pady=12)
            return
        for provider in providers:
            card = self._card(
                self.provider_cards_host,
                f"{provider.name}  ·  {provider.product}",
                f"{provider.summary}  |  Poslední veřejný update v katalogu: {provider.release_label} ({provider.release_date}).",
            )
            card.pack(fill="x", pady=(0, 10))
            body = tk.Frame(card, bg=PANEL)
            body.pack(fill="x", padx=14, pady=(0, 12))
            tk.Label(body, text="Typy funkcí: " + " • ".join(provider.capabilities),
                     bg=PANEL, fg=TEXT, font=("Segoe UI", 9), wraplength=1040, justify="left").pack(anchor="w", pady=(0, 4))
            tk.Label(body, text="Režimy / rozhraní: " + ", ".join(provider.modes),
                     bg=PANEL, fg=ACCENT2, font=("Segoe UI", 8), wraplength=1040, justify="left").pack(anchor="w", pady=(0, 4))
            tk.Label(body, text="Požadavky: " + "; ".join(provider.prerequisites),
                     bg=PANEL, fg=MUTED, font=("Segoe UI", 8), wraplength=1040, justify="left").pack(anchor="w", pady=(0, 6))
            tk.Label(body, text=provider.source_note, bg=PANEL, fg=MUTED,
                     font=("Segoe UI", 8, "italic"), wraplength=1040, justify="left").pack(anchor="w", pady=(0, 7))
            path_row = tk.Frame(body, bg=PANEL)
            path_row.pack(fill="x")
            tk.Label(path_row, text="Cesta k programu", bg=PANEL, fg=TEXT,
                     font=("Segoe UI", 8), width=15, anchor="w").pack(side="left")
            entry = tk.Entry(path_row, textvariable=self.provider_path_vars[provider.provider_id],
                             bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat")
            entry.pack(side="left", fill="x", expand=True, ipady=6, padx=5)
            self._button(path_row, "Vybrat EXE", lambda pid=provider.provider_id: self._provider_choose_executable(pid)).pack(side="left", padx=3)
            self._button(path_row, "Spustit", lambda pid=provider.provider_id: self._provider_launch(pid), True).pack(side="left", padx=3)
            self._button(path_row, "Oficiální update", lambda url=provider.source_url: webbrowser.open(url)).pack(side="left", padx=3)

    def _provider_choose_executable(self, provider_id: str):
        provider = self.provider_catalog.get(provider_id)
        path = filedialog.askopenfilename(
            parent=self.root,
            title=f"Vybrat {provider.name}",
            filetypes=[("Windows aplikace", "*.exe"), ("Všechny soubory", "*.*")],
        )
        if not path:
            return
        try:
            executable = self.provider_catalog.validate_executable(path)
        except ProviderCatalogError as exc:
            messagebox.showerror(provider.name, str(exc), parent=self.root)
            return
        self.provider_path_vars[provider_id].set(str(executable))
        self.settings_store.save({f"provider_{provider_id}_path": str(executable)})
        self.status.set(f"Cesta k {provider.name} uložena.")

    def _provider_launch(self, provider_id: str):
        provider = self.provider_catalog.get(provider_id)
        path = self.provider_path_vars[provider_id].get().strip()
        if not path:
            self._provider_choose_executable(provider_id)
            path = self.provider_path_vars[provider_id].get().strip()
            if not path:
                return
        try:
            self.provider_catalog.launch(provider_id, path)
            self.status.set(f"Spuštěn externí program: {provider.name}. Operaci potvrď a proveď v jeho vlastním rozhraní.")
        except ProviderCatalogError as exc:
            messagebox.showerror(provider.name, str(exc), parent=self.root)

    # ------------------------------------------------------------------
    # Remote device operations: owner-controlled Google / Android Enterprise
    # ------------------------------------------------------------------
    def _remote_operations_page(self):
        self.clear_content()
        self._section_heading(
            "Vzdálené operace",
            "Vzdálené zamknutí, reset přístupového kódu a vymazání přes oficiální Google služby. FRP se řeší pouze přes vlastníka nebo oprávněnou správu zařízení.",
        )

        consumer = self._card(
            self.content,
            "1. Osobní zařízení – Google Find Hub",
            "Pro zařízení přihlášená k vlastnímu Google účtu. Vyžaduje přihlášení vlastníka, zapnutý Find Hub a připojení zařízení.",
        )
        consumer.pack(fill="x", pady=(0, 10))
        row = tk.Frame(consumer, bg=PANEL)
        row.pack(fill="x", padx=14, pady=12)
        self._button(row, "Otevřít Find Hub – najít / zamknout / vymazat", lambda: webbrowser.open(FIND_HUB_URL), True).pack(side="left")
        self._button(row, "Obnova Google účtu", lambda: webbrowser.open(GOOGLE_RECOVERY_URL)).pack(side="left", padx=8)
        tk.Label(
            consumer,
            text="Pozor: vzdálené vymazání přes Find Hub odstraní data, ale samo o sobě neodstraní FRP. Po resetu může telefon stále vyžadovat dříve synchronizovaný Google účet.",
            bg=PANEL, fg=ACCENT, font=("Segoe UI", 9, "bold"), wraplength=980, justify="left",
        ).pack(anchor="w", padx=16, pady=(0, 12))

        local = self._card(
            self.content,
            "2. Google účet na připojeném odemčeném telefonu",
            "ACID FLASH otevře nastavení účtů na vybraném ADB zařízení. Vlastník účtu musí jeho odebrání potvrdit přímo na telefonu.",
        )
        local.pack(fill="x", pady=(0, 10))
        local_row = tk.Frame(local, bg=PANEL)
        local_row.pack(fill="x", padx=14, pady=12)
        self._button(local_row, "Otevřít nastavení účtů v Androidu", self._remote_open_account_settings, True).pack(side="left")
        self._button(local_row, "Oficiální informace o FRP", lambda: webbrowser.open(GOOGLE_DEVICE_PROTECTION_URL)).pack(side="left", padx=8)
        tk.Label(
            local,
            text="Před běžným továrním resetem: vlastník zařízení otevře Nastavení → Hesla a účty / Účty → Google → Odebrat účet a potom spustí reset z Nastavení. Pokud je telefon už zablokovaný ověřením Google, použij obnovu účtu nebo podporu výrobce s dokladem o vlastnictví.",
            bg=PANEL, fg=MUTED, font=("Segoe UI", 9), wraplength=980, justify="left",
        ).pack(anchor="w", padx=16, pady=(0, 12))

        enterprise = self._card(
            self.content,
            "3. Android Enterprise – vzdálené servisní příkazy",
            "Pro zařízení předem zaregistrovaná do Android Management API a spravovaná oprávněným administrátorem. Není to metoda pro libovolný zamčený telefon.",
        )
        enterprise.pack(fill="both", expand=True, pady=(0, 10))
        key_row = tk.Frame(enterprise, bg=PANEL)
        key_row.pack(fill="x", padx=14, pady=(12, 6))
        tk.Label(key_row, text="Service account JSON", bg=PANEL, fg=TEXT, width=18, anchor="w").pack(side="left")
        tk.Entry(key_row, textvariable=self.remote_ops_key_path_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                 relief="flat").pack(side="left", fill="x", expand=True, padx=6, ipady=7)
        self._button(key_row, "Vybrat", self._remote_choose_service_account).pack(side="left")

        enterprise_row = tk.Frame(enterprise, bg=PANEL)
        enterprise_row.pack(fill="x", padx=14, pady=(0, 8))
        tk.Label(enterprise_row, text="Enterprise ID", bg=PANEL, fg=TEXT, width=18, anchor="w").pack(side="left")
        tk.Entry(enterprise_row, textvariable=self.remote_ops_enterprise_id_var, bg=PANEL2, fg=TEXT,
                 insertbackground=TEXT, relief="flat", width=42).pack(side="left", padx=6, ipady=7)
        self._button(enterprise_row, "Připojit a načíst zařízení", self._remote_connect_enterprise, True).pack(side="left", padx=6)
        self._button(enterprise_row, "Stav poslední operace", self._remote_refresh_operation).pack(side="left", padx=4)
        tk.Label(
            enterprise,
            text="Klíč servisního účtu zůstává v uvedeném souboru; do nastavení ACID FLASH se ukládá pouze jeho cesta. API vyžaduje zapnutý Android Management API, správně nakonfigurovanou Google Enterprise a administrátorská oprávnění.",
            bg=PANEL, fg=MUTED, font=("Segoe UI", 8), wraplength=980, justify="left",
        ).pack(anchor="w", padx=16, pady=(0, 8))

        table_wrap = tk.Frame(enterprise, bg=PANEL)
        table_wrap.pack(fill="both", expand=True, padx=14, pady=(0, 8))
        columns = ("model", "device_id", "mode", "ownership", "state")
        self.remote_ops_tree = ttk.Treeview(table_wrap, columns=columns, show="headings", height=7, selectmode="browse")
        headers = (("model", "Zařízení", 220), ("device_id", "Device ID", 180),
                   ("mode", "Management", 130), ("ownership", "Vlastnictví", 130), ("state", "Stav", 100))
        for col, title, width in headers:
            self.remote_ops_tree.heading(col, text=title)
            self.remote_ops_tree.column(col, width=width, anchor="w")
        self.remote_ops_tree.pack(side="left", fill="both", expand=True)
        scroll = ttk.Scrollbar(table_wrap, orient="vertical", command=self.remote_ops_tree.yview)
        scroll.pack(side="right", fill="y")
        self.remote_ops_tree.configure(yscrollcommand=scroll.set)

        action_row = tk.Frame(enterprise, bg=PANEL)
        action_row.pack(fill="x", padx=14, pady=(0, 6))
        self._button(action_row, "Zamknout", lambda: self._remote_enterprise_action("LOCK"), True).pack(side="left")
        self._button(action_row, "Reset přístupového kódu", lambda: self._remote_enterprise_action("RESET_PASSWORD")).pack(side="left", padx=6)
        self._button(action_row, "Restartovat", lambda: self._remote_enterprise_action("REBOOT")).pack(side="left")
        self._button(action_row, "Vymazat zařízení / profil", lambda: self._remote_enterprise_action("WIPE")).pack(side="left", padx=6)
        self._button(action_row, "Uvolnit firemní správu", lambda: self._remote_enterprise_action("RELINQUISH_OWNERSHIP")).pack(side="left")

        option_row = tk.Frame(enterprise, bg=PANEL)
        option_row.pack(fill="x", padx=14, pady=(0, 10))
        tk.Checkbutton(
            option_row, text="Ponechat FRP ochranu po WIPE", variable=self.remote_ops_preserve_frp_var,
            bg=PANEL, fg=TEXT, activebackground=PANEL, activeforeground=TEXT, selectcolor=PANEL2,
            font=("Segoe UI", 9),
        ).pack(side="left")
        tk.Label(
            option_row,
            text="Vypnutí této volby odstraní FRP reset data pouze při oficiálním WIPE firemního DEVICE_OWNER zařízení.",
            bg=PANEL, fg=ACCENT, font=("Segoe UI", 8), wraplength=660, justify="left",
        ).pack(side="left", padx=12)

        self.remote_ops_output = tk.Text(enterprise, height=5, bg=BG, fg=TEXT, insertbackground=TEXT,
                                         relief="flat", font=("Consolas", 8), wrap="word")
        self.remote_ops_output.pack(fill="x", padx=14, pady=(0, 12))
        self.remote_ops_output.insert(
            "1.0",
            "Připoj Google Enterprise účet a načti již zaregistrovaná zařízení.\n"
            "LOCK / RESET_PASSWORD / REBOOT vyžadují odpovídající správní režim. WIPE smaže celý firemní telefon nebo pouze pracovní profil podle režimu registrace.\n"
            "Clear FRP data je dostupné jen při plném firemním DEVICE_OWNER WIPE; není to obecný FRP bypass.\n",
        )

    def _remote_choose_service_account(self):
        path = filedialog.askopenfilename(
            parent=self.root, title="Vyber Google service account JSON",
            filetypes=(("Google service account", "*.json"), ("Všechny soubory", "*.*")),
        )
        if path:
            self.remote_ops_key_path_var.set(path)
            self._remote_save_settings()

    def _remote_save_settings(self):
        self.settings_store.save({
            "android_enterprise_id": self.remote_ops_enterprise_id_var.get().strip() or None,
            "android_service_account_file": self.remote_ops_key_path_var.get().strip() or None,
        })

    def _remote_connect_enterprise(self):
        enterprise_id = self.remote_ops_enterprise_id_var.get().strip()
        key_path = self.remote_ops_key_path_var.get().strip()
        if not enterprise_id or not key_path:
            messagebox.showinfo("Android Enterprise", "Vyplň Enterprise ID a vyber JSON servisního účtu.", parent=self.root)
            return
        self._remote_save_settings()
        try:
            client = AndroidManagementClient(enterprise_id, key_path)
            devices = client.list_devices()
        except RemoteOperationsError as exc:
            messagebox.showerror("Android Enterprise", str(exc), parent=self.root)
            return
        self.remote_ops_client = client
        self.remote_ops_devices = devices
        self.remote_ops_device_map = {}
        for item in self.remote_ops_tree.get_children():
            self.remote_ops_tree.delete(item)
        for device in devices:
            label = f"{device.display_name}"
            self.remote_ops_device_map[device.device_id] = device
            self.remote_ops_tree.insert("", "end", iid=device.device_id,
                                        values=(label, device.device_id, device.management_mode,
                                                device.ownership, device.state))
        self._remote_log(f"Připojeno k Enterprise {enterprise_id}. Načteno zařízení: {len(devices)}.")
        self.status.set(f"Android Enterprise: načteno {len(devices)} spravovaných zařízení.")

    def _remote_log(self, text: str):
        if self.remote_ops_output and self.remote_ops_output.winfo_exists():
            self.remote_ops_output.insert("end", text.rstrip() + "\n")
            self.remote_ops_output.see("end")

    def _remote_open_account_settings(self):
        device = self._selected_device_for(mode="ADB", require_ready=True)
        if not device:
            return
        try:
            result = open_android_account_settings(self.service.adb, device.serial)
            self._remote_log(f"{device.serial}: {result}")
            self.status.set("Otevřeno nastavení účtů. Odebrání Google účtu musí potvrdit vlastník na telefonu.")
        except RemoteOperationsError as exc:
            messagebox.showerror("Nastavení Google účtu", str(exc), parent=self.root)

    def _remote_selected_managed_device(self) -> ManagedAndroidDevice | None:
        if not self.remote_ops_client:
            messagebox.showinfo("Android Enterprise", "Nejprve připoj Android Enterprise.", parent=self.root)
            return None
        selection = self.remote_ops_tree.selection() if hasattr(self, "remote_ops_tree") else ()
        if not selection:
            messagebox.showinfo("Android Enterprise", "Vyber spravované zařízení v seznamu.", parent=self.root)
            return None
        return self.remote_ops_device_map.get(selection[0])

    def _remote_enterprise_action(self, action: str):
        device = self._remote_selected_managed_device()
        if not device or not self.remote_ops_client:
            return
        action_label = {
            "LOCK": "vzdálené zamknutí",
            "RESET_PASSWORD": "reset spravovaného přístupového kódu",
            "REBOOT": "vzdálený restart",
            "WIPE": "vymazání zařízení nebo pracovního profilu",
            "RELINQUISH_OWNERSHIP": "uvolnění firemní správy",
        }.get(action, action)
        password = None
        confirmation = None
        preserve_frp = bool(self.remote_ops_preserve_frp_var.get())
        if action == "RESET_PASSWORD":
            password = simpledialog.askstring(
                "Reset přístupového kódu", "Zadej nové heslo/PIN (min. 6 znaků):", show="*", parent=self.root,
            )
            if password is None:
                return
            confirm_password = simpledialog.askstring(
                "Potvrzení kódu", "Zadej nový kód ještě jednou:", show="*", parent=self.root,
            )
            if password != confirm_password:
                messagebox.showerror("Reset přístupového kódu", "Zadané kódy se neshodují.", parent=self.root)
                return
        if action in {"WIPE", "RELINQUISH_OWNERSHIP"}:
            detail = "" 
            if action == "WIPE":
                if device.ownership == "COMPANY_OWNED":
                    detail = ("Proběhne firemní tovární reset. FRP reset data se odstraní."
                              if not preserve_frp else "Proběhne firemní tovární reset; FRP reset data zůstanou zachována.")
                else:
                    detail = "Odebere se pouze spravovaný pracovní profil; osobní data a osobní Google účet zůstanou zachovány."
            else:
                detail = "Odstraní se pracovní profil a správa organizace; osobní profil bude zachován."
            typed = simpledialog.askstring(
                "Potvrzení destruktivní operace",
                f"{action_label}\n{device.display_name}\n{detail}\n\nZadej přesné Device ID pro potvrzení:\n{device.device_id}",
                parent=self.root,
            )
            if typed != device.device_id:
                self._remote_log(f"Zrušeno: {action_label} pro {device.device_id} nebylo potvrzeno.")
                return
            confirmation = typed
        else:
            if not messagebox.askyesno(
                "Potvrdit vzdálenou operaci",
                f"Provést {action_label} na {device.display_name} ({device.device_id})?",
                parent=self.root,
            ):
                return
        try:
            result = self.remote_ops_client.issue_command(
                device, action, new_password=password,
                preserve_frp_data=preserve_frp,
                confirmation_device_id=confirmation,
            )
            self.remote_ops_last_operation = result.operation_name
            self._remote_log(f"Odesláno: {action}. Operation: {result.operation_name}")
            self.status.set(f"Android Enterprise: příkaz {action} byl odeslán.")
            messagebox.showinfo(
                "Android Enterprise",
                f"Příkaz {action} byl odeslán Googlu.\n\nOperace: {result.operation_name}\n\nZařízení musí být online a příkaz musí potvrdit Android Device Policy.",
                parent=self.root,
            )
            password = None
        except RemoteOperationsError as exc:
            password = None
            messagebox.showerror("Android Enterprise", str(exc), parent=self.root)

    def _remote_refresh_operation(self):
        if not self.remote_ops_client or not self.remote_ops_last_operation:
            messagebox.showinfo("Android Enterprise", "Zatím nebyla odeslána žádná operace.", parent=self.root)
            return
        try:
            result = self.remote_ops_client.get_operation(self.remote_ops_last_operation)
            if result.get("done"):
                if result.get("error"):
                    detail = (result.get("error") or {}).get("message", "Neznámá chyba")
                    state = f"CHYBA: {detail}"
                else:
                    state = "DOKONČENO"
            else:
                state = "ČEKÁ NA POTVRZENÍ ZAŘÍZENÍ / PROVÁDÍ SE"
            self._remote_log(f"Stav operace {self.remote_ops_last_operation}: {state}")
            self.status.set(f"Android Enterprise: {state}")
            messagebox.showinfo("Stav vzdálené operace", state, parent=self.root)
        except RemoteOperationsError as exc:
            messagebox.showerror("Stav vzdálené operace", str(exc), parent=self.root)

    # ------------------------------------------------------------------
    # Android Settings shortcuts (public system intents only)
    # ------------------------------------------------------------------
    def _android_settings_shortcuts_page(self):
        self.clear_content()
        self._section_heading(
            "Skrytá nastavení Androidu",
            "Rychlé otevření systémových stránek nastavení přes standardní Android intent. Nejde o obcházení oprávnění; OEM může některé stránky skrývat nebo nepodporovat."
        )
        card = self._card(self.content, "Systémové nastavení", "Vyber autorizované ADB zařízení a známou systémovou akci. ACID FLASH používá pouze allowlist android.settings.* intentů, nikoli libovolné názvy aktivit.")
        card.pack(fill="x", pady=(10, 10))
        row = tk.Frame(card, bg=PANEL)
        row.pack(fill="x", padx=14, pady=10)
        tk.Label(row, text="Stránka", bg=PANEL, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 8))
        self.android_settings_shortcut_map = {
            f"{item.title}  ·  {item.description}": item.key
            for item in AndroidSettingsShortcuts.SHORTCUTS
        }
        self.android_settings_shortcut_var = tk.StringVar(value=next(iter(self.android_settings_shortcut_map)))
        self.android_settings_shortcut_combo = ttk.Combobox(
            row, textvariable=self.android_settings_shortcut_var, state="readonly", width=76,
            values=list(self.android_settings_shortcut_map.keys()),
        )
        self.android_settings_shortcut_combo.pack(side="left", fill="x", expand=True)
        self.android_settings_shortcut_combo.bind("<<ComboboxSelected>>", self._android_settings_shortcut_selection_changed)

        pkg_row = tk.Frame(card, bg=PANEL)
        pkg_row.pack(fill="x", padx=14, pady=(0, 10))
        tk.Label(pkg_row, text="ID balíčku (jen Detail aplikace / Oprávnění aplikace)", bg=PANEL, fg=MUTED, width=48, anchor="w").pack(side="left")
        self.android_settings_package_var = tk.StringVar()
        self.android_settings_package_entry = tk.Entry(pkg_row, textvariable=self.android_settings_package_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat")
        self.android_settings_package_entry.pack(side="left", fill="x", expand=True, ipady=7)
        buttons = tk.Frame(card, bg=PANEL)
        buttons.pack(fill="x", padx=14, pady=(0, 12))
        self._button(buttons, "Otevřít v telefonu", self._android_open_settings_shortcut, True).pack(side="left")
        self._button(buttons, "Obnovit zařízení", self.refresh_devices).pack(side="left", padx=8)
        self.android_settings_output = tk.Text(self.content, height=14, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat", font=("Consolas", 9), wrap="word")
        self.android_settings_output.pack(fill="both", expand=True, padx=4, pady=(0, 8))
        self.android_settings_output.insert("1.0", "Například Možnosti pro vývojáře, Usage Access, přístup k oznámením, optimalizace baterie, VPN, Wi-Fi nebo detail konkrétní aplikace.\n\nPokud OEM danou stránku neposkytuje, Android vrátí chybu Activity not found. ACID FLASH nebude zkoušet neveřejné activity třetích aplikací.")
        self._android_settings_shortcut_selection_changed()

    def _android_settings_shortcut_selection_changed(self, _event=None):
        if not hasattr(self, "android_settings_shortcut_var"):
            return
        label = self.android_settings_shortcut_var.get()
        key = self.android_settings_shortcut_map.get(label, "")
        item = AndroidSettingsShortcuts.BY_KEY.get(key)
        if not item or not hasattr(self, "android_settings_package_entry"):
            return
        self.android_settings_package_entry.configure(state="normal" if item.requires_package else "disabled")
        if not item.requires_package:
            self.android_settings_package_var.set("")

    def _android_open_settings_shortcut(self):
        device = self._selected_device_for(mode="ADB", require_ready=True)
        if not device:
            return
        label = self.android_settings_shortcut_var.get()
        key = self.android_settings_shortcut_map.get(label)
        if not key:
            messagebox.showerror("Skrytá nastavení", "Vyber platnou systémovou stránku.", parent=self.root)
            return
        package = self.android_settings_package_var.get().strip()
        self._start_background_task(
            "Otevření Android Settings",
            lambda: self.android_settings_shortcuts.open(device.serial, key, package),
            self._android_open_settings_shortcut_done,
        )

    def _android_open_settings_shortcut_done(self, result, error):
        output = f"CHYBA\n\n{error}" if error else str(result)
        self._set_text(self.android_settings_output, output)
        self.status.set("Android Settings: " + ("chyba" if error else "požadavek odeslán"))

    # ------------------------------------------------------------------
    # Bootloader unlock + Magisk rooting wizard
    # ------------------------------------------------------------------
    def _bootloader_root_page(self):
        self.clear_content()
        self._section_heading(
            "Bootloader & Root",
            "Průvodce OEM odemčením a Magisk rootem. Aplikace připraví kroky a ověří zařízení; fyzické potvrzení zůstává na telefonu.",
        )
        warning = self._card(self.content, "Důležitá informace", "Bootloader unlock obvykle provede tovární reset. Root obraz musí být získán ze stejného firmware a patchnut přímo na cílovém zařízení.")
        warning.pack(fill="x", pady=(0, 10))
        tk.Label(warning, text="Odemknutí může smazat všechna uživatelská data. Samsung, Xiaomi a další výrobci mohou vyžadovat vlastní oficiální postup, účet, čekací lhůtu nebo Download Mode.",
                 bg=PANEL, fg=ACCENT, font=("Segoe UI", 9, "bold"), wraplength=900, justify="left").pack(anchor="w", padx=16, pady=(8, 14))
        selected = self.selected_device
        matrix_text = "Není vybrané zařízení; přesný OEM profil nelze určit."
        if selected:
            try:
                facts = self.service.device_info(selected)
                maker = facts.get("Výrobce", "")
                model = facts.get("Model", "")
                codename = facts.get("Zařízení", "")
                profile = self.oem_unlock_matrix.find(maker, model, codename)
                matrix_text = (f"{maker} {model} / {codename} · {profile.status.value}\n"
                    f"Postup: {profile.method}. {profile.notes}\n"
                    "Neznámý model zůstává UNKNOWN; vlastní profil vyžaduje ověřený zdroj výrobce.")
            except Exception as exc:
                matrix_text = f"OEM profil nelze načíst: {exc}"
        matrix_card = self._card(self.content, "OEM Unlock Support Matrix", matrix_text)
        matrix_card.pack(fill="x", pady=(0, 10))

        notebook = ttk.Notebook(self.content)
        notebook.pack(fill="both", expand=True)
        self.bootloader_root_notebook = notebook
        unlock_tab = tk.Frame(notebook, bg=BG)
        root_tab = tk.Frame(notebook, bg=BG)
        xiaomi_tab = tk.Frame(notebook, bg=BG)
        module_tab = tk.Frame(notebook, bg=BG)
        notebook.add(unlock_tab, text="  BOOTLOADER UNLOCK  ")
        notebook.add(root_tab, text="  MAGISK ROOT  ")
        notebook.add(xiaomi_tab, text="  XIAOMI UNLOCK  ")
        notebook.add(module_tab, text="  MAGISK MODULES  ")

        card = self._card(unlock_tab, "1. Zařízení a kontrola podpory", "Vyber Android v běžném ADB režimu nebo již připojené Fastboot zařízení v horní liště.")
        card.pack(fill="x", pady=(10, 10))
        actions = tk.Frame(card, bg=PANEL)
        actions.pack(fill="x", padx=14, pady=12)
        self._button(actions, "Načíst stav", self._bootloader_inspect, True).pack(side="left")
        self._button(actions, "ADB → Bootloader", self._bootloader_reboot).pack(side="left", padx=8)
        self._button(actions, "Obnovit zařízení", self.refresh_devices).pack(side="left")

        method_card = self._card(unlock_tab, "2. OEM odemčení", "Standardní Fastboot flashing unlock je výchozí. Legacy OEM variantu používej pouze tehdy, když ji dokumentuje výrobce.")
        method_card.pack(fill="x", pady=(0, 10))
        method_row = tk.Frame(method_card, bg=PANEL)
        method_row.pack(fill="x", padx=14, pady=12)
        tk.Label(method_row, text="Metoda", bg=PANEL, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(side="left", padx=(0, 8))
        self.bootloader_method_var = tk.StringVar(value="Standard Fastboot (doporučeno)")
        ttk.Combobox(method_row, textvariable=self.bootloader_method_var, state="readonly", width=34,
                     values=["Standard Fastboot (doporučeno)", "Legacy fastboot oem unlock"]).pack(side="left")
        unlock_action_row = tk.Frame(method_card, bg=PANEL)
        unlock_action_row.pack(fill="x", padx=14, pady=(0, 12))
        self._button(unlock_action_row, "ODEMKNOUT BOOTLOADER", self._bootloader_unlock, True).pack(side="left")

        note = tk.Label(unlock_tab,
            text="Pixel / Motorola / řada dalších OEM: obvykle standardní Fastboot po povolení OEM unlocking. Xiaomi / Redmi / POCO: často Mi Unlock + svázaný účet a případná čekací lhůta. Samsung: nepoužívá standardní Fastboot unlock; postup závisí na modelu, regionu a Download Mode.",
            bg=BG, fg=MUTED, font=("Segoe UI", 9), wraplength=940, justify="left")
        note.pack(anchor="w", padx=8, pady=(0, 8))
        self.bootloader_output = tk.Text(unlock_tab, height=10, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                         relief="flat", font=("Consolas", 9), wrap="word")
        self.bootloader_output.pack(fill="both", expand=True, padx=4, pady=(0, 8))
        self.bootloader_output.insert("1.0", "Načti stav zařízení. V ADB režimu lze zobrazit OEM unlock podporu a build; ve Fastboot režimu lze ověřit product, unlocked a unlock ability.\n")

        root_card = self._card(root_tab, "Magisk – patch boot / init_boot", "Automatizované kroky na PC; samotný patch probíhá v oficiální aplikaci Magisk na telefonu.")
        root_card.pack(fill="x", pady=(10, 10))
        root_info = tk.Label(root_card,
            text="1. Načti informace o zařízení.  2. Vyber stock boot.img / init_boot.img / vendor_boot.img / recovery.img z přesného stejného buildu.  3. ACID FLASH jej přenese do telefonu.  4. V Magisku zvol Install → Select and Patch a File.  5. Vrať magisk_patched*.img do PC a flashni jej do ověřeného oddílu.",
            bg=PANEL, fg=MUTED, font=("Segoe UI", 9), wraplength=940, justify="left")
        root_info.pack(anchor="w", padx=16, pady=(8, 12))
        row = tk.Frame(root_card, bg=PANEL)
        row.pack(fill="x", padx=14, pady=(0, 10))
        self._button(row, "Kontrola zařízení", self._root_inspect, True).pack(side="left")
        self._button(row, "Oficiální Magisk releases", lambda: webbrowser.open("https://github.com/topjohnwu/Magisk/releases")).pack(side="left", padx=8)
        self._button(row, "ADB → Fastboot", self._root_reboot_fastboot).pack(side="left")

        self.root_stock_image_var = tk.StringVar()
        self.root_target_partition_var = tk.StringVar(value="boot")
        self.root_patched_remote_var = tk.StringVar(value="/sdcard/Download/magisk_patched.img")
        self.root_patched_local_var = tk.StringVar()
        path_row = tk.Frame(root_card, bg=PANEL)
        path_row.pack(fill="x", padx=14, pady=(0, 8))
        tk.Label(path_row, text="Stock image", bg=PANEL, fg=TEXT, width=12, anchor="w").pack(side="left")
        tk.Entry(path_row, textvariable=self.root_stock_image_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                 relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=6)
        self._button(path_row, "Vybrat", self._root_pick_stock_image).pack(side="left")
        partition_row = tk.Frame(root_card, bg=PANEL)
        partition_row.pack(fill="x", padx=14, pady=(0, 8))
        tk.Label(partition_row, text="Cílový oddíl", bg=PANEL, fg=TEXT, width=12, anchor="w").pack(side="left")
        self.root_partition_combo = ttk.Combobox(partition_row, textvariable=self.root_target_partition_var, state="readonly", width=18,
                     values=["boot", "init_boot", "vendor_boot", "recovery"])
        self.root_partition_combo.pack(side="left", padx=6)
        self._button(partition_row, "Zjistit oddíly ve Fastbootu", self._root_inspect_fastboot_partitions).pack(side="left", padx=6)
        self._button(partition_row, "Přenést stock image do telefonu", self._root_stage_stock_image, True).pack(side="left", padx=8)
        remote_row = tk.Frame(root_card, bg=PANEL)
        remote_row.pack(fill="x", padx=14, pady=(0, 8))
        tk.Label(remote_row, text="Patched cesta", bg=PANEL, fg=TEXT, width=12, anchor="w").pack(side="left")
        tk.Entry(remote_row, textvariable=self.root_patched_remote_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                 relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=6)
        self._button(remote_row, "Stáhnout patched image", self._root_pull_patched_image).pack(side="left")
        local_row = tk.Frame(root_card, bg=PANEL)
        local_row.pack(fill="x", padx=14, pady=(0, 12))
        tk.Label(local_row, text="Patched image", bg=PANEL, fg=TEXT, width=12, anchor="w").pack(side="left")
        tk.Entry(local_row, textvariable=self.root_patched_local_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                 relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=6)
        self._button(local_row, "Vybrat soubor", self._root_pick_patched_image).pack(side="left")
        self._button(local_row, "FLASH MAGISK IMAGE", self._root_flash_patched_image, True).pack(side="left", padx=(8, 0))
        magisk_row = tk.Frame(root_card, bg=PANEL)
        magisk_row.pack(fill="x", padx=14, pady=(0, 12))
        self.root_magisk_apk_var = tk.StringVar()
        tk.Label(magisk_row, text="Magisk APK", bg=PANEL, fg=TEXT, width=12, anchor="w").pack(side="left")
        tk.Entry(magisk_row, textvariable=self.root_magisk_apk_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                 relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=6)
        self._button(magisk_row, "Vybrat APK", self._root_pick_magisk_apk).pack(side="left")
        self._button(magisk_row, "Nainstalovat + spustit Magisk", self._root_install_magisk_apk, True).pack(side="left", padx=(8, 0))
        self.root_output = tk.Text(root_tab, height=9, bg=PANEL, fg=TEXT, insertbackground=TEXT,
                                   relief="flat", font=("Consolas", 9), wrap="word")
        self.root_output.pack(fill="both", expand=True, padx=4, pady=(0, 8))
        self.root_output.insert("1.0", "Magisk musí patchnout stock image na stejném telefonu, na kterém bude obraz použit. Nepoužívej patched image z jiného zařízení, ani když má stejný model.\n")

        self._build_xiaomi_unlock_tab(xiaomi_tab)
        self._build_magisk_module_tab(module_tab)
        external_tab = tk.Frame(notebook, bg=BG)
        notebook.add(external_tab, text="  EXTERNÍ NÁSTROJE & SLUŽBY  ")
        self._build_external_tool_catalog_tab(external_tab)

    def _build_xiaomi_unlock_tab(self, parent):
        intro = self._card(
            parent, "Xiaomi / Redmi / POCO – oficiální odemykání",
            "ACID FLASH zkontroluje zařízení, vysvětlí větev MIUI vs. HyperOS a otevře oficiální nástroje. Přihlášení, oprávnění a čekací lhůta zůstávají přímo u Xiaomi."
        )
        intro.pack(fill="x", pady=(10, 10))
        actions = tk.Frame(intro, bg=PANEL)
        actions.pack(fill="x", padx=14, pady=10)
        self._button(actions, "Načíst stav Xiaomi zařízení", self._xiaomi_inspect, True).pack(side="left")
        self._button(actions, "Xiaomi Community", lambda: webbrowser.open("https://new.c.mi.com/global/")).pack(side="left", padx=8)
        self._button(actions, "České info Xiaomi", lambda: webbrowser.open("https://new.c.mi.com/cz/post/10115")).pack(side="left")
        self._button(actions, "Oficiální Mi Unlock", lambda: webbrowser.open(XiaomiUnlockAssistant.OFFICIAL_MI_UNLOCK_URL)).pack(side="left", padx=8)
        self._button(actions, "Pravidla HyperOS", lambda: webbrowser.open("https://new.c.mi.com/global/post/1980495")).pack(side="left", padx=8)

        official = self._card(parent, "Oficiální Mi Unlock pro Windows", "Vyber Mi Unlock stažený z oficiální stránky Xiaomi. Aplikace se spustí samostatně; ACID FLASH nikdy nezadává ani neukládá Mi Account heslo.")
        official.pack(fill="x", pady=(0, 10))
        row = tk.Frame(official, bg=PANEL)
        row.pack(fill="x", padx=14, pady=10)
        tk.Entry(row, textvariable=self.xiaomi_official_tool_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
        self._button(row, "Vybrat Mi Unlock .exe", self._xiaomi_pick_official_tool).pack(side="left")
        self._button(row, "Uložit cestu", self._xiaomi_save_tool_paths).pack(side="left", padx=8)
        self._button(row, "Spustit oficiální nástroj", self._xiaomi_launch_official, True).pack(side="left")

        cli = self._card(parent, "Volitelný komunitní nástroj MiForge", "MiForge je samostatný komunitní Python CLI. Xiaomi server podle dokumentace stále kontroluje účet, oprávnění a čekání; nejde o bypass. Instalaci provádíš ručně, hesla ani session ACID FLASH nepřebírá.")
        cli.pack(fill="x", pady=(0, 10))
        cli_row = tk.Frame(cli, bg=PANEL)
        cli_row.pack(fill="x", padx=14, pady=10)
        tk.Entry(cli_row, textvariable=self.xiaomi_miforge_cli_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
        self._button(cli_row, "Vybrat miunlock(.exe)", self._xiaomi_pick_miforge_cli).pack(side="left")
        self._button(cli_row, "Uložit cestu", self._xiaomi_save_tool_paths).pack(side="left", padx=8)
        self._button(cli_row, "Spustit MiForge CLI", self._xiaomi_launch_miforge, True).pack(side="left")
        links = tk.Frame(cli, bg=PANEL)
        links.pack(fill="x", padx=14, pady=(0, 10))
        self._button(links, "MiForge GitHub", lambda: webbrowser.open(XiaomiUnlockAssistant.MIFORGE_URL)).pack(side="left")
        self._button(links, "Python downloads", lambda: webbrowser.open("https://www.python.org/downloads/")).pack(side="left", padx=8)

        errors = self._card(parent, "Analyzátor chyb Mi Unlock", "Vlož přesný text chyby nebo kód. Nástroj navrhne oficiální další krok, nikoliv obcházení oprávnění.")
        errors.pack(fill="x", pady=(0, 10))
        erow = tk.Frame(errors, bg=PANEL)
        erow.pack(fill="x", padx=14, pady=10)
        self._button(erow, "Analyzovat chybový kód", self._xiaomi_classify_error, True).pack(side="left")
        self._button(erow, "Zkontrolovat Python", self._xiaomi_python_status).pack(side="left", padx=8)

        self.xiaomi_output = tk.Text(parent, height=13, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat", font=("Consolas", 9), wrap="word")
        self.xiaomi_output.pack(fill="both", expand=True, padx=4, pady=(0, 8))
        self.xiaomi_output.insert("1.0", "Připoj Xiaomi / Redmi / POCO zařízení. V ADB režimu lze číst MIUI/HyperOS, model, codename a stav bootloaderu. Ve Fastboot režimu lze číst pouze dostupné Fastboot proměnné.\n\nDůležité: odemčení může smazat uživatelská data a snížit zabezpečení telefonu. Xiaomi může odmítnout žádost podle účtu, regionu, kvóty nebo čekací lhůty.\n")

    def _build_magisk_module_tab(self, parent):
        card = self._card(parent, "Kontrola Magisk Module ZIP", "Před instalací prohlédne module.prop, hash, skripty, nebezpečné cesty a rizikové příkazy. Kontrola je heuristická, nikoli antivirový certifikát.")
        card.pack(fill="x", pady=(10, 10))
        row = tk.Frame(card, bg=PANEL)
        row.pack(fill="x", padx=14, pady=10)
        tk.Entry(row, textvariable=self.magisk_module_path_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
        self._button(row, "Vybrat modul ZIP", self._magisk_module_pick).pack(side="left")
        self._button(row, "Analyzovat ZIP", self._magisk_module_inspect, True).pack(side="left", padx=8)
        action = tk.Frame(card, bg=PANEL)
        action.pack(fill="x", padx=14, pady=(0, 12))
        self._button(action, "Přenést na vybrané ADB zařízení", self._magisk_module_stage).pack(side="left")
        self._button(action, "Oficiální Magisk releases", lambda: webbrowser.open("https://github.com/topjohnwu/Magisk/releases")).pack(side="left", padx=8)
        self.magisk_module_output = tk.Text(parent, height=17, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat", font=("Consolas", 9), wrap="word")
        self.magisk_module_output.pack(fill="both", expand=True, padx=4, pady=(0, 8))
        self.magisk_module_output.insert("1.0", "Vyber ZIP modulu Magisk a spusť analýzu. ACID FLASH skripty neextrahuje ani nespouští.\nPo přenosu do telefonu otevři aplikaci Magisk → Modules → Install from storage a modul nainstaluj ručně až po vlastní kontrole.\n")

    def _build_external_tool_catalog_tab(self, parent):
        intro = self._card(
            parent,
            "Veřejné repozitáře, nástroje a služby",
            "Katalog odděluje oficiální zdroje, veřejné komunitní projekty, neověřené komerční služby a nedostupné odkazy. Položka katalogu se sama nestahuje ani nespouští.",
        )
        intro.pack(fill="x", pady=(10, 10))
        search_row = tk.Frame(intro, bg=PANEL)
        search_row.pack(fill="x", padx=14, pady=10)
        self.external_catalog_search = tk.StringVar()
        tk.Label(search_row, text="Hledat", bg=PANEL, fg=TEXT).pack(side="left", padx=(0, 8))
        search_entry = tk.Entry(
            search_row, textvariable=self.external_catalog_search,
            bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat",
        )
        search_entry.pack(side="left", fill="x", expand=True, ipady=7)
        search_entry.bind("<KeyRelease>", lambda _event: self._external_catalog_refresh())
        self.external_catalog_tree = ttk.Treeview(
            parent, columns=("trust", "category", "platform"), show="tree headings", height=11,
        )
        self.external_catalog_tree.heading("#0", text="NÁSTROJ / SLUŽBA")
        self.external_catalog_tree.heading("trust", text="STAV ZDROJE")
        self.external_catalog_tree.heading("category", text="TYP")
        self.external_catalog_tree.heading("platform", text="PLATFORMA")
        self.external_catalog_tree.column("#0", width=260, anchor="w")
        self.external_catalog_tree.column("trust", width=245, anchor="w")
        self.external_catalog_tree.column("category", width=185, anchor="w")
        self.external_catalog_tree.column("platform", width=175, anchor="w")
        self.external_catalog_tree.pack(fill="both", expand=True, padx=4, pady=(0, 8))
        self.external_catalog_tree.bind("<<TreeviewSelect>>", self._external_catalog_selected)
        detail = self._card(parent, "Detail a rizika", "Otevření webového odkazu je ruční. Neověřený poskytovatel nikdy nedostane Mi Account heslo, 2FA kód, session cookie, deviceToken ani vzdálený přístup z ACID FLASH.")
        detail.pack(fill="both", expand=True, pady=(0, 8))
        self.external_catalog_detail = tk.Text(
            detail, height=10, bg=PANEL, fg=TEXT, insertbackground=TEXT,
            relief="flat", font=("Consolas", 9), wrap="word",
        )
        self.external_catalog_detail.pack(fill="both", expand=True, padx=14, pady=10)
        self.external_catalog_detail.insert(
            "1.0",
            "Vyber položku katalogu.\n\n"
            "Oficiální Mi Unlock a Xiaomi Community zůstávají preferovanou cestou.\n"
            "MiForge je veřejný komunitní projekt, ale neznamená schválení Xiaomi.\n"
            "Instant unlock služby jsou uvedeny pouze jako neověřené externí nabídky; ACID FLASH je neautomatizuje.",
        )
        self.external_catalog_detail.configure(state="disabled")
        buttons = tk.Frame(parent, bg=BG)
        buttons.pack(fill="x", pady=(0, 10))
        self._button(buttons, "Otevřít odkaz", self._external_catalog_open, True).pack(side="left")
        self._button(buttons, "Obnovit katalog", self._external_catalog_refresh).pack(side="left", padx=8)
        self.external_catalog_selected_key = None
        self._external_catalog_refresh()

    def _external_catalog_refresh(self):
        tree = getattr(self, "external_catalog_tree", None)
        if tree is None or not tree.winfo_exists():
            return
        tree.delete(*tree.get_children())
        query = self.external_catalog_search.get() if hasattr(self, "external_catalog_search") else ""
        entries = self.external_tool_catalog.search(query)
        for entry in entries:
            tree.insert(
                "", "end", iid=entry.key, text=entry.name,
                values=(entry.trust, entry.category, entry.platform),
            )
        if entries:
            tree.selection_set(entries[0].key)
            self._external_catalog_show(entries[0])
        else:
            self.external_catalog_selected_key = None
            self._external_catalog_set_detail("Nic neodpovídá zadanému hledání.")

    def _external_catalog_set_detail(self, value: str):
        output = getattr(self, "external_catalog_detail", None)
        if output is None or not output.winfo_exists():
            return
        output.configure(state="normal")
        output.delete("1.0", "end")
        output.insert("1.0", value)
        output.configure(state="disabled")

    def _external_catalog_show(self, entry: ExternalToolEntry):
        self.external_catalog_selected_key = entry.key
        lines = [
            entry.name,
            "=" * 72,
            f"Typ: {entry.category}",
            f"Stav zdroje: {entry.trust}",
            f"Platforma: {entry.platform}",
            f"Licence / původ: {entry.license}",
            f"Zdroj: {entry.source_url}",
            f"Projekt: {entry.project_url}",
            "",
            "Popis:",
            entry.summary,
            "",
            "Deklarované funkce:",
            *[f"  • {item}" for item in entry.capabilities],
            "",
            "Omezení a rizika:",
            *[f"  • {item}" for item in entry.caveats],
            "",
            "Integrace v ACID FLASH:",
            entry.integration,
        ]
        self._external_catalog_set_detail("\n".join(lines))

    def _external_catalog_selected(self, _event=None):
        tree = getattr(self, "external_catalog_tree", None)
        if tree is None:
            return
        selection = tree.selection()
        if not selection:
            return
        try:
            self._external_catalog_show(self.external_tool_catalog.get(selection[0]))
        except KeyError:
            self.external_catalog_selected_key = None

    def _external_catalog_open(self):
        key = getattr(self, "external_catalog_selected_key", None)
        if not key:
            messagebox.showinfo("Externí nástroje", "Nejdřív vyber položku katalogu.", parent=self.root)
            return
        entry = self.external_tool_catalog.get(key)
        if not entry.trust.startswith("OFICIÁLNÍ"):
            message = (
                f"{entry.name}\n\nStav: {entry.trust}\n\n"
                "Jde o externí třetí stranu, nikoli oficiální ani schválenou integraci ACID FLASH. "
                "Neodesílej hesla, 2FA, tokeny, session cookies ani vzdálený přístup.\n\nOtevřít stránku?"
            )
            if not messagebox.askyesno("Neověřený externí zdroj", message, icon="warning", parent=self.root):
                return
        webbrowser.open(entry.source_url)

    def _apk_component_inspector_page(self):
        self.clear_content()
        self._section_heading(
            "APK Manifest & Component Inspector",
            "Statická kontrola veřejných deklarací AndroidManifest.xml: exportované Activity, Service, Receiver a Content Provider, intent filtry a deklarovaná oprávnění. Nečte neveřejný kód ani nespouští komponenty.",
        )
        source = self._card(
            self.content,
            "1. APK nebo AndroidManifest.xml",
            "Pro APK je potřeba Android SDK apkanalyzer (Android SDK & Emulátor → Command-line Tools). Samostatný textový XML manifest lze analyzovat bez SDK.",
        )
        source.pack(fill="x", pady=(0, 10))
        row = tk.Frame(source, bg=PANEL)
        row.pack(fill="x", padx=14, pady=12)
        tk.Entry(
            row, textvariable=self.apk_component_path_var, bg=PANEL2, fg=TEXT,
            insertbackground=TEXT, relief="flat",
        ).pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 8))
        self._button(row, "Vybrat APK / XML…", self._apk_components_pick).pack(side="left")
        self._button(row, "Analyzovat manifest", self._apk_components_inspect, True).pack(side="left", padx=8)
        self._button(row, "Zkontrolovat apkanalyzer", self._apk_components_tool_status).pack(side="left")
        report_card = self._card(
            self.content,
            "2. Nalezené deklarace",
            "Exportovaná komponenta není automaticky zranitelnost. Je to veřejný vstup, jehož oprávnění a validaci volajícího je třeba posoudit v kontextu.",
        )
        report_card.pack(fill="both", expand=True)
        self.apk_component_output = tk.Text(
            report_card, bg=PANEL, fg=TEXT, insertbackground=TEXT,
            relief="flat", font=("Consolas", 9), wrap="word", height=20,
        )
        self.apk_component_output.pack(fill="both", expand=True, padx=14, pady=12)
        self.apk_component_output.insert(
            "1.0",
            "Vyber soubor APK nebo veřejný AndroidManifest.xml a spusť analýzu.\n\n"
            "Analýza je statická. Neotevírá private component APIs, nenačítá runtime kód třetích aplikací a nevolá žádné intent akce.",
        )
        self.apk_component_output.configure(state="disabled")

    def _apk_components_pick(self):
        path = filedialog.askopenfilename(
            title="Vybrat APK nebo AndroidManifest.xml",
            filetypes=[("Android aplikace / manifest", "*.apk *.xml"), ("APK", "*.apk"), ("Android manifest", "*.xml"), ("Všechny soubory", "*.*")],
        )
        if path:
            self.apk_component_path_var.set(path)
            self.apk_component_report = None

    def _apk_components_inspect(self):
        source = self.apk_component_path_var.get().strip()
        if not source:
            self._apk_components_pick()
            source = self.apk_component_path_var.get().strip()
        if not source:
            return
        apkanalyzer = self.apk_component_inspector.find_apkanalyzer(self.android_sdk_manager.sdk_root)
        self._start_background_task(
            "Statická analýza APK manifestu",
            lambda: self.apk_component_inspector.inspect(source, apkanalyzer_path=apkanalyzer),
            self._apk_components_done,
        )

    def _apk_components_done(self, report, error):
        if error:
            self._set_text(self.apk_component_output, f"ANALÝZA SELHALA\n\n{error}")
            self.status.set("APK manifest: analýza selhala.")
            return
        self.apk_component_report = report
        lines = [
            "ACID FLASH | APK MANIFEST AUDIT",
            "=" * 84,
            f"Zdroj: {report.source}",
            f"Package: {report.package}",
            f"Verze: {report.version_name} (code {report.version_code})",
            f"Min SDK: {report.min_sdk} | Target SDK: {report.target_sdk}",
            "",
            f"Deklarovaná oprávnění ({len(report.permissions)}):",
            *[f"  {permission}" for permission in report.permissions],
            "",
            f"Vlastní definice oprávnění ({len(report.custom_permissions)}):",
            *[f"  {permission}" for permission in report.custom_permissions],
            "",
            f"Komponenty ({len(report.components)}):",
        ]
        for component in report.components:
            exported = "true" if component.exported is True else "false" if component.exported is False else "neuvedeno"
            lines.extend([
                f"  [{component.kind}] {component.name}",
                f"    exported={exported} | permission={component.permission or 'neuvedeno'} | process={component.process or 'default'}",
            ])
            if component.authorities:
                lines.append(f"    authorities={component.authorities}")
            if component.actions:
                lines.append("    actions=" + ", ".join(component.actions))
            if component.categories:
                lines.append("    categories=" + ", ".join(component.categories))
            if component.data_schemes or component.data_hosts:
                lines.append("    data=" + ", ".join(component.data_schemes) + " / " + ", ".join(component.data_hosts))
        lines.extend(["", f"Upozornění ({len(report.warnings)}):"])
        lines.extend(f"  • {item}" for item in report.warnings)
        lines.extend([
            "",
            "Rozsah auditu: pouze veřejný manifest. Tato zpráva neprokazuje bezpečnost ani zranitelnost aplikace.",
            "Nečte private APIs, DEX metody, lokální data, účty, tokeny ani obsah aplikace za běhu.",
        ])
        self._set_text(self.apk_component_output, "\n".join(lines))
        self.status.set(f"APK Manifest: {len(report.components)} komponent, {len(report.warnings)} upozornění.")

    def _apk_components_tool_status(self):
        path = self.apk_component_inspector.find_apkanalyzer(self.android_sdk_manager.sdk_root)
        message = f"apkanalyzer: {path}" if path else (
            "apkanalyzer nebyl nalezen. Nainstaluj Android SDK Command-line Tools "
            "v sekci Android SDK & Emulátor, nebo otevři samostatný AndroidManifest.xml."
        )
        self._set_text(self.apk_component_output, message)

    def _xiaomi_inspect(self):
        device = self._selected_device_for(require_ready=True)
        if not device:
            return
        if device.mode == "ADB":
            task = lambda: self.xiaomi_unlock_assistant.inspect_android(device.serial)
        elif device.mode == "Fastboot":
            task = lambda: self.xiaomi_unlock_assistant.inspect_fastboot(device.serial)
        else:
            messagebox.showinfo("Xiaomi", "Pro kontrolu použij autorizované ADB nebo Fastboot režim.", parent=self.root)
            return
        self._xiaomi_inspect_serial = device.serial
        self._start_background_task("Xiaomi preflight", task, self._xiaomi_inspect_done)

    def _xiaomi_inspect_done(self, result, error):
        if error:
            self._set_text(self.xiaomi_output, f"XIAOMI PREFLIGHT SELHAL\n\n{error}")
        else:
            lines = ["ACID FLASH | XIAOMI PREFLIGHT", "=" * 56]
            lines.extend(f"{key}: {value}" for key, value in result.items())
            self._set_text(self.xiaomi_output, "\n".join(lines))
        self.status.set("Xiaomi preflight: " + ("selhal" if error else "dokončen"))

    def _xiaomi_pick_official_tool(self):
        path = filedialog.askopenfilename(title="Vybrat oficiální Mi Unlock", filetypes=[("Mi Unlock EXE", "*.exe"), ("Všechny soubory", "*.*")])
        if path:
            self.xiaomi_official_tool_var.set(path)
            self._xiaomi_save_tool_paths()

    def _xiaomi_pick_miforge_cli(self):
        path = filedialog.askopenfilename(title="Vybrat MiForge CLI z Python venv", filetypes=[("MiUnlock CLI", "miunlock.exe"), ("Programy", "*.exe"), ("Všechny soubory", "*.*")])
        if path:
            self.xiaomi_miforge_cli_var.set(path)
            self._xiaomi_save_tool_paths()

    def _xiaomi_save_tool_paths(self):
        self.settings_store.save({
            "miunlock_path": self.xiaomi_official_tool_var.get().strip(),
            "miforge_cli_path": self.xiaomi_miforge_cli_var.get().strip(),
        })
        self.status.set("Cesty k externím Xiaomi nástrojům uloženy.")

    def _xiaomi_launch_official(self):
        path = self.xiaomi_official_tool_var.get().strip()
        if not path:
            self._xiaomi_pick_official_tool()
            path = self.xiaomi_official_tool_var.get().strip()
        if not path:
            return
        if not messagebox.askyesno("Spustit oficiální Mi Unlock", "Otevře se samostatný program Xiaomi. Přihlašovací údaje zadávej pouze do oficiálního okna Xiaomi; ACID FLASH je neuvidí ani neuloží. U odemčení může dojít k vymazání dat. Pokračovat?", icon="warning", parent=self.root):
            return
        try:
            proc = self.xiaomi_unlock_assistant.launch_official_tool(path)
            self._set_text(self.xiaomi_output, f"Oficiální Mi Unlock byl spuštěn jako samostatný proces. PID: {getattr(proc, 'pid', 'neznámé')}\n\nACID FLASH nevyplňuje přihlášení, neshromažďuje heslo ani nečte Mi Unlock session.")
        except XiaomiUnlockError as exc:
            messagebox.showerror("Mi Unlock", str(exc), parent=self.root)

    def _xiaomi_launch_miforge(self):
        path = self.xiaomi_miforge_cli_var.get().strip()
        if not path:
            self._xiaomi_pick_miforge_cli()
            path = self.xiaomi_miforge_cli_var.get().strip()
        if not path:
            return
        if not messagebox.askyesno("Spustit komunitní MiForge", "Spustí se samostatné komunitní CLI a může požadovat přihlášení k Xiaomi účtu. Zadávej údaje jen do jeho vlastního okna, ověř zdroj programu a počítej s tím, že MiForge může spravovat svou vlastní session. Xiaomi server stále rozhoduje o oprávnění a čekací době. Pokračovat?", icon="warning", parent=self.root):
            return
        try:
            proc = self.xiaomi_unlock_assistant.launch_miforge_cli(path)
            self._set_text(self.xiaomi_output, f"MiForge CLI bylo spuštěno samostatně. PID: {getattr(proc, 'pid', 'neznámé')}\n\nACID FLASH nepřebírá přihlašovací údaje ani session.")
        except XiaomiUnlockError as exc:
            messagebox.showerror("MiForge", str(exc), parent=self.root)

    def _xiaomi_classify_error(self):
        value = simpledialog.askstring("Analyzátor Mi Unlock", "Vlož přesný text chyby nebo číselný kód:", parent=self.root)
        if not value:
            return
        info = XiaomiUnlockAssistant.classify_error(value)
        self._set_text(self.xiaomi_output, f"KÓD: {info['code']}\n{info['title']}\n\nDoporučený postup:\n{info['action']}")

    def _xiaomi_python_status(self):
        info = XiaomiUnlockAssistant.python_status()
        self._set_text(self.xiaomi_output, f"Python: {info['version']}\nCesta: {info['path'] or 'Nenalezeno'}\nDostupnost: {info['available']}\n\nMiForge lze instalovat ručně v izolovaném Python venv podle jeho oficiální dokumentace. ACID FLASH žádné vzdálené instalační skripty nespouští.")

    def _magisk_module_pick(self):
        path = filedialog.askopenfilename(title="Vybrat ZIP Magisk modulu", filetypes=[("Magisk ZIP", "*.zip"), ("Všechny soubory", "*.*")])
        if path:
            self.magisk_module_path_var.set(path)
            self.magisk_module_last_report = None

    def _magisk_module_inspect(self):
        path = self.magisk_module_path_var.get().strip()
        if not path:
            self._magisk_module_pick()
            path = self.magisk_module_path_var.get().strip()
        if not path:
            return
        self._start_background_task("Analýza Magisk modulu", lambda: MagiskModuleInspector.inspect(path), self._magisk_module_inspect_done)

    def _magisk_module_inspect_done(self, report, error):
        self.magisk_module_last_report = None if error else report
        if error:
            self._set_text(self.magisk_module_output, f"ANALÝZA SELHALA\n\n{error}")
            return
        lines = [
            "ACID FLASH | MAGISK MODULE REPORT", "=" * 54,
            f"Název: {report.name}", f"ID: {report.module_id}", f"Verze: {report.version} ({report.version_code})",
            f"Autor: {report.author}", f"Popis: {report.description}", f"Minimální Magisk: {report.min_magisk_version}",
            f"Velikost: {self._human_bytes(report.size)}", f"Položky ZIP: {report.entries}", f"SHA-256: {report.sha256}",
            "Skripty: " + (", ".join(report.scripts) if report.scripts else "žádné rozpoznané"), "", "UPOZORNĚNÍ:"
        ]
        lines.extend(f"• {warning}" for warning in report.warnings)
        if not report.warnings:
            lines.append("• Nebyl nalezen známý rizikový vzor. To není potvrzení bezpečnosti modulu.")
        lines.extend(["", "Skripty nebyly spuštěny ani extrahovány. Kontrola je heuristická."])
        self._set_text(self.magisk_module_output, "\n".join(lines))

    def _magisk_module_stage(self):
        device = self._selected_device_for(mode="ADB", require_ready=True)
        if not device:
            return
        report = self.magisk_module_last_report
        if not report or report.path != str(Path(self.magisk_module_path_var.get().strip()).expanduser().resolve()):
            messagebox.showinfo("Magisk modul", "Nejdřív proveď analýzu aktuálního ZIP souboru.", parent=self.root)
            return
        if not messagebox.askyesno("Přenést Magisk modul", f"Přenést {report.name} ({report.module_id}) na {device.serial}?\n\nZIP se pouze zkopíruje do Download. Nic se neinstaluje ani nespouští. Instalaci musíš provést ručně v aplikaci Magisk.", icon="warning", parent=self.root):
            return
        self._start_background_task(
            "Přenos Magisk modulu",
            lambda: MagiskModuleInspector.stage_to_device(self.service.adb, device.serial, report.path),
            self._magisk_module_stage_done,
        )

    def _magisk_module_stage_done(self, remote_path, error):
        if error:
            self._set_text(self.magisk_module_output, f"PŘENOS SELHAL\n\n{error}")
        else:
            self._set_text(self.magisk_module_output, f"ZIP byl přenesen do: {remote_path}\n\nOtevři Magisk → Modules → Install from storage, vyber ZIP a nejprve zkontroluj případné změny požadované modulem. ACID FLASH modul automaticky neinstaluje ani nespouští.")

    def _bootloader_inspect(self):
        device = self._selected_device_for(require_ready=True)
        if not device:
            return
        if device.mode == "Fastboot":
            task = lambda: self.bootloader_wizard.inspect_fastboot(device.serial)
        elif device.mode in {"ADB", "Recovery ADB"}:
            self.bootloader_inspect_serial = device.serial
            task = lambda: self.bootloader_wizard.inspect_android(device.serial)
        else:
            messagebox.showinfo("Bootloader", f"Nepodporovaný režim: {device.mode}")
            return
        self._start_background_task("Kontrola bootloaderu", task, self._bootloader_inspect_done)

    def _bootloader_inspect_done(self, result, error):
        if not error and isinstance(result, dict) and "Výrobce" in result:
            self.bootloader_last_android_info = dict(result)
            self.bootloader_last_android_serial = getattr(self, "bootloader_inspect_serial", None)
        if not hasattr(self, "bootloader_output") or not self.bootloader_output.winfo_exists():
            return
        if error:
            self._set_text(self.bootloader_output, f"Kontrola selhala:\n{error}")
        else:
            lines = ["ACID FLASH | BOOTLOADER PREFLIGHT", "=" * 58]
            lines.extend(f"{key}: {value}" for key, value in result.items())
            self._set_text(self.bootloader_output, "\n".join(lines))
        self.status.set("Kontrola bootloaderu dokončena." if not error else "Kontrola bootloaderu selhala.")

    def _bootloader_reboot(self):
        device = self._selected_device_for(mode="ADB", require_ready=True)
        if not device:
            return
        if not messagebox.askyesno("Restart do bootloaderu", f"Restartovat {device.serial} do bootloaderu?", parent=self.root):
            return
        self._start_background_task(
            "ADB → Bootloader", lambda: self.bootloader_wizard.reboot_to_bootloader(device.serial),
            lambda result, error: self._bootloader_action_done("Restart do bootloaderu", result, error),
        )

    def _bootloader_unlock(self):
        device = self._selected_device_for(require_ready=True)
        if not device:
            return
        if device.mode not in {"ADB", "Fastboot"}:
            messagebox.showinfo("Bootloader", f"Odemčení vyžaduje autorizované ADB nebo Fastboot. Aktuální režim: {device.mode}.", parent=self.root)
            return
        method_label = self.bootloader_method_var.get() if hasattr(self, "bootloader_method_var") else "Standard Fastboot (doporučeno)"
        method = "legacy" if method_label.startswith("Legacy") else "standard"
        profile = (getattr(self, "bootloader_last_android_info", {})
                   if getattr(self, "bootloader_last_android_serial", None) == device.serial else {})
        manufacturer = str(profile.get("Výrobce", "")).casefold()
        if device.mode == "Fastboot" and not profile:
            guidance = (
                "Výrobce nelze spolehlivě zjistit pouze z generického Fastboot rozhraní. "
                "Restartuj telefon do Androidu, vyber jej v ADB a spusť Načíst stav. "
                "Teprve poté lze rozhodnout, zda je standardní OEM postup pro daného výrobce podporovaný."
            )
            messagebox.showwarning("Nejdřív ověř výrobce", guidance, parent=self.root)
            self._set_text(self.bootloader_output, guidance + "\n\nUnlock příkaz nebyl odeslán.")
            return
        if device.mode == "Fastboot" and any(token in manufacturer for token in ("samsung", "xiaomi", "redmi", "poco", "huawei", "honor")):
            guidance = profile.get("Doporučený oficiální postup", self.bootloader_wizard.unlock_recommendation(manufacturer))
            messagebox.showwarning("OEM postup zařízení", guidance, parent=self.root)
            self._set_text(self.bootloader_output, guidance + "\n\nObecný Fastboot unlock nebyl odeslán.")
            return
        warning = (
            f"Odemknout bootloader zařízení {device.serial}?\n\n"
            "Při ADB režimu aplikace automaticky restartuje stejné sériové číslo do Fastbootu a ověří get_unlock_ability. "
            "Odemčení obvykle provede tovární reset a smaže všechna uživatelská data. "
            "Telefon následně zobrazí fyzické potvrzení. Pokračuj jen na vlastním nebo oprávněně spravovaném zařízení."
        )
        if not messagebox.askyesno("NEVRATNÁ OPERACE", warning, icon="warning", parent=self.root):
            return
        phrase = simpledialog.askstring("Potvrzení odemčení", "Pro potvrzení napiš přesně ODEMKNI:", parent=self.root)
        if phrase is None:
            return
        if device.mode == "ADB":
            task = lambda: self.bootloader_wizard.unlock_from_android(
                device.serial, method=method, confirmation_phrase=phrase
            )
        else:
            task = lambda: self.bootloader_wizard.unlock(
                device.serial, method=method, confirmation_phrase=phrase,
                manufacturer=profile.get("Výrobce", ""),
            )
        self._start_background_task(
            "OEM Bootloader Unlock", task,
            lambda result, error: self._bootloader_action_done("Bootloader Unlock", result, error),
        )

    def _bootloader_action_done(self, title, result, error):
        output = f"{title}\n\nCHYBA:\n{error}" if error else f"{title}\n\n{result}"
        if hasattr(self, "bootloader_output") and self.bootloader_output.winfo_exists():
            self._set_text(self.bootloader_output, output)
        if hasattr(self, "root_output") and self.root_output.winfo_exists():
            self._set_text(self.root_output, output)
        self.status.set(f"{title}: {'selhalo' if error else 'dokončeno / požadavek odeslán'}.")
        self.root.after(1800, self.refresh_devices)

    def _root_inspect_fastboot_partitions(self):
        device = self._selected_device_for(mode="Fastboot", require_ready=True)
        if not device:
            return
        self._start_background_task(
            "Kontrola boot oddílů ve Fastbootu",
            lambda: self.rooting_workflow.inspect_fastboot_partitions(device.serial),
            self._root_inspect_fastboot_partitions_done,
        )

    def _root_inspect_fastboot_partitions_done(self, result, error):
        if error:
            self._set_text(self.root_output, f"ZJIŠTĚNÍ FASTBOOT ODDÍLŮ SELHALO:\n{error}")
            self.status.set("Zjištění boot oddílů selhalo.")
            return
        available = list(result or [])
        if available and hasattr(self, "root_partition_combo") and self.root_partition_combo.winfo_exists():
            self.root_partition_combo.configure(values=available)
            if self.root_target_partition_var.get() not in available:
                self.root_target_partition_var.set(available[0])
        self._set_text(self.root_output, "FASTBOOT PARTITION DISCOVERY\n\n" +
                       ("\n".join(f"• {name}" for name in available) if available else
                        "Fastboot nevrátil velikost pro boot/init_boot/vendor_boot/recovery." ) +
                       "\n\nTento seznam je orientační; ověř cílový oddíl podle přesného firmware a pokynů Magisk.")
        self.status.set(f"Fastboot: nalezeno {len(available)} boot oddílů.")

    def _root_pick_magisk_apk(self):
        path = filedialog.askopenfilename(
            title="Vybrat Magisk APK",
            filetypes=[("Android aplikace", "*.apk"), ("Všechny soubory", "*.*")],
        )
        if path:
            self.root_magisk_apk_var.set(path)

    def _root_install_magisk_apk(self):
        device = self._selected_device_for(mode="ADB", require_ready=True)
        if not device:
            return
        path = self.root_magisk_apk_var.get().strip()
        if not path:
            self._root_pick_magisk_apk()
            path = self.root_magisk_apk_var.get().strip()
        if not path:
            return
        if not Path(path).is_file() or Path(path).suffix.casefold() != ".apk":
            messagebox.showerror("Magisk APK", "Vyber existující .apk soubor.", parent=self.root)
            return
        self.root_magisk_pending = (device.serial, path)
        self._start_background_task(
            "Kontrola Magisk APK",
            lambda: self.apk_manager.read_apk_manifest(path),
            self._root_magisk_manifest_done,
        )

    def _root_magisk_manifest_done(self, manifest, error):
        pending = self.root_magisk_pending
        self.root_magisk_pending = None
        if error:
            self._set_text(self.root_output, f"KONTROLA MAGISK APK SELHALA:\n{error}")
            self.status.set("Kontrola Magisk APK selhala.")
            return
        if not pending:
            return
        serial, path = pending
        if manifest.package != "com.topjohnwu.magisk":
            messagebox.showerror(
                "Magisk APK",
                f"Vybraný APK má balíček {manifest.package}, nikoli očekávaný com.topjohnwu.magisk.\n\n"
                "Vyber Magisk APK z oficiálního topjohnwu/Magisk releases.", parent=self.root,
            )
            return
        if not messagebox.askyesno(
            "Instalovat Magisk",
            f"Nainstalovat a spustit Magisk na {serial}?\n\n"
            "Ověřil se package ID, nikoli kryptografický podpis APK. Stahuj APK pouze z oficiálního projektu Magisk.",
            parent=self.root,
        ):
            return
        self._start_background_task(
            "Instalace Magisk APK",
            lambda: self._install_and_launch_magisk(serial, path),
            self._root_magisk_install_done,
        )

    def _install_and_launch_magisk(self, serial: str, path: str) -> str:
        install = self.apk_manager.install_apk(serial, path, replace=True)
        launch = self.apk_manager.launch_app(serial, "com.topjohnwu.magisk")
        return f"{install}\n\nSPUŠTĚNÍ MAGISK:\n{launch}"

    def _root_magisk_install_done(self, result, error):
        self._set_text(self.root_output, f"INSTALACE MAGISK SELHALA:\n{error}" if error else
                       f"MAGISK NAINSTALOVÁN A SPUŠTĚN\n\n{result}\n\nNyní patchni stock boot/init_boot image v aplikaci Magisk.")
        self.status.set("Magisk instalace selhala." if error else "Magisk nainstalován a spuštěn.")

    def _root_inspect(self):
        device = self._selected_device_for(mode="ADB", require_ready=True)
        if not device:
            return
        self._start_background_task(
            "Magisk root preflight", lambda: self.rooting_workflow.inspect_device(device.serial),
            self._root_inspect_done,
        )

    def _root_inspect_done(self, result, error):
        if error:
            self._set_text(self.root_output, f"Kontrola rootu selhala:\n{error}")
            self.status.set("Magisk preflight selhal.")
            return
        lines = ["ACID FLASH | ROOT PREFLIGHT", "=" * 58]
        lines.extend(f"{key}: {value}" for key, value in result.items())
        self._set_text(self.root_output, "\n".join(lines))
        candidate = result.get("Doporučený obraz (kandidát)", "")
        if candidate.startswith("init_boot"):
            self.root_target_partition_var.set("init_boot")
        elif candidate.startswith("boot"):
            self.root_target_partition_var.set("boot")
        self.status.set("Root preflight dokončen. Kandidátní oddíl je nutné ověřit proti firmware a Magisk Ramdisk.")

    def _root_pick_stock_image(self):
        path = filedialog.askopenfilename(
            title="Vybrat přesný stock boot image",
            filetypes=[("Android boot image", "*.img *.bin"), ("Všechny soubory", "*.*")],
        )
        if path:
            self.root_stock_image_var.set(path)

    def _root_stage_stock_image(self):
        device = self._selected_device_for(mode="ADB", require_ready=True)
        if not device:
            return
        path = self.root_stock_image_var.get().strip()
        if not path:
            self._root_pick_stock_image()
            path = self.root_stock_image_var.get().strip()
        if not path:
            return
        if not messagebox.askyesno("Přenést stock image", "Přenést vybraný stock image do Download složky telefonu pro patchování v Magisku?\n\nSoubor musí odpovídat přesnému build fingerprint zařízení.", parent=self.root):
            return
        self._start_background_task(
            "Přenos stock boot image",
            lambda: self.rooting_workflow.stage_stock_image(device.serial, path),
            lambda result, error: self._root_stage_done(result, error),
        )

    def _root_stage_done(self, result, error):
        if error:
            self._set_text(self.root_output, f"Přenos stock image selhal:\n{error}")
        else:
            self._set_text(self.root_output,
                "STOCK IMAGE PŘENESEN\n\n"
                f"Telefon: {result.get('remote_path')}\nSHA-256: {result.get('sha256')}\n\n"
                "Na telefonu otevři Magisk → Install → Select and Patch a File. Vyber přenesený obraz a spusť patch. Výsledný magisk_patched*.img vrať do počítače.")
        self.status.set("Stock image přenesen." if not error else "Přenos stock image selhal.")

    def _root_reboot_fastboot(self):
        device = self._selected_device_for(mode="ADB", require_ready=True)
        if not device:
            return
        if not messagebox.askyesno("Restart do Fastboot", "Restartovat zařízení do bootloaderu / Fastboot?", parent=self.root):
            return
        self._start_background_task(
            "Android → Fastboot", lambda: self.bootloader_wizard.reboot_to_bootloader(device.serial),
            lambda result, error: self._bootloader_action_done("Restart do Fastboot", result, error),
        )

    def _root_pull_patched_image(self):
        device = self._selected_device_for(mode="ADB", require_ready=True)
        if not device:
            return
        remote = self.root_patched_remote_var.get().strip()
        target = filedialog.asksaveasfilename(
            title="Uložit patched Magisk image", defaultextension=".img",
            initialfile="magisk_patched.img", filetypes=[("Android image", "*.img *.bin")],
        )
        if not target:
            return
        if Path(target).exists():
            if not messagebox.askyesno("Přepsat soubor", f"Soubor existuje:\n{target}\nPřepsat?", parent=self.root):
                return
            Path(target).unlink()
        self._start_background_task(
            "Stažení patched Magisk image",
            lambda: self.rooting_workflow.pull_patched_image(device.serial, remote, target),
            lambda result, error: self._root_pull_done(result, error),
        )

    def _root_pull_done(self, result, error):
        if error:
            self._set_text(self.root_output, f"Stažení patched image selhalo:\n{error}")
        else:
            self.root_patched_local_var.set(result["path"])
            self._set_text(self.root_output, f"PATCHED IMAGE OVĚŘEN\n\nSoubor: {result['path']}\nVelikost: {result['size']} B\nSHA-256: {result['sha256']}\n\nPřed flashováním ověř, že obraz vznikl na tomto zařízení a ze stejného firmware buildu.")
        self.status.set("Patched image stažen a zkontrolován." if not error else "Stažení patched image selhalo.")

    def _root_pick_patched_image(self):
        path = filedialog.askopenfilename(title="Vybrat magisk_patched image", filetypes=[("Android image", "*.img *.bin"), ("Všechny soubory", "*.*")])
        if path:
            self.root_patched_local_var.set(path)

    def _root_flash_patched_image(self):
        device = self._selected_device_for(mode="Fastboot", require_ready=True)
        if not device:
            return
        path = self.root_patched_local_var.get().strip()
        if not path:
            self._root_pick_patched_image()
            path = self.root_patched_local_var.get().strip()
        if not path:
            return
        partition = self.root_target_partition_var.get().strip()
        warning = (f"Flashovat Magisk patched image do {partition} na {device.serial}?\n\n"
                   "Nesprávný nebo cizí boot image může způsobit bootloop. Pokračuj jen s obrazem patchnutým na tomto zařízení a ze stejného buildu.")
        if not messagebox.askyesno("Potvrdit root flash", warning, icon="warning", parent=self.root):
            return
        phrase = simpledialog.askstring("Potvrzení flash", "Pro potvrzení napiš přesně FLASH ROOT:", parent=self.root)
        if phrase is None or phrase.strip().upper() != "FLASH ROOT":
            messagebox.showinfo("ACID FLASH", "Flash byl zrušen; text potvrzení se neshoduje.", parent=self.root)
            return
        self._start_background_task(
            "Flash Magisk patched image",
            lambda: self.rooting_workflow.flash_patched_image(device.serial, partition, path),
            lambda result, error: self._root_flash_done(result, error),
        )

    def _root_flash_done(self, result, error):
        if error:
            self._set_text(self.root_output, f"ROOT FLASH SELHAL:\n{error}")
        else:
            self._set_text(self.root_output,
                f"MAGISK IMAGE ZAPSÁN\n\nOddíl: {result['partition']}\nSHA-256: {result['sha256']}\n\nNyní můžeš restartovat zařízení. Po startu otevři aplikaci Magisk a dokonči případné dodatečné nastavení.")
        self.status.set("Magisk image flash dokončen." if not error else "Magisk image flash selhal.")
        self.root.after(1800, self.refresh_devices)

    # ------------------------------------------------------------------
    # Device-matched Android dial codes
    # ------------------------------------------------------------------
    def _dial_codes_page(self):
        self.clear_content()
        self._section_heading("Dial Codes", "Seznam MMI / servisních kódů přizpůsobený výrobci a modelu právě vybraného Android zařízení.")
        target = self._card(self.content, "Detekované zařízení", "Kódy jsou filtrovány podle výrobce a modelu. Dostupnost se může lišit podle firmware, regionu, CSC a aplikace Telefon.")
        target.pack(fill="x", pady=(0, 10))
        row = tk.Frame(target, bg=PANEL)
        row.pack(fill="x", padx=14, pady=12)
        self.dial_device_label = tk.Label(row, text="Zatím nebylo načteno zařízení.", bg=PANEL, fg=TEXT, font=("Segoe UI", 10, "bold"))
        self.dial_device_label.pack(side="left", fill="x", expand=True)
        self._button(row, "Načíst kódy pro zařízení", self._load_dial_codes, True).pack(side="right")
        search_row = tk.Frame(self.content, bg=BG)
        search_row.pack(fill="x", pady=(0, 8))
        tk.Label(search_row, text="Hledat", bg=BG, fg=MUTED, font=("Segoe UI", 9, "bold")).pack(side="left")
        self.dial_search_var = tk.StringVar()
        search = tk.Entry(search_row, textvariable=self.dial_search_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat")
        search.pack(side="left", fill="x", expand=True, padx=8, ipady=7)
        self.dial_search_var.trace_add("write", lambda *_: self._render_dial_codes())
        list_card = self._card(self.content, "Dostupné kódy", "Vyber kód pro zobrazení podrobností a zkopírování.")
        list_card.pack(fill="both", expand=True)
        self.dial_tree = ttk.Treeview(list_card, columns=("code", "title", "category", "confidence"), show="headings", height=9)
        for col, title, width in (("code", "KÓD", 170), ("title", "FUNKCE", 260), ("category", "KATEGORIE", 120), ("confidence", "KOMPATIBILITA", 220)):
            self.dial_tree.heading(col, text=title)
            self.dial_tree.column(col, width=width, anchor="w")
        self.dial_tree.pack(fill="both", expand=True, padx=12, pady=10)
        self.dial_tree.bind("<<TreeviewSelect>>", self._on_dial_code_selected)
        self.dial_detail = tk.Text(list_card, height=5, bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat", font=("Segoe UI", 9), wrap="word")
        self.dial_detail.pack(fill="x", padx=12, pady=(0, 10))
        action_row = tk.Frame(list_card, bg=PANEL)
        action_row.pack(fill="x", padx=12, pady=(0, 12))
        self._button(action_row, "Kopírovat kód", self._copy_selected_dial_code, True).pack(side="left")
        self._button(action_row, "Vymazat filtr", lambda: self.dial_search_var.set("")).pack(side="left", padx=8)
        self.dial_codes_records = []
        self._load_dial_codes()

    def _load_dial_codes(self):
        device = self.selected_device
        if not device:
            self.dial_codes_records = self.dial_code_catalog.for_device("", "")
            self.dial_device_label.configure(text="Žádné zařízení není vybráno • zobrazeny pouze univerzální kódy")
            self._render_dial_codes()
            return
        if device.mode not in {"ADB", "Recovery ADB"} or device.state.casefold() != "device":
            self.dial_codes_records = []
            self.dial_device_label.configure(text=f"{device.serial} • dial kódy vyžadují běžící a autorizovaný Android (ADB)")
            self._render_dial_codes()
            return
        try:
            info = self.service.device_info(device)
            maker = info.get("Výrobce", "")
            model = info.get("Model", "")
            self.dial_codes_records = self.dial_code_catalog.for_device(maker, model)
            self.dial_device_label.configure(text=f"{maker}  {model}  •  {device.serial}")
            self._render_dial_codes()
            self.status.set(f"Načteno {len(self.dial_codes_records)} dial kódů pro {maker} {model}.")
        except Exception as exc:
            self.dial_device_label.configure(text=f"Diagnostika zařízení selhala: {exc}")
            self.dial_codes_records = self.dial_code_catalog.for_device("", "")
            self._render_dial_codes()

    def _render_dial_codes(self):
        if not hasattr(self, "dial_tree") or not self.dial_tree.winfo_exists():
            return
        self.dial_tree.delete(*self.dial_tree.get_children())
        query = self.dial_search_var.get().strip()
        records = [item for item in self.dial_codes_records if not query or query.casefold() in " ".join((item.code, item.title, item.description, item.category)).casefold()]
        self.dial_visible_records = records
        for index, item in enumerate(records):
            self.dial_tree.insert("", "end", iid=str(index), values=(item.code, item.title, item.category, item.confidence))
        self._set_text(self.dial_detail, "Vyber kód. ACID FLASH jej pouze zobrazí a zkopíruje; kód se nikdy automaticky nespouští ani nevytočí.")

    def _on_dial_code_selected(self, _event=None):
        selection = self.dial_tree.selection()
        if not selection:
            return
        index = int(selection[0])
        item = self.dial_visible_records[index]
        self._set_text(self.dial_detail,
            f"{item.code}  |  {item.title}\n\n{item.description}\n\nKompatibilita: {item.confidence}\nPoznámka: {item.note}")

    def _copy_selected_dial_code(self):
        if not hasattr(self, "dial_tree"):
            return
        selection = self.dial_tree.selection()
        if not selection:
            return
        item = self.dial_visible_records[int(selection[0])]
        self.root.clipboard_clear()
        self.root.clipboard_append(item.code)
        self.status.set(f"Zkopírován dial kód {item.code}. Zadej jej ručně do aplikace Telefon v mobilu.")

    # ------------------------------------------------------------------
    # Searchable ADB / Fastboot help reference
    # ------------------------------------------------------------------
    def _command_reference_page(self):
        self.clear_content()
        self._section_heading("Příručka ADB / Fastboot", "Vyhledatelný katalog příkazů s vysvětlením, příklady a označením dopadu na zařízení.")
        filters = self._card(self.content, "Filtry příkazů", "Použij text, nástroj nebo pracovní kategorii.")
        filters.pack(fill="x", pady=(0, 10))
        row = tk.Frame(filters, bg=PANEL)
        row.pack(fill="x", padx=14, pady=12)
        self.command_search_var = tk.StringVar()
        tk.Entry(row, textvariable=self.command_search_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
        self.command_tool_var = tk.StringVar(value="Vše")
        ttk.Combobox(row, textvariable=self.command_tool_var, state="readonly", width=12, values=["Vše", "ADB", "Fastboot"]).pack(side="left", padx=4)
        self.command_category_var = tk.StringVar(value="Vše")
        self.command_category_combo = ttk.Combobox(row, textvariable=self.command_category_var, state="readonly", width=18, values=["Vše"])
        self.command_category_combo.pack(side="left", padx=4)
        self._button(row, "Vymazat", self._clear_command_filters).pack(side="left", padx=(8, 0))
        self.command_search_var.trace_add("write", lambda *_: self._render_command_reference())
        self.command_tool_var.trace_add("write", lambda *_: self._update_command_categories())
        self.command_category_var.trace_add("write", lambda *_: self._render_command_reference())

        catalog = self._card(self.content, "Příkazy", "Kliknutím na řádek zobrazíš vysvětlení a plný příkazový tvar.")
        catalog.pack(fill="both", expand=True)
        self.command_tree = ttk.Treeview(catalog, columns=("tool", "category", "title", "risk"), show="headings", height=12)
        for col, title, width in (("tool", "NÁSTROJ", 85), ("category", "KATEGORIE", 140), ("title", "PŘÍKAZ", 280), ("risk", "DOPAD", 230)):
            self.command_tree.heading(col, text=title)
            self.command_tree.column(col, width=width, anchor="w")
        self.command_tree.pack(fill="both", expand=True, padx=12, pady=10)
        self.command_tree.bind("<<TreeviewSelect>>", self._on_command_selected)
        self.command_detail = tk.Text(catalog, height=8, bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat", font=("Consolas", 9), wrap="word")
        self.command_detail.pack(fill="x", padx=12, pady=(0, 8))
        action = tk.Frame(catalog, bg=PANEL)
        action.pack(fill="x", padx=12, pady=(0, 12))
        self._button(action, "Kopírovat příkaz", self._copy_selected_command, True).pack(side="left")
        self.command_records = []
        self._update_command_categories()
        self._render_command_reference()

    def _update_command_categories(self):
        if not hasattr(self, "command_category_combo") or not self.command_category_combo.winfo_exists():
            return
        tool = self.command_tool_var.get() or "Vše"
        categories = ["Vše", *self.command_reference.categories(tool)]
        current = self.command_category_var.get()
        self.command_category_combo.configure(values=categories)
        self.command_category_var.set(current if current in categories else "Vše")
        self._render_command_reference()

    def _render_command_reference(self):
        if not hasattr(self, "command_tree") or not self.command_tree.winfo_exists():
            return
        tool = self.command_tool_var.get() if hasattr(self, "command_tool_var") else "Vše"
        category = self.command_category_var.get() if hasattr(self, "command_category_var") else "Vše"
        query = self.command_search_var.get() if hasattr(self, "command_search_var") else ""
        self.command_records = self.command_reference.search(query, tool, category)
        self.command_tree.delete(*self.command_tree.get_children())
        for index, item in enumerate(self.command_records):
            self.command_tree.insert("", "end", iid=str(index), values=(item.tool, item.category, item.title, item.risk))
        self._set_text(self.command_detail, f"Nalezeno příkazů: {len(self.command_records)}. Vyber příkaz pro detail.")

    def _on_command_selected(self, _event=None):
        selection = self.command_tree.selection()
        if not selection:
            return
        item = self.command_records[int(selection[0])]
        detail = (
            f"{item.tool}  /  {item.category}\n{item.title}\n\n"
            f"PŘÍKAZ:\n{item.command}\n\nVYSVĚTLENÍ:\n{item.explanation}\n\n"
            f"PŘÍKLAD:\n{item.example or item.command}\n\nDOPAD: {item.risk}"
        )
        self._set_text(self.command_detail, detail)

    def _copy_selected_command(self):
        selection = self.command_tree.selection()
        if not selection:
            return
        item = self.command_records[int(selection[0])]
        command = item.example or item.command
        self.root.clipboard_clear()
        self.root.clipboard_append(command)
        self.status.set("Příkaz zkopírován. Nahraď zástupné hodnoty SERIAL / PACKAGE / IMAGE skutečnými údaji.")

    def _clear_command_filters(self):
        self.command_search_var.set("")
        self.command_tool_var.set("Vše")
        self.command_category_var.set("Vše")

    def _settings_page(self):
        self.clear_content()
        self._section_heading("Nastavení nástrojů", "Instaluj oficiální Platform Tools nebo nastav vlastní cesty. Nastavení se ukládá mezi spuštěními.")

        managed = self.platform_manager.status()
        manager = self._card(self.content, "Android SDK Platform-Tools", "ADB a Fastboot jsou součástí jedné oficiální sady od Googlu.")
        manager.pack(fill="x", pady=(0, 12))
        details = (f"Instalační složka: {managed.directory}\n"
                   f"ADB: {managed.adb_version}\nFastboot: {managed.fastboot_version}\n"
                   f"Stav: {managed.message}")
        tk.Label(manager, text=details, bg=PANEL, fg=TEXT, font=("Consolas", 9),
                 justify="left", anchor="w").pack(fill="x", padx=16, pady=12)
        manager_actions = tk.Frame(manager, bg=PANEL)
        manager_actions.pack(fill="x", padx=14, pady=(0, 14))
        self._button(manager_actions, "Otevřít oficiální stažení", self.open_platform_tools_page).pack(side="left")
        self._button(manager_actions, "Importovat stažený ZIP", self.import_platform_tools, True).pack(side="left", padx=8)
        self._button(manager_actions, "Vybrat existující složku", self.choose_platform_tools_folder).pack(side="left")

        card = self._card(self.content, "Vlastní cesty", "Použij pouze adb.exe a fastboot.exe ze stejné verze Platform Tools.")
        card.pack(fill="x")
        self.adb_path_var = tk.StringVar(value=self.service.adb or "")
        self.fastboot_path_var = tk.StringVar(value=self.service.fastboot or "")
        self._tool_path_row(card, "ADB", self.adb_path_var)
        self._tool_path_row(card, "Fastboot", self.fastboot_path_var)
        self.ios_tools_dir_var = tk.StringVar(value=self.ios_device_diagnostics.tool_directory)
        ios_row = tk.Frame(card, bg=PANEL)
        ios_row.pack(fill="x", padx=14, pady=(12, 0))
        tk.Label(ios_row, text="iOS Tools", width=10, anchor="w", bg=PANEL, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(side="left")
        ttk.Entry(ios_row, textvariable=self.ios_tools_dir_var).pack(side="left", fill="x", expand=True, ipady=8, padx=8)
        self._button(ios_row, "Vybrat složku", self.choose_ios_tools_folder).pack(side="left")
        row = tk.Frame(card, bg=PANEL)
        row.pack(fill="x", padx=14, pady=14)
        self._button(row, "Použít a uložit cesty", self.apply_tool_paths, True).pack(side="left")
        self._button(row, "Znovu načíst zařízení", self.refresh_devices).pack(side="left", padx=8)

        bundle_card = self._card(self.content, "Android App Bundle tools",
                                 "Volitelný Google bundletool a kompatibilní Java runtime pro instalaci .apks setů; JDK 17+ je doporučeno.")
        bundle_card.pack(fill="x", pady=(12, 0))
        self.bundletool_jar_var = tk.StringVar(value=self.bundletool_jar_path)
        self.java_path_var = tk.StringVar(value=self.java_path or shutil.which("java") or "")
        bundle_row = tk.Frame(bundle_card, bg=PANEL)
        bundle_row.pack(fill="x", padx=14, pady=(12, 0))
        tk.Label(bundle_row, text="bundletool JAR", width=14, anchor="w", bg=PANEL, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(side="left")
        tk.Entry(bundle_row, textvariable=self.bundletool_jar_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                 relief="flat", font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, ipady=7, padx=8)
        self._button(bundle_row, "Vybrat JAR", self.browse_bundletool_jar).pack(side="left")
        java_row = tk.Frame(bundle_card, bg=PANEL)
        java_row.pack(fill="x", padx=14, pady=12)
        tk.Label(java_row, text="Java", width=14, anchor="w", bg=PANEL, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(side="left")
        tk.Entry(java_row, textvariable=self.java_path_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                 relief="flat", font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, ipady=7, padx=8)
        self._button(java_row, "Vybrat Java", self.browse_java_executable).pack(side="left")
        self._button(bundle_card, "Uložit App Bundle nástroje", self.save_app_bundle_tools).pack(anchor="w", padx=14, pady=(0, 12))

    def browse_bundletool_jar(self):
        path = filedialog.askopenfilename(title="Vybrat bundletool-all.jar",
                                          filetypes=[("Java archive", "*.jar"), ("Všechny soubory", "*.*")])
        if path and hasattr(self, "bundletool_jar_var"):
            self.bundletool_jar_var.set(path)

    def browse_java_executable(self):
        path = filedialog.askopenfilename(title="Vybrat Java executable",
                                          filetypes=[("Java executable", "java.exe"), ("Všechny soubory", "*.*")])
        if path and hasattr(self, "java_path_var"):
            self.java_path_var.set(path)

    def save_app_bundle_tools(self):
        jar = self.bundletool_jar_var.get().strip() if hasattr(self, "bundletool_jar_var") else self.bundletool_jar_path
        java = self.java_path_var.get().strip() if hasattr(self, "java_path_var") else self.java_path
        if jar and (not Path(jar).is_file() or Path(jar).suffix.casefold() != ".jar"):
            messagebox.showerror("Neplatný nástroj", f"Bundletool JAR nebyl nalezen nebo nemá příponu .jar:\n{jar}")
            return
        if java and not Path(java).is_file():
            messagebox.showerror("Neplatná Java", f"Java executable nebyl nalezen:\n{java}")
            return
        self.bundletool_jar_path = jar
        self.java_path = java
        self.settings_store.save({"bundletool_jar": jar, "java_path": java})
        self.status.set("Cesty k bundletool a Java byly uloženy.")
        messagebox.showinfo("ACID FLASH", "Cesty k App Bundle nástrojům byly uloženy.")

    def open_platform_tools_page(self):
        webbrowser.open(OFFICIAL_RELEASES_URL)
        self.status.set("Otevřena oficiální stránka Android SDK Platform-Tools.")

    def import_platform_tools(self):
        archive = filedialog.askopenfilename(title="Vybrat stažený ZIP Platform Tools",
                                             filetypes=[("ZIP archiv", "*.zip"), ("Všechny soubory", "*.*")])
        if not archive:
            return
        try:
            status = self.platform_manager.import_archive(archive)
            if not status.ready:
                raise ValueError(status.message)
            self.service.set_tool_paths(status.adb_path, status.fastboot_path)
            self.file_manager.adb_path = self.service.adb
            self.app_backup_manager.adb_path = self.service.adb
            self.device_data_backup.file_manager.adb_path = self.service.adb
            self.apk_manager.adb_path = self.service.adb
            self.debloater_manager.adb_path = self.service.adb
            self.android_diagnostics.adb_path = self.service.adb
            self.wireless_adb.adb_path = self.service.adb
            self.adb_connection_manager.adb_path = self.service.adb
            self.device_control.adb_path = self.service.adb
            self.device_access.adb_path = self.service.adb
            self.permission_profile_manager.adb_path = self.service.adb
            self.process_monitor.adb_path = self.service.adb
            self.device_health.adb_path = self.service.adb
            self.network_diagnostics.adb_path = self.service.adb
            self.storage_inspector.adb_path = self.service.adb
            self.dynamic_partition_inspector.adb_path = self.service.adb
            self.fastboot_diagnostics.fastboot_path = self.service.fastboot
            self.fastboot_access.fastboot_path = self.service.fastboot
            self.bootloader_wizard.adb_path = self.service.adb
            self.bootloader_wizard.fastboot_path = self.service.fastboot
            self.rooting_workflow.adb_path = self.service.adb
            self.rooting_workflow.fastboot_path = self.service.fastboot
            self.package_inspector.adb_path = self.service.adb
            self.settings_store.save({"adb_path": status.adb_path,
                                      "fastboot_path": status.fastboot_path,
                                      "platform_tools_dir": status.directory,
                                      "ios_tools_dir": self.ios_device_diagnostics.tool_directory})
            self.adb_path_var.set(status.adb_path or "")
            self.fastboot_path_var.set(status.fastboot_path or "")
            self.refresh_devices()
            messagebox.showinfo("ACID FLASH", "Platform Tools byly nainstalovány a nastaveny.\n\n"
                                f"ADB: {status.adb_version}\nFastboot: {status.fastboot_version}")
            self.select_section("Nastavení")
        except (OSError, ValueError, zipfile.BadZipFile) as exc:
            messagebox.showerror("Instalace Platform Tools", str(exc))

    def choose_platform_tools_folder(self):
        folder = filedialog.askdirectory(title="Vybrat složku platform-tools")
        if not folder:
            return
        root = Path(folder)
        adb = root / "adb.exe"
        fastboot = root / "fastboot.exe"
        if not adb.is_file() or not fastboot.is_file():
            messagebox.showerror("Neplatná složka", "Vybraná složka musí obsahovat adb.exe i fastboot.exe.")
            return
        self.platform_manager = PlatformToolsManager(root)
        status = self.platform_manager.status()
        self.service.set_tool_paths(status.adb_path, status.fastboot_path)
        self.file_manager.adb_path = self.service.adb
        self.app_backup_manager.adb_path = self.service.adb
        self.device_data_backup.file_manager.adb_path = self.service.adb
        self.apk_manager.adb_path = self.service.adb
        self.debloater_manager.adb_path = self.service.adb
        self.android_diagnostics.adb_path = self.service.adb
        self.wireless_adb.adb_path = self.service.adb
        self.adb_connection_manager.adb_path = self.service.adb
        self.device_control.adb_path = self.service.adb
        self.device_access.adb_path = self.service.adb
        self.permission_profile_manager.adb_path = self.service.adb
        self.process_monitor.adb_path = self.service.adb
        self.device_health.adb_path = self.service.adb
        self.network_diagnostics.adb_path = self.service.adb
        self.storage_inspector.adb_path = self.service.adb
        self.dynamic_partition_inspector.adb_path = self.service.adb
        self.fastboot_diagnostics.fastboot_path = self.service.fastboot
        self.fastboot_access.fastboot_path = self.service.fastboot
        self.bootloader_wizard.adb_path = self.service.adb
        self.bootloader_wizard.fastboot_path = self.service.fastboot
        self.rooting_workflow.adb_path = self.service.adb
        self.rooting_workflow.fastboot_path = self.service.fastboot
        self.package_inspector.adb_path = self.service.adb
        self.adb_path_var.set(status.adb_path or "")
        self.fastboot_path_var.set(status.fastboot_path or "")
        self.settings_store.save({"adb_path": status.adb_path,
                                  "fastboot_path": status.fastboot_path,
                                  "platform_tools_dir": status.directory,
                                  "ios_tools_dir": self.ios_device_diagnostics.tool_directory})
        self.refresh_devices()
        self.status.set("Platform Tools nastaveny z existující složky.")
        self.select_section("Nastavení")

    def _tool_path_row(self, parent, label: str, variable: tk.StringVar):
        row = tk.Frame(parent, bg=PANEL)
        row.pack(fill="x", padx=14, pady=(12, 0))
        tk.Label(row, text=label, width=10, anchor="w", bg=PANEL, fg=TEXT, font=("Segoe UI", 9, "bold")).pack(side="left")
        tk.Entry(row, textvariable=variable, bg=PANEL2, fg=TEXT, insertbackground=TEXT,
                 relief="flat", font=("Segoe UI", 9)).pack(side="left", fill="x", expand=True, ipady=8, padx=8)
        self._button(row, "Procházet", lambda v=variable: self._browse_exe(v)).pack(side="left")

    def _browse_exe(self, variable: tk.StringVar):
        path = filedialog.askopenfilename(title="Vybrat Android Platform Tool", filetypes=[("Windows aplikace", "*.exe"), ("Všechny soubory", "*.*")])
        if path:
            variable.set(path)

    def apply_tool_paths(self):
        adb = self.adb_path_var.get().strip() or None
        fastboot = self.fastboot_path_var.get().strip() or None
        ios_tools_dir = self.ios_tools_dir_var.get().strip() if hasattr(self, "ios_tools_dir_var") else self.ios_device_diagnostics.tool_directory
        if ios_tools_dir and not Path(ios_tools_dir).is_dir():
            messagebox.showerror("Neplatná cesta", f"Složka iOS Tools nebyla nalezena:\n{ios_tools_dir}")
            return
        for label, value in (("ADB", adb), ("Fastboot", fastboot)):
            if value and not Path(value).is_file():
                messagebox.showerror("Neplatná cesta", f"{label} soubor nebyl nalezen:\n{value}")
                return
        self.service.set_tool_paths(adb, fastboot)
        self.ios_device_diagnostics.set_tool_directory(ios_tools_dir or None)
        self.ios_service_tools.set_tool_directory(ios_tools_dir or None)
        self.file_manager.adb_path = self.service.adb
        self.app_backup_manager.adb_path = self.service.adb
        self.device_data_backup.file_manager.adb_path = self.service.adb
        self.apk_manager.adb_path = self.service.adb
        self.debloater_manager.adb_path = self.service.adb
        self.android_diagnostics.adb_path = self.service.adb
        self.wireless_adb.adb_path = self.service.adb
        self.adb_connection_manager.adb_path = self.service.adb
        self.device_control.adb_path = self.service.adb
        self.device_access.adb_path = self.service.adb
        self.permission_profile_manager.adb_path = self.service.adb
        self.process_monitor.adb_path = self.service.adb
        self.device_health.adb_path = self.service.adb
        self.network_diagnostics.adb_path = self.service.adb
        self.storage_inspector.adb_path = self.service.adb
        self.dynamic_partition_inspector.adb_path = self.service.adb
        self.fastboot_diagnostics.fastboot_path = self.service.fastboot
        self.fastboot_access.fastboot_path = self.service.fastboot
        self.bootloader_wizard.adb_path = self.service.adb
        self.bootloader_wizard.fastboot_path = self.service.fastboot
        self.rooting_workflow.adb_path = self.service.adb
        self.rooting_workflow.fastboot_path = self.service.fastboot
        self.package_inspector.adb_path = self.service.adb
        self.settings_store.save({"adb_path": self.service.adb or "",
                                  "fastboot_path": self.service.fastboot or "",
                                  "platform_tools_dir": str(self.platform_manager.install_dir),
                                  "ios_tools_dir": self.ios_device_diagnostics.tool_directory})
        self.refresh_devices()
        messagebox.showinfo("ACID FLASH", "Cesty k nástrojům byly použity a uloženy.")

    # ------------------------------------------------------------------
    # Professional service-center workflow: intake, inspection, grading,
    # work items, external screening evidence and printable local reports.
    # ------------------------------------------------------------------
    def _service_center_page(self):
        self.clear_content()
        self._section_heading(
            "Servisní centrum",
            "Profesionální příjem zařízení, technická kontrola, výkupní evidence a servisní zakázky v jednom pracovním toku.",
        )
        summary = self.service_center.dashboard()
        stats = tk.Frame(self.content, bg=BG)
        stats.pack(fill="x", pady=(0, 12))
        self._stat(stats, "OTEVŘENÉ ZAKÁZKY", str(summary.get("OPEN", 0)), "Přijato až připraveno")
        self._stat(stats, "DIAGNOSTIKA", str(summary.get("DIAGNOSIS", 0)), "Čeká na kontrolu")
        self._stat(stats, "ČEKÁ NA DÍLY", str(summary.get("WAITING_PARTS", 0)), "Blokované zakázky")
        self._stat(stats, "PŘIPRAVENO", str(summary.get("READY", 0)), "Čeká na předání")

        self.service_tabs = ttk.Notebook(self.content)
        self.service_tabs.pack(fill="both", expand=True)
        intake_tab = tk.Frame(self.service_tabs, bg=BG)
        jobs_tab = tk.Frame(self.service_tabs, bg=BG)
        screening_tab = tk.Frame(self.service_tabs, bg=BG)
        self.service_tabs.add(intake_tab, text="  Příjem zařízení  ")
        self.service_tabs.add(jobs_tab, text="  Zakázky a diagnostika  ")
        self.service_tabs.add(screening_tab, text="  Externí screening  ")
        self._service_intake_tab(intake_tab)
        self._service_jobs_tab(jobs_tab)
        self._service_screening_tab(screening_tab)

    def _service_intake_tab(self, parent):
        self._section_heading_in(parent, "Nový příjem", "Založ servisní zakázku, výkupní nebo zástavní technický příjem. Identifikátory se kontrolují ještě před uložením.")
        card = self._card(parent, "Identifikace zařízení a zákazníka", "Při připojení přes ADB lze předvyplnit část údajů. IMEI a vlastnický status se automaticky nedohadují.")
        card.pack(fill="both", expand=True, pady=(0, 10))
        body = tk.Frame(card, bg=PANEL)
        body.pack(fill="both", expand=True, padx=14, pady=12)
        self.service_form_vars = {}
        self.service_form_texts = {}

        def field(row, col, label, key, width=34, values=None):
            cell = tk.Frame(body, bg=PANEL)
            cell.grid(row=row, column=col, sticky="ew", padx=(0 if col == 0 else 14, 0), pady=4)
            tk.Label(cell, text=label.upper(), bg=PANEL, fg=MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w")
            variable = tk.StringVar()
            self.service_form_vars[key] = variable
            if values:
                widget = ttk.Combobox(cell, textvariable=variable, values=values, state="readonly", width=width)
                if values:
                    variable.set(values[0])
            else:
                widget = ttk.Entry(cell, textvariable=variable, width=width)
            widget.pack(fill="x", pady=(3, 0), ipady=4)
            return widget

        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=1)
        field(0, 0, "Typ transakce", "category", values=("Oprava", "Výkup", "Trade-in", "Zástavní příjem", "Technická kontrola"))
        field(0, 1, "Typ zařízení", "device_type", values=("Telefon", "Tablet", "Notebook", "Hodinky", "Jiné"))
        field(1, 0, "Výrobce", "manufacturer")
        field(1, 1, "Model", "model")
        field(2, 0, "Varianta / kód modelu", "variant")
        field(2, 1, "Sériové číslo", "serial")
        field(3, 0, "IMEI 1", "imei1")
        field(3, 1, "IMEI 2", "imei2")
        field(4, 0, "Barva", "color")
        field(4, 1, "Paměť / kapacita", "storage")
        field(5, 0, "Verze systému", "os_version")
        field(5, 1, "ADB serial / USB identifikátor", "adb_serial")
        field(6, 0, "Zákazník / předávající osoba", "owner_name")
        field(6, 1, "Kontakt", "owner_contact")
        field(7, 0, "Interní reference / doklad (neukládej celé ID)", "owner_reference")
        field(7, 1, "Přiřazený technik", "assigned_to")

        for row, label, key, height in (
            (8, "POPIS ZÁVADY / DŮVOD PŘÍJMU", "issue_reported", 2),
            (9, "PŘÍSLUŠENSTVÍ", "accessories", 1),
            (10, "POZNÁMKY K PŘÍJMU", "intake_notes", 2),
        ):
            cell = tk.Frame(body, bg=PANEL)
            cell.grid(row=row, column=0, columnspan=2, sticky="ew", pady=5)
            tk.Label(cell, text=label, bg=PANEL, fg=MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w")
            widget = tk.Text(cell, height=height, bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat", font=("Segoe UI", 9), wrap="word")
            widget.pack(fill="x", pady=(3, 0))
            self.service_form_texts[key] = widget

        price_row = tk.Frame(body, bg=PANEL)
        price_row.grid(row=11, column=0, columnspan=2, sticky="ew", pady=5)
        self.service_form_vars["purchase_offer"] = tk.StringVar()
        self.service_form_vars["target_resale_price"] = tk.StringVar()
        self.service_form_vars["labor_estimate"] = tk.StringVar()
        self.service_form_vars["parts_estimate"] = tk.StringVar()
        for label, key in (("VÝKUPNÍ NABÍDKA", "purchase_offer"), ("CÍLOVÁ PRODEJNÍ CENA", "target_resale_price"), ("ODHAD PRÁCE", "labor_estimate"), ("ODHAD DÍLŮ", "parts_estimate")):
            box = tk.Frame(price_row, bg=PANEL)
            box.pack(side="left", fill="x", expand=True, padx=(0, 8))
            tk.Label(box, text=label, bg=PANEL, fg=MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w")
            ttk.Entry(box, textvariable=self.service_form_vars[key]).pack(fill="x", pady=(3, 0), ipady=4)
        self.service_authorized = tk.BooleanVar(value=False)
        ttk.Checkbutton(body, text="Mám oprávnění vlastníka / zákazníka provést požadovanou servisní operaci a zařízení převzít.",
                        variable=self.service_authorized).grid(row=12, column=0, columnspan=2, sticky="w", pady=(8, 4))
        action = tk.Frame(body, bg=PANEL)
        action.grid(row=13, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        self._button(action, "Načíst z připojeného zařízení", self._service_center_fill_from_device).pack(side="left")
        self._button(action, "Přijmout zařízení a založit zakázku", self._service_center_create_ticket, True).pack(side="right")
        tk.Label(parent, text="Lokální evidence ukládá identifikátory, zákaznický kontakt a servisní historii do databáze ACID FLASH na tomto počítači. Nezadávej celé kopie občanských průkazů ani jiné nadbytečné osobní údaje.",
                 bg=BG, fg=MUTED, font=("Segoe UI", 8), wraplength=950, justify="left").pack(anchor="w", pady=(2, 8))

    def _service_center_fill_from_device(self):
        device = self._selected_device_for(require_ready=False)
        if not device:
            return
        try:
            info = self.service.device_info(device)
        except Exception as exc:
            messagebox.showerror("Příjem zařízení", f"Informace se nepodařilo načíst: {exc}", parent=self.root)
            return
        values = {
            "manufacturer": info.get("Výrobce", ""),
            "model": info.get("Model", ""),
            "variant": info.get("Zařízení", "") or info.get("Produkt", ""),
            "serial": device.serial if device.mode == "Fastboot" else "",
            "adb_serial": device.serial,
            "os_version": info.get("Android", ""),
        }
        for key, value in values.items():
            if key in self.service_form_vars and value and value not in {"Nezjištěno", "unknown"}:
                self.service_form_vars[key].set(value)
        self.status.set(f"Předvyplněna identita zařízení {device.serial}. IMEI je nutné ověřit samostatně.")

    def _service_center_create_ticket(self):
        form = self.service_form_vars
        category_map = {"Oprava": "repair", "Výkup": "buyback", "Trade-in": "trade_in", "Zástavní příjem": "pawn_intake", "Technická kontrola": "inspection"}
        device_map = {"Telefon": "phone", "Tablet": "tablet", "Notebook": "laptop", "Hodinky": "watch", "Jiné": "other"}
        values = {key: variable.get().strip() for key, variable in form.items()}
        category = category_map.get(values.pop("category", "Oprava"), "repair")
        device_type = device_map.get(values.pop("device_type", "Telefon"), "phone")
        for key, widget in self.service_form_texts.items():
            values[key] = widget.get("1.0", "end").strip()
        values["authorization_received"] = self.service_authorized.get()
        values["operator"] = "local-operator"
        duplicates = self.service_center.find_duplicate_device(imei=values.get("imei1", "") or values.get("imei2", ""), serial=values.get("serial", ""))
        if duplicates:
            details = "\n".join(f"{row['ticket_code']} · {row['manufacturer']} {row['model']} · {row['status']}" for row in duplicates[:8])
            if not messagebox.askyesno("Duplicitní identifikátor", f"Zařízení už existuje v evidenci:\n{details}\n\nPokračovat a založit další zakázku?", parent=self.root):
                return
        try:
            ticket_code = self.service_center.create_ticket(category=category, device_type=device_type, **values)
        except ServiceCenterError as exc:
            messagebox.showerror("Příjem zařízení", str(exc), parent=self.root)
            return
        self.status.set(f"Zařízení přijato: {ticket_code}")
        messagebox.showinfo("Servisní centrum", f"Zakázka {ticket_code} byla založena. Automaticky byl vytvořen checklist zařízení.", parent=self.root)
        self._service_center_refresh_jobs()
        self.service_tabs.select(1)
        self._service_center_select_ticket_code(ticket_code)

    def _service_jobs_tab(self, parent):
        self._section_heading_in(parent, "Zakázky a diagnostika", "Každá zakázka má vlastní checklist, stavový workflow, auditní historii, díly/práci a exportovatelný protokol.")
        top = tk.Frame(parent, bg=BG)
        top.pack(fill="x", pady=(0, 8))
        self.service_search_var = tk.StringVar()
        ttk.Entry(top, textvariable=self.service_search_var, width=32).pack(side="left", padx=(0, 8), ipady=4)
        self._button(top, "Hledat / obnovit", self._service_center_refresh_jobs, True).pack(side="left")
        self._button(top, "Nový příjem", lambda: self.service_tabs.select(0)).pack(side="left", padx=8)
        self.service_ticket_tree = ttk.Treeview(parent, columns=("code", "category", "device", "status", "grade", "assigned", "created"), show="headings", height=8)
        columns = (("code", "ZAKÁZKA", 145), ("category", "TYP", 90), ("device", "ZAŘÍZENÍ", 190),
                   ("status", "STAV", 150), ("grade", "GRADE", 75), ("assigned", "TECHNIK", 120), ("created", "PŘIJATO", 150))
        for key, label, width in columns:
            self.service_ticket_tree.heading(key, text=label)
            self.service_ticket_tree.column(key, width=width, anchor="w")
        self.service_ticket_tree.pack(fill="both", expand=True, pady=(0, 8))
        self.service_ticket_tree.bind("<<TreeviewSelect>>", self._service_center_on_ticket_selected)
        controls = self._card(parent, "Akce vybrané zakázky", "Změny stavů, checklist, externí screening a přílohy se zaznamenávají do append-only auditní historie.")
        controls.pack(fill="x", pady=(0, 8))
        row1 = tk.Frame(controls, bg=PANEL)
        row1.pack(fill="x", padx=12, pady=(10, 5))
        self.service_status_var = tk.StringVar(value=STATUS_LABELS["DIAGNOSIS"])
        ttk.Combobox(row1, textvariable=self.service_status_var, state="readonly", width=24,
                     values=tuple(STATUS_LABELS[item] for item in TICKET_STATUSES)).pack(side="left", padx=(0, 8))
        self._button(row1, "Změnit stav", self._service_center_update_status, True).pack(side="left", padx=4)
        self.service_grade_var = tk.StringVar(value="UNASSESSED")
        ttk.Combobox(row1, textvariable=self.service_grade_var, state="readonly", width=12, values=GRADES).pack(side="left", padx=(12, 4))
        self._button(row1, "Uložit grade", self._service_center_set_grade).pack(side="left", padx=4)
        self._button(row1, "Checklist", self._service_center_edit_checklist).pack(side="left", padx=4)
        self._button(row1, "Přiřadit technika", self._service_center_assign).pack(side="left", padx=4)
        row2 = tk.Frame(controls, bg=PANEL)
        row2.pack(fill="x", padx=12, pady=(4, 10))
        self._button(row2, "Poznámka", self._service_center_add_note).pack(side="left", padx=4)
        self._button(row2, "Díl / práce", self._service_center_add_work_item).pack(side="left", padx=4)
        self._button(row2, "Foto / příloha", self._service_center_add_attachment).pack(side="left", padx=4)
        self._button(row2, "Export protokolu HTML", self._service_center_export_report, True).pack(side="right", padx=4)
        detail = self._card(parent, "Detail zakázky", "Vyber záznam v tabulce. Zobrazí se identita, stav testů, externí kontroly a audit.")
        detail.pack(fill="both", expand=True)
        self.service_ticket_detail = tk.Text(detail, height=8, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat", font=("Consolas", 9), wrap="word")
        self.service_ticket_detail.pack(fill="both", expand=True, padx=12, pady=10)
        self._service_center_refresh_jobs()

    def _service_screening_tab(self, parent):
        self._section_heading_in(parent, "Kontrola statusu zařízení", "Profesionální buyback a zástavní provozy kombinují identitu zařízení s externími kontrolami ztráty/krádeže, financování, operátorského zámku, MDM a aktivačního zámku.")
        card = self._card(parent, "Konektory poskytovatelů", "V této verzi lze uložit výsledek provedený v externí službě. Automatické API dotazy vyžadují smlouvu, účet a API přístup daného poskytovatele.")
        card.pack(fill="x", pady=(0, 12))
        tk.Label(card, text="Připravené integrační cíle: GSMA Device Check · Phonecheck API · M360 API · NSYS. Bez aktivních přihlašovacích údajů se žádná kontrola nevydává za ověřenou.",
                 bg=PANEL, fg=TEXT, font=("Segoe UI", 10), wraplength=900, justify="left").pack(anchor="w", padx=14, pady=14)
        form = self._card(parent, "Zapsat výsledek externí kontroly", "Vyber zakázku v záložce Zakázky a následně ulož skutečný výsledek z portálu/API poskytovatele.")
        form.pack(fill="x", pady=(0, 12))
        row = tk.Frame(form, bg=PANEL)
        row.pack(fill="x", padx=14, pady=12)
        self.service_risk_provider = tk.StringVar(value="GSMA Device Check")
        self.service_risk_type = tk.StringVar(value="IMEI / blacklist")
        self.service_risk_status = tk.StringVar(value="INCONCLUSIVE")
        self.service_risk_reference = tk.StringVar()
        ttk.Combobox(row, textvariable=self.service_risk_provider, state="readonly", width=22,
                     values=("GSMA Device Check", "Phonecheck", "M360", "NSYS", "Ruční kontrola")).pack(side="left", padx=(0, 8))
        ttk.Combobox(row, textvariable=self.service_risk_type, state="readonly", width=22,
                     values=("IMEI / blacklist", "Finance status", "SIM-lock", "Activation Lock / FRP", "MDM / enrollment", "Parts authenticity")).pack(side="left", padx=8)
        ttk.Combobox(row, textvariable=self.service_risk_status, state="readonly", width=20,
                     values=("INCONCLUSIVE", "CLEAR", "FLAGGED", "PROVIDER_UNAVAILABLE", "NOT_CHECKED")).pack(side="left", padx=8)
        ttk.Entry(row, textvariable=self.service_risk_reference, width=24).pack(side="left", padx=8, ipady=4)
        self._button(row, "Zapsat k zakázce", self._service_center_record_risk, True).pack(side="left", padx=6)
        tk.Label(parent, text="U výsledků CLEAR/FLAGGED musí být uveden konkrétní poskytovatel a reference. Kontrola IMEI sama o sobě nepotvrzuje vlastnictví ani legální původ zařízení. Pokud provider není připojen, nastav INCONCLUSIVE.",
                 bg=BG, fg=MUTED, font=("Segoe UI", 8), wraplength=950, justify="left").pack(anchor="w")

    def _service_center_refresh_jobs(self):
        if not hasattr(self, "service_ticket_tree") or not self.service_ticket_tree.winfo_exists():
            return
        try:
            rows = self.service_center.list_tickets(query=self.service_search_var.get().strip())
        except ServiceCenterError as exc:
            messagebox.showerror("Servisní centrum", str(exc), parent=self.root)
            return
        self.service_ticket_tree.delete(*self.service_ticket_tree.get_children())
        for row in rows:
            device_label = f"{row['manufacturer']} {row['model']}".strip() or row["device_type"]
            self.service_ticket_tree.insert("", "end", iid=row["ticket_code"], values=(
                row["ticket_code"], row["category"], device_label, STATUS_LABELS.get(row["status"], row["status"]),
                row["grade"], row["assigned_to"], row["created_at"][:19].replace("T", " "),
            ))
        self.status.set(f"Servisní centrum: načteno {len(rows)} zakázek.")

    def _service_center_selected_code(self):
        if not hasattr(self, "service_ticket_tree") or not self.service_ticket_tree.winfo_exists():
            return None
        selected = self.service_ticket_tree.selection()
        return selected[0] if selected else None

    def _service_center_select_ticket_code(self, code: str):
        if hasattr(self, "service_ticket_tree") and self.service_ticket_tree.winfo_exists() and self.service_ticket_tree.exists(code):
            self.service_ticket_tree.selection_set(code)
            self.service_ticket_tree.focus(code)
            self._service_center_on_ticket_selected()

    def _service_center_on_ticket_selected(self, _event=None):
        code = self._service_center_selected_code()
        if not code:
            return
        try:
            ticket = self.service_center.get_ticket(code)
        except ServiceCenterError as exc:
            self._set_text(self.service_ticket_detail, str(exc))
            return
        checks = ticket["checks"]
        passed = sum(1 for item in checks if item["result"] == "PASS")
        failed = sum(1 for item in checks if item["result"] == "FAIL")
        pending = sum(1 for item in checks if item["result"] == "NOT_TESTED")
        lines = [
            f"{ticket['ticket_code']}  |  {ticket['manufacturer']} {ticket['model']}",
            f"Typ: {ticket['category']}  |  Stav: {STATUS_LABELS.get(ticket['status'], ticket['status'])}  |  Grade: {ticket['grade']}",
            f"Serial: {ticket['serial'] or '—'}  |  IMEI1: {ticket['imei1'] or '—'}  |  IMEI2: {ticket['imei2'] or '—'}",
            f"Zákazník: {ticket['owner_name'] or '—'}  |  Kontakt: {ticket['owner_contact'] or '—'}  |  Technik: {ticket['assigned_to'] or '—'}",
            f"Checklist: PASS {passed}  |  FAIL {failed}  |  NEOTESTOVÁNO {pending}",
            f"Externí kontroly: {len(ticket['risk_checks'])}  |  Přílohy: {len(ticket['attachments'])}  |  Práce/díly: {len(ticket['work_items'])}",
            "", f"Závada / důvod: {ticket['issue_reported'] or '—'}", f"Příslušenství: {ticket['accessories'] or '—'}",
            f"Poznámky: {ticket['intake_notes'] or '—'}", "", "POSLEDNÍ UDÁLOSTI:",
        ]
        lines.extend(f"{event['created_at']} · {event['operator']} · {event['event_type']} · {event['details']}" for event in ticket["events"][-8:])
        self._set_text(self.service_ticket_detail, "\n".join(lines))
        self.service_grade_var.set(ticket["grade"])

    def _service_center_update_status(self):
        code = self._service_center_selected_code()
        if not code:
            messagebox.showinfo("Servisní centrum", "Vyber zakázku.", parent=self.root)
            return
        label = self.service_status_var.get()
        reverse = {value: key for key, value in STATUS_LABELS.items()}
        target = reverse.get(label, label)
        if not messagebox.askyesno("Změna stavu", f"Změnit stav zakázky {code} na {label}?", parent=self.root):
            return
        try:
            self.service_center.update_status(code, target, operator="local-operator")
        except ServiceCenterError as exc:
            messagebox.showerror("Změna stavu", str(exc), parent=self.root)
            return
        self._service_center_refresh_jobs()
        self._service_center_select_ticket_code(code)

    def _service_center_set_grade(self):
        code = self._service_center_selected_code()
        if not code:
            messagebox.showinfo("Servisní centrum", "Vyber zakázku.", parent=self.root)
            return
        try:
            self.service_center.set_grade(code, self.service_grade_var.get(), operator="local-operator")
            self._service_center_on_ticket_selected()
        except ServiceCenterError as exc:
            messagebox.showerror("Grade", str(exc), parent=self.root)

    def _service_center_assign(self):
        code = self._service_center_selected_code()
        if not code:
            messagebox.showinfo("Servisní centrum", "Vyber zakázku.", parent=self.root)
            return
        value = simpledialog.askstring("Přiřadit technika", "Jméno nebo ID technika:", parent=self.root)
        if value is None:
            return
        try:
            self.service_center.assign_ticket(code, value, operator="local-operator")
            self._service_center_refresh_jobs()
            self._service_center_select_ticket_code(code)
        except ServiceCenterError as exc:
            messagebox.showerror("Přiřazení", str(exc), parent=self.root)

    def _service_center_add_note(self):
        code = self._service_center_selected_code()
        if not code:
            messagebox.showinfo("Servisní centrum", "Vyber zakázku.", parent=self.root)
            return
        note = simpledialog.askstring("Poznámka", "Text poznámky:", parent=self.root)
        if not note:
            return
        self.service_center.add_note(code, note, operator="local-operator")
        self._service_center_on_ticket_selected()

    def _service_center_add_work_item(self):
        code = self._service_center_selected_code()
        if not code:
            messagebox.showinfo("Servisní centrum", "Vyber zakázku.", parent=self.root)
            return
        item_type = simpledialog.askstring("Díl / práce", "Typ položky: PART, LABOR nebo OTHER", initialvalue="PART", parent=self.root)
        if item_type is None:
            return
        item_type = item_type.upper().strip()
        description = simpledialog.askstring("Díl / práce", "Popis dílu nebo práce:", parent=self.root)
        if not description:
            return
        try:
            quantity = simpledialog.askfloat("Množství", "Množství:", initialvalue=1, minvalue=0.01, parent=self.root)
            if quantity is None:
                return
            cost = simpledialog.askfloat("Náklad", "Náklad za jednotku:", initialvalue=0, minvalue=0, parent=self.root)
            if cost is None:
                return
            price = simpledialog.askfloat("Cena", "Prodejní cena za jednotku:", initialvalue=cost, minvalue=0, parent=self.root)
            if price is None:
                return
            self.service_center.add_work_item(code, item_type, description, quantity=quantity, unit_cost=cost, unit_price=price, operator="local-operator")
            self._service_center_on_ticket_selected()
        except ServiceCenterError as exc:
            messagebox.showerror("Díl / práce", str(exc), parent=self.root)

    def _service_center_add_attachment(self):
        code = self._service_center_selected_code()
        if not code:
            messagebox.showinfo("Servisní centrum", "Vyber zakázku.", parent=self.root)
            return
        path = filedialog.askopenfilename(parent=self.root, title="Vyber fotografii nebo servisní přílohu",
            filetypes=(("Podporované soubory", "*.jpg *.jpeg *.png *.webp *.txt *.log *.pdf"), ("Vše", "*.*")))
        if not path:
            return
        stage = simpledialog.askstring("Příloha", "Fáze: INTAKE, BEFORE, AFTER nebo QC", initialvalue="BEFORE", parent=self.root)
        if stage is None:
            return
        caption = simpledialog.askstring("Příloha", "Popisek:", parent=self.root) or ""
        try:
            record = self.service_center.add_attachment(code, path, stage=stage, caption=caption, operator="local-operator")
            messagebox.showinfo("Příloha přidána", f"Uloženo: {record['path']}\nSHA-256: {record['sha256']}", parent=self.root)
            self._service_center_on_ticket_selected()
        except ServiceCenterError as exc:
            messagebox.showerror("Příloha", str(exc), parent=self.root)

    def _service_center_record_risk(self):
        code = self._service_center_selected_code()
        if not code:
            messagebox.showinfo("Externí screening", "Nejdřív vyber zakázku v záložce Zakázky.", parent=self.root)
            return
        reference = self.service_risk_reference.get().strip()
        provider = self.service_risk_provider.get()
        status = self.service_risk_status.get()
        if status in {"CLEAR", "FLAGGED"} and not reference:
            messagebox.showwarning("Externí screening", "Pro výsledek CLEAR/FLAGGED doplň reference/ID výsledku poskytovatele.", parent=self.root)
            return
        try:
            self.service_center.record_risk_check(code, provider, self.service_risk_type.get(), status,
                reference=reference, details="Výsledek zapsal operátor z externí služby.", operator="local-operator")
            messagebox.showinfo("Externí screening", f"Výsledek {status} byl uložen k zakázce {code}.", parent=self.root)
            self.service_tabs.select(1)
            self._service_center_select_ticket_code(code)
        except ServiceCenterError as exc:
            messagebox.showerror("Externí screening", str(exc), parent=self.root)

    def _service_center_edit_checklist(self):
        code = self._service_center_selected_code()
        if not code:
            messagebox.showinfo("Checklist", "Vyber zakázku.", parent=self.root)
            return
        ticket = self.service_center.get_ticket(code)
        dialog = tk.Toplevel(self.root)
        dialog.title(f"Diagnostický checklist · {code}")
        dialog.geometry("900x620")
        dialog.configure(bg=BG)
        tk.Label(dialog, text=f"{code} · {ticket['manufacturer']} {ticket['model']}", bg=BG, fg=TEXT,
                 font=("Segoe UI", 15, "bold")).pack(anchor="w", padx=16, pady=(14, 6))
        tree = ttk.Treeview(dialog, columns=("category", "label", "result"), show="headings", height=15)
        for key, label, width in (("category", "OBLAST", 160), ("label", "TEST / KONTROLA", 480), ("result", "VÝSLEDEK", 140)):
            tree.heading(key, text=label)
            tree.column(key, width=width, anchor="w")
        tree.pack(fill="both", expand=True, padx=16, pady=8)
        note_var = tk.StringVar()
        result_var = tk.StringVar(value="PASS")
        controls = tk.Frame(dialog, bg=BG)
        controls.pack(fill="x", padx=16, pady=8)
        ttk.Combobox(controls, textvariable=result_var, state="readonly", width=20, values=CHECK_RESULTS).pack(side="left", padx=(0, 8))
        ttk.Entry(controls, textvariable=note_var).pack(side="left", fill="x", expand=True, padx=8, ipady=4)
        code_map = {}
        for item in ticket["checks"]:
            tree.insert("", "end", iid=item["code"], values=(item["category"], item["label"], item["result"]))
            code_map[item["code"]] = item
        def selected_check(_event=None):
            selection = tree.selection()
            if selection:
                item = code_map[selection[0]]
                result_var.set(item["result"])
                note_var.set(item["note"])
        tree.bind("<<TreeviewSelect>>", selected_check)
        def save_check():
            selection = tree.selection()
            if not selection:
                messagebox.showinfo("Checklist", "Vyber položku checklistu.", parent=dialog)
                return
            check_code = selection[0]
            try:
                self.service_center.record_check(code, check_code, result_var.get(), note=note_var.get(), operator="local-operator")
                tree.set(check_code, "result", result_var.get())
                code_map[check_code]["result"] = result_var.get()
                code_map[check_code]["note"] = note_var.get()
                self._service_center_select_ticket_code(code)
            except ServiceCenterError as exc:
                messagebox.showerror("Checklist", str(exc), parent=dialog)
        self._button(controls, "Uložit výsledek", save_check, True).pack(side="left", padx=8)
        self._button(controls, "Zavřít", dialog.destroy).pack(side="right")
        tk.Label(dialog, text="PASS = prošlo · FAIL = závada · NOT_TESTED = neotestováno · NOT_APPLICABLE = nevztahuje se",
                 bg=BG, fg=MUTED, font=("Segoe UI", 8)).pack(anchor="w", padx=16, pady=(0, 12))

    def _service_center_export_report(self):
        code = self._service_center_selected_code()
        if not code:
            messagebox.showinfo("Export protokolu", "Vyber zakázku.", parent=self.root)
            return
        path = filedialog.asksaveasfilename(parent=self.root, title="Uložit inspekční protokol",
            defaultextension=".html", initialfile=f"{code}.html", filetypes=(("HTML protokol", "*.html"),))
        if not path:
            return
        try:
            output = self.service_center.export_html(code, path)
            self.status.set(f"Protokol exportován: {output}")
            messagebox.showinfo("Export protokolu", f"Protokol uložen:\n{output}", parent=self.root)
        except (ServiceCenterError, OSError) as exc:
            messagebox.showerror("Export protokolu", str(exc), parent=self.root)


    def _scrcpy_page(self):
        self.clear_content()
        self._section_heading(
            "Zrcadlení a ovládání Androidu",
            "Přenos obrazu a zvuku, ovládání klávesnicí/myší a nahrávání přes oficiální scrcpy. Funguje přes USB i bezdrátové ADB."
        )
        source = self._card(
            self.content, "1. Oficiální scrcpy",
            "Stáhni ZIP pouze z oficiálního projektu Genymobile, rozbal ho a vyber scrcpy.exe. ACID FLASH nespouští neověřené instalátory ani nestahuje spustitelné soubory automaticky."
        )
        source.pack(fill="x", pady=(0, 10))
        path_row = tk.Frame(source, bg=PANEL)
        path_row.pack(fill="x", padx=14, pady=(10, 12))
        self.scrcpy_path_var = tk.StringVar(value=self.scrcpy_manager.executable)
        tk.Entry(
            path_row, textvariable=self.scrcpy_path_var, bg=PANEL2, fg=TEXT,
            insertbackground=TEXT, relief="flat", font=("Segoe UI", 9),
        ).pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
        self._button(path_row, "Vybrat scrcpy.exe", self._scrcpy_browse).pack(side="left")
        self._button(path_row, "Ověřit verzi", self._scrcpy_probe, True).pack(side="left", padx=(8, 0))
        action_link = tk.Label(
            source, text="Oficiální scrcpy releases: github.com/Genymobile/scrcpy/releases",
            bg=PANEL, fg=ACCENT2, cursor="hand2", font=("Segoe UI", 8, "underline"),
        )
        action_link.pack(anchor="w", padx=14, pady=(0, 10))
        action_link.bind("<Button-1>", lambda _e: webbrowser.open("https://github.com/Genymobile/scrcpy/releases"))

        target = self._card(
            self.content, "2. Cílové Android zařízení",
            "Vyber přesné sériové číslo. Bezdrátové zařízení musí být nejprve spárované a připojené v záložce Správa zařízení → Bezdrátové ADB."
        )
        target.pack(fill="x", pady=(0, 10))
        target_row = tk.Frame(target, bg=PANEL)
        target_row.pack(fill="x", padx=14, pady=(10, 12))
        tk.Label(target_row, text="ADB serial", bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 8))
        ready = [d for d in self.devices if d.mode.casefold() == "adb" and d.state.casefold() in {"device", "connected"}]
        serials = [d.serial for d in ready]
        initial = self.selected_device.serial if self.selected_device and self.selected_device.serial in serials else (serials[0] if serials else "")
        self.scrcpy_device_var = tk.StringVar(value=initial)
        self.scrcpy_device_combo = ttk.Combobox(
            target_row, textvariable=self.scrcpy_device_var, values=serials,
            state="readonly", width=34,
        )
        self.scrcpy_device_combo.pack(side="left", padx=(0, 8))
        self._button(target_row, "Obnovit zařízení", self._scrcpy_refresh_devices).pack(side="left")

        options = self._card(
            self.content, "3. Kvalita a volby relace",
            "Vyšší rozlišení, bitrate a FPS zvyšují datový tok i zatížení počítače a telefonu."
        )
        options.pack(fill="x", pady=(0, 10))
        row1 = tk.Frame(options, bg=PANEL)
        row1.pack(fill="x", padx=14, pady=(10, 6))
        self.scrcpy_size_var = tk.StringVar(value="1920")
        self.scrcpy_fps_var = tk.StringVar(value="60")
        self.scrcpy_bitrate_var = tk.StringVar(value="8M")
        self.scrcpy_codec_var = tk.StringVar(value="h264")
        for label, variable, values, width in (
            ("Max. velikost", self.scrcpy_size_var, None, 9),
            ("FPS", self.scrcpy_fps_var, None, 7),
            ("Bitrate", self.scrcpy_bitrate_var, ["2M", "4M", "8M", "12M", "16M", "24M"], 9),
            ("Kodek", self.scrcpy_codec_var, ["h264", "h265", "av1"], 9),
        ):
            tk.Label(row1, text=label, bg=PANEL, fg=MUTED).pack(side="left", padx=(0, 5))
            if values is None:
                widget = tk.Entry(row1, textvariable=variable, width=width, bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat")
            else:
                widget = ttk.Combobox(row1, textvariable=variable, values=values, width=width, state="readonly")
            widget.pack(side="left", padx=(0, 14), ipady=4)
        row2 = tk.Frame(options, bg=PANEL)
        row2.pack(fill="x", padx=14, pady=(0, 10))
        self.scrcpy_audio_var = tk.BooleanVar(value=True)
        self.scrcpy_screen_off_var = tk.BooleanVar(value=False)
        self.scrcpy_record_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(row2, text="Přenášet zvuk (Android 11+)", variable=self.scrcpy_audio_var).pack(side="left", padx=(0, 14))
        ttk.Checkbutton(row2, text="Vypnout displej telefonu během relace", variable=self.scrcpy_screen_off_var).pack(side="left", padx=(0, 14))
        ttk.Checkbutton(row2, text="Nahrávat obrazovku", variable=self.scrcpy_record_var).pack(side="left")

        controls = self._card(
            self.content, "4. Spustit / ukončit",
            "Ukončit lze pouze relaci scrcpy, kterou spustila tato instance ACID FLASH. Ostatní procesy ani ADB relace se neukončují."
        )
        controls.pack(fill="x", pady=(0, 10))
        button_row = tk.Frame(controls, bg=PANEL)
        button_row.pack(fill="x", padx=14, pady=(10, 12))
        self._button(button_row, "Spustit zrcadlení a ovládání", self._scrcpy_start, True).pack(side="left")
        self._button(button_row, "Ukončit vlastní relaci", self._scrcpy_stop).pack(side="left", padx=8)
        self.scrcpy_status_var = tk.StringVar(
            value=f"Aktivní relace: {self.scrcpy_manager.active_serial}" if self.scrcpy_manager.is_running()
            else "Stav: připraveno. Vyber scrcpy.exe a autorizované ADB zařízení."
        )
        tk.Label(controls, textvariable=self.scrcpy_status_var, bg=PANEL, fg=ACCENT2, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=14, pady=(0, 12))

    def _scrcpy_browse(self):
        path = filedialog.askopenfilename(
            title="Vybrat scrcpy executable",
            filetypes=[("Windows executable", "scrcpy.exe"), ("Všechny soubory", "*.*")],
        )
        if path:
            self.scrcpy_path_var.set(path)
            self.scrcpy_manager.set_executable(path)
            self.settings_store.save({"scrcpy_path": path})
            self.saved_settings["scrcpy_path"] = path
            self.status.set("Cesta k scrcpy byla uložena.")

    def _scrcpy_probe(self):
        path = self.scrcpy_path_var.get().strip()
        self.scrcpy_manager.set_executable(path)
        try:
            version = self.scrcpy_manager.version()
            self.settings_store.save({"scrcpy_path": path})
            self.saved_settings["scrcpy_path"] = path
            self.scrcpy_status_var.set(f"Ověřeno: {version}")
            self.status.set("scrcpy executable bylo ověřeno.")
        except ScrcpyError as exc:
            self.scrcpy_status_var.set(f"Chyba: {exc}")
            messagebox.showerror("scrcpy", str(exc), parent=self.root)

    def _scrcpy_refresh_devices(self):
        self.refresh_devices()
        if not hasattr(self, "scrcpy_device_combo") or not self.scrcpy_device_combo.winfo_exists():
            return
        ready = [d.serial for d in self.devices if d.mode.casefold() == "adb" and d.state.casefold() in {"device", "connected"}]
        self.scrcpy_device_combo.configure(values=ready)
        if self.scrcpy_device_var.get() not in ready:
            self.scrcpy_device_var.set(ready[0] if ready else "")
        self.scrcpy_status_var.set(f"Autorizovaná ADB zařízení: {len(ready)}")

    def _scrcpy_start(self):
        serial = self.scrcpy_device_var.get().strip()
        if not serial:
            messagebox.showinfo("scrcpy", "Nejdřív obnov seznam a vyber autorizované ADB zařízení.", parent=self.root)
            return
        record_path = None
        if self.scrcpy_record_var.get():
            record_path = filedialog.asksaveasfilename(
                title="Uložit záznam obrazovky",
                defaultextension=".mp4",
                filetypes=[("MP4 video", "*.mp4"), ("MKV video", "*.mkv")],
            )
            if not record_path:
                return
        try:
            options = ScrcpyLaunchOptions(
                max_size=int(self.scrcpy_size_var.get()),
                max_fps=int(self.scrcpy_fps_var.get()),
                video_bit_rate=self.scrcpy_bitrate_var.get(),
                video_codec=self.scrcpy_codec_var.get(),
                audio=self.scrcpy_audio_var.get(),
                turn_screen_off=self.scrcpy_screen_off_var.get(),
                record_path=record_path,
            )
            self.scrcpy_manager.set_executable(self.scrcpy_path_var.get())
            self.scrcpy_manager.version()
            pid = self.scrcpy_manager.start(serial, options)
            self.settings_store.save({"scrcpy_path": self.scrcpy_path_var.get().strip()})
            self.scrcpy_status_var.set(f"Spuštěno pro {serial}. PID: {pid}")
            self.status.set(f"scrcpy běží pro zařízení {serial}.")
        except (ValueError, ScrcpyError) as exc:
            messagebox.showerror("scrcpy", str(exc), parent=self.root)
            self.scrcpy_status_var.set(f"Chyba: {exc}")

    def _scrcpy_stop(self):
        try:
            stopped = self.scrcpy_manager.stop()
            self.scrcpy_status_var.set("Vlastní scrcpy relace byla ukončena." if stopped else "Žádná vlastní scrcpy relace neběží.")
            self.status.set("scrcpy relace ukončena." if stopped else "Žádná vlastní scrcpy relace není aktivní.")
        except (OSError, subprocess.SubprocessError) as exc:
            messagebox.showerror("scrcpy", str(exc), parent=self.root)

    def _on_close(self):
        try:
            self._stop_android_logcat_stream(silent=True)
        except Exception:
            pass
        try:
            self._adb_device_watch_stop()
        except Exception:
            pass
        try:
            self.scrcpy_manager.stop()
        except Exception:
            pass
        try:
            self.service_center.close()
        except Exception:
            pass
        self.root.destroy()


    # ------------------------------------------------------------------
    # Root / recovery / Termux / Android platform engineering workspaces
    # ------------------------------------------------------------------
    def _magisk_workspace_page(self):
        self.clear_content()
        self._section_heading(
            "Magisk & Zygisk",
            "Správa MagiskSU modulů, statická kontrola Zygisk ZIP a kompatibilita root implementace.",
        )
        overview = self._card(
            self.content, "Magisk workspace",
            "Magisk poskytuje MagiskSU, moduly, MagiskBoot a Zygisk. Operace modulů probíhají jen na vybraném autorizovaném ADB zařízení a vyžadují schválený root přístup.",
        )
        overview.pack(fill="x", pady=(0, 10))
        row = tk.Frame(overview, bg=PANEL)
        row.pack(fill="x", padx=14, pady=10)
        self._button(row, "Načíst Magisk a moduly", self._magisk_workspace_refresh, True).pack(side="left")
        self._button(row, "Oficiální Magisk releases", lambda: webbrowser.open("https://github.com/topjohnwu/Magisk/releases")).pack(side="left", padx=8)
        self._button(row, "Český návod", lambda: webbrowser.open("https://github.com/waldwmar/ACID-FLASH/blob/main/ACID-Flash/docs/MAGISK_CZ.md")).pack(side="left", padx=8)

        module_card = self._card(
            self.content, "Nainstalované moduly",
            "Zapnutí/vypnutí a odebrání se plánuje pomocí značek Magisku pro příští start. ACID FLASH nemaže složky modulů ručně ani nespouští jejich instalační skripty.",
        )
        module_card.pack(fill="both", expand=True, pady=(0, 10))
        cols = ("module_id", "name", "version", "state")
        self.magisk_modules_tree = ttk.Treeview(module_card, columns=cols, show="headings", height=7)
        for col, label, width in [
            ("module_id", "ID MODULU", 210), ("name", "NÁZEV", 230),
            ("version", "VERZE", 120), ("state", "STAV", 190),
        ]:
            self.magisk_modules_tree.heading(col, text=label)
            self.magisk_modules_tree.column(col, width=width, anchor="w")
        self.magisk_modules_tree.pack(fill="both", expand=True, padx=14, pady=10)
        self.magisk_module_state_map = {}
        actions = tk.Frame(module_card, bg=PANEL)
        actions.pack(fill="x", padx=14, pady=(0, 12))
        self._button(actions, "Zapnout", lambda: self._magisk_workspace_action("enable")).pack(side="left")
        self._button(actions, "Vypnout", lambda: self._magisk_workspace_action("disable")).pack(side="left", padx=8)
        self._button(actions, "Naplánovat odebrání", lambda: self._magisk_workspace_action("remove")).pack(side="left", padx=8)

        zygisk_card = self._card(
            self.content, "Zygisk / Zygisk Next – kontrola ZIP",
            "Statická inspekce module.prop, podporovaných ABI, požadavků a kontrolního součtu. Žádné shell skripty z ZIPu se nespouštějí.",
        )
        zygisk_card.pack(fill="x", pady=(0, 10))
        self.magisk_zygisk_path_var = tk.StringVar()
        zrow = tk.Frame(zygisk_card, bg=PANEL)
        zrow.pack(fill="x", padx=14, pady=10)
        tk.Entry(zrow, textvariable=self.magisk_zygisk_path_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
        self._button(zrow, "Vybrat ZIP", self._magisk_zygisk_pick).pack(side="left")
        self._button(zrow, "Analyzovat", self._magisk_zygisk_inspect, True).pack(side="left", padx=8)
        self.magisk_zygisk_output = tk.Text(zygisk_card, height=8, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat", font=("Consolas", 9), wrap="word")
        self.magisk_zygisk_output.pack(fill="x", padx=14, pady=(0, 12))
        self.magisk_zygisk_output.insert("1.0", "Zygisk Next je samostatná implementace Zygisk pro Magisk/KernelSU. U Magisku musí být vestavěný Zygisk vypnutý a nesmí běžet konkurenční root implementace.")
        self.magisk_zygisk_output.configure(state="disabled")

        note = self._card(
            self.content, "Důležité upozornění",
            "Změny stavových značek modulu se projeví při příštím restartu. Modul může být pro systém kritický; před vypnutím nebo odebráním si ověř jeho účel a měj připravenou obnovu zařízení.",
        )
        note.pack(fill="x")

    def _magisk_workspace_refresh(self):
        device = self._selected_device_for(mode="ADB", require_ready=True)
        if not device:
            return
        self._magisk_workspace_serial = device.serial
        self._start_background_task(
            "Kontrola MagiskSU a modulů",
            lambda: self.magisk_workspace.inspect_device(device.serial),
            self._magisk_workspace_refresh_done,
        )

    def _magisk_workspace_refresh_done(self, report, error):
        tree = getattr(self, "magisk_modules_tree", None)
        if tree is None or not tree.winfo_exists():
            return
        tree.delete(*tree.get_children())
        self.magisk_module_state_map = {}
        if error:
            self.status.set("Magisk kontrola selhala.")
            messagebox.showerror("Magisk", str(error), parent=self.root)
            return
        for item in report.modules:
            tree.insert("", "end", iid=item.module_id, values=(item.module_id, item.name, item.version, item.state))
            self.magisk_module_state_map[item.module_id] = item
        summary = (
            f"Zařízení: {report.serial}\nMagisk: {report.magisk_version}\n"
            f"Magisk path: {report.magisk_path or 'nezjištěno'}\n"
            f"Root dostupný: {'ano' if report.root_available else 'ne'}\n"
            f"Modulů: {len(report.modules)}\n\n{report.note}"
        )
        self.status.set(f"Magisk: {len(report.modules)} modulů načteno.")
        messagebox.showinfo("Magisk preflight", summary, parent=self.root)

    def _magisk_workspace_action(self, action):
        tree = getattr(self, "magisk_modules_tree", None)
        selected = tree.selection() if tree and tree.winfo_exists() else ()
        if not selected:
            messagebox.showinfo("Magisk", "Vyber nejprve modul ze seznamu.", parent=self.root)
            return
        module_id = selected[0]
        device = self._selected_device_for(mode="ADB", require_ready=True)
        if not device:
            return
        if action == "enable":
            label = "zapnout"
            task = lambda: self.magisk_workspace.set_module_enabled(device.serial, module_id, True)
        elif action == "disable":
            label = "vypnout"
            task = lambda: self.magisk_workspace.set_module_enabled(device.serial, module_id, False)
        else:
            label = "naplánovat odebrání"
            task = lambda: self.magisk_workspace.request_module_uninstall(device.serial, module_id)
        if not messagebox.askyesno(
            "Potvrdit změnu Magisk modulu",
            f"Opravdu chceš {label} modul {module_id} na zařízení {device.serial}?\n\n"
            "Změna se projeví až při dalším startu Androidu. Zkontroluj, zda modul není nezbytný pro start systému.",
            icon="warning", parent=self.root,
        ):
            return
        self._start_background_task("Magisk module action", task, self._magisk_workspace_action_done)

    def _magisk_workspace_action_done(self, result, error):
        if error:
            messagebox.showerror("Magisk modul", str(error), parent=self.root)
            self.status.set("Změna Magisk modulu selhala.")
        else:
            messagebox.showinfo("Magisk modul", str(result), parent=self.root)
            self.status.set("Změna Magisk modulu byla naplánována.")
            self._magisk_workspace_refresh()

    def _root_platform_manager_page(self):
        self.clear_content()
        self._section_heading(
            "Root Platform Manager",
            "Jednotná správa modulů Magisk, KernelSU a APatch s kontrolou cílového správce.",
        )
        overview = self._card(
            self.content, "Bezpečný root workspace",
            "Používej pouze na zařízení, které vlastníš nebo máš oprávnění spravovat. Modulové instalační skripty se spouštějí na telefonu s root oprávněním; mohou změnit systém nebo způsobit bootloop. ACID FLASH je na počítači nespouští a automaticky nerestartuje zařízení.",
        )
        overview.pack(fill="x", pady=(0, 10))

        controls = self._card(
            self.content, "1. Detekce root správců a modulů",
            "Kontrola vyžaduje autorizované ADB a root přístup schválený na telefonu. Pokud jsou nalezeny více než jeden správce, zvol cílový správce ručně.",
        )
        controls.pack(fill="x", pady=(0, 10))
        row = tk.Frame(controls, bg=PANEL)
        row.pack(fill="x", padx=14, pady=10)
        self._button(row, "Načíst správce a moduly", self._root_platform_refresh, True).pack(side="left")
        tk.Label(row, text="Cílový správce", bg=PANEL, fg=TEXT).pack(side="left", padx=(18, 8))
        self.root_platform_provider_var = tk.StringVar(value="")
        self.root_platform_provider_combo = ttk.Combobox(
            row, textvariable=self.root_platform_provider_var,
            values=(), state="readonly", width=18,
        )
        self.root_platform_provider_combo.pack(side="left")
        self.root_platform_provider_combo.set("")

        modules = self._card(
            self.content, "2. Moduly v /data/adb/modules",
            "Inventář čte module.prop a značky disable/remove/update. Neprovádí instalaci ani nespouští skripty.",
        )
        modules.pack(fill="both", expand=True, pady=(0, 10))
        cols = ("module_id", "name", "version", "state")
        self.root_platform_modules_tree = ttk.Treeview(modules, columns=cols, show="headings", height=7)
        for col, label, width in [
            ("module_id", "ID MODULU", 210), ("name", "NÁZEV", 240),
            ("version", "VERZE", 120), ("state", "STAV", 190),
        ]:
            self.root_platform_modules_tree.heading(col, text=label)
            self.root_platform_modules_tree.column(col, width=width, anchor="w")
        self.root_platform_modules_tree.pack(fill="both", expand=True, padx=14, pady=10)
        actions = tk.Frame(modules, bg=PANEL)
        actions.pack(fill="x", padx=14, pady=(0, 12))
        self._button(actions, "Zapnout", lambda: self._root_platform_module_action("enable")).pack(side="left")
        self._button(actions, "Vypnout", lambda: self._root_platform_module_action("disable")).pack(side="left", padx=7)
        self._button(actions, "Naplánovat odebrání", lambda: self._root_platform_module_action("uninstall")).pack(side="left", padx=7)
        self._button(actions, "Vrátit odebrání", lambda: self._root_platform_module_action("undo")).pack(side="left", padx=7)

        install = self._card(
            self.content, "3. Kontrola a instalace modulu ZIP",
            "ZIP se staticky zkontroluje včetně module.prop, hashů, cest a rizikových vzorů. Po výslovném potvrzení se předá nativnímu CLI vybraného správce.",
        )
        install.pack(fill="x", pady=(0, 10))
        self.root_platform_archive_var = tk.StringVar(value="")
        self.root_platform_archive_report = None
        install_row = tk.Frame(install, bg=PANEL)
        install_row.pack(fill="x", padx=14, pady=10)
        tk.Entry(
            install_row, textvariable=self.root_platform_archive_var,
            bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat",
        ).pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
        self._button(install_row, "Vybrat ZIP", self._root_platform_archive_pick).pack(side="left")
        self._button(install_row, "Analyzovat", self._root_platform_archive_inspect, True).pack(side="left", padx=7)
        install_actions = tk.Frame(install, bg=PANEL)
        install_actions.pack(fill="x", padx=14, pady=(0, 10))
        self._button(install_actions, "Instalovat přes vybraného správce", self._root_platform_install).pack(side="left")

        self.root_platform_output = tk.Text(
            self.content, height=10, bg=PANEL, fg=TEXT, insertbackground=TEXT,
            relief="flat", font=("Consolas", 9), wrap="word",
        )
        self.root_platform_output.pack(fill="both", expand=True, padx=4, pady=(0, 8))
        self.root_platform_output.insert(
            "1.0",
            "Nejdřív načti root správce a moduly.\n\n"
            "Podporovaní správci: Magisk (magisk), KernelSU (ksud), APatch (apd).\n"
            "Instalaci modulu prováděj pouze po kontrole varování a SHA-256.\n",
        )
        self._root_platform_report = None
        self._root_platform_module_map = {}

    def _root_platform_refresh(self):
        device = self._selected_device_for(mode="ADB", require_ready=True)
        if not device:
            return
        self._root_platform_serial = device.serial
        self._start_background_task(
            "Detekce Magisk / KernelSU / APatch",
            lambda: self.root_platform_manager.inspect_device(device.serial),
            self._root_platform_refresh_done,
        )

    def _root_platform_refresh_done(self, report, error):
        tree = getattr(self, "root_platform_modules_tree", None)
        output = getattr(self, "root_platform_output", None)
        if tree is None or not tree.winfo_exists():
            return
        tree.delete(*tree.get_children())
        self._root_platform_module_map = {}
        if error:
            self.status.set("Root Platform Manager: kontrola selhala.")
            if output and output.winfo_exists():
                self._set_text(output, f"KONTROLA SELHALA\n{error}")
            messagebox.showerror("Root Platform Manager", str(error), parent=self.root)
            return
        self._root_platform_report = report
        providers = [item.provider_id for item in report.providers]
        combo = getattr(self, "root_platform_provider_combo", None)
        if combo is not None and combo.winfo_exists():
            combo.configure(values=providers)
            # A single detected provider is unambiguous. Multiple providers require
            # a deliberate manual choice and therefore stay unselected.
            self.root_platform_provider_var.set(providers[0] if len(providers) == 1 else "")
        for item in report.modules:
            tree.insert("", "end", iid=item.module_id, values=(item.module_id, item.name, item.version, item.state))
            self._root_platform_module_map[item.module_id] = item
        lines = [
            "ROOT PLATFORM PREFLIGHT", "=" * 64,
            f"Zařízení: {report.serial}",
            f"Root dostupný: {'ano' if report.root_available else 'ne'}",
            "Nalezení správci:",
        ]
        lines.extend(
            f"• {item.provider_id}: {item.cli_name} ({item.executable})"
            for item in report.providers
        )
        if not report.providers:
            lines.append("• Nebyl nalezen žádný podporovaný root správce.")
        lines.extend(["", f"Modulů: {len(report.modules)}", report.note])
        self._set_text(output, "\n".join(lines))
        self.status.set(f"Root Platform Manager: {len(report.providers)} správců, {len(report.modules)} modulů.")

    def _root_platform_archive_pick(self):
        path = filedialog.askopenfilename(
            title="Vybrat root modul ZIP",
            filetypes=[("Modul ZIP", "*.zip"), ("Všechny soubory", "*.*")],
        )
        if path:
            self.root_platform_archive_var.set(path)
            self.root_platform_archive_report = None

    def _root_platform_archive_inspect(self):
        path = self.root_platform_archive_var.get().strip()
        if not path:
            messagebox.showinfo("Root Platform Manager", "Vyber nejprve ZIP modulu.", parent=self.root)
            return
        try:
            report = self.root_platform_manager.inspect_module_archive(path)
            self.root_platform_archive_report = report
            lines = [
                "STATICKÁ KONTROLA MODULU", "=" * 64,
                f"Název: {report.name or report.module_id}",
                f"ID: {report.module_id}",
                f"Verze: {report.version} ({report.version_code})",
                f"Autor: {report.author or 'neuveden'}",
                f"SHA-256: {report.sha256}",
                f"Položek ZIP: {report.entries}",
                "", "Varování:",
                *([f"• {item}" for item in report.warnings] or ["• Nebyla nalezena heuristická varování."]),
                "", "Statická kontrola není antivirus a nezaručuje bezpečnost modulu.",
                "Instalační skripty budou spuštěny na telefonu s root oprávněním.",
            ]
            self._set_text(self.root_platform_output, "\n".join(lines))
            self.status.set(f"Modul {report.module_id} byl analyzován.")
        except RootPlatformManagerError as exc:
            self.root_platform_archive_report = None
            messagebox.showerror("Kontrola modulu", str(exc), parent=self.root)

    def _root_platform_install(self):
        report = getattr(self, "root_platform_archive_report", None)
        path = self.root_platform_archive_var.get().strip()
        provider_id = self.root_platform_provider_var.get().strip()
        if not report or not path:
            messagebox.showinfo("Root Platform Manager", "Nejdřív vyber a analyzuj ZIP modulu.", parent=self.root)
            return
        if not provider_id:
            messagebox.showinfo("Root Platform Manager", "Vyber cílového správce. Při více správcích se volba neprovádí automaticky.", parent=self.root)
            return
        device = self._selected_device_for(mode="ADB", require_ready=True)
        if not device:
            return
        warnings = "\n".join(f"• {item}" for item in report.warnings) or "• Heuristická varování nebyla nalezena."
        detail = (
            f"Instalovat modul {report.name or report.module_id}?\n\n"
            f"ID: {report.module_id}\nSprávce: {provider_id}\nZařízení: {device.serial}\n"
            f"SHA-256: {report.sha256}\n\n{warnings}\n\n"
            "Instalační skripty poběží na Androidu s root oprávněním a mohou změnit systém nebo způsobit bootloop."
        )
        if not messagebox.askyesno("Potvrdit instalaci root modulu", detail, icon="warning", parent=self.root):
            return
        self._start_background_task(
            "Instalace root modulu",
            lambda: self.root_platform_manager.install_module(
                device.serial, provider_id, path, confirmed=True,
            ),
            self._root_platform_operation_done,
        )

    def _root_platform_module_action(self, action):
        tree = getattr(self, "root_platform_modules_tree", None)
        selected = tree.selection() if tree and tree.winfo_exists() else ()
        if not selected:
            messagebox.showinfo("Root Platform Manager", "Vyber modul ze seznamu.", parent=self.root)
            return
        provider_id = self.root_platform_provider_var.get().strip()
        if not provider_id:
            messagebox.showinfo("Root Platform Manager", "Vyber cílového root správce.", parent=self.root)
            return
        device = self._selected_device_for(mode="ADB", require_ready=True)
        if not device:
            return
        module_id = selected[0]
        labels = {
            "enable": ("zapnout", lambda: self.root_platform_manager.set_module_enabled(device.serial, provider_id, module_id, True)),
            "disable": ("vypnout", lambda: self.root_platform_manager.set_module_enabled(device.serial, provider_id, module_id, False)),
            "uninstall": ("naplánovat odebrání", lambda: self.root_platform_manager.request_module_uninstall(device.serial, provider_id, module_id)),
            "undo": ("vrátit naplánované odebrání", lambda: self.root_platform_manager.undo_module_uninstall(device.serial, provider_id, module_id)),
        }
        if action not in labels:
            return
        label, task = labels[action]
        if not messagebox.askyesno(
            "Potvrdit správu root modulu",
            f"Opravdu chceš {label} modul {module_id}?\n\nSprávce: {provider_id}\nZařízení: {device.serial}\n\n"
            "Změna může ovlivnit start Androidu. Před pokračováním měj připravenou obnovu zařízení.",
            icon="warning", parent=self.root,
        ):
            return
        self._start_background_task("Root module action", task, self._root_platform_operation_done)

    def _root_platform_operation_done(self, result, error):
        if error:
            messagebox.showerror("Root Platform Manager", str(error), parent=self.root)
            self.status.set("Operace root modulu selhala.")
        else:
            messagebox.showinfo("Root Platform Manager", str(result), parent=self.root)
            self.status.set("Operace root modulu dokončena. Restart nebyl spuštěn.")
            self._root_platform_refresh()

    def _magisk_zygisk_pick(self):
        path = filedialog.askopenfilename(
            title="Vybrat Zygisk Next ZIP",
            filetypes=[("Magisk module ZIP", "*.zip"), ("Všechny soubory", "*.*")],
        )
        if path:
            self.magisk_zygisk_path_var.set(path)

    def _magisk_zygisk_inspect(self):
        path = self.magisk_zygisk_path_var.get().strip()
        if not path:
            self._magisk_zygisk_pick()
            path = self.magisk_zygisk_path_var.get().strip()
        if not path:
            return
        try:
            report = inspect_zygisk_module(path)
            generic = MagiskModuleInspector.inspect(path)
            lines = [
                "Zygisk module report", "=" * 58,
                f"Název: {report.name}", f"ID: {report.module_id}",
                f"Verze: {report.version} ({report.version_code})",
                f"Minimální Magisk: {report.minimum_magisk_version}",
                f"ABI: {', '.join(report.architectures) or 'neuvedena'}",
                f"SHA-256 ZIP: {report.sha256}",
                f"Vnitřní SHA-256 soubory ověřeny: {report.embedded_checksums_valid}",
                "Vnitřní checksum chyby: " + (", ".join(report.embedded_checksums_invalid) or "žádné"),
                "", "Požadavky z README:",
                *[f"• {item}" for item in report.requirements],
                "", "Heuristická kontrola skriptů:",
                *[f"• {item}" for item in generic.warnings],
                "", "Upozornění:",
                *[f"• {item}" for item in report.warnings],
                "", "Kontrola neinstaluje, nerozbaluje do telefonu a nespouští ZIP.",
            ]
            self._set_text(self.magisk_zygisk_output, "\n".join(lines))
        except MagiskWorkspaceError as exc:
            self._set_text(self.magisk_zygisk_output, f"ANALÝZA SELHALA\n{exc}")

    def _twrp_workspace_page(self):
        self.clear_content()
        self._section_heading(
            "TWRP & Recovery",
            "Inspekce TWRP manifestu, ověření recovery/boot/vendor_boot oddílů a generátor build skriptu pro konkrétní codename.",
        )
        manifest_card = self._card(
            self.content, "Repo manifest",
            "Přiložený manifest platform_manifest_twrp_aosp branch twrp-12.1 je zdrojová definice repozitářů, nikoli hotový recovery image.",
        )
        manifest_card.pack(fill="x", pady=(0, 10))
        self.twrp_manifest_path_var = tk.StringVar()
        row = tk.Frame(manifest_card, bg=PANEL)
        row.pack(fill="x", padx=14, pady=10)
        tk.Entry(row, textvariable=self.twrp_manifest_path_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat").pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
        self._button(row, "Vybrat manifest ZIP/XML", self._twrp_manifest_pick).pack(side="left")
        self._button(row, "Analyzovat manifest", self._twrp_manifest_inspect, True).pack(side="left", padx=8)
        self.twrp_manifest_output = tk.Text(manifest_card, height=7, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat", font=("Consolas", 9), wrap="word")
        self.twrp_manifest_output.pack(fill="x", padx=14, pady=(0, 12))
        self.twrp_manifest_output.insert("1.0", "Vyber přiložený ZIP s default.xml nebo soubor manifestu. Nástroj pouze čte XML.")
        self.twrp_manifest_output.configure(state="disabled")

        build_card = self._card(
            self.content, "Generátor TWRP build skriptu",
            "Příprava probíhá přes AOSP Repo v Linuxu/WSL. Kód se automaticky nestahuje ani nekompiluje; ACID FLASH pouze vytvoří skript.",
        )
        build_card.pack(fill="x", pady=(0, 10))
        self.twrp_codename_var = tk.StringVar()
        self.twrp_branch_var = tk.StringVar(value="twrp-12.1")
        self.twrp_workspace_var = tk.StringVar(value="twrp-build")
        self.twrp_target_var = tk.StringVar(value="recovery")
        form = tk.Frame(build_card, bg=PANEL)
        form.pack(fill="x", padx=14, pady=10)
        tk.Label(form, text="Codename zařízení", bg=PANEL, fg=TEXT).grid(row=0, column=0, sticky="w")
        tk.Entry(form, textvariable=self.twrp_codename_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat", width=22).grid(row=0, column=1, padx=8, pady=4)
        tk.Label(form, text="Větev manifestu", bg=PANEL, fg=TEXT).grid(row=0, column=2, sticky="w")
        tk.Entry(form, textvariable=self.twrp_branch_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat", width=18).grid(row=0, column=3, padx=8, pady=4)
        tk.Label(form, text="Pracovní složka", bg=PANEL, fg=TEXT).grid(row=1, column=0, sticky="w")
        tk.Entry(form, textvariable=self.twrp_workspace_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat", width=22).grid(row=1, column=1, padx=8, pady=4)
        tk.Label(form, text="Cíl výstupu", bg=PANEL, fg=TEXT).grid(row=1, column=2, sticky="w")
        ttk.Combobox(form, textvariable=self.twrp_target_var, values=("recovery", "boot", "vendor_boot"), state="readonly", width=16).grid(row=1, column=3, padx=8, pady=4)
        self._button(build_card, "Vygenerovat a uložit build_twrp.sh", self._twrp_build_plan, True).pack(anchor="w", padx=14, pady=(0, 12))

        fastboot_card = self._card(
            self.content, "Rozložení recovery oddílů zařízení",
            "Read-only dotazy Fastboot getvar. Výstup neprokazuje kompatibilitu obrazu; vždy je potřeba přesné device tree a codename.",
        )
        fastboot_card.pack(fill="x", pady=(0, 10))
        self.twrp_fastboot_output = tk.Text(fastboot_card, height=6, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat", font=("Consolas", 9), wrap="word")
        self.twrp_fastboot_output.pack(fill="x", padx=14, pady=10)
        self._button(fastboot_card, "Zkontrolovat oddíly vybraného Fastboot zařízení", self._twrp_fastboot_inspect).pack(anchor="w", padx=14, pady=(0, 12))
        self._button(self.content, "Oficiální TWRP", lambda: webbrowser.open("https://twrp.me/")).pack(anchor="w")

    def _twrp_manifest_pick(self):
        path = filedialog.askopenfilename(
            title="Vybrat TWRP manifest",
            filetypes=[("Manifest archive/XML", "*.zip *.xml"), ("Všechny soubory", "*.*")],
        )
        if path:
            self.twrp_manifest_path_var.set(path)

    def _twrp_manifest_inspect(self):
        path = self.twrp_manifest_path_var.get().strip()
        if not path:
            self._twrp_manifest_pick()
            path = self.twrp_manifest_path_var.get().strip()
        if not path:
            return
        try:
            report = TWRPWorkspace.inspect_manifest(path)
            lines = [
                "TWRP REPO MANIFEST", "=" * 54,
                f"Soubor: {report.source_path}", f"Větev: {report.branch}",
                f"Výchozí revision: {report.revision}", f"Repo projekty: {report.project_count}",
                f"bootable/recovery: {'ano' if report.has_recovery_project else 'ne / nenalezeno'}",
                "", "Poznámky:", *[f"• {item}" for item in report.notes],
            ]
            self._set_text(self.twrp_manifest_output, "\n".join(lines))
        except TWRPWorkspaceError as exc:
            self._set_text(self.twrp_manifest_output, f"MANIFEST ANALÝZA SELHALA\n{exc}")

    def _twrp_build_plan(self):
        try:
            plan = TWRPWorkspace.build_plan(
                self.twrp_codename_var.get(), self.twrp_target_var.get(),
                self.twrp_branch_var.get(), self.twrp_workspace_var.get(),
            )
        except TWRPWorkspaceError as exc:
            messagebox.showerror("TWRP build plan", str(exc), parent=self.root)
            return
        output = filedialog.asksaveasfilename(
            title="Uložit TWRP build skript", defaultextension=".sh",
            initialfile=f"build_twrp_{plan.codename}.sh",
            filetypes=[("Bash script", "*.sh"), ("Všechny soubory", "*.*")],
        )
        if not output:
            return
        Path(output).write_text(plan.script, encoding="utf-8", newline="\n")
        messagebox.showinfo(
            "TWRP build plan",
            f"Skript byl uložen:\n{output}\n\nCíl: {plan.target}\nCodename: {plan.codename}\n\n"
            "Spouštěj jej v odpovídajícím Linux/WSL build prostředí až po ověření device tree, zdrojů a kompatibility.",
            parent=self.root,
        )
        self.status.set("TWRP build skript vygenerován.")

    def _twrp_fastboot_inspect(self):
        device = self._selected_device_for(mode="Fastboot", require_ready=True)
        if not device:
            return
        self._start_background_task(
            "TWRP Fastboot layout",
            lambda: self.twrp_workspace.inspect_fastboot_layout(device.serial),
            self._twrp_fastboot_inspect_done,
        )

    def _twrp_fastboot_inspect_done(self, report, error):
        if error:
            self._set_text(self.twrp_fastboot_output, f"KONTROLA SELHALA\n{error}")
            return
        lines = [f"Zařízení: {report.serial}", "Přítomné oddíly: " + (", ".join(report.present) or "žádné potvrzené")]
        lines.append("Nenalezené: " + (", ".join(report.unavailable) or "žádné"))
        lines.append(report.note)
        self._set_text(self.twrp_fastboot_output, "\n\n".join(lines))

    def _termux_workspace_page(self):
        self.clear_content()
        self._section_heading(
            "Termux & CLI",
            "Kontrola Termux aplikace a pluginů, kompatibility podpisů APK a generování českých instalačních skriptů.",
        )
        status_card = self._card(
            self.content, "Termux ekosystém",
            "Termux je linuxové prostředí pro Android. Základní aplikace a její pluginy musí být instalovány ze stejného distribučního zdroje, protože používají společné podpisové klíče.",
        )
        status_card.pack(fill="x", pady=(0, 10))
        row = tk.Frame(status_card, bg=PANEL)
        row.pack(fill="x", padx=14, pady=10)
        self._button(row, "Detekovat Termux a pluginy", self._termux_inspect_device, True).pack(side="left")
        self._button(row, "Oficiální Termux GitHub", lambda: webbrowser.open("https://github.com/termux/termux-app")).pack(side="left", padx=8)
        self._button(row, "Termux packages", lambda: webbrowser.open("https://github.com/termux/termux-packages")).pack(side="left", padx=8)
        self.termux_device_output = tk.Text(status_card, height=8, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat", font=("Consolas", 9), wrap="word")
        self.termux_device_output.pack(fill="x", padx=14, pady=(0, 12))
        self.termux_device_output.insert("1.0", "Vyber zařízení v ADB režimu a spusť detekci.")
        self.termux_device_output.configure(state="disabled")

        package_card = self._card(
            self.content, "Generátor české instalační sady Termux",
            "Zaškrtni pouze požadované balíčky. Výsledný shell skript se uloží do souboru; nic se automaticky nespouští na telefonu.",
        )
        package_card.pack(fill="x", pady=(0, 10))
        self.termux_package_vars = {}
        grid = tk.Frame(package_card, bg=PANEL)
        grid.pack(fill="x", padx=14, pady=10)
        for index, (package, label) in enumerate(TermuxWorkspace.PACKAGES.items()):
            var = tk.BooleanVar(value=package in {"git", "python", "openssh", "curl"})
            self.termux_package_vars[package] = var
            tk.Checkbutton(
                grid, text=f"{label} ({package})", variable=var, bg=PANEL, fg=TEXT,
                activebackground=PANEL, activeforeground=TEXT, selectcolor=PANEL2,
            ).grid(row=index // 3, column=index % 3, sticky="w", padx=6, pady=3)
        self.termux_update_first_var = tk.BooleanVar(value=True)
        self.termux_upgrade_var = tk.BooleanVar(value=False)
        opts = tk.Frame(package_card, bg=PANEL)
        opts.pack(fill="x", padx=14, pady=(0, 8))
        tk.Checkbutton(opts, text="Nejdřív pkg update", variable=self.termux_update_first_var, bg=PANEL, fg=TEXT, activebackground=PANEL, selectcolor=PANEL2).pack(side="left")
        tk.Checkbutton(opts, text="Také pkg upgrade", variable=self.termux_upgrade_var, bg=PANEL, fg=TEXT, activebackground=PANEL, selectcolor=PANEL2).pack(side="left", padx=12)
        self._button(package_card, "Vygenerovat setup.sh", self._termux_generate_script, True).pack(anchor="w", padx=14, pady=(0, 12))

        deploy_card = self._card(
            self.content, "Přenos skriptu a kontrola podpisů",
            "Přenos pouze zkopíruje .sh do Download. V Termuxu nejprve spusť termux-setup-storage a skript ručně zkontroluj. Podpisy ověř před instalací pluginů.",
        )
        deploy_card.pack(fill="x")
        deploy_row = tk.Frame(deploy_card, bg=PANEL)
        deploy_row.pack(fill="x", padx=14, pady=10)
        self._button(deploy_row, "Přenést vybraný setup.sh na telefon", self._termux_stage_script).pack(side="left")
        self._button(deploy_row, "Porovnat podpisy Termux APK", self._termux_compare_signatures, True).pack(side="left", padx=8)
        self.termux_signer_path_var = tk.StringVar()
        signer_row = tk.Frame(deploy_card, bg=PANEL)
        signer_row.pack(fill="x", padx=14, pady=(0, 10))
        tk.Label(signer_row, text="apksigner:", bg=PANEL, fg=MUTED).pack(side="left")
        tk.Entry(signer_row, textvariable=self.termux_signer_path_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat").pack(side="left", fill="x", expand=True, ipady=6, padx=8)
        self._button(signer_row, "Vybrat", self._termux_pick_apksigner).pack(side="left")
        self.termux_last_script_path = None
        self.termux_last_serial = None

    def _termux_inspect_device(self):
        device = self._selected_device_for(mode="ADB", require_ready=True)
        if not device:
            return
        self.termux_last_serial = device.serial
        self._start_background_task(
            "Termux plugin inspection",
            lambda: self.termux_workspace.inspect_device(device.serial),
            self._termux_inspect_done,
        )

    def _termux_inspect_done(self, packages, error):
        if error:
            self._set_text(self.termux_device_output, f"DETEKCE SELHALA\n{error}")
            return
        lines = ["TERMUX PACKAGE STATUS", "=" * 58]
        for item in packages:
            state = "INSTALOVÁNO" if item.installed else "není nainstalováno"
            version = f" | {item.version_name} ({item.version_code})" if item.version_name else ""
            lines.append(f"{item.name} [{item.package_id}]: {state}{version}")
            lines.append(f"  {item.note}")
        lines.extend([
            "",
            "Důležité: všechny Termux aplikace/pluginy musí být podepsány stejným distribučním klíčem.",
            "Při změně F-Droid ↔ GitHub nejprve zálohuj Termux data a odinstaluj všechny Termux pluginy podle oficiálního návodu.",
        ])
        self._set_text(self.termux_device_output, "\n".join(lines))
        self.status.set("Termux pluginy zkontrolovány.")

    def _termux_generate_script(self):
        selected = [name for name, var in self.termux_package_vars.items() if var.get()]
        try:
            script = TermuxWorkspace.generate_setup_script(
                selected, self.termux_update_first_var.get(), self.termux_upgrade_var.get()
            )
        except TermuxWorkspaceError as exc:
            messagebox.showerror("Termux", str(exc), parent=self.root)
            return
        target = filedialog.asksaveasfilename(
            title="Uložit Termux setup.sh", defaultextension=".sh",
            initialfile="acid-termux-setup.sh",
            filetypes=[("Shell script", "*.sh"), ("Všechny soubory", "*.*")],
        )
        if not target:
            return
        Path(target).write_text(script, encoding="utf-8", newline="\n")
        self.termux_last_script_path = target
        messagebox.showinfo("Termux", f"Skript byl uložen:\n{target}\n\nPřed spuštěním jej otevři a zkontroluj.", parent=self.root)
        self.status.set("Termux setup skript vygenerován.")

    def _termux_stage_script(self):
        device = self._selected_device_for(mode="ADB", require_ready=True)
        if not device:
            return
        path = self.termux_last_script_path
        if not path or not Path(path).is_file():
            path = filedialog.askopenfilename(
                title="Vybrat Termux shell skript",
                filetypes=[("Shell script", "*.sh"), ("Všechny soubory", "*.*")],
            )
        if not path:
            return
        if not messagebox.askyesno(
            "Přenést Termux skript",
            f"Zkopírovat {Path(path).name} na zařízení {device.serial} do Download/ACID-FLASH-Termux?\n"
            "Skript se pouze přenese. Nebude spuštěn.",
            parent=self.root,
        ):
            return
        self._start_background_task(
            "Termux script staging",
            lambda: self.termux_workspace.stage_script(device.serial, path),
            self._termux_stage_done,
        )

    def _termux_stage_done(self, remote, error):
        if error:
            messagebox.showerror("Termux staging", str(error), parent=self.root)
        else:
            messagebox.showinfo(
                "Termux staging",
                f"Skript zkopírován do:\n{remote}\n\nV Termuxu nejdřív spusť termux-setup-storage, otevři soubor, zkontroluj ho a teprve poté jej případně spusť.",
                parent=self.root,
            )

    def _termux_pick_apksigner(self):
        path = filedialog.askopenfilename(
            title="Vybrat apksigner",
            filetypes=[("Android SDK apksigner", "apksigner.exe"), ("Všechny soubory", "*.*")],
        )
        if path:
            self.termux_signer_path_var.set(path)

    def _termux_compare_signatures(self):
        apks = filedialog.askopenfilenames(
            title="Vybrat Termux APK a pluginy ze stejného zdroje",
            filetypes=[("Android packages", "*.apk"), ("Všechny soubory", "*.*")],
        )
        if len(apks) < 2:
            messagebox.showinfo("Termux signatures", "Vyber alespoň dvě APK.", parent=self.root)
            return
        signer = self.termux_signer_path_var.get().strip()
        if not signer:
            self._termux_pick_apksigner()
            signer = self.termux_signer_path_var.get().strip()
        if not signer:
            return
        try:
            report = TermuxWorkspace(self.service.adb, signer).compare_apk_signatures(apks)
            self._set_text(
                self.termux_device_output,
                report.message + "\n\n" + "\n".join(
                    f"{Path(path).name}: {fingerprint}" for path, fingerprint in zip(report.paths, report.fingerprints)
                ),
            )
        except TermuxWorkspaceError as exc:
            messagebox.showerror("Termux signature check", str(exc), parent=self.root)

    def _android_platform_page(self):
        self.clear_content()
        self._section_heading(
            "Android Platform – AIDL & GBL",
            "Statická kontrola Stable AIDL / HAL rozhraní a inspekce Google Generic Bootloader release balíků.",
        )
        aidl_card = self._card(
            self.content, "AIDL / Stable AIDL Inspector",
            "AIDL je IPC rozhraní mezi procesy. Pro HAL přes hranici system/vendor se používá Stable AIDL, @VintfStability a stability: \"vintf\"; běžné aplikace AIDL nepoužívají jako veřejné SDK API.",
        )
        aidl_card.pack(fill="x", pady=(0, 10))
        aidl_row = tk.Frame(aidl_card, bg=PANEL)
        aidl_row.pack(fill="x", padx=14, pady=10)
        self._button(aidl_row, "Vybrat .aidl / Android.bp", self._aidl_pick_file).pack(side="left")
        self._button(aidl_row, "Vybrat zdrojovou složku", self._aidl_pick_directory).pack(side="left", padx=8)
        self._button(aidl_row, "Spustit AIDL audit", self._aidl_inspect, True).pack(side="left")
        self.aidl_path_var = tk.StringVar()
        tk.Entry(aidl_card, textvariable=self.aidl_path_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat").pack(fill="x", padx=14, pady=(0, 10), ipady=6)
        self.aidl_output = tk.Text(aidl_card, height=8, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat", font=("Consolas", 9), wrap="word")
        self.aidl_output.pack(fill="x", padx=14, pady=(0, 12))
        self.aidl_output.insert("1.0", "Audit čte pouze .aidl a Android.bp soubory. Nic nekompiluje a žádné AIDL služby nenasazuje.")
        self.aidl_output.configure(state="disabled")

        gbl_card = self._card(
            self.content, "GBL release ZIP Inspector",
            "Rozpozná podepsané produkční signed-gbl-img balíky, manifest build ID a developerský EFI obraz. Struktura ZIP není důkazem certifikace.",
        )
        gbl_card.pack(fill="x", pady=(0, 10))
        gbl_row = tk.Frame(gbl_card, bg=PANEL)
        gbl_row.pack(fill="x", padx=14, pady=10)
        self._button(gbl_row, "Vybrat GBL ZIP", self._gbl_pick).pack(side="left")
        self._button(gbl_row, "Analyzovat release", self._gbl_inspect, True).pack(side="left", padx=8)
        self.gbl_path_var = tk.StringVar()
        tk.Entry(gbl_card, textvariable=self.gbl_path_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat").pack(fill="x", padx=14, pady=(0, 10), ipady=6)
        self.gbl_output = tk.Text(gbl_card, height=7, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat", font=("Consolas", 9), wrap="word")
        self.gbl_output.pack(fill="x", padx=14, pady=(0, 12))
        self.gbl_output.insert("1.0", "Vyber oficiální GBL release ZIP. Inspekce nevykoná flash ani změnu bootloaderu.")
        self.gbl_output.configure(state="disabled")

        facts_card = self._card(
            self.content, "GBL kompatibilita – ruční evidence požadavků",
            "UEFI, AVB, Fastboot, slot selection a dynamické oddíly musí být potvrzené pro konkrétní board/OEM. Vlastnosti nelze odhadnout jen z ADB.",
        )
        facts_card.pack(fill="x")
        self.gbl_arch_var = tk.StringVar(value="arm64-v8a")
        self.gbl_android_var = tk.StringVar(value="16")
        tk.Label(facts_card, text="Architektura", bg=PANEL, fg=TEXT).pack(anchor="w", padx=14, pady=(10, 0))
        ttk.Combobox(facts_card, textvariable=self.gbl_arch_var, values=("arm64-v8a", "armeabi-v7a", "x86_64", "x86", "neznámá"), state="readonly").pack(anchor="w", padx=14, pady=3)
        tk.Label(facts_card, text="Verze Androidu", bg=PANEL, fg=TEXT).pack(anchor="w", padx=14, pady=(5, 0))
        tk.Entry(facts_card, textvariable=self.gbl_android_var, bg=PANEL2, fg=TEXT, insertbackground=TEXT, relief="flat", width=12).pack(anchor="w", padx=14, pady=3, ipady=4)
        self.gbl_fact_vars = {}
        fact_names = [
            ("uefi", "UEFI compliance potvrzeno výrobcem"),
            ("avb", "AVB implementace potvrzena"),
            ("fastboot", "Fastboot protokol dostupný"),
            ("slots", "A/B slot selection potvrzeno"),
            ("dynamic", "Dynamické oddíly podporovány"),
            ("oem", "OEM rozšíření / board požadavky známé"),
        ]
        for key, label in fact_names:
            var = tk.StringVar(value="Neznámé")
            self.gbl_fact_vars[key] = var
            line = tk.Frame(facts_card, bg=PANEL)
            line.pack(fill="x", padx=14, pady=2)
            tk.Label(line, text=label, bg=PANEL, fg=TEXT, width=38, anchor="w").pack(side="left")
            ttk.Combobox(line, textvariable=var, values=("Neznámé", "Ano", "Ne"), state="readonly", width=12).pack(side="left")
        self._button(facts_card, "Vyhodnotit kompatibilitu", self._gbl_assess).pack(anchor="w", padx=14, pady=12)
        self._button(self.content, "Oficiální AIDL dokumentace", lambda: webbrowser.open("https://source.android.com/docs/core/architecture/aidl")).pack(anchor="w", pady=(10, 0))
        self._button(self.content, "Oficiální GBL releases", lambda: webbrowser.open("https://source.android.com/docs/core/architecture/bootloader/generic-bootloader/gbl-release-builds")).pack(anchor="w", pady=(6, 0))

    def _aidl_pick_file(self):
        path = filedialog.askopenfilename(
            title="Vybrat AIDL nebo Android.bp",
            filetypes=[("AIDL / Soong", "*.aidl Android.bp"), ("Všechny soubory", "*.*")],
        )
        if path:
            self.aidl_path_var.set(path)

    def _aidl_pick_directory(self):
        path = filedialog.askdirectory(title="Vybrat AIDL projekt")
        if path:
            self.aidl_path_var.set(path)

    def _aidl_inspect(self):
        path = self.aidl_path_var.get().strip()
        if not path:
            self._aidl_pick_file()
            path = self.aidl_path_var.get().strip()
        if not path:
            return
        try:
            report = AIDLInspector.inspect(path)
            lines = [
                "AIDL SOURCE AUDIT", "=" * 62,
                f"Kořen: {report.root_path}", f"Soubory: {report.files_scanned}",
                f"Rozhraní / typy: {report.interfaces}", f"@VintfStability: {report.stable_markers}",
                "", f"Nálezy ({len(report.findings)}):",
            ]
            lines.extend(f"[{finding.severity}] {finding.file_path}: {finding.message}" for finding in report.findings)
            lines.extend([
                "", "Audit je heuristický statický rozbor. Neověřuje běžící Binder služby ani VINTF manifest cílového zařízení.",
            ])
            self._set_text(self.aidl_output, "\n".join(lines))
        except AIDLInspectorError as exc:
            self._set_text(self.aidl_output, f"AIDL AUDIT SELHAL\n{exc}")

    def _gbl_pick(self):
        path = filedialog.askopenfilename(title="Vybrat GBL release ZIP", filetypes=[("GBL ZIP", "*.zip"), ("Všechny soubory", "*.*")])
        if path:
            self.gbl_path_var.set(path)

    def _gbl_inspect(self):
        path = self.gbl_path_var.get().strip()
        if not path:
            self._gbl_pick()
            path = self.gbl_path_var.get().strip()
        if not path:
            return
        try:
            report = GBLInspector.inspect_release_zip(path)
            lines = [
                "GBL RELEASE PACKAGE", "=" * 62,
                f"Build ID: {report.build_id or 'nezjištěno'}",
                f"Produkční image entries: {len(report.production_images)}",
                *[f"  {item}" for item in report.production_images],
                f"Developer image entries: {len(report.developer_images)}",
                f"Manifesty: {len(report.manifest_files)}",
                f"Repo projekty v manifestu: {report.project_count}",
                f"SHA-256 ZIP: {report.sha256}",
                "", "Upozornění:", *[f"• {item}" for item in report.findings],
            ]
            self._set_text(self.gbl_output, "\n".join(lines))
        except GBLInspectorError as exc:
            self._set_text(self.gbl_output, f"GBL INSPECTION FAILED\n{exc}")

    def _gbl_assess(self):
        def tri(key):
            value = self.gbl_fact_vars[key].get()
            return True if value == "Ano" else False if value == "Ne" else None
        facts = GBLDeviceFacts(
            architecture=self.gbl_arch_var.get(),
            android_version=self.gbl_android_var.get(),
            uefi_compliance_confirmed=tri("uefi"),
            avb_supported=tri("avb"),
            fastboot_available=tri("fastboot"),
            ab_slot_selection_confirmed=tri("slots"),
            dynamic_partitions_supported=tri("dynamic"),
            oem_extension_requirements_known=tri("oem"),
        )
        report = GBLInspector.assess_device(facts)
        lines = [f"GBL STATUS: {report.status}", "=" * 52]
        lines.extend(f"{label}: {value}" for label, value in report.checks)
        lines.extend(["", report.note])
        self._set_text(self.gbl_output, "\n".join(lines))

    def _device_intelligence_page(self):
        self.clear_content()
        self._section_heading("Device Intelligence", "Konsolidovaný read-only report z ADB/Fastboot, systémových vlastností a health snapshotů.")
        selected = self.selected_device
        summary = (f"{selected.serial} · {selected.mode} · {selected.state}" if selected else "Není vybrané zařízení.")
        card = self._card(self.content, "Cílové zařízení", summary)
        card.pack(fill="x", pady=(0, 10))
        row = tk.Frame(card, bg=PANEL); row.pack(fill="x", padx=14, pady=12)
        self._button(row, "Načíst diagnostický profil", self._run_device_intelligence, True).pack(side="left")
        self._button(row, "Exportovat JSON", self._export_device_intelligence).pack(side="left", padx=8)
        self._button(row, "Export pro zákaznický portál", self._export_customer_portal_report).pack(side="left", padx=8)
        self.device_intelligence_output = tk.Text(self.content, bg=PANEL, fg=TEXT, insertbackground=TEXT,
            relief="flat", font=("Consolas", 9), wrap="word", height=24)
        self.device_intelligence_output.pack(fill="both", expand=True)
        self.device_intelligence_output.insert("1.0", "Vyber zařízení v horní liště a spusť diagnostiku.")
        self.device_intelligence_output.configure(state="disabled")
        self.device_intelligence_last_report = None

    def _run_device_intelligence(self):
        device = self.selected_device
        if not device:
            messagebox.showinfo("Device Intelligence", "Nejdřív vyber zařízení.", parent=self.root); return
        self._start_background_task("Device Intelligence", lambda: self.device_intelligence.collect(device),
                                    self._device_intelligence_done)

    def _device_intelligence_done(self, report, error):
        if error:
            messagebox.showerror("Device Intelligence", error, parent=self.root); return
        self.device_intelligence_last_report = report
        if hasattr(self, "device_intelligence_output") and self.device_intelligence_output.winfo_exists():
            self.device_intelligence_output.configure(state="normal")
            self.device_intelligence_output.delete("1.0", "end")
            self.device_intelligence_output.insert("1.0", report.to_text())
            self.device_intelligence_output.configure(state="disabled")
        self.status.set(f"Device Intelligence dokončeno: {report.serial}")

    def _export_device_intelligence(self):
        report = getattr(self, "device_intelligence_last_report", None)
        if not report:
            messagebox.showinfo("Export", "Nejdřív načti diagnostický profil.", parent=self.root); return
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".json",
            filetypes=[("JSON", "*.json"), ("Text", "*.txt")], title="Export Device Intelligence")
        if not path: return
        try:
            Path(path).write_text(report.to_json() if path.casefold().endswith(".json") else report.to_text(), encoding="utf-8")
            self.status.set(f"Report uložen: {path}")
        except OSError as exc:
            messagebox.showerror("Export", str(exc), parent=self.root)

    def _export_customer_portal_report(self):
        report = getattr(self, "device_intelligence_last_report", None)
        if not report:
            messagebox.showinfo("Export", "Nejdřív načti diagnostický profil.", parent=self.root); return
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".json",
            filetypes=[("Sanitized JSON", "*.json")], title="Export pro Jotform / zákaznický portál")
        if not path: return
        try:
            CustomerPortalExport.export_json(report, path)
            self.status.set("Sanitizovaný zákaznický report exportován.")
        except Exception as exc:
            messagebox.showerror("Export", str(exc), parent=self.root)

    def _firmware_lab_page(self):
        self.clear_content()
        self._section_heading("Firmware Lab", "Read-only analýza OTA payloadů a IMG, SHA-256, oddílů a kompatibility. Žádné flashování z této stránky.")
        card = self._card(self.content, "Zdroj firmware", "Podporuje payload.bin, OTA ZIP a IMG. Delta OTA může vyžadovat odpovídající původní IMG.")
        card.pack(fill="x", pady=(0, 10))
        row = tk.Frame(card, bg=PANEL); row.pack(fill="x", padx=14, pady=14)
        self.firmware_lab_path = tk.StringVar()
        ttk.Entry(row, textvariable=self.firmware_lab_path).pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
        self._button(row, "Vybrat soubor", self._firmware_lab_choose).pack(side="left", padx=(0, 8))
        self._button(row, "Analyzovat", self._firmware_lab_inspect, True).pack(side="left")
        tool_row = tk.Frame(card, bg=PANEL); tool_row.pack(fill="x", padx=14, pady=(0, 12))
        self._button(tool_row, "Nastavit payload-dumper-go…", self._firmware_lab_choose_external).pack(side="left")
        self._button(tool_row, "Vypsat oddíly externím nástrojem", self._firmware_lab_external_list).pack(side="left", padx=8)
        self.firmware_lab_output = tk.Text(self.content, bg=PANEL, fg=TEXT, insertbackground=TEXT,
            relief="flat", font=("Consolas", 9), wrap="word", height=24)
        self.firmware_lab_output.pack(fill="both", expand=True)
        self.firmware_lab_output.insert("1.0", "Vyber firmware soubor a spusť read-only analýzu.")
        self.firmware_lab_output.configure(state="disabled")
        self.firmware_lab_last_report = None

    def _firmware_lab_choose(self):
        path = filedialog.askopenfilename(parent=self.root, title="Vybrat firmware",
            filetypes=[("Firmware", "payload.bin *.zip *.img"), ("Všechny soubory", "*.*")])
        if path: self.firmware_lab_path.set(path)

    def _firmware_lab_choose_external(self):
        path = filedialog.askopenfilename(parent=self.root, title="Vybrat payload-dumper-go",
            filetypes=[("Executable", "*.exe"), ("Všechny soubory", "*.*")])
        if not path: return
        self.payload_dumper_go.set_executable(path)
        self.settings_store.save({"payload_dumper_go_path": path})
        self.status.set("Externí payload-dumper-go cesta uložena.")

    def _firmware_lab_external_list(self):
        payload = self.firmware_lab_path.get().strip()
        if not payload:
            messagebox.showinfo("Firmware Lab", "Nejdřív vyber OTA ZIP nebo payload.bin.", parent=self.root); return
        self._start_background_task("payload-dumper-go list",
            lambda: self.payload_dumper_go.list_partitions(payload), self._firmware_lab_external_done)

    def _firmware_lab_external_done(self, result, error):
        if error:
            messagebox.showerror("payload-dumper-go", error, parent=self.root); return
        if hasattr(self, "firmware_lab_output") and self.firmware_lab_output.winfo_exists():
            self.firmware_lab_output.configure(state="normal"); self.firmware_lab_output.delete("1.0", "end")
            self.firmware_lab_output.insert("1.0", "EXTERNAL PAYLOAD-DUMPER-GO / LIST\n" + str(result))
            self.firmware_lab_output.configure(state="disabled")

    def _firmware_lab_inspect(self):
        path = self.firmware_lab_path.get().strip()
        if not path:
            messagebox.showinfo("Firmware Lab", "Vyber firmware soubor.", parent=self.root); return
        self._start_background_task("Firmware Lab", lambda: self.firmware_lab.inspect(path),
                                    self._firmware_lab_done)

    def _firmware_lab_done(self, report, error):
        if error:
            messagebox.showerror("Firmware Lab", error, parent=self.root); return
        self.firmware_lab_last_report = report
        if hasattr(self, "firmware_lab_output") and self.firmware_lab_output.winfo_exists():
            self.firmware_lab_output.configure(state="normal")
            self.firmware_lab_output.delete("1.0", "end")
            self.firmware_lab_output.insert("1.0", report.to_json())
            self.firmware_lab_output.configure(state="disabled")
        self.status.set("Firmware Lab: analýza dokončena.")


    def _lock_service_center_page(self):
        self.clear_content()
        self._section_heading("Lock Service Center", "Diagnostika FRP, Activation Lock, MDM/Knox, SIM/network lock a bootloaderu. Read-only analýza; bez obcházení autentizace nebo správcovských omezení.")
        selected = self.selected_device
        label = f"{selected.serial} · {selected.mode}" if selected else "Neurčené zařízení"
        card = self._card(self.content, "Servisní případ", label)
        card.pack(fill="x", pady=(0, 10))
        row = tk.Frame(card, bg=PANEL); row.pack(fill="x", padx=14, pady=10)
        self.lock_authorized_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(row, text="Potvrzuji, že mám oprávnění zařízení diagnostikovat a servisovat", variable=self.lock_authorized_var).pack(side="left")
        self.lock_evidence = tk.Text(self.content, bg=PANEL, fg=TEXT, insertbackground=TEXT,
            relief="flat", font=("Consolas", 9), wrap="word", height=10)
        self.lock_evidence.pack(fill="x", pady=(0, 8))
        self.lock_evidence.insert("1.0", "Vlož sem výstup diagnostiky ADB/Fastboot nebo servisní hlášení. Nepřidávej hesla, tokeny ani osobní údaje.\n\nPříklady: fastboot getvar all (před sdílením odstraň sériová čísla), adb shell dumpsys device_policy")
        actions = tk.Frame(self.content, bg=BG); actions.pack(fill="x", pady=(0, 8))
        self._button(actions, "Načíst důkazy ze zařízení", self._lock_service_collect, True).pack(side="left")
        self._button(actions, "Analyzovat zámky", self._lock_service_analyze).pack(side="left", padx=8)
        self._button(actions, "Exportovat protokol JSON", self._lock_service_export).pack(side="left")
        self.lock_service_output = tk.Text(self.content, bg=PANEL, fg=TEXT, insertbackground=TEXT,
            relief="flat", font=("Consolas", 9), wrap="word", height=17)
        self.lock_service_output.pack(fill="both", expand=True)
        self.lock_service_output.insert("1.0", "Výstup analýzy se zobrazí zde.\n\nPodporované operace: oficiální OEM odemknutí bootloaderu, ověření SIM odblokování operátorem, kontrola stavu FRP/Activation Lock/MDM a servisní evidence. Obcházení těchto zámků není součástí aplikace.")
        self.lock_service_output.configure(state="disabled")
        self.lock_service_last_report = None

    def _lock_service_collect(self):
        device = self.selected_device
        if not device:
            messagebox.showinfo("Lock Service Center", "Nejdřív připoj a vyber zařízení.", parent=self.root); return
        if not self.lock_authorized_var.get():
            messagebox.showwarning("Oprávnění", "Před sběrem potvrď oprávnění k diagnostice zařízení.", parent=self.root); return
        mode = "Fastboot" if str(getattr(device, "mode", "")).lower() == "fastboot" else "ADB"
        collector = LockEvidenceCollector(getattr(self.service, "adb", None),
                                          getattr(self.service, "fastboot", None))
        self._start_background_task("Read-only sběr lock evidence",
            lambda: collector.collect(device.serial, mode), self._lock_service_collect_done)

    def _lock_service_collect_done(self, bundle, error):
        if error:
            messagebox.showerror("Lock Service Center", error, parent=self.root); return
        self.lock_evidence.delete("1.0", "end")
        self.lock_evidence.insert("1.0", bundle.as_text())
        self.status.set("Lock Service Center: read-only důkazy načteny. Spusť analýzu.")

    def _lock_service_analyze(self):
        evidence = self.lock_evidence.get("1.0", "end-1c")
        device = self.selected_device
        label = f"{device.serial} · {device.mode}" if device else "Ruční diagnostický vstup"
        try:
            report = LockServiceCenter.analyze(evidence, label, self.lock_authorized_var.get())
        except Exception as exc:
            messagebox.showerror("Lock Service Center", str(exc), parent=self.root); return
        self.lock_service_last_report = report
        self.lock_service_output.configure(state="normal")
        self.lock_service_output.delete("1.0", "end")
        self.lock_service_output.insert("1.0", report.to_text())
        self.lock_service_output.configure(state="disabled")
        self.status.set("Lock Service Center: diagnostika dokončena.")

    def _lock_service_export(self):
        report = getattr(self, "lock_service_last_report", None)
        if not report:
            messagebox.showinfo("Export", "Nejdřív spusť analýzu.", parent=self.root); return
        path = filedialog.asksaveasfilename(parent=self.root, defaultextension=".json",
            filetypes=[("JSON", "*.json")], title="Export Lock Service protokolu")
        if not path: return
        try:
            Path(path).write_text(report.to_json(), encoding="utf-8")
            self.status.set("Lock Service protokol uložen.")
        except OSError as exc:
            messagebox.showerror("Export", str(exc), parent=self.root)

    def _usb_lab_page(self):
        self.clear_content()
        self._section_heading("USB Lab", "Windows PnP diagnostika a omezený ADB transfer test. Rychlost není měřením fyzické USB linky.")
        card = self._card(self.content, "USB / PnP zařízení", "Read-only inventář zařízení a ovladačů Windows.")
        card.pack(fill="x", pady=(0, 10))
        row = tk.Frame(card, bg=PANEL); row.pack(fill="x", padx=14, pady=12)
        self._button(row, "Skenovat USB / PnP", self._usb_lab_scan, True).pack(side="left")
        self._button(row, "ADB transfer test (1 MiB)", self._usb_lab_transfer).pack(side="left", padx=8)
        self.usb_lab_output = tk.Text(self.content, bg=PANEL, fg=TEXT, insertbackground=TEXT,
            relief="flat", font=("Consolas", 9), wrap="word", height=24)
        self.usb_lab_output.pack(fill="both", expand=True)
        self.usb_lab_output.insert("1.0", "USB PnP scan funguje ve Windows. ADB transfer test vyžaduje autorizované ADB zařízení.")
        self.usb_lab_output.configure(state="disabled")

    def _usb_lab_write(self, value):
        self.usb_lab_output.configure(state="normal"); self.usb_lab_output.delete("1.0", "end")
        self.usb_lab_output.insert("1.0", value); self.usb_lab_output.configure(state="disabled")

    def _usb_lab_scan(self):
        self._start_background_task("USB PnP scan", self.usb_diagnostics.scan, self._usb_lab_scan_done)

    def _usb_lab_scan_done(self, report, error):
        if error:
            self._usb_lab_write("CHYBA: " + error); return
        lines = [report.message, f"Podporováno: {report.supported}", f"Problémy: {report.problem_count}"]
        lines += [f"- {d.name} | {d.status} | {d.device_class} | {d.service_mode} | {d.instance_id}" for d in report.devices]
        if hasattr(self, "usb_lab_output") and self.usb_lab_output.winfo_exists(): self._usb_lab_write("\n".join(lines))

    def _usb_lab_transfer(self):
        device = self._selected_device_for(mode="ADB", require_ready=True)
        if not device: return
        self._start_background_task("USB ADB transfer test",
            lambda: self.usb_lab.transfer_test(device.serial, 1024 * 1024), self._usb_lab_transfer_done)

    def _usb_lab_transfer_done(self, report, error):
        if error:
            messagebox.showerror("USB Lab", error, parent=self.root); return
        if hasattr(self, "usb_lab_output") and self.usb_lab_output.winfo_exists():
            self._usb_lab_write("USB LAB TRANSFER TEST\n" + "\n".join(f"{k}: {v}" for k, v in report.to_dict().items()))
        self.status.set("USB Lab transfer test dokončen.")

    def _service_token_center_page(self):
        self.clear_content()
        self._section_heading("Service Token Center", "Automatická autorizace a obnova dokumentovaných tokenů. Tajné údaje se neukládají do settings.json ani logů.")
        backend = self.credential_store.backend_name()
        secure = self.credential_store.available()
        card = self._card(self.content, "Systémové úložiště přihlašovacích údajů",
            f"Backend: {backend} · persistentní ukládání: {'DOSTUPNÉ' if secure else 'VYPNUTO'}")
        card.pack(fill="x", pady=(0, 10))
        body = tk.Frame(card, bg=PANEL); body.pack(fill="x", padx=14, pady=12)
        tk.Label(body, text=("Tokeny lze bezpečně uložit přes systémový credential store." if secure else
            "Bezpečný keyring backend není dostupný. ACID FLASH odmítne ukládat tokeny do plaintextu."),
            bg=PANEL, fg=TEXT, justify="left", wraplength=950).pack(anchor="w")
        google = self._card(self.content, "Google Android Management OAuth", "Používá existující AndroidManagementClient a google-auth refresh flow; nevytváří druhý OAuth klient.")
        google.pack(fill="x", pady=(0, 10))
        grow = tk.Frame(google, bg=PANEL); grow.pack(fill="x", padx=14, pady=12)
        self._button(grow, "Ověřit a obnovit Google OAuth", self._token_center_google_check, True).pack(side="left")
        self.token_center_output = tk.Text(self.content, bg=PANEL, fg=TEXT, height=12, wrap="word", relief="flat")
        self.token_center_output.pack(fill="both", expand=True)
        self.token_center_output.insert("1.0", "Google OAuth vyžaduje nastavené Enterprise ID a soubor servisního účtu.\n\n"
            "CROM ServiceUnlock, Octoplus, Chimera a UnlockTool zůstávají externí aplikace, dokud výrobce neposkytne dokumentované API/SDK.")
        self.token_center_output.configure(state="disabled")
        mcp = self._card(self.content, "MCP read-only integration", "Připravený manifest obsahuje pouze diagnostické nástroje. MCP server se automaticky nespouští.")
        mcp.pack(fill="x", pady=(10, 0))
        tk.Label(mcp, text="\n".join(f"• {item['name']} – {item['description']}" for item in list_mcp_readonly_tools()),
                 bg=PANEL, fg=MUTED, justify="left", wraplength=1000).pack(anchor="w", padx=14, pady=12)

    def _token_center_google_check(self):
        enterprise = self.remote_ops_enterprise_id_var.get().strip()
        key_file = self.remote_ops_key_path_var.get().strip()
        if not enterprise or not key_file:
            messagebox.showinfo("Google OAuth", "Nastav Enterprise ID a soubor servisního účtu v sekci Vzdálené operace.", parent=self.root); return
        try:
            client = AndroidManagementClient(enterprise, key_file)
            token = client._access_token()
            # Never render or log the returned bearer token.
            if not token: raise RuntimeError("OAuth token nebyl vrácen.")
            self.token_center_output.configure(state="normal")
            self.token_center_output.delete("1.0", "end")
            self.token_center_output.insert("1.0", "Google OAuth: autorizace úspěšná.\nAccess token byl obnoven/ověřen v paměti a nebyl zobrazen ani zapsán do logu.\n"
                "Service-account JSON zůstává na původní cestě; zabezpeč jej oprávněními OS.")
            self.token_center_output.configure(state="disabled")
            self.status.set("Google OAuth ověřeno; token zůstal skrytý.")
        except Exception as exc:
            messagebox.showerror("Google OAuth", str(exc), parent=self.root)

    def _ios_readiness_choose(self):
        path = filedialog.askopenfilename(parent=self.root, title="Vybrat IPSW", filetypes=[("iOS IPSW", "*.ipsw")])
        if path: self.ios_readiness_ipsw.set(path)

    def _ios_readiness_inspect(self):
        try:
            report = self.ios_recovery_planner.inspect_ipsw(self.ios_readiness_ipsw.get().strip(),
                self.ios_readiness_product.get().strip())
            self.ios_readiness_output.configure(state="normal"); self.ios_readiness_output.delete("1.0", "end")
            self.ios_readiness_output.insert("1.0", "\n".join(f"{k}: {v}" for k, v in report.to_dict().items()))
            self.ios_readiness_output.configure(state="disabled")
        except Exception as exc:
            messagebox.showerror("iOS Recovery Readiness", str(exc), parent=self.root)

    def select_section(self, name: str):
        if name != "Logcat & Bugreport" and (getattr(self, "logcat_stream_active", False) or getattr(getattr(self, "logcat_monitor", None), "running", False)):
            self._stop_android_logcat_stream(silent=True)
        self.active_section = name
        for section, button in self.nav_buttons.items():
            active = section == name
            button.configure(bg=SELECTED if active else PANEL,
                             fg=ACCENT if active else TEXT,
                             font=("Segoe UI", 9, "bold" if active else "normal"))
        if name == "Přehled":
            self._overview()
        elif name == "Device Intelligence":
            self._device_intelligence_page()
        elif name == "Firmware Lab":
            self._firmware_lab_page()
        elif name == "USB Lab":
            self._usb_lab_page()
        elif name == "Service Token Center":
            self._service_token_center_page()
        elif name == "Lock Service Center":
            self._lock_service_center_page()
        elif name == "Vzdálené operace":
            self._remote_operations_page()
        elif name == "Servisní poskytovatelé":
            self._provider_catalog_page()
        elif name == "Flash ROM":
            self._rom_page()
        elif name == "Flash Engine":
            self._flash_engine_page()
        elif name == "Fastboot Diagnostika":
            self._fastboot_diagnostics_page()
        elif name == "Dynamické oddíly":
            self._dynamic_partition_page()
        elif name == "Boot Image / AVB":
            self._boot_image_page()
        elif name == "Payload Dumper":
            self._payload_dumper_page()
        elif name == "Oddíly IMG":
            self._img_analyzer_page()
        elif name == "Databáze zařízení":
            self._device_database_page()
        elif name == "ADB Sideload":
            self._adb_sideload_page()
        elif name == "Správce souborů":
            self._file_manager_page()
        elif name == "Záloha APK":
            self._app_backup_page()
        elif name == "Záloha a obnova dat":
            self._device_data_backup_page()
        elif name == "iOS Backup Inspector":
            self._ios_backup_page()
        elif name == "iOS Diagnostika":
            self._ios_device_diagnostics_page()
        elif name == "Šifrovaná data":
            self._encrypted_data_page()
        elif name == "APK Manager":
            self._apk_manager_page()
        elif name == "APK Komponenty":
            self._apk_component_inspector_page()
        elif name == "Debloater":
            self._debloater_page()
        elif name == "Android SDK & Emulátor":
            self._android_runtime_page()
        elif name == "Zrcadlení a ovládání":
            self._scrcpy_page()
        elif name == "Firmware Manager":
            self._firmware_manager_page()
        elif name == "Logcat & Bugreport":
            self._android_diagnostics_page()
        elif name == "Správa zařízení":
            self._device_management_page()
        elif name == "Skrytá nastavení":
            self._android_settings_shortcuts_page()
        elif name == "Ovladače USB":
            self._usb_drivers_page()
        elif name == "Nástroje":
            self._tools_page()
        elif name == "Kontrola souborů":
            self._artifact_inspector_page()
        elif name == "Pokročilé mazání":
            self._destructive_actions_page()
        elif name == "Bootloader & Root":
            self._bootloader_root_page()
        elif name == "Magisk & Zygisk":
            self._magisk_workspace_page()
        elif name == "Root Platform Manager":
            self._root_platform_manager_page()
        elif name == "TWRP & Recovery":
            self._twrp_workspace_page()
        elif name == "Termux & CLI":
            self._termux_workspace_page()
        elif name == "Android Platform AIDL / GBL":
            self._android_platform_page()
        elif name == "Dial Codes":
            self._dial_codes_page()
        elif name == "Příručka ADB / Fastboot":
            self._command_reference_page()
        elif name == "Nastavení":
            self._settings_page()
        else:
            self.clear_content()
            self._section_heading(name, {
                "ADB Sideload": "Příprava a kontrola ZIP balíčku pro Recovery ADB Sideload.",
                "Správce souborů": "Prohlížení souborů ve sdíleném Android úložišti přes ADB.",
                "Záloha APK": "Export seznamu aplikací a zálohování APK souborů.",
                "Ovladače USB": "Diagnostika ovladačů WinUSB a připojení ve Windows.",
            }.get(name, "Modul ve vývoji."))
            card = self._card(self.content, "Modul ve vývoji", "Základní rozhraní je připravené.")
            card.pack(fill="x")
            tk.Label(card, text="Tento modul zatím neprovádí žádné operace. Další vývoj doplní kontroly kompatibility, protokolování a potvrzovací kroky.",
                     bg=PANEL, fg=MUTED, font=("Segoe UI", 9), wraplength=800, justify="left").pack(anchor="w", padx=16, pady=14)


def run():
    root = tk.Tk()
    AcidFlashApp(root)
    root.mainloop()
