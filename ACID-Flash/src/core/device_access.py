"""ADB privilege, Android permission and package administration controls.

Every operation is scoped to an explicitly selected ADB serial.  ACID FLASH
surfaces the result reported by Android rather than pretending that ADB can
override platform-enforced permission protection levels.
"""
from __future__ import annotations

import re
import shlex
import subprocess
from dataclasses import dataclass
from typing import Callable


class DeviceAccessError(RuntimeError):
    """An ADB device-access operation could not be completed."""


@dataclass(frozen=True)
class PrivilegeStatus:
    shell_identity: str
    root_available: bool
    root_identity: str
    adb_root_capable: str


@dataclass(frozen=True)
class AndroidUser:
    user_id: str
    name: str
    flags: str = ""


class AndroidDeviceAccess:
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    PACKAGE_RE = re.compile(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+\Z")
    PERMISSION_RE = re.compile(r"[A-Za-z0-9_.]+(?::[A-Za-z0-9_.]+)?\Z")
    APPOP_RE = re.compile(r"[A-Za-z0-9_:.-]{1,128}\Z")
    USER_RE = re.compile(r"[0-9]{1,6}\Z")
    USER_NAME_RE = re.compile(r"[A-Za-z0-9 _.-]{1,48}\Z")
    USER_RESTRICTION_RE = re.compile(r"[a-z][a-z0-9_]{0,79}\Z")
    MAX_COMMAND_LENGTH = 32768
    APP_OP_MODES = {"allow", "ignore", "deny", "default", "foreground", "errored"}

    def __init__(self, adb_path: str | None, runner: Callable | None = None) -> None:
        self.adb_path = adb_path
        self._runner = runner or subprocess.run

    def _adb(self) -> str:
        if not self.adb_path:
            raise DeviceAccessError("ADB nebylo nalezeno. Nastav Android Platform Tools.")
        return self.adb_path

    @classmethod
    def _validate_serial(cls, serial: str) -> str:
        if not cls.SERIAL_RE.fullmatch(serial or ""):
            raise DeviceAccessError("Neplatné sériové číslo ADB zařízení.")
        return serial

    @classmethod
    def _validate_package(cls, package: str) -> str:
        if not cls.PACKAGE_RE.fullmatch(package or ""):
            raise DeviceAccessError("Neplatný identifikátor Android balíčku.")
        return package

    @classmethod
    def _validate_user(cls, user_id: str | int) -> str:
        value = str(user_id)
        if not cls.USER_RE.fullmatch(value):
            raise DeviceAccessError("Android user ID musí být nezáporné celé číslo.")
        return value

    def _run(self, serial: str, suffix: list[str], timeout: int = 45) -> tuple[str, str, int]:
        serial = self._validate_serial(serial)
        try:
            proc = self._runner(
                [self._adb(), "-s", serial, *suffix], capture_output=True,
                text=True, encoding="utf-8", errors="replace", timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise DeviceAccessError(f"ADB operace překročila časový limit ({timeout} s).") from exc
        except OSError as exc:
            raise DeviceAccessError(f"ADB nelze spustit: {exc}") from exc
        return proc.stdout or "", proc.stderr or "", int(proc.returncode or 0)

    @staticmethod
    def _result(label: str, stdout: str, stderr: str, code: int) -> str:
        output = "\n".join(part.strip() for part in (stdout, stderr) if part and part.strip())
        if code != 0:
            raise DeviceAccessError(output or f"{label} selhala (kód {code}).")
        return output or f"{label}: příkaz byl zařízení předán bez textového výstupu."

    def list_users(self, serial: str) -> tuple[AndroidUser, ...]:
        """List Android users/profiles so permission and package operations can target them."""
        out, err, code = self._run(serial, ["shell", "pm", "list", "users"], timeout=20)
        text = out or err
        if code != 0:
            out, err, code = self._run(serial, ["shell", "cmd", "user", "list"], timeout=20)
            text = out or err
        if code != 0:
            raise DeviceAccessError(text.strip() or "Android nedokázal vypsat uživatele.")
        users: list[AndroidUser] = []
        for match in re.finditer(r"UserInfo\{([0-9]{1,6}):([^:}]*):?([^}]*)\}", text):
            user_id, name, flags = match.groups()
            users.append(AndroidUser(user_id, name.strip() or f"User {user_id}", flags.strip()))
        if not users:
            # Some OEM builds emit a simplified table; accept explicit numeric IDs only.
            for line in text.splitlines():
                match = re.match(r"\s*(?:User\s+)?([0-9]{1,6})(?:\s*[: -]\s*(.*))?$", line, re.IGNORECASE)
                if match:
                    user_id, name = match.groups()
                    users.append(AndroidUser(user_id, (name or f"User {user_id}").strip()))
        unique = {item.user_id: item for item in users}
        return tuple(sorted(unique.values(), key=lambda item: int(item.user_id)))

    def user_action(
        self, serial: str, action: str, user_id: str | int | None = None,
        name: str | None = None, profile_type: str = "standard",
        parent_user_id: str | int = 0, restriction_key: str | None = None,
        restriction_value: bool | None = None,
    ) -> str:
        """Create and administer Android users, profiles and user restrictions."""
        normalized = str(action or "").strip().casefold()
        if normalized == "create":
            value = (name or "").strip()
            if not self.USER_NAME_RE.fullmatch(value):
                raise DeviceAccessError("Název Android uživatele musí mít 1–48 znaků (písmena, čísla, mezery, tečka, pomlčka nebo podtržítko).")
            kind = str(profile_type or "standard").strip().casefold()
            if kind == "standard":
                suffix = ["shell", "pm", "create-user", value]
            elif kind == "guest":
                suffix = ["shell", "pm", "create-user", "--guest", value]
            elif kind == "restricted":
                suffix = ["shell", "pm", "create-user", "--restricted", value]
            elif kind == "ephemeral":
                suffix = ["shell", "pm", "create-user", "--ephemeral", value]
            elif kind == "managed":
                parent = self._validate_user(parent_user_id)
                suffix = ["shell", "pm", "create-user", "--profileOf", parent, "--managed", value]
            else:
                raise DeviceAccessError("Profil musí být standard, guest, managed, restricted nebo ephemeral.")
            label = f"Vytvoření Android profilu ({kind})"
        else:
            if user_id is None:
                raise DeviceAccessError("Vyber Android user ID.")
            user = self._validate_user(user_id)
            commands = {
                "remove": ["shell", "pm", "remove-user", user],
                "switch": ["shell", "am", "switch-user", user],
                "start": ["shell", "am", "start-user", "-w", user],
                "stop": ["shell", "am", "stop-user", "-w", user],
                "mark-guest-for-deletion": ["shell", "pm", "mark-guest-for-deletion", user],
            }
            if normalized == "rename":
                value = (name or "").strip()
                if not self.USER_NAME_RE.fullmatch(value):
                    raise DeviceAccessError("Nový název uživatele musí mít 1–48 znaků.")
                suffix = ["shell", "pm", "rename-user", user, value]
            elif normalized in {"set-restriction", "get-restriction"}:
                key = str(restriction_key or "").strip()
                if normalized == "set-restriction":
                    if not self.USER_RESTRICTION_RE.fullmatch(key):
                        raise DeviceAccessError("Neplatný klíč omezení Android uživatele.")
                    if not isinstance(restriction_value, bool):
                        raise DeviceAccessError("Nastav stav omezení na true nebo false.")
                    suffix = ["shell", "pm", "set-user-restriction", "--user", user, key,
                              "true" if restriction_value else "false"]
                else:
                    suffix = ["shell", "pm", "get-user-restriction", "--user", user, "--all"] if not key or key == "*" else [
                        "shell", "pm", "get-user-restriction", "--user", user, key
                    ]
            elif normalized in commands:
                suffix = commands[normalized]
            else:
                raise DeviceAccessError("Neznámá správa Android uživatele nebo profilu.")
            label = f"Android user {normalized}"
        out, err, code = self._run(serial, suffix, timeout=180)
        return self._result(label, out, err, code)

    def user_capacity(self, serial: str) -> dict[str, str]:
        """Read current user and Android's reported user/profile capacity."""
        checks = {
            "current_user": ["shell", "am", "get-current-user"],
            "max_users": ["shell", "pm", "get-max-users"],
            "max_running_users": ["shell", "pm", "get-max-running-users"],
        }
        result: dict[str, str] = {}
        errors: list[str] = []
        for key, command in checks.items():
            out, err, code = self._run(serial, command, timeout=20)
            value = (out or err).strip()
            result[key] = value if code == 0 and value else "Nedostupné na tomto buildu"
            if code != 0 and value:
                errors.append(f"{key}: {value}")
        result["details"] = "\n".join(errors)
        return result

    def privilege_status(self, serial: str) -> PrivilegeStatus:
        shell_out, shell_err, shell_code = self._run(serial, ["shell", "id"], timeout=15)
        shell_id = self._result("Zjištění identity shell", shell_out, shell_err, shell_code)
        root_out, root_err, root_code = self._run(serial, ["shell", "su", "-c", "id"], timeout=15)
        root_identity = "\n".join(x.strip() for x in (root_out, root_err) if x.strip())
        root = root_code == 0 and bool(re.search(r"\buid=0\(root\)", root_identity))
        if not root_identity:
            root_identity = "su není dostupné nebo odmítlo požadavek."
        props_out, props_err, props_code = self._run(
            serial, ["shell", "getprop", "ro.debuggable"], timeout=10
        )
        debuggable = props_out.strip() if props_code == 0 else "unknown"
        if root:
            root_capability = "Root dostupný přes su."
        elif debuggable == "1":
            root_capability = "Build je označen ro.debuggable=1; lze zkusit adb root."
        else:
            root_capability = "Zařízení neposkytuje důkaz podpory adb root. Lze to ověřit příkazem adb root; retail buildy jej obvykle odmítnou."
        return PrivilegeStatus(shell_id, root, root_identity, root_capability)

    def adb_root(self, serial: str, enable: bool = True) -> str:
        action = "root" if enable else "unroot"
        out, err, code = self._run(serial, [action], timeout=25)
        return self._result(f"ADB {action}", out, err, code)

    def remount(self, serial: str, auto_reboot: bool = False) -> str:
        args = ["remount"] + (["-R"] if auto_reboot else [])
        out, err, code = self._run(serial, args, timeout=90)
        return self._result("ADB remount", out, err, code)

    def execute_shell(self, serial: str, command: str, as_root: bool = False, timeout: int = 120) -> str:
        if not isinstance(command, str) or not command.strip() or "\x00" in command:
            raise DeviceAccessError("Zadej neprázdný Android shell příkaz.")
        if len(command) > self.MAX_COMMAND_LENGTH:
            raise DeviceAccessError(f"Příkaz překračuje limit {self.MAX_COMMAND_LENGTH} znaků.")
        suffix = ["shell", "su", "-c", command] if as_root else ["shell", command]
        out, err, code = self._run(serial, suffix, timeout=timeout)
        return self._result("Root shell" if as_root else "ADB shell", out, err, code)

    def permission_action(
        self, serial: str, package: str, permission: str, grant: bool, user_id: str | int = 0
    ) -> str:
        package = self._validate_package(package)
        if not self.PERMISSION_RE.fullmatch(permission or ""):
            raise DeviceAccessError("Neplatný název oprávnění.")
        user = self._validate_user(user_id)
        verb = "grant" if grant else "revoke"
        out, err, code = self._run(
            serial, ["shell", "pm", verb, "--user", user, package, permission], timeout=30
        )
        return self._result(f"{verb} {permission}", out, err, code)

    def appop_action(
        self, serial: str, package: str, operation: str, mode: str, user_id: str | int = 0
    ) -> str:
        package = self._validate_package(package)
        if not self.APPOP_RE.fullmatch(operation or ""):
            raise DeviceAccessError("Neplatný název AppOp. Použij konstantu ve tvaru CAPS_WITH_UNDERSCORES.")
        if mode not in self.APP_OP_MODES:
            raise DeviceAccessError(f"Nepodporovaný režim AppOps: {mode}")
        user = self._validate_user(user_id)
        out, err, code = self._run(
            serial, ["shell", "cmd", "appops", "set", "--user", user, package, operation, mode], timeout=30
        )
        return self._result(f"AppOps {operation} → {mode}", out, err, code)

    def package_action(
        self, serial: str, package: str, action: str, user_id: str | int = 0, keep_data: bool = False
    ) -> str:
        package = self._validate_package(package)
        user = self._validate_user(user_id)
        commands = {
            "force-stop": ["shell", "am", "force-stop", "--user", user, package],
            "enable": ["shell", "pm", "enable", "--user", user, package],
            "disable": ["shell", "pm", "disable-user", "--user", user, package],
            "install-existing": ["shell", "cmd", "package", "install-existing", "--user", user, package],
            "suspend": ["shell", "cmd", "package", "suspend", "--user", user, package],
            "unsuspend": ["shell", "cmd", "package", "unsuspend", "--user", user, package],
            "clear-data": ["shell", "pm", "clear", "--user", user, package],
            "uninstall-user": ["shell", "pm", "uninstall", "--user", user]
                + (["-k"] if keep_data else []) + [package],
        }
        if action not in commands:
            raise DeviceAccessError("Neznámá správcovská operace balíčku.")
        out, err, code = self._run(serial, commands[action], timeout=120)
        return self._result(f"Správa balíčku {action}", out, err, code)
