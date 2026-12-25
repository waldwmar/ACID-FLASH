"""Android SDK, AVD emulator and device discovery for ACID FLASH.

Uses Google's installed Android SDK tools. It does not bundle proprietary SDK
components, silently accept licences, or claim that an APK is compatible with
all virtual/physical Android targets.
"""
from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


ANDROID_CLI_URL = "https://developer.android.com/tools/agents/android-cli"
ANDROID_STUDIO_URL = "https://developer.android.com/studio"
ANDROID_CMDLINE_TOOLS_URL = "https://developer.android.com/tools"
ANDROID_EMULATOR_URL = "https://developer.android.com/studio/run/emulator"

_AVD_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_SERIAL_RE = re.compile(r"^emulator-[0-9]{2,6}$")
_DEVICE_SERIAL_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
_API_RE = re.compile(r"^[0-9]{2,3}$")
_PACKAGE_RE = re.compile(r"^[A-Za-z0-9_.;/+-]{1,180}$")


class AndroidRuntimeError(RuntimeError):
    """An SDK, emulator or ADB operation failed validation or execution."""


@dataclass(frozen=True)
class AndroidSDKStatus:
    sdk_root: str
    adb_path: str | None
    fastboot_path: str | None
    android_cli_path: str | None
    sdkmanager_path: str | None
    emulator_path: str | None
    avdmanager_path: str | None
    installed_platforms: tuple[str, ...]
    installed_system_images: tuple[str, ...]
    installed_build_tools: tuple[str, ...]

    @property
    def ready_for_device_tools(self) -> bool:
        return bool(self.adb_path and self.fastboot_path)

    @property
    def ready_for_emulator(self) -> bool:
        return bool(self.adb_path and self.emulator_path)


@dataclass(frozen=True)
class AndroidAdbTarget:
    serial: str
    state: str
    details: str = ""

    @property
    def is_emulator(self) -> bool:
        return bool(_SERIAL_RE.fullmatch(self.serial))


class AndroidSDKManager:
    """Discover and manage Google's Android SDK and Android Virtual Devices."""

    def __init__(self, sdk_root: str | Path | None = None, adb_path: str | Path | None = None) -> None:
        self.sdk_root = Path(sdk_root).expanduser() if sdk_root else self.default_sdk_root()
        self.adb_override = str(adb_path) if adb_path else None
        self._emulator_processes: dict[str, subprocess.Popen] = {}

    @staticmethod
    def default_sdk_root() -> Path:
        for key in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
            value = os.environ.get(key, "").strip()
            if value and Path(value).expanduser().is_dir():
                return Path(value).expanduser()
        if os.name == "nt":
            local = os.environ.get("LOCALAPPDATA")
            if local:
                return Path(local) / "Android" / "Sdk"
            return Path.home() / "AppData" / "Local" / "Android" / "Sdk"
        return Path.home() / "Android" / "Sdk"

    def set_sdk_root(self, sdk_root: str | Path) -> Path:
        path = Path(sdk_root).expanduser()
        if not path.exists() or not path.is_dir():
            raise AndroidRuntimeError(f"Složka Android SDK neexistuje: {path}")
        self.sdk_root = path.resolve()
        return self.sdk_root

    @staticmethod
    def _executable_name(stem: str) -> tuple[str, ...]:
        if os.name == "nt":
            return (f"{stem}.exe", f"{stem}.bat", f"{stem}.cmd", stem)
        return (stem,)

    def _find_in(self, directories: Iterable[Path], stem: str) -> Path | None:
        for directory in directories:
            for name in self._executable_name(stem):
                candidate = directory / name
                if candidate.is_file():
                    return candidate.resolve()
        return None

    def discover_tools(self) -> dict[str, Path | None]:
        root = self.sdk_root
        cmdline = [root / "cmdline-tools" / version / "bin" for version in ("latest",)]
        cmdline += sorted((root / "cmdline-tools").glob("*/bin"), reverse=True) if (root / "cmdline-tools").is_dir() else []
        legacy = [root / "tools" / "bin", root / "cmdline-tools" / "bin"]
        path_android = shutil.which("android")
        path_sdkmanager = shutil.which("sdkmanager")
        adb = (Path(self.adb_override).expanduser() if self.adb_override else None)
        if not (adb and adb.is_file()):
            adb = self._find_in([root / "platform-tools"], "adb")
        fastboot = self._find_in([root / "platform-tools"], "fastboot")
        android_cli = self._find_in([*cmdline, root / "cmdline-tools" / "latest" / "bin"], "android")
        if not android_cli and path_android:
            android_cli = Path(path_android).resolve()
        sdkmanager = self._find_in([*cmdline, *legacy], "sdkmanager")
        if not sdkmanager and path_sdkmanager:
            sdkmanager = Path(path_sdkmanager).resolve()
        emulator = self._find_in([root / "emulator"], "emulator")
        avdmanager = self._find_in([*cmdline, *legacy], "avdmanager")
        return {
            "adb": adb,
            "fastboot": fastboot,
            "android_cli": android_cli,
            "sdkmanager": sdkmanager,
            "emulator": emulator,
            "avdmanager": avdmanager,
        }

    @staticmethod
    def _command_for_script(args: list[str]) -> list[str]:
        """Launch .bat/.cmd tools through cmd.exe without enabling shell=True."""
        if os.name == "nt" and Path(args[0]).suffix.casefold() in {".bat", ".cmd"}:
            command_line = subprocess.list2cmdline(args)
            return [os.environ.get("COMSPEC", "cmd.exe"), "/d", "/s", "/c", command_line]
        return args

    @staticmethod
    def _run(args: list[str], timeout: int = 120, input_text: str | None = None) -> tuple[str, str, int | None]:
        try:
            proc = subprocess.run(
                AndroidSDKManager._command_for_script(args),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                input=input_text,
                timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            return proc.stdout or "", proc.stderr or "", proc.returncode
        except subprocess.TimeoutExpired:
            return "", f"Příkaz překročil časový limit ({timeout} s).", None
        except OSError as exc:
            return "", str(exc), None

    @staticmethod
    def _combined(out: str, err: str) -> str:
        return "\n".join(part.strip() for part in (out, err) if part and part.strip()).strip()

    def status(self) -> AndroidSDKStatus:
        tools = self.discover_tools()
        root = self.sdk_root
        platforms = tuple(sorted(
            path.name for path in (root / "platforms").glob("android-*") if path.is_dir()
        )) if (root / "platforms").is_dir() else ()
        images: list[str] = []
        image_root = root / "system-images"
        if image_root.is_dir():
            for path in image_root.glob("android-*/*/*"):
                if path.is_dir():
                    images.append("/".join(path.parts[-3:]))
        builds = tuple(sorted(
            path.name for path in (root / "build-tools").iterdir() if path.is_dir()
        )) if (root / "build-tools").is_dir() else ()
        return AndroidSDKStatus(
            sdk_root=str(root.resolve()),
            adb_path=str(tools["adb"]) if tools["adb"] else None,
            fastboot_path=str(tools["fastboot"]) if tools["fastboot"] else None,
            android_cli_path=str(tools["android_cli"]) if tools["android_cli"] else None,
            sdkmanager_path=str(tools["sdkmanager"]) if tools["sdkmanager"] else None,
            emulator_path=str(tools["emulator"]) if tools["emulator"] else None,
            avdmanager_path=str(tools["avdmanager"]) if tools["avdmanager"] else None,
            installed_platforms=platforms,
            installed_system_images=tuple(sorted(images)),
            installed_build_tools=builds,
        )

    def _require_adb(self) -> Path:
        path = self.discover_tools()["adb"]
        if not path:
            raise AndroidRuntimeError(
                "ADB nebylo nalezeno. Nainstaluj Android SDK Platform-Tools nebo nastav platnou cestu k ADB."
            )
        return path

    def _require_emulator(self) -> Path:
        path = self.discover_tools()["emulator"]
        if not path:
            raise AndroidRuntimeError(
                "Android Emulator nebyl nalezen. Nainstaluj SDK komponentu 'emulator'."
            )
        return path

    def _require_avdmanager(self) -> Path:
        path = self.discover_tools()["avdmanager"]
        if not path:
            raise AndroidRuntimeError(
                "AVD Manager nebyl nalezen. Nainstaluj Android SDK Command-line Tools."
            )
        return path

    @staticmethod
    def _normalise_package_name(package: str) -> str:
        value = str(package).strip().replace("/", ";")
        if not _PACKAGE_RE.fullmatch(value) or any(part in {"", ".", ".."} for part in value.split(";")):
            raise AndroidRuntimeError(f"Neplatný identifikátor SDK balíčku: {package!r}")
        return value

    def _sdk_install_command(self, packages: list[str]) -> list[str]:
        tools = self.discover_tools()
        if tools["android_cli"]:
            cli_names = [name.replace(";", "/") for name in packages]
            return [str(tools["android_cli"]), f"--sdk={self.sdk_root}", "sdk", "install", *cli_names]
        if tools["sdkmanager"]:
            return [str(tools["sdkmanager"]), f"--sdk_root={self.sdk_root}", *packages]
        raise AndroidRuntimeError(
            "SDK Manager nebyl nalezen. Nainstaluj Android CLI nebo Android SDK Command-line Tools a vyber správnou složku SDK."
        )

    def install_packages(self, packages: Iterable[str], accept_licenses: bool = False, timeout: int = 3600) -> str:
        """Install validated stable SDK packages after explicit licence consent."""
        names = [self._normalise_package_name(item) for item in packages]
        if not names or len(names) > 20 or len(set(names)) != len(names):
            raise AndroidRuntimeError("Vyber 1 až 20 různých SDK balíčků.")
        if not accept_licenses:
            raise AndroidRuntimeError("Instalace byla zastavena: nejprve potvrď přijetí licencí Android SDK.")
        command = self._sdk_install_command(names)
        # The calling UI must obtain consent before setting accept_licenses=True.
        out, err, code = self._run(command, timeout=timeout, input_text="y\n" * 80)
        result = self._combined(out, err)
        if code != 0:
            raise AndroidRuntimeError(result or "Instalace SDK balíčků selhala.")
        return result or f"Instalace dokončena: {', '.join(names)}"

    def update_packages(self, packages: Iterable[str] | None = None, accept_licenses: bool = False,
                        timeout: int = 3600) -> str:
        if not accept_licenses:
            raise AndroidRuntimeError("Aktualizace byla zastavena bez potvrzení licencí Android SDK.")
        names = [self._normalise_package_name(x) for x in packages or []]
        tools = self.discover_tools()
        if tools["android_cli"]:
            command = [str(tools["android_cli"]), f"--sdk={self.sdk_root}", "sdk", "update", *[x.replace(";", "/") for x in names]]
        elif tools["sdkmanager"]:
            command = [str(tools["sdkmanager"]), f"--sdk_root={self.sdk_root}", "--update", *names]
        else:
            raise AndroidRuntimeError("SDK Manager nebyl nalezen.")
        out, err, code = self._run(command, timeout=timeout, input_text="y\n" * 80)
        result = self._combined(out, err)
        if code != 0:
            raise AndroidRuntimeError(result or "Aktualizace SDK selhala.")
        return result or "Android SDK bylo aktualizováno."

    def accept_sdk_licenses(self, timeout: int = 300) -> str:
        """Run the official sdkmanager licence prompt after a separate UI confirmation."""
        sdkmanager = self.discover_tools()["sdkmanager"]
        if not sdkmanager:
            raise AndroidRuntimeError(
                "Příkaz sdkmanager --licenses není dostupný. Novější Android CLI ukládá přijaté licence při instalaci balíčků."
            )
        out, err, code = self._run(
            [str(sdkmanager), f"--sdk_root={self.sdk_root}", "--licenses"],
            timeout=timeout, input_text="y\n" * 80,
        )
        result = self._combined(out, err)
        if code != 0:
            raise AndroidRuntimeError(result or "Přijetí SDK licencí se nezdařilo.")
        return result or "Dokončeno zpracování licencí Android SDK."

    def install_apk_with_android_cli(
        self,
        serial: str,
        apk_path: str | Path,
        replace: bool = True,
        delta_install: bool = True,
        timeout: int = 900,
    ) -> str:
        """Install one validated APK with Google's Android CLI.

        Android CLI supports incremental/delta deployment and explicit device
        selection. The caller performs the APK manifest inspection first; this
        method independently validates its path and serial before spawning the
        external process. Split sets continue to use APKManager.install_apk_set.
        """
        device = str(serial or "").strip()
        if not _DEVICE_SERIAL_RE.fullmatch(device):
            raise AndroidRuntimeError("Neplatný identifikátor cílového ADB zařízení.")
        apk = Path(apk_path).expanduser()
        if not apk.is_file() or apk.suffix.casefold() != ".apk":
            raise AndroidRuntimeError("Vyber existující soubor s příponou .apk.")
        if apk.stat().st_size <= 0 or apk.stat().st_size > 8 * 1024**3:
            raise AndroidRuntimeError("APK je prázdné nebo překračuje limit 8 GiB.")
        android_cli = self.discover_tools()["android_cli"]
        if not android_cli:
            raise AndroidRuntimeError("Android CLI nebylo nalezeno. Použij ADB instalaci nebo nainstaluj oficiální Android CLI.")

        args = [
            str(android_cli), f"--sdk={self.sdk_root}", "install",
            f"--device={device}", f"--apks={apk.resolve()}",
        ]
        if replace:
            args.append("--install-options=-r")
        if delta_install:
            args.append("--use-delta-install")
        out, err, code = self._run(args, timeout=timeout)
        result = self._combined(out, err)
        if code != 0:
            raise AndroidRuntimeError(result or f"Android CLI instalace APK selhala (kód {code}).")
        return result or f"Android CLI dokončilo instalaci APK na zařízení {device}."

    def list_avds(self) -> list[str]:
        emulator = self._require_emulator()
        out, err, code = self._run([str(emulator), "-list-avds"], timeout=30)
        if code != 0:
            raise AndroidRuntimeError(self._combined(out, err) or "Seznam AVD se nepodařilo načíst.")
        return sorted({line.strip() for line in out.splitlines() if _AVD_RE.fullmatch(line.strip())}, key=str.casefold)

    def create_avd(self, name: str, api_level: str = "37", image_variant: str = "google_apis",
                   device_profile: str = "pixel_6", abi: str = "x86_64", force: bool = False) -> str:
        avd_name = str(name).strip()
        api = str(api_level).strip()
        if not _AVD_RE.fullmatch(avd_name):
            raise AndroidRuntimeError("Název AVD smí obsahovat pouze písmena, číslice, tečku, podtržítko a pomlčku (max. 64 znaků).")
        if not _API_RE.fullmatch(api):
            raise AndroidRuntimeError("Android API Level musí být číslo, například 37 (Android 17).")
        if image_variant not in {"google_apis", "google_apis_playstore", "default"}:
            raise AndroidRuntimeError("Nepodporovaná varianta system image.")
        if abi not in {"x86_64", "arm64-v8a"}:
            raise AndroidRuntimeError("Nepodporovaná architektura system image.")
        # avdmanager accepts display-name profiles such as "Nexus 5X" as one
        # argument. No shell is used, so whitespace is safe; command syntax and
        # control characters remain disallowed.
        if not re.fullmatch(r"[A-Za-z0-9._ -]{1,64}", str(device_profile)) or str(device_profile).startswith("-"):
            raise AndroidRuntimeError("Neplatný profil virtuálního zařízení.")
        image_id = f"system-images;android-{api};{image_variant};{abi}"
        expected = self.sdk_root / "system-images" / f"android-{api}" / image_variant / abi
        if not expected.is_dir():
            raise AndroidRuntimeError(
                f"Chybí system image {image_id}. Nejdřív ji nainstaluj přes SDK Manager."
            )
        existing = set(self.list_avds())
        if avd_name in existing and not force:
            raise AndroidRuntimeError(f"AVD {avd_name} už existuje. Zvol jiný název nebo potvrď přepsání.")
        command = [str(self._require_avdmanager()), "create", "avd", "-n", avd_name,
                   "-k", image_id, "-d", device_profile]
        if force:
            command.append("--force")
        out, err, code = self._run(command, timeout=180, input_text="no\n")
        result = self._combined(out, err)
        if code != 0:
            raise AndroidRuntimeError(result or "Vytvoření AVD selhalo.")
        if avd_name not in self.list_avds():
            raise AndroidRuntimeError("AVD Manager nevrátil chybu, ale nové virtuální zařízení nebylo nalezeno.")
        return result or f"AVD {avd_name} bylo vytvořeno."

    def start_emulator(self, avd_name: str, cold_boot: bool = False, wipe_data: bool = False,
                       gpu_mode: str = "auto") -> str:
        name = str(avd_name).strip()
        if not _AVD_RE.fullmatch(name):
            raise AndroidRuntimeError("Neplatný název AVD.")
        if name not in set(self.list_avds()):
            raise AndroidRuntimeError(f"AVD {name} není nainstalované.")
        if gpu_mode not in {"auto", "host", "swiftshader"}:
            raise AndroidRuntimeError("Neplatný režim vykreslování GPU.")
        emulator = self._require_emulator()
        args = [str(emulator), "-avd", name, "-gpu", gpu_mode]
        if cold_boot:
            args.append("-no-snapshot-load")
        if wipe_data:
            args.append("-wipe-data")
        try:
            flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            process = subprocess.Popen(
                self._command_for_script(args),
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=flags,
                start_new_session=(os.name != "nt"),
            )
        except OSError as exc:
            raise AndroidRuntimeError(f"Android Emulator se nepodařilo spustit: {exc}") from exc
        self._emulator_processes[name] = process
        return f"Android Emulator pro AVD {name} byl spuštěn (PID {process.pid}). První start může trvat několik minut."

    def list_adb_targets(self) -> list[AndroidAdbTarget]:
        adb = self._require_adb()
        out, err, code = self._run([str(adb), "devices", "-l"], timeout=25)
        if code != 0:
            raise AndroidRuntimeError(self._combined(out, err) or "ADB nemohl vypsat připojená zařízení.")
        targets: list[AndroidAdbTarget] = []
        for line in out.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("List of devices"):
                continue
            parts = stripped.split()
            if len(parts) >= 2 and _SERIAL_RE.fullmatch(parts[0]):
                targets.append(AndroidAdbTarget(parts[0], parts[1], " ".join(parts[2:])))
        return targets

    def wait_for_emulator(self, timeout: int = 300, poll_interval: float = 3.0) -> str:
        """Wait for any online emulator to finish Android boot and return its serial."""
        adb = self._require_adb()
        deadline = time.monotonic() + max(1, timeout)
        last_seen: list[str] = []
        while time.monotonic() < deadline:
            targets = self.list_adb_targets()
            online = [target.serial for target in targets if target.state == "device"]
            emulators = [serial for serial in online if _SERIAL_RE.fullmatch(serial)]
            last_seen = emulators
            for serial in emulators:
                out, _err, code = self._run([str(adb), "-s", serial, "shell", "getprop", "sys.boot_completed"], timeout=10)
                if code == 0 and out.strip() == "1":
                    return serial
            time.sleep(max(0.5, poll_interval))
        raise AndroidRuntimeError(
            "Android Emulator se do časového limitu plně nespustil. "
            f"Nalezená emulator zařízení: {', '.join(last_seen) or 'žádná'}. "
            "Zkontroluj virtualizaci CPU, Windows Hypervisor Platform/WHPX a log emulatoru."
        )

    def stop_emulator(self, serial: str) -> str:
        if not _SERIAL_RE.fullmatch(str(serial or "")):
            raise AndroidRuntimeError("Z bezpečnostních důvodů lze tímto tlačítkem vypnout jen ADB zařízení emulator-NNNN.")
        adb = self._require_adb()
        out, err, code = self._run([str(adb), "-s", serial, "emu", "kill"], timeout=20)
        result = self._combined(out, err)
        if code != 0:
            raise AndroidRuntimeError(result or f"Vypnutí emulátoru {serial} selhalo.")
        return result or f"Příkaz vypnutí byl odeslán emulátoru {serial}."

    def acceleration_check(self) -> str:
        emulator = self._require_emulator()
        out, err, code = self._run([str(emulator), "-accel-check"], timeout=30)
        result = self._combined(out, err)
        if code != 0:
            raise AndroidRuntimeError(result or "Kontrola hardwarové akcelerace selhala.")
        return result or "Kontrola hardwarové akcelerace byla dokončena."
