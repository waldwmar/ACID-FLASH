"""Small JSON settings store for ACID Flash."""
from __future__ import annotations

import json
import os
from pathlib import Path


class SettingsStore:
    def __init__(self, path: str | Path | None = None) -> None:
        if path is None:
            base = os.environ.get("APPDATA") or os.environ.get("LOCALAPPDATA")
            root = Path(base) if base else Path.home() / ".config"
            path = root / "ACIDFlash" / "settings.json"
        self.path = Path(path).expanduser()

    def load(self) -> dict[str, str]:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                return {}
            allowed = (
                "adb_path", "fastboot_path", "platform_tools_dir", "ios_tools_dir",
                "bundletool_jar", "java_path", "lpdump_path", "lpunpack_path", "simg2img_path", "lpmake_path", "lpadd_path",
                "python_path", "unpack_bootimg_path", "avbtool_path", "theme_name", "auto_theme",
                "android_enterprise_id", "android_service_account_file", "scrcpy_path",
                "provider_octoplus_path", "provider_chimera_path", "provider_unlocktool_path",
                "miunlock_path", "miforge_cli_path", "payload_dumper_go_path",
            )
            return {key: str(data[key]) for key in allowed if isinstance(data.get(key), str)}
        except (OSError, json.JSONDecodeError):
            return {}

    def save(self, values: dict[str, str | None]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        allowed = {
            "adb_path", "fastboot_path", "platform_tools_dir", "ios_tools_dir",
            "bundletool_jar", "java_path", "lpdump_path", "lpunpack_path", "simg2img_path", "lpmake_path", "lpadd_path",
                "python_path", "unpack_bootimg_path", "avbtool_path", "theme_name", "auto_theme",
                "android_enterprise_id", "android_service_account_file", "scrcpy_path",
                "provider_octoplus_path", "provider_chimera_path", "provider_unlocktool_path",
                "miunlock_path", "miforge_cli_path", "payload_dumper_go_path",
        }
        existing = self.load()
        clean = dict(existing)
        for key, value in values.items():
            if key not in allowed:
                continue
            if value:
                clean[key] = str(value)
            else:
                clean.pop(key, None)
        temp = self.path.with_suffix(".tmp")
        temp.write_text(json.dumps(clean, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(self.path)
