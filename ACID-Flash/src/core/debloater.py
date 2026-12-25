"""Rootless Android system-app management using serial-scoped ADB.

The UAD-NG community package catalogue is fetched only on explicit request,
validated, and cached locally. No catalogue data is bundled into ACID FLASH.
All device-changing operations are scoped to one Android user/profile.
"""
from __future__ import annotations

import csv
import json
import os
import re
import subprocess
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable


CATALOG_URL = (
    "https://raw.githubusercontent.com/Universal-Debloater-Alliance/"
    "universal-android-debloater-next-generation/refs/heads/main/resources/assets/uad_lists.json"
)
MAX_CATALOG_BYTES = 8 * 1024 * 1024
MAX_PACKAGES = 20_000
_SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
_PACKAGE_RE = re.compile(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+\Z")
_USER_RE = re.compile(r"UserInfo\{(\d+):([^:}]*)(?::([^}]*))?\}")

# These are core Android/account/telephony components, not normal debloat targets.
# OEM launchers and vendor system apps are intentionally not hard-coded here.
_HARD_PROTECTED = frozenset({
    "android",
    "com.android.systemui",
    "com.android.settings",
    "com.android.phone",
    "com.android.server.telecom",
    "com.android.providers.telephony",
    "com.android.providers.settings",
    "com.android.permissioncontroller",
    "com.google.android.permissioncontroller",
    "com.google.android.gms",
    "com.google.android.gsf",
    "com.android.vending",
    "com.android.providers.contacts",
    "com.android.providers.downloads",
    # Common default launchers (vendor variants differ; the community list is advisory).
    "com.android.launcher3",
    "com.miui.home",
    "com.google.android.apps.nexuslauncher",
    "com.sec.android.app.launcher",
    "com.oppo.launcher",
    "com.coloros.launcher",
    "com.realme.launcher",
    "com.oneplus.launcher",
    "com.huawei.android.launcher",
    "com.motorola.launcher3",
    "com.vivo.launcher",
    "com.bbk.launcher2",
    "com.transsion.XOSLauncher",
    # Common input methods; never offer these for package removal.
    "com.google.android.inputmethod.latin",
    "com.android.inputmethod.latin",
    "com.samsung.android.honeyboard",
    "com.touchtype.swiftkey",
    "com.baidu.input",
    "com.sohu.inputmethod.sogou",
    "com.iflytek.inputmethod",
})

_REMOVAL_LABELS = {
    "Recommended": "Doporučeno",
    "Advanced": "Pokročilé",
    "Expert": "Expertní",
    "Unsafe": "Nebezpečné",
}


class DebloaterError(RuntimeError):
    """Raised when package discovery or management cannot be completed."""


@dataclass(frozen=True)
class AndroidUser:
    user_id: int
    name: str
    current: bool = False


@dataclass(frozen=True)
class PackageCatalogEntry:
    package: str
    source: str = "Unknown"
    description: str = "Balíček není v komunitní databázi UAD-NG. Jeho účel nebyl ověřen."
    dependencies: tuple[str, ...] = ()
    needed_by: tuple[str, ...] = ()
    labels: tuple[str, ...] = ()
    removal: str = "Unknown"

    @property
    def localized_removal(self) -> str:
        return _REMOVAL_LABELS.get(self.removal, "Neznámé")


@dataclass(frozen=True)
class AndroidPackageRecord:
    package: str
    user_id: int
    is_system: bool
    state: str
    catalog: PackageCatalogEntry

    @property
    def can_recommend_removal(self) -> bool:
        return self.is_system and self.catalog.removal == "Recommended" and self.package not in _HARD_PROTECTED


@dataclass(frozen=True)
class DebloatOperationResult:
    package: str
    action: str
    success: bool
    message: str


@dataclass(frozen=True)
class DebloatSnapshot:
    serial: str
    user_id: int
    created_at: str
    states: dict[str, str]


class AndroidDebloater:
    """List and change package state for a selected Android user without root."""

    def __init__(
        self,
        adb_path: str | None = None,
        catalog_path: str | Path | None = None,
        runner: Callable | None = None,
        catalog_fetcher: Callable[[str], bytes] | None = None,
    ) -> None:
        self.adb_path = adb_path
        self.catalog_path = Path(catalog_path) if catalog_path else self._default_catalog_path()
        self._runner = runner or subprocess.run
        self._catalog_fetcher = catalog_fetcher or self._fetch_catalog_bytes
        self._catalog: dict[str, PackageCatalogEntry] = {}
        self._catalog_loaded = False

    @staticmethod
    def _default_catalog_path() -> Path:
        base = os.environ.get("APPDATA") or os.environ.get("LOCALAPPDATA")
        root = Path(base) if base else Path.home() / ".config"
        return root / "ACIDFlash" / "cache" / "uad_lists.json"

    @staticmethod
    def _fetch_catalog_bytes(url: str) -> bytes:
        request = urllib.request.Request(
            url,
            headers={"User-Agent": "ACID-FLASH-Debloater/0.41.0", "Accept": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=25) as response:
            raw = response.read(MAX_CATALOG_BYTES + 1)
        if len(raw) > MAX_CATALOG_BYTES:
            raise DebloaterError("Komunitní databáze překračuje limit 8 MiB.")
        return raw

    @staticmethod
    def _validate_serial(serial: str) -> None:
        if not _SERIAL_RE.fullmatch(serial or ""):
            raise DebloaterError("Neplatné sériové číslo ADB zařízení.")

    @staticmethod
    def _validate_package(package: str) -> None:
        if package not in {"android"} and not _PACKAGE_RE.fullmatch(package or ""):
            raise DebloaterError(f"Neplatný identifikátor balíčku: {package!r}.")

    @staticmethod
    def _validate_user_id(user_id: int | str) -> int:
        try:
            value = int(user_id)
        except (TypeError, ValueError) as exc:
            raise DebloaterError("Android user ID musí být celé číslo.") from exc
        if value < 0 or value > 9999:
            raise DebloaterError("Android user ID je mimo povolený rozsah 0–9999.")
        return value

    def _adb(self) -> str:
        import shutil
        candidate = Path(self.adb_path).expanduser() if self.adb_path else None
        if candidate and candidate.is_file():
            return str(candidate.resolve())
        found = shutil.which("adb")
        if found:
            return str(Path(found).resolve())
        raise DebloaterError("ADB nebylo nalezeno. Nastav Android Platform Tools v Nastavení.")

    def _run(self, args: list[str], timeout: int = 45) -> tuple[str, str, int | None]:
        try:
            proc = self._runner(
                args,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            return proc.stdout or "", proc.stderr or "", proc.returncode
        except subprocess.TimeoutExpired:
            return "", f"Příkaz překročil časový limit ({timeout} s).", None
        except OSError as exc:
            return "", str(exc), None

    def _require_device(self, serial: str) -> None:
        self._validate_serial(serial)
        out, err, code = self._run([self._adb(), "-s", serial, "get-state"], timeout=15)
        if code != 0 or out.strip() != "device":
            raise DebloaterError((out + "\n" + err).strip() or "Zařízení není online nebo nemá potvrzené ADB oprávnění.")

    @staticmethod
    def _parse_package_lines(output: str) -> set[str]:
        packages: set[str] = set()
        for line in output.splitlines():
            line = line.strip()
            if not line.startswith("package:"):
                continue
            package = line.partition(":")[2].strip().split("=", 1)[-1]
            if package == "android" or _PACKAGE_RE.fullmatch(package):
                packages.add(package)
        return packages

    @staticmethod
    def parse_users(output: str) -> list[AndroidUser]:
        users: list[AndroidUser] = []
        for match in _USER_RE.finditer(output or ""):
            user_id = int(match.group(1))
            name = (match.group(2) or f"User {user_id}").strip() or f"User {user_id}"
            flags = (match.group(3) or "").casefold()
            users.append(AndroidUser(user_id, name, "current" in flags))
        if not users and "0" in (output or ""):
            users.append(AndroidUser(0, "Owner", True))
        return users

    @staticmethod
    def parse_current_user_id(output: str) -> int | None:
        """Parse the integer emitted by `cmd activity get-current-user` / `am get-current-user`."""
        match = re.search(r"(?m)^\s*(\d+)\s*$", output or "")
        if not match:
            return None
        value = int(match.group(1))
        return value if 0 <= value <= 9999 else None

    def list_users(self, serial: str) -> list[AndroidUser]:
        self._require_device(serial)
        out, err, code = self._run([self._adb(), "-s", serial, "shell", "pm", "list", "users"])
        if code != 0:
            raise DebloaterError((out + "\n" + err).strip() or "Nepodařilo se načíst Android uživatele.")
        users = self.parse_users(out)

        # The flags printed by `pm list users` are not consistent across OEMs and
        # Android releases. Ask ActivityManager for the active foreground user.
        current_out, _, current_code = self._run(
            [self._adb(), "-s", serial, "shell", "cmd", "activity", "get-current-user"], timeout=15
        )
        current_id = self.parse_current_user_id(current_out) if current_code == 0 else None
        if current_id is None:
            current_out, _, current_code = self._run(
                [self._adb(), "-s", serial, "shell", "am", "get-current-user"], timeout=15
            )
            current_id = self.parse_current_user_id(current_out) if current_code == 0 else None
        if current_id is not None:
            users = [AndroidUser(item.user_id, item.name, item.user_id == current_id) for item in users]
        return sorted(users, key=lambda item: (not item.current, item.user_id))

    def load_catalog(self, force_refresh: bool = False) -> dict[str, PackageCatalogEntry]:
        if self._catalog_loaded and not force_refresh:
            return dict(self._catalog)
        if force_refresh:
            try:
                raw = self._catalog_fetcher(CATALOG_URL)
                parsed = self._parse_catalog_bytes(raw)
                self._write_catalog_cache(raw)
                self._catalog = parsed
                self._catalog_loaded = True
                return dict(parsed)
            except Exception as exc:
                raise DebloaterError(f"Aktualizace UAD-NG databáze selhala: {exc}") from exc
        if self.catalog_path.is_file():
            try:
                raw = self.catalog_path.read_bytes()
                self._catalog = self._parse_catalog_bytes(raw)
                self._catalog_loaded = True
                return dict(self._catalog)
            except Exception:
                # An invalid cache is never trusted; keep operating with unknown labels.
                self._catalog = {}
        self._catalog_loaded = True
        return dict(self._catalog)

    def _write_catalog_cache(self, raw: bytes) -> None:
        self.catalog_path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.catalog_path.with_suffix(self.catalog_path.suffix + ".tmp")
        temp.write_bytes(raw)
        temp.replace(self.catalog_path)

    @staticmethod
    def _parse_catalog_bytes(raw: bytes) -> dict[str, PackageCatalogEntry]:
        if not raw or len(raw) > MAX_CATALOG_BYTES:
            raise DebloaterError("Komunitní databáze je prázdná nebo příliš velká.")
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise DebloaterError("Komunitní databáze neobsahuje platný UTF-8 JSON.") from exc
        if not isinstance(payload, dict) or not payload or len(payload) > MAX_PACKAGES:
            raise DebloaterError("Struktura komunitní databáze není platná.")
        result: dict[str, PackageCatalogEntry] = {}
        for package, value in payload.items():
            if not isinstance(package, str) or not (package == "android" or _PACKAGE_RE.fullmatch(package)):
                continue
            if not isinstance(value, dict):
                continue
            removal = value.get("removal")
            if removal not in {"Recommended", "Advanced", "Expert", "Unsafe"}:
                removal = "Unknown"
            def string_tuple(key: str) -> tuple[str, ...]:
                items = value.get(key, [])
                if not isinstance(items, list):
                    return ()
                return tuple(item for item in items if isinstance(item, str) and len(item) <= 255)[:256]
            source = value.get("list") if isinstance(value.get("list"), str) else "Unknown"
            description = value.get("description") if isinstance(value.get("description"), str) else "Bez popisu."
            result[package] = PackageCatalogEntry(
                package=package,
                source=source[:80],
                description=description[:12_000],
                dependencies=string_tuple("dependencies"),
                needed_by=string_tuple("neededBy"),
                labels=string_tuple("labels"),
                removal=removal,
            )
        if not result:
            raise DebloaterError("Databáze neobsahuje žádné platné identifikátory balíčků.")
        return result

    def list_packages(self, serial: str, user_id: int | str = 0, include_third_party: bool = False) -> list[AndroidPackageRecord]:
        self._require_device(serial)
        uid = self._validate_user_id(user_id)
        base = [self._adb(), "-s", serial, "shell", "pm", "list", "packages"]
        all_out, all_err, all_code = self._run(base + ["--user", str(uid)], timeout=90)
        if all_code != 0:
            raise DebloaterError((all_out + "\n" + all_err).strip() or "Seznam balíčků se nepodařilo načíst.")
        installed = self._parse_package_lines(all_out)
        if len(installed) > MAX_PACKAGES:
            raise DebloaterError("Telefon vrátil neobvykle velký seznam balíčků.")
        sys_out, sys_err, sys_code = self._run(base + ["-s", "--user", str(uid)], timeout=90)
        if sys_code != 0:
            raise DebloaterError((sys_out + "\n" + sys_err).strip() or "Klasifikaci systémových balíčků se nepodařilo načíst.")
        system = self._parse_package_lines(sys_out)
        dis_out, dis_err, dis_code = self._run(base + ["-d", "--user", str(uid)], timeout=90)
        if dis_code != 0:
            # Older OEM package managers may not implement the -d filter.
            disabled: set[str] = set()
        else:
            disabled = self._parse_package_lines(dis_out)
        catalog = self.load_catalog()
        result: list[AndroidPackageRecord] = []
        for package in sorted(installed, key=str.casefold):
            is_system = package in system
            if not include_third_party and not is_system:
                continue
            entry = catalog.get(package, PackageCatalogEntry(package=package))
            state = "Zakázáno" if package in disabled else "Povoleno"
            result.append(AndroidPackageRecord(package, uid, is_system, state, entry))
        return result

    def _preflight_package_change(
        self,
        package: str,
        installed: set[str],
        record: AndroidPackageRecord | None,
        allow_risky: bool,
    ) -> None:
        self._validate_package(package)
        if package in _HARD_PROTECTED:
            raise DebloaterError(f"{package} je chráněná základní součást Androidu a nelze ji odebrat ani vypnout v ACID FLASH.")
        if record is None:
            raise DebloaterError(f"Balíček {package} není v aktuálním seznamu cílového profilu. Obnov seznam aplikací.")
        if not record.is_system:
            raise DebloaterError(f"{package} není systémový balíček. Debloater spravuje pouze předinstalované systémové aplikace.")
        if record.catalog.removal in {"Unsafe", "Expert", "Unknown"} and not allow_risky:
            raise DebloaterError(
                f"{package} má úroveň {record.catalog.localized_removal}. Pro zásah je nutné výslovně povolit expertní/neznámé balíčky."
            )
        dependencies = set(record.catalog.needed_by) & installed
        if dependencies and not allow_risky:
            names = ", ".join(sorted(dependencies)[:8])
            raise DebloaterError(f"{package} používají další nainstalované balíčky: {names}. Zásah je zablokován.")

    def change_package_state(
        self,
        serial: str,
        user_id: int | str,
        package: str,
        action: str,
        current_records: Iterable[AndroidPackageRecord],
        allow_risky: bool = False,
    ) -> DebloatOperationResult:
        self._require_device(serial)
        uid = self._validate_user_id(user_id)
        self._validate_package(package)
        record_map = {item.package: item for item in current_records}
        installed = set(record_map)
        if action in {"uninstall", "disable"}:
            self._preflight_package_change(package, installed, record_map.get(package), allow_risky)
        elif action == "enable":
            if package not in record_map:
                raise DebloaterError(f"Balíček {package} není pro tento profil nainstalovaný. Použij obnovu systémového balíčku.")
            if not record_map[package].is_system:
                raise DebloaterError(f"{package} není systémový balíček. Použij běžný APK Manager.")
        elif action != "restore":
            raise DebloaterError("Neznámá operace Debloateru.")
        if action == "uninstall":
            args = [self._adb(), "-s", serial, "shell", "pm", "uninstall", "-k", "--user", str(uid), package]
        elif action == "disable":
            args = [self._adb(), "-s", serial, "shell", "pm", "disable-user", "--user", str(uid), package]
        elif action == "enable":
            args = [self._adb(), "-s", serial, "shell", "pm", "enable", "--user", str(uid), package]
        else:
            args = [self._adb(), "-s", serial, "shell", "cmd", "package", "install-existing", "--user", str(uid), package]
        out, err, code = self._run(args, timeout=90)
        message = (out + "\n" + err).strip()
        success = code == 0 and not any(token in message.casefold() for token in ("failure", "unknown package", "not installed"))
        if action == "restore" and not success:
            # A package may still be installed but disabled; enable is a valid fallback.
            fallback = [self._adb(), "-s", serial, "shell", "pm", "enable", "--user", str(uid), package]
            out2, err2, code2 = self._run(fallback, timeout=60)
            message = (out2 + "\n" + err2).strip() or message
            success = code2 == 0 and "failure" not in message.casefold()
        return DebloatOperationResult(package, action, success, message or ("OK" if success else f"ADB skončilo s kódem {code}."))

    def batch_change(
        self,
        serial: str,
        user_id: int | str,
        packages: Iterable[str],
        action: str,
        current_records: Iterable[AndroidPackageRecord],
        allow_risky: bool = False,
    ) -> list[DebloatOperationResult]:
        self._require_device(serial)
        uid = self._validate_user_id(user_id)
        selected = tuple(dict.fromkeys(packages))
        if not selected:
            raise DebloaterError("Nebyly vybrány žádné balíčky.")
        if len(selected) > 500:
            raise DebloaterError("Jedna dávka je omezena na 500 balíčků.")
        records = tuple(current_records)
        record_map = {item.package: item for item in records}
        installed = set(record_map)
        for package in selected:
            if action in {"uninstall", "disable"}:
                self._preflight_package_change(package, installed, record_map.get(package), allow_risky)
            elif action == "enable":
                self._validate_package(package)
                record = record_map.get(package)
                if record is None or not record.is_system:
                    raise DebloaterError(f"{package} není nainstalovaný systémový balíček tohoto profilu.")
            elif action == "restore":
                self._validate_package(package)
            else:
                raise DebloaterError("Neznámá operace Debloateru.")
        # Do not silently stop after one package fails; report each exact result.
        results = []
        for package in selected:
            try:
                results.append(self.change_package_state(serial, uid, package, action, records, allow_risky))
            except Exception as exc:
                results.append(DebloatOperationResult(package, action, False, str(exc)))
        return results

    @staticmethod
    def create_snapshot(serial: str, user_id: int | str, records: Iterable[AndroidPackageRecord]) -> DebloatSnapshot:
        AndroidDebloater._validate_serial(serial)
        uid = AndroidDebloater._validate_user_id(user_id)
        states = {item.package: ("disabled" if item.state == "Zakázáno" else "enabled") for item in records if item.is_system}
        return DebloatSnapshot(serial, uid, datetime.now(timezone.utc).isoformat(), states)

    @staticmethod
    def save_snapshot(path: str | Path, snapshot: DebloatSnapshot) -> Path:
        destination = Path(path).expanduser()
        if destination.exists():
            raise DebloaterError("Soubor snapshot již existuje. Vyber jinou cestu, aby se nic nepřepsalo.")
        payload = {
            "format": "acid-flash-debloater-snapshot-v1",
            "serial": snapshot.serial,
            "user_id": snapshot.user_id,
            "created_at": snapshot.created_at,
            "states": snapshot.states,
        }
        destination.parent.mkdir(parents=True, exist_ok=True)
        temp = destination.with_suffix(destination.suffix + ".tmp")
        temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(destination)
        return destination

    @staticmethod
    def load_snapshot(path: str | Path) -> DebloatSnapshot:
        try:
            payload = json.loads(Path(path).expanduser().read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise DebloaterError(f"Snapshot nelze načíst: {exc}") from exc
        if not isinstance(payload, dict) or payload.get("format") != "acid-flash-debloater-snapshot-v1":
            raise DebloaterError("Soubor nemá podporovaný formát ACID FLASH snapshotu.")
        serial = payload.get("serial")
        user_id = AndroidDebloater._validate_user_id(payload.get("user_id"))
        AndroidDebloater._validate_serial(serial or "")
        states = payload.get("states")
        if not isinstance(states, dict) or len(states) > MAX_PACKAGES:
            raise DebloaterError("Snapshot obsahuje neplatný seznam stavů balíčků.")
        validated: dict[str, str] = {}
        for package, state in states.items():
            AndroidDebloater._validate_package(package)
            if state not in {"enabled", "disabled"}:
                raise DebloaterError(f"Snapshot obsahuje neplatný stav balíčku {package}.")
            validated[package] = state
        created_at = payload.get("created_at") if isinstance(payload.get("created_at"), str) else ""
        return DebloatSnapshot(serial, user_id, created_at, validated)

    def apply_snapshot(self, serial: str, user_id: int | str, snapshot: DebloatSnapshot,
                       current_records: Iterable[AndroidPackageRecord]) -> list[DebloatOperationResult]:
        uid = self._validate_user_id(user_id)
        if snapshot.serial != serial:
            raise DebloaterError(f"Snapshot patří zařízení {snapshot.serial}, aktuálně je vybráno {serial}.")
        if snapshot.user_id != uid:
            raise DebloaterError(f"Snapshot patří Android profilu {snapshot.user_id}, aktuálně je vybrán profil {uid}.")
        self._require_device(serial)
        records = tuple(current_records)
        results: list[DebloatOperationResult] = []
        current = {item.package: item for item in records}
        for package, desired in snapshot.states.items():
            record = current.get(package)
            if desired == "enabled" and record is None:
                restored = self.change_package_state(serial, uid, package, "restore", records, allow_risky=True)
                results.append(restored)
            elif desired == "disabled" and record is None:
                restored = self.change_package_state(serial, uid, package, "restore", records, allow_risky=True)
                results.append(restored)
                if restored.success:
                    cached = self._catalog.get(package, PackageCatalogEntry(package=package))
                    synthetic = AndroidPackageRecord(package, uid, True, "Povoleno", cached)
                    results.append(self.change_package_state(serial, uid, package, "disable", records + (synthetic,), allow_risky=True))
            elif desired == "disabled" and record and record.state != "Zakázáno":
                results.append(self.change_package_state(serial, uid, package, "disable", records, allow_risky=True))
            elif desired == "enabled" and record and record.state == "Zakázáno":
                results.append(self.change_package_state(serial, uid, package, "enable", records, allow_risky=True))
        return results

    @staticmethod
    def export_selection(path: str | Path, packages: Iterable[str]) -> Path:
        destination = Path(path).expanduser()
        selected = tuple(dict.fromkeys(packages))
        for package in selected:
            AndroidDebloater._validate_package(package)
        if destination.exists():
            raise DebloaterError("Exportní soubor již existuje; vyber jinou cestu.")
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("x", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["package"])
            for package in selected:
                writer.writerow([package])
        return destination
