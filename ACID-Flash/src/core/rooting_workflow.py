"""Guided, device-specific Magisk image patch and flash workflow."""
from __future__ import annotations

import hashlib
import re
import subprocess
from pathlib import Path
from typing import Callable


class RootingWorkflowError(RuntimeError):
    pass


class RootingWorkflow:
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    TARGETS = {"boot", "init_boot", "vendor_boot", "recovery"}
    REMOTE_STOCK = "/sdcard/Download/ACID-FLASH-stock-image.img"

    def __init__(self, adb_path: str | None, fastboot_path: str | None, runner: Callable | None = None):
        self.adb_path = adb_path
        self.fastboot_path = fastboot_path
        self._runner = runner or subprocess.run

    def _run(self, executable: str | None, args: list[str], timeout: int = 60):
        if not executable:
            raise RootingWorkflowError("Potřebný nástroj nebyl nalezen. Nastav Platform-Tools.")
        try:
            return self._runner(
                [executable, *args], capture_output=True, text=True,
                encoding="utf-8", errors="replace", timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise RootingWorkflowError("Operace překročila časový limit. Zkontroluj USB spojení a stav zařízení.") from exc
        except OSError as exc:
            raise RootingWorkflowError(f"Nástroj nelze spustit: {exc}") from exc

    @classmethod
    def _serial(cls, serial: str) -> str:
        value = str(serial or "").strip()
        if not cls.SERIAL_RE.fullmatch(value):
            raise RootingWorkflowError("Neplatné sériové číslo zařízení.")
        return value

    @staticmethod
    def sha256(path: str | Path) -> str:
        digest = hashlib.sha256()
        with Path(path).open("rb") as handle:
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(block)
        return digest.hexdigest()

    @staticmethod
    def _props(text: str) -> dict[str, str]:
        result = {}
        for line in (text or "").splitlines():
            line = line.strip()
            if line.startswith("[") and "]: [" in line:
                key, value = line[1:].split("]: [", 1)
                result[key] = value.rstrip("]")
        return result

    def inspect_device(self, serial: str) -> dict[str, str]:
        serial = self._serial(serial)
        state = self._run(self.adb_path, ["-s", serial, "get-state"], timeout=15)
        if state.returncode != 0 or (state.stdout or "").strip().casefold() != "device":
            raise RootingWorkflowError("Zařízení není dostupné přes autorizované ADB.")
        proc = self._run(self.adb_path, ["-s", serial, "shell", "getprop"], timeout=30)
        if proc.returncode != 0:
            raise RootingWorkflowError((proc.stderr or proc.stdout or "Nelze načíst systémové vlastnosti.").strip())
        props = self._props(proc.stdout or "")
        sdk = props.get("ro.build.version.sdk", "")
        # Android 13+ devices commonly use init_boot, but layout is OEM-specific.
        # This is deliberately labelled a candidate until Fastboot / firmware metadata confirms it.
        target = "init_boot (kandidát; ověřit layout)" if sdk.isdigit() and int(sdk) >= 33 else "boot (kandidát; ověřit layout)"
        lock_state = props.get("ro.boot.flash.locked", "")
        verified = props.get("ro.boot.verifiedbootstate", "")
        unlocked = lock_state == "0" or verified.casefold() == "orange"
        return {
            "Výrobce": props.get("ro.product.manufacturer", "Nezjištěno"),
            "Model": props.get("ro.product.model", "Nezjištěno"),
            "Codename": props.get("ro.product.device", "Nezjištěno"),
            "Build fingerprint": props.get("ro.build.fingerprint", "Nezjištěno"),
            "Android": props.get("ro.build.version.release", "Nezjištěno"),
            "SDK": props.get("ro.build.version.sdk", "Nezjištěno"),
            "Aktivní slot": props.get("ro.boot.slot_suffix", "Nezjištěno"),
            "Bootloader locked": lock_state or "Nezjištěno",
            "Verified Boot": verified or "Nezjištěno",
            "Bootloader unlocked": "Ano" if unlocked else ("Ne" if lock_state == "1" else "Nezjištěno"),
            "Doporučený obraz (kandidát)": target,
            "Poznámka k layoutu": "Cílový oddíl je jen kandidát podle verze Androidu. Ověř ho podle přesného firmware, Magisk Ramdisk a dostupných Fastboot oddílů.",
        }

    def _fastboot_partition_size(self, serial: str, partition: str) -> int | None:
        serial = self._serial(serial)
        target = str(partition or "").strip().casefold()
        if target not in self.TARGETS:
            raise RootingWorkflowError("Neplatný cílový boot oddíl.")
        proc = self._run(
            self.fastboot_path, ["-s", serial, "getvar", f"partition-size:{target}"], timeout=12
        )
        output = "\n".join(x for x in (proc.stdout or "", proc.stderr or "") if x)
        match = re.search(
            r"partition-size:" + re.escape(target) + r"\s*:\s*(0x[0-9a-fA-F]+)", output, re.I
        )
        if proc.returncode != 0 or not match:
            return None
        size = int(match.group(1), 16)
        return size if size > 0 else None

    def inspect_fastboot_partitions(self, serial: str) -> list[str]:
        serial = self._serial(serial)
        listing = self._run(self.fastboot_path, ["devices", "-l"], timeout=20)
        if listing.returncode != 0 or not any(line.split() and line.split()[0] == serial for line in (listing.stdout or "").splitlines()):
            raise RootingWorkflowError("Zařízení není připojeno v režimu Fastboot.")
        return [
            partition for partition in ("init_boot", "boot", "vendor_boot", "recovery")
            if self._fastboot_partition_size(serial, partition) is not None
        ]

    def stage_stock_image(self, serial: str, image_path: str | Path) -> dict[str, str]:
        serial = self._serial(serial)
        path = Path(image_path).expanduser().resolve()
        self.validate_image(path)
        state = self._run(self.adb_path, ["-s", serial, "get-state"], timeout=15)
        if state.returncode != 0 or (state.stdout or "").strip().casefold() != "device":
            raise RootingWorkflowError("Zdrojový telefon není dostupný přes ADB.")
        digest = self.sha256(path)
        proc = self._run(self.adb_path, ["-s", serial, "push", str(path), self.REMOTE_STOCK], timeout=180)
        if proc.returncode != 0:
            raise RootingWorkflowError((proc.stderr or proc.stdout or "Přenos obrazu selhal.").strip())
        return {"remote_path": self.REMOTE_STOCK, "sha256": digest, "output": (proc.stdout or "").strip()}

    @classmethod
    def validate_image(cls, image_path: str | Path) -> Path:
        path = Path(image_path).expanduser().resolve()
        if not path.is_file() or path.suffix.casefold() not in {".img", ".bin"}:
            raise RootingWorkflowError("Vyber bootovací .img/.bin obraz z přesně odpovídajícího firmware.")
        if path.stat().st_size < 512 * 1024:
            raise RootingWorkflowError("Vybraný obraz je podezřele malý.")
        with path.open("rb") as handle:
            magic = handle.read(4096)
        if not any(marker in magic for marker in (b"ANDROID!", b"VNDRBOOT")):
            raise RootingWorkflowError("Soubor nevypadá jako Android boot/vendor_boot obraz.")
        return path

    def pull_patched_image(self, serial: str, remote_path: str, destination: str | Path) -> dict[str, str]:
        serial = self._serial(serial)
        remote = str(remote_path or "").strip()
        if not remote.startswith("/sdcard/") or ".." in Path(remote).parts:
            raise RootingWorkflowError("Zadej úplnou cestu k patched image v /sdcard/.")
        dest = Path(destination).expanduser().resolve()
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            raise RootingWorkflowError(f"Cílový soubor již existuje: {dest}")
        proc = self._run(self.adb_path, ["-s", serial, "pull", remote, str(dest)], timeout=240)
        if proc.returncode != 0 or not dest.is_file():
            raise RootingWorkflowError((proc.stderr or proc.stdout or "Stažení patched image selhalo.").strip())
        try:
            self.validate_image(dest)
        except Exception:
            dest.unlink(missing_ok=True)
            raise
        return {"path": str(dest), "sha256": self.sha256(dest), "size": str(dest.stat().st_size)}

    def flash_patched_image(self, serial: str, partition: str, image_path: str | Path) -> dict[str, str]:
        serial = self._serial(serial)
        target = str(partition or "").strip().casefold()
        if target not in self.TARGETS:
            raise RootingWorkflowError("Root obraz lze flashovat pouze do boot, init_boot, vendor_boot nebo recovery.")
        path = self.validate_image(image_path)
        listing = self._run(self.fastboot_path, ["devices", "-l"], timeout=20)
        if listing.returncode != 0 or not any(line.split() and line.split()[0] == serial for line in (listing.stdout or "").splitlines()):
            raise RootingWorkflowError("Vybrané zařízení není připojeno v režimu Fastboot.")
        lock = self._run(self.fastboot_path, ["-s", serial, "getvar", "unlocked"], timeout=15)
        lock_text = (lock.stdout or "") + "\n" + (lock.stderr or "")
        match = re.search(r"unlocked\s*:\s*(yes|no|true|false|1|0)", lock_text, re.I)
        if not match or match.group(1).casefold() not in {"yes", "true", "1"}:
            raise RootingWorkflowError("Fastboot nepotvrdil odemčený bootloader. Root obraz se nebude zapisovat.")
        available_partitions = self.inspect_fastboot_partitions(serial)
        if target not in available_partitions:
            raise RootingWorkflowError(
                f"Oddíl {target} nebyl na tomto zařízení potvrzen jako existující a nenulový. "
                f"Dostupné kandidáty: {', '.join(available_partitions) or 'žádné'}. Flash byl zastaven."
            )
        partition_size = self._fastboot_partition_size(serial, target)
        if partition_size is None:
            raise RootingWorkflowError(f"Velikost oddílu {target} se nepodařilo ověřit.")
        if path.stat().st_size > partition_size:
            raise RootingWorkflowError(
                f"Patched image má {path.stat().st_size:,} B, ale oddíl {target} má jen {partition_size:,} B. "
                "Zápis by přesáhl kapacitu oddílu a byl zastaven."
            )
        digest = self.sha256(path)
        proc = self._run(self.fastboot_path, ["-s", serial, "flash", target, str(path)], timeout=600)
        output = "\n".join(x.strip() for x in (proc.stdout or "", proc.stderr or "") if x.strip())
        if proc.returncode != 0:
            raise RootingWorkflowError(output or "Flash Magisk obrazu selhal.")
        return {"output": output or "Patched image bylo zapsáno.", "sha256": digest, "partition": target}
