"""Owner-authorized remote device operations.

This module integrates with Google's Android Management API for devices that
were explicitly enrolled into an enterprise before servicing. It does not
bypass screen locks, Google FRP, account verification, MDM enrollment or OEM
activation locks. For consumer devices it only opens the owner's official
Google account/device-management pages or the on-device account settings UI.
"""
from __future__ import annotations

import json
import re
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable


API_BASE = "https://androidmanagement.googleapis.com/v1"
API_SCOPE = "https://www.googleapis.com/auth/androidmanagement"
FIND_HUB_URL = "https://android.com/find"
GOOGLE_RECOVERY_URL = "https://accounts.google.com/signin/recovery"
GOOGLE_DEVICE_PROTECTION_URL = "https://support.google.com/android/answer/9459346"

SERIAL_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
ENTERPRISE_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


class RemoteOperationsError(RuntimeError):
    """A validation, authentication or Android Management API error."""


@dataclass(frozen=True)
class ManagedAndroidDevice:
    name: str
    device_id: str
    manufacturer: str
    model: str
    serial_number: str
    management_mode: str
    ownership: str
    state: str
    last_status_report_time: str = ""

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> "ManagedAndroidDevice":
        name = str(data.get("name", ""))
        match = re.fullmatch(r"enterprises/[^/]+/devices/([^/]+)", name)
        if not match:
            raise RemoteOperationsError("Google API vrátil neplatnou cestu zařízení.")
        hardware = data.get("hardwareInfo") or {}
        return cls(
            name=name,
            device_id=match.group(1),
            manufacturer=str(hardware.get("manufacturer", "")),
            model=str(hardware.get("model", "")),
            serial_number=str(hardware.get("serialNumber", "")),
            management_mode=str(data.get("managementMode", "MANAGEMENT_MODE_UNSPECIFIED")),
            ownership=str(data.get("ownership", "OWNERSHIP_UNSPECIFIED")),
            state=str(data.get("state", "STATE_UNSPECIFIED")),
            last_status_report_time=str(data.get("lastStatusReportTime", "")),
        )

    @property
    def is_fully_managed(self) -> bool:
        return self.management_mode == "DEVICE_OWNER"

    @property
    def is_company_owned(self) -> bool:
        return self.ownership == "COMPANY_OWNED"

    @property
    def display_name(self) -> str:
        return " ".join(part for part in (self.manufacturer, self.model) if part) or self.device_id


@dataclass(frozen=True)
class RemoteCommandResult:
    operation_name: str
    command_type: str
    raw: dict[str, Any]


class AndroidManagementClient:
    """Small Android Management API client using a service-account JSON key.

    The key contents are never written to app settings or logs. Only its path
    is kept by the UI. OAuth is loaded lazily so the app still works without
    optional Google API dependencies when enterprise management is unused.
    """

    def __init__(
        self,
        enterprise_id: str,
        service_account_file: str | Path,
        *,
        token_provider: Callable[[], str] | None = None,
        urlopen: Callable[..., Any] | None = None,
    ) -> None:
        enterprise_id = str(enterprise_id or "").strip()
        if enterprise_id.startswith("enterprises/"):
            enterprise_id = enterprise_id.split("/", 1)[1]
        if not ENTERPRISE_RE.fullmatch(enterprise_id):
            raise RemoteOperationsError("Neplatné Google Enterprise ID.")
        key_path = Path(service_account_file).expanduser()
        if not key_path.is_file():
            raise RemoteOperationsError("Soubor servisního účtu Google nebyl nalezen.")
        self.enterprise_id = enterprise_id
        self.service_account_file = key_path.resolve()
        self._token_provider = token_provider
        self._urlopen = urlopen or urllib.request.urlopen
        self._credentials = None

    def _access_token(self) -> str:
        if self._token_provider:
            token = self._token_provider()
            if not token:
                raise RemoteOperationsError("Google OAuth nevrátil přístupový token.")
            return token
        try:
            from google.auth.transport.requests import Request
            from google.oauth2 import service_account
        except ImportError as exc:
            raise RemoteOperationsError(
                "Chybí závislost google-auth. Nainstaluj requirements.txt nebo spusť aktualizaci závislostí."
            ) from exc
        if self._credentials is None:
            try:
                self._credentials = service_account.Credentials.from_service_account_file(
                    str(self.service_account_file), scopes=[API_SCOPE]
                )
            except Exception as exc:
                raise RemoteOperationsError(f"Nelze načíst přihlašovací soubor Google: {exc}") from exc
        try:
            if not self._credentials.valid:
                self._credentials.refresh(Request())
            return str(self._credentials.token)
        except Exception as exc:
            raise RemoteOperationsError(f"Google OAuth selhalo: {exc}") from exc

    def _request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        url = f"{API_BASE}/{path.lstrip('/')}"
        body = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=body,
            method=method.upper(),
            headers={
                "Authorization": f"Bearer {self._access_token()}",
                "Accept": "application/json",
                **({"Content-Type": "application/json; charset=utf-8"} if body is not None else {}),
            },
        )
        try:
            response = self._urlopen(request, timeout=30)
            with response:
                raw = response.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            try:
                raw_error = exc.read().decode("utf-8", errors="replace")
                parsed = json.loads(raw_error) if raw_error else {}
                message = (parsed.get("error") or {}).get("message") or f"HTTP {exc.code}"
            except Exception:
                message = f"HTTP {exc.code}"
            raise RemoteOperationsError(f"Google Android Management API: {message}") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise RemoteOperationsError(f"Nelze kontaktovat Google Android Management API: {exc}") from exc
        if not raw.strip():
            return {}
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise RemoteOperationsError("Google API vrátilo neplatnou JSON odpověď.") from exc
        if not isinstance(data, dict):
            raise RemoteOperationsError("Google API vrátilo neočekávaný formát odpovědi.")
        return data

    def list_devices(self, page_size: int = 100) -> list[ManagedAndroidDevice]:
        page_size = max(1, min(int(page_size), 100))
        token = None
        devices: list[ManagedAndroidDevice] = []
        while True:
            query = {"pageSize": str(page_size)}
            if token:
                query["pageToken"] = token
            path = f"enterprises/{urllib.parse.quote(self.enterprise_id, safe='')}/devices?{urllib.parse.urlencode(query)}"
            data = self._request("GET", path)
            for item in data.get("devices", []) or []:
                if isinstance(item, dict):
                    devices.append(ManagedAndroidDevice.from_api(item))
            token = data.get("nextPageToken")
            if not token:
                break
        return devices

    def issue_command(
        self,
        device: ManagedAndroidDevice,
        command_type: str,
        *,
        new_password: str | None = None,
        preserve_frp_data: bool = True,
        confirmation_device_id: str | None = None,
    ) -> RemoteCommandResult:
        command_type = str(command_type or "").strip().upper()
        supported = {"LOCK", "RESET_PASSWORD", "REBOOT", "WIPE", "RELINQUISH_OWNERSHIP"}
        if command_type not in supported:
            raise RemoteOperationsError("Nepodporovaný vzdálený příkaz.")
        if not device.name.startswith(f"enterprises/{self.enterprise_id}/devices/"):
            raise RemoteOperationsError("Vybrané zařízení nepatří do nakonfigurovaného Enterprise účtu.")
        if command_type in {"RESET_PASSWORD", "REBOOT"} and not device.is_fully_managed:
            raise RemoteOperationsError(f"{command_type} vyžaduje plně spravované zařízení (DEVICE_OWNER).")
        if command_type == "RESET_PASSWORD" and not device.is_company_owned:
            raise RemoteOperationsError("RESET_PASSWORD je povolen pouze pro firemní zařízení spravované organizací.")
        if command_type == "RESET_PASSWORD":
            if not device.is_fully_managed:
                raise RemoteOperationsError("RESET_PASSWORD vyžaduje plně spravované zařízení (DEVICE_OWNER).")
            if not new_password or len(new_password) < 6:
                raise RemoteOperationsError("Nové heslo musí mít alespoň 6 znaků.")
        if command_type == "WIPE":
            if device.management_mode not in {"DEVICE_OWNER", "PROFILE_OWNER"}:
                raise RemoteOperationsError("WIPE vyžaduje spravované zařízení s režimem Device Owner nebo Profile Owner.")
            if device.management_mode == "DEVICE_OWNER" and device.ownership != "COMPANY_OWNED":
                raise RemoteOperationsError("Úplný wipe je povolen jen pro zařízení evidované Googlem jako firemní.")
            if not preserve_frp_data and device.ownership != "COMPANY_OWNED":
                raise RemoteOperationsError("FRP reset data lze při WIPE odstranit pouze na firemním zařízení spravovaném organizací.")
            if not confirmation_device_id or confirmation_device_id != device.device_id:
                raise RemoteOperationsError("Wipe vyžaduje přesné potvrzení ID zařízení.")
        if command_type == "RELINQUISH_OWNERSHIP":
            if device.ownership != "COMPANY_OWNED" or device.management_mode != "PROFILE_OWNER":
                raise RemoteOperationsError("Relinquish Ownership vyžaduje firemní zařízení se spravovaným pracovním profilem.")
            if not confirmation_device_id or confirmation_device_id != device.device_id:
                raise RemoteOperationsError("Uvolnění vlastnictví vyžaduje přesné potvrzení ID zařízení.")

        command: dict[str, Any] = {"type": command_type}
        if command_type == "RESET_PASSWORD":
            command["newPassword"] = new_password
            command["resetPasswordFlags"] = ["REQUIRE_ENTRY", "LOCK_NOW"]
        elif command_type == "WIPE":
            if preserve_frp_data:
                command["wipeParams"] = {"wipeDataFlags": ["PRESERVE_RESET_PROTECTION_DATA"]}
            # Omitting PRESERVE_RESET_PROTECTION_DATA uses Google's documented
            # company-owned WIPE default, which also removes FRP reset data.
        path = f"enterprises/{urllib.parse.quote(self.enterprise_id, safe='')}/devices/{urllib.parse.quote(device.device_id, safe='')}:issueCommand"
        result = self._request("POST", path, command)
        operation_name = str(result.get("name", ""))
        if not operation_name:
            raise RemoteOperationsError("Google API nepředalo název operace; stav příkazu nelze ověřit.")
        # The API may echo command metadata. Never retain a reset password in
        # returned data, logs, or UI state.
        def redact(value: Any) -> Any:
            if isinstance(value, dict):
                return {
                    key: ("[REDACTED]" if key.casefold() in {"newpassword", "password"} else redact(item))
                    for key, item in value.items()
                }
            if isinstance(value, list):
                return [redact(item) for item in value]
            return value
        return RemoteCommandResult(operation_name, command_type, redact(result))

    def get_operation(self, operation_name: str) -> dict[str, Any]:
        prefix = f"enterprises/{self.enterprise_id}/devices/"
        if not operation_name or not operation_name.startswith(prefix) or "/operations/" not in operation_name:
            raise RemoteOperationsError("Neplatné ID Google operace.")
        return self._request("GET", operation_name)


def open_android_account_settings(adb_path: str | None, serial: str) -> str:
    """Open Android's account settings UI on an already-authorized device.

    The device owner must remove the Google account manually in Settings.
    The function does not call AccountManager APIs or silently remove accounts.
    """
    if not adb_path:
        raise RemoteOperationsError("ADB nebylo nalezeno.")
    if not SERIAL_RE.fullmatch(serial or ""):
        raise RemoteOperationsError("Neplatné sériové číslo ADB zařízení.")
    try:
        result = subprocess.run(
            [str(adb_path), "-s", serial, "shell", "am", "start", "-a", "android.settings.SYNC_SETTINGS"],
            capture_output=True, text=True, errors="replace", timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RemoteOperationsError(f"Nelze otevřít nastavení účtů na zařízení: {exc}") from exc
    text = "\n".join(part.strip() for part in (result.stdout, result.stderr) if part and part.strip())
    if result.returncode != 0:
        raise RemoteOperationsError(text or "Android odmítl otevřít nastavení účtů.")
    return text or "Nastavení účtů bylo otevřeno. Odstranění účtu potvrď přímo na telefonu jeho vlastníkem."
