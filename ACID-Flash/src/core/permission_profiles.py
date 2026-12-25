"""Encrypted, user-scoped Android runtime-permission and AppOps profiles."""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from src.core.encrypted_data import EncryptedDataError, SecureVaultManager


class PermissionProfileError(RuntimeError):
    """Permission profile capture, encryption or restore failed."""


_SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
_PACKAGE_RE = re.compile(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+\Z")
_USER_RE = re.compile(r"[0-9]{1,6}\Z")
_PERMISSION_RE = re.compile(r"[A-Za-z0-9_.]+(?::[A-Za-z0-9_.]+)?\Z")
_APPOP_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,127}\Z")
_APPOP_MODES = {"allow", "ignore", "deny", "default", "foreground", "errored"}
_PROFILE_FORMAT = "acid-flash-permission-profile"
_PROFILE_VERSION = 1
_PROFILE_FILENAME = "permission-profile.json"
_MAX_PROFILE_BYTES = 2 * 1024 * 1024


@dataclass(frozen=True)
class PermissionProfile:
    package: str
    source_serial: str
    source_model: str
    android_release: str
    source_user_id: str
    created_at: str
    runtime_permissions: dict[str, bool]
    app_ops: dict[str, str]
    warnings: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return {
            "format": _PROFILE_FORMAT,
            "version": _PROFILE_VERSION,
            "package": self.package,
            "source": {
                "serial": self.source_serial,
                "model": self.source_model,
                "android_release": self.android_release,
                "user_id": self.source_user_id,
            },
            "created_at": self.created_at,
            "runtime_permissions": dict(sorted(self.runtime_permissions.items())),
            "app_ops": dict(sorted(self.app_ops.items())),
            "warnings": list(self.warnings),
        }


@dataclass(frozen=True)
class PermissionProfileAction:
    category: str
    name: str
    desired: str
    status: str
    detail: str = ""


@dataclass(frozen=True)
class PermissionProfileRestoreReport:
    serial: str
    package: str
    user_id: str
    actions: tuple[PermissionProfileAction, ...]

    @property
    def applied(self) -> int:
        return sum(item.status == "applied" for item in self.actions)

    @property
    def failed(self) -> int:
        return sum(item.status == "failed" for item in self.actions)

    @property
    def skipped(self) -> int:
        return sum(item.status == "skipped" for item in self.actions)


class PermissionProfileManager:
    """Capture and restore package permission state through documented ADB shell APIs.

    Permission profiles are stored as ACID VAULT files (scrypt + AES-256-GCM).
    Only runtime permissions declared by the app and package-scoped AppOps are
    included. Android remains the authority and can refuse any restore action.
    """

    def __init__(
        self,
        adb_path: str | None,
        vault_manager: SecureVaultManager | None = None,
        runner: Callable | None = None,
    ) -> None:
        self.adb_path = adb_path
        self.vault_manager = vault_manager or SecureVaultManager()
        self._runner = runner or subprocess.run

    @staticmethod
    def _validate_serial(serial: str) -> str:
        value = str(serial or "").strip()
        if not _SERIAL_RE.fullmatch(value):
            raise PermissionProfileError("Neplatné sériové číslo ADB zařízení.")
        return value

    @staticmethod
    def _validate_package(package: str) -> str:
        value = str(package or "").strip()
        if not _PACKAGE_RE.fullmatch(value):
            raise PermissionProfileError("Neplatný identifikátor Android balíčku.")
        return value

    @staticmethod
    def _validate_user(user_id: str | int) -> str:
        value = str(user_id)
        if not _USER_RE.fullmatch(value):
            raise PermissionProfileError("Android user ID musí být nezáporné celé číslo.")
        return value

    def _run(self, serial: str, suffix: list[str], timeout: int = 45) -> tuple[str, str, int]:
        serial = self._validate_serial(serial)
        if not self.adb_path:
            raise PermissionProfileError("ADB nebylo nalezeno. Nastav Android Platform Tools.")
        try:
            result = self._runner(
                [self.adb_path, "-s", serial, *suffix], capture_output=True,
                text=True, encoding="utf-8", errors="replace", timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise PermissionProfileError(f"ADB překročilo časový limit ({timeout} s).") from exc
        except OSError as exc:
            raise PermissionProfileError(f"ADB nelze spustit: {exc}") from exc
        return result.stdout or "", result.stderr or "", int(result.returncode or 0)

    @staticmethod
    def _combined(stdout: str, stderr: str) -> str:
        return "\n".join(part.strip() for part in (stdout, stderr) if part and part.strip())

    @classmethod
    def parse_package_dump(cls, dumpsys: str, user_id: str | int) -> tuple[tuple[str, ...], dict[str, bool]]:
        """Parse manifest-requested permissions and runtime state for one user.

        The parser intentionally requires a user-specific `runtime permissions:`
        section. It will not silently treat global or another user's state as the
        selected user's state.
        """
        user = cls._validate_user(user_id)
        requested: list[str] = []
        lines = (dumpsys or "").splitlines()
        requested_start = None
        requested_indent = None
        for index, line in enumerate(lines):
            match = re.match(r"^(\s*)requested permissions:\s*$", line, re.IGNORECASE)
            if match:
                requested_start = index + 1
                requested_indent = len(match.group(1))
                break
        if requested_start is not None:
            for line in lines[requested_start:]:
                if line.strip() and len(line) - len(line.lstrip()) <= requested_indent:
                    break
                match = re.search(r"([A-Za-z0-9_.]+(?::[A-Za-z0-9_.]+)?)", line.strip())
                if match and cls._permission_name_is_plausible(match.group(1)):
                    requested.append(match.group(1))

        user_start = None
        user_end = len(lines)
        user_pattern = re.compile(rf"^\s*User\s+{re.escape(user)}:\s*", re.IGNORECASE)
        next_user_pattern = re.compile(r"^\s*User\s+[0-9]{1,6}:\s*", re.IGNORECASE)
        for index, line in enumerate(lines):
            if user_pattern.match(line):
                user_start = index + 1
                for end in range(user_start, len(lines)):
                    if next_user_pattern.match(lines[end]):
                        user_end = end
                        break
                break
        if user_start is None:
            raise PermissionProfileError(f"`dumpsys package` neposkytl stav uživatele {user}.")

        user_lines = lines[user_start:user_end]
        runtime_marker = None
        for index, line in enumerate(user_lines):
            if re.match(r"^\s*runtime permissions:\s*$", line, re.IGNORECASE):
                runtime_marker = index + 1
                break
        if runtime_marker is None:
            if not requested:
                return (), {}
            raise PermissionProfileError(
                "Android nevrátil samostatnou sekci runtime permissions pro vybraného uživatele; profil nebyl vytvořen, aby neuložil nesprávný stav."
            )

        runtime: dict[str, bool] = {}
        for line in user_lines[runtime_marker:]:
            # Runtime permission entries have a fully qualified name and an
            # explicit granted=true/false state. Other dumpsys sections are ignored.
            match = re.match(
                r"^\s*([A-Za-z0-9_.]+(?::[A-Za-z0-9_.]+)?)\s*:\s*granted=(true|false)\b",
                line, re.IGNORECASE,
            )
            if match and cls._permission_name_is_plausible(match.group(1)):
                runtime[match.group(1)] = match.group(2).casefold() == "true"
        requested_set = set(requested)
        # If an OEM dump lists a runtime entry missing from requested permissions,
        # retain it only when the package dump still exposes the permission entry.
        for name in list(runtime):
            if requested_set and name not in requested_set:
                del runtime[name]
        return tuple(sorted(set(requested), key=str.casefold)), dict(sorted(runtime.items()))

    @staticmethod
    def _permission_name_is_plausible(name: str) -> bool:
        return bool(_PERMISSION_RE.fullmatch(name) and "." in name)

    @staticmethod
    def parse_app_ops(output: str) -> dict[str, str]:
        found: dict[str, str] = {}
        pattern = re.compile(
            r"^\s*([A-Za-z][A-Za-z0-9_]{0,127})\s*:\s*(allow|ignore|deny|default|foreground|errored)(?=$|[\s;,])",
            re.IGNORECASE,
        )
        for line in (output or "").splitlines():
            match = pattern.match(line)
            if match:
                operation = match.group(1).upper()
                mode = match.group(2).lower()
                if _APPOP_RE.fullmatch(operation) and mode in _APPOP_MODES:
                    found[operation] = mode
        return dict(sorted(found.items()))

    def capture(self, serial: str, package: str, user_id: str | int = 0) -> PermissionProfile:
        serial = self._validate_serial(serial)
        package = self._validate_package(package)
        user = self._validate_user(user_id)
        packages_out, packages_err, packages_code = self._run(
            serial, ["shell", "pm", "list", "packages", "--user", user], timeout=60
        )
        if packages_code != 0:
            raise PermissionProfileError(self._combined(packages_out, packages_err) or "Android nedokázal vypsat balíčky pro vybraného uživatele.")
        installed = {
            line.strip().partition(":")[2].strip()
            for line in packages_out.splitlines() if line.strip().startswith("package:")
        }
        if package not in installed:
            raise PermissionProfileError(f"Balíček {package} není nainstalovaný pro Android user {user}.")

        dumpsys_out, dumpsys_err, dumpsys_code = self._run(
            serial, ["shell", "dumpsys", "package", package], timeout=60
        )
        if dumpsys_code != 0:
            raise PermissionProfileError(self._combined(dumpsys_out, dumpsys_err) or "Android nedokázal načíst stav balíčku.")
        requested, runtime = self.parse_package_dump(dumpsys_out, user)

        warnings: list[str] = []
        appops_out, appops_err, appops_code = self._run(
            serial, ["shell", "cmd", "appops", "get", "--user", user, package], timeout=30
        )
        if appops_code != 0:
            # Older builds may expose appops as a direct shell command.
            appops_out, appops_err, appops_code = self._run(
                serial, ["shell", "appops", "get", "--user", user, package], timeout=30
            )
        if appops_code == 0:
            app_ops = self.parse_app_ops(self._combined(appops_out, appops_err))
        else:
            app_ops = {}
            warnings.append("AppOps nebyly na tomto Android/OEM buildu dostupné; profil obsahuje pouze runtime permissions.")

        model_out, _, model_code = self._run(serial, ["shell", "getprop", "ro.product.model"], timeout=12)
        release_out, _, release_code = self._run(serial, ["shell", "getprop", "ro.build.version.release"], timeout=12)
        return PermissionProfile(
            package=package,
            source_serial=serial,
            source_model=model_out.strip() if model_code == 0 and model_out.strip() else "unknown",
            android_release=release_out.strip() if release_code == 0 and release_out.strip() else "unknown",
            source_user_id=user,
            created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            runtime_permissions=runtime,
            app_ops=app_ops,
            warnings=tuple(warnings),
        )

    @staticmethod
    def validate_profile_dict(data: object) -> PermissionProfile:
        if not isinstance(data, dict) or data.get("format") != _PROFILE_FORMAT or data.get("version") != _PROFILE_VERSION:
            raise PermissionProfileError("Soubor neobsahuje podporovaný ACID FLASH Permission Profile.")
        package = PermissionProfileManager._validate_package(data.get("package", ""))
        source = data.get("source")
        if not isinstance(source, dict):
            raise PermissionProfileError("Profil nemá platná metadata zdrojového zařízení.")
        serial = PermissionProfileManager._validate_serial(source.get("serial", "unknown"))
        model = str(source.get("model", "unknown"))[:160]
        release = str(source.get("android_release", "unknown"))[:80]
        user = PermissionProfileManager._validate_user(source.get("user_id", "0"))
        created_at = str(data.get("created_at", ""))[:80]

        raw_permissions = data.get("runtime_permissions")
        if not isinstance(raw_permissions, dict) or len(raw_permissions) > 500:
            raise PermissionProfileError("Profil obsahuje neplatný seznam runtime permissions.")
        permissions: dict[str, bool] = {}
        for name, granted in raw_permissions.items():
            if not isinstance(name, str) or not _PERMISSION_RE.fullmatch(name) or "." not in name or not isinstance(granted, bool):
                raise PermissionProfileError("Profil obsahuje neplatný runtime permission záznam.")
            permissions[name] = granted

        raw_ops = data.get("app_ops")
        if not isinstance(raw_ops, dict) or len(raw_ops) > 1000:
            raise PermissionProfileError("Profil obsahuje neplatný seznam AppOps.")
        app_ops: dict[str, str] = {}
        for name, mode in raw_ops.items():
            if not isinstance(name, str) or not _APPOP_RE.fullmatch(name) or not isinstance(mode, str) or mode.lower() not in _APPOP_MODES:
                raise PermissionProfileError("Profil obsahuje neplatný AppOp záznam.")
            app_ops[name.upper()] = mode.lower()
        raw_warnings = data.get("warnings", [])
        if not isinstance(raw_warnings, list) or len(raw_warnings) > 100:
            raise PermissionProfileError("Profil obsahuje neplatný seznam upozornění.")
        warnings = tuple(str(item)[:500] for item in raw_warnings)
        return PermissionProfile(
            package=package, source_serial=serial, source_model=model,
            android_release=release, source_user_id=user,
            created_at=created_at, runtime_permissions=permissions,
            app_ops=app_ops, warnings=warnings,
        )

    def export_encrypted(
        self,
        profile: PermissionProfile,
        output_file: str | Path,
        password: str,
    ) -> str:
        target = Path(output_file).expanduser().absolute()
        if target.suffix.casefold() != ".acidvault":
            raise PermissionProfileError("Šifrovaný profil musí mít příponu .acidvault.")
        if target.exists() or target.is_symlink():
            raise PermissionProfileError("Cílový soubor již existuje; přepsání je zablokováno.")
        if not target.parent.is_dir():
            raise PermissionProfileError("Cílová složka neexistuje.")
        try:
            self.vault_manager.validate_password(password)
            with tempfile.TemporaryDirectory(prefix="acid-permission-profile-") as temp_dir:
                source_dir = Path(temp_dir)
                (source_dir / _PROFILE_FILENAME).write_text(
                    json.dumps(profile.to_dict(), ensure_ascii=False, sort_keys=True, indent=2),
                    encoding="utf-8",
                )
                result = self.vault_manager.create_vault(source_dir, target, password)
                return result.path
        except (EncryptedDataError, OSError, TypeError, ValueError) as exc:
            raise PermissionProfileError(f"Šifrovaný profil nelze vytvořit: {exc}") from exc

    def import_encrypted(self, vault_file: str | Path, password: str) -> PermissionProfile:
        path = Path(vault_file).expanduser().resolve()
        if path.suffix.casefold() != ".acidvault" or not path.is_file():
            raise PermissionProfileError("Vyber existující ACID VAULT soubor s příponou .acidvault.")
        try:
            with tempfile.TemporaryDirectory(prefix="acid-permission-profile-restore-") as temp_dir:
                extracted = Path(temp_dir) / "content"
                self.vault_manager.extract_vault(path, extracted, password)
                payload = extracted / _PROFILE_FILENAME
                if not payload.is_file() or payload.stat().st_size > _MAX_PROFILE_BYTES:
                    raise PermissionProfileError("Šifrovaný archiv neobsahuje platný permission-profile.json.")
                data = json.loads(payload.read_text(encoding="utf-8"))
                return self.validate_profile_dict(data)
        except PermissionProfileError:
            raise
        except (EncryptedDataError, OSError, UnicodeError, json.JSONDecodeError, TypeError, ValueError) as exc:
            raise PermissionProfileError(f"Permission Profile nelze bezpečně načíst: {exc}") from exc

    def restore(
        self,
        serial: str,
        profile: PermissionProfile,
        user_id: str | int = 0,
    ) -> PermissionProfileRestoreReport:
        serial = self._validate_serial(serial)
        user = self._validate_user(user_id)
        package = self._validate_package(profile.package)

        packages_out, packages_err, packages_code = self._run(
            serial, ["shell", "pm", "list", "packages", "--user", user], timeout=60
        )
        if packages_code != 0:
            raise PermissionProfileError(self._combined(packages_out, packages_err) or "Nelze ověřit cílové balíčky.")
        installed = {
            line.strip().partition(":")[2].strip()
            for line in packages_out.splitlines() if line.strip().startswith("package:")
        }
        if package not in installed:
            raise PermissionProfileError(f"Balíček {package} není nainstalovaný pro cílového uživatele {user}.")

        dumpsys_out, dumpsys_err, dumpsys_code = self._run(
            serial, ["shell", "dumpsys", "package", package], timeout=60
        )
        if dumpsys_code != 0:
            raise PermissionProfileError(self._combined(dumpsys_out, dumpsys_err) or "Nelze ověřit deklarovaná oprávnění cílové aplikace.")
        requested, _current_runtime = self.parse_package_dump(dumpsys_out, user)
        requested_set = set(requested)

        actions: list[PermissionProfileAction] = []
        for permission, granted in profile.runtime_permissions.items():
            if permission not in requested_set:
                actions.append(PermissionProfileAction(
                    "runtime permission", permission, "granted" if granted else "denied",
                    "skipped", "Cílová verze aplikace toto oprávnění nedeklaruje.",
                ))
                continue
            verb = "grant" if granted else "revoke"
            out, err, code = self._run(
                serial, ["shell", "pm", verb, "--user", user, package, permission], timeout=35
            )
            detail = self._combined(out, err)
            actions.append(PermissionProfileAction(
                "runtime permission", permission, "granted" if granted else "denied",
                "applied" if code == 0 else "failed", detail or ("OK" if code == 0 else f"Exit code {code}"),
            ))

        for operation, mode in profile.app_ops.items():
            if not _APPOP_RE.fullmatch(operation) or mode not in _APPOP_MODES:
                actions.append(PermissionProfileAction("AppOp", operation, mode, "skipped", "Neplatná nebo nepodporovaná položka profilu."))
                continue
            out, err, code = self._run(
                serial, ["shell", "cmd", "appops", "set", "--user", user, package, operation, mode], timeout=35
            )
            detail = self._combined(out, err)
            actions.append(PermissionProfileAction(
                "AppOp", operation, mode, "applied" if code == 0 else "failed",
                detail or ("OK" if code == 0 else f"Exit code {code}"),
            ))
        return PermissionProfileRestoreReport(serial, package, user, tuple(actions))
