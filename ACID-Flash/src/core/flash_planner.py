"""Fastboot image planning and explicit, revalidated execution."""
from __future__ import annotations

import hashlib
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

# Common targets are suggestions in the UI, not an exhaustive allow-list.
BOOTLOADER_PARTITIONS = {
    "boot", "init_boot", "vendor_boot", "dtbo", "vbmeta", "vbmeta_system",
    "vbmeta_vendor", "recovery", "abl", "xbl", "xbl_config", "aop",
    "tz", "hyp", "devcfg", "qupfw", "bluetooth", "dsp", "logo",
    "odm", "modem", "radio", "bootloader",
}
FASTBOOTD_PARTITIONS = {
    "system", "system_ext", "vendor", "product", "odm", "vendor_dlkm",
    "system_dlkm", "odm_dlkm", "super", "cache", "userdata", "metadata",
}
ALLOWED_PARTITIONS = BOOTLOADER_PARTITIONS | FASTBOOTD_PARTITIONS
SLOT_AWARE_PARTITIONS = (BOOTLOADER_PARTITIONS | FASTBOOTD_PARTITIONS) - {
    "recovery", "super", "cache", "userdata", "metadata", "bootloader",
    "abl", "xbl", "xbl_config", "aop", "tz", "hyp", "devcfg", "qupfw",
    "bluetooth", "dsp", "logo", "modem", "radio",
}
_SERIAL_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
_PARTITION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
# Account/activation protection is deliberately not a firmware target in ACID FLASH.
_PROTECTED_PARTITIONS = {"frp", "frp_a", "frp_b", "frp_ab", "frp_config"}
_IMAGE_SUFFIXES = {".img", ".bin", ".mbn", ".elf", ".sin", ".fls", ".img_sparse"}


class FlashExecutionError(RuntimeError):
    """Fastboot flash execution failed or its preconditions changed."""


@dataclass
class FlashPlan:
    ready: bool
    serial: str
    mode: str
    image_path: str
    partition: str
    image_size: int = 0
    partition_size: int | None = None
    image_sha256: str = ""
    command_args: list[str] = field(default_factory=list)
    command_preview: str = ""
    checks: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class FlashExecutionResult:
    serial: str
    partition: str
    image_path: str
    image_size: int
    image_sha256: str
    stdout: str
    stderr: str
    command: str


class FlashPlanner:
    """Prepare user-selected Fastboot flash plans; execution is a separate step."""

    @staticmethod
    def _parse_fastboot_value(text: str, variable: str) -> str:
        pattern = re.compile(
            rf"(?:\(bootloader\)\s*)?{re.escape(variable)}\s*:\s*(.*?)\s*$",
            re.IGNORECASE,
        )
        for line in text.splitlines():
            match = pattern.search(line.strip())
            if match:
                value = match.group(1).strip().strip("'\"")
                if value and not value.lower().startswith(("unknown", "not found", "failed", "error")):
                    return value
        return "unknown"

    @staticmethod
    def _sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(4 * 1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def prepare(
        self,
        *,
        fastboot_path: str | None,
        serial: str,
        device_mode: str,
        image_path: str | Path,
        partition: str,
        slot: str | None,
        unlocked: str,
        partition_size: int | None,
    ) -> FlashPlan:
        errors: list[str] = []
        checks: list[str] = []
        warnings: list[str] = []
        image = Path(image_path).expanduser() if str(image_path).strip() else Path()
        resolved_image = ""
        image_size = 0
        image_sha256 = ""
        base_partition = (partition or "").strip()
        normalized_partition = base_partition.casefold()
        selected_slot = (slot or "").strip().lower()
        target_partition = base_partition

        if not fastboot_path or not Path(fastboot_path).is_file():
            errors.append("Fastboot executable nebyl nalezen.")
        else:
            checks.append("Fastboot executable je dostupný.")

        if not _SERIAL_RE.fullmatch(serial or ""):
            errors.append("Sériové číslo zařízení chybí nebo obsahuje nepovolené znaky.")
        else:
            checks.append(f"Cílové sériové číslo je explicitně nastaveno: {serial}.")

        if not _PARTITION_RE.fullmatch(base_partition):
            errors.append("Neplatný název oddílu. Použij 1–128 písmen, číslic, teček, pomlček nebo podtržítek; první znak musí být písmeno nebo číslice.")
        elif normalized_partition in _PROTECTED_PARTITIONS or normalized_partition.startswith("frp_"):
            errors.append("Tento oddíl souvisí s FRP/aktivační ochranou a není podporovaným cílem ACID FLASH.")
        else:
            if selected_slot:
                if selected_slot not in ("a", "b"):
                    errors.append("Slot musí být a nebo b.")
                elif normalized_partition.endswith(("_a", "_b")):
                    if not normalized_partition.endswith("_" + selected_slot):
                        errors.append("Název oddílu už obsahuje jiný slot než vybraný slot.")
                else:
                    target_partition = f"{base_partition}_{selected_slot}"
            elif normalized_partition in SLOT_AWARE_PARTITIONS:
                errors.append("Tento běžný A/B oddíl vyžaduje výslovný výběr slotu A nebo B.")
            if not errors:
                checks.append(f"Cílový oddíl je explicitně zvolen: {target_partition}.")

        known_mode = "FastbootD" if normalized_partition in FASTBOOTD_PARTITIONS else (
            "Fastboot" if normalized_partition in BOOTLOADER_PARTITIONS else None
        )
        if device_mode not in {"Fastboot", "FastbootD"}:
            errors.append("Režim zařízení nebylo možné určit. Připoj zařízení znovu ve Fastboot nebo FastbootD.")
        elif known_mode and device_mode != known_mode:
            errors.append(f"Oddíl {base_partition} obvykle vyžaduje režim {known_mode}; zařízení je v režimu {device_mode}.")
        else:
            checks.append(f"Aktuální režim zařízení: {device_mode}.")
            if not known_mode:
                warnings.append("Jde o expertní vlastní název oddílu; Fastboot a zařízení musí potvrdit, že je v tomto režimu zapisovatelný.")

        if unlocked.strip().lower() in {"yes", "true", "1"}:
            checks.append("Fastboot hlásí odemčený bootloader.")
        elif unlocked.strip().lower() in {"no", "false", "0"}:
            errors.append("Bootloader je zamčený. Fastboot běžné obrazy nezapíše.")
        else:
            errors.append("Bootloader nevrátil ověřitelný stav odemčení.")

        if not str(image_path).strip():
            errors.append("Není vybrán obraz oddílu.")
        elif not image.is_file():
            errors.append("Vybraný soubor neexistuje nebo není běžný soubor.")
        elif image.suffix.lower() not in _IMAGE_SUFFIXES:
            errors.append("Vyber samostatný obraz (.img, .bin, .mbn, .elf, .sin nebo .fls). ROM ZIP a OTA payload nejprve zpracuj příslušným modulem.")
        else:
            try:
                image_size = image.stat().st_size
                if image_size <= 0:
                    errors.append("Obraz oddílu je prázdný.")
                else:
                    resolved_image = str(image.resolve())
                    image_sha256 = self._sha256(image)
                    checks.append(f"Soubor existuje: {image_size:,} B; SHA-256 {image_sha256}.")
            except OSError as exc:
                errors.append(f"Soubor obrazu nelze přečíst: {exc}")

        if partition_size is None or partition_size <= 0:
            errors.append(f"Velikost cílového oddílu {target_partition} nebyla potvrzena přes Fastboot.")
        elif image_size > partition_size:
            errors.append(f"Obraz je větší než oddíl ({image_size:,} B > {partition_size:,} B).")
        else:
            checks.append(f"Velikost obrazu se vejde do oddílu ({image_size:,} / {partition_size:,} B).")

        command_args: list[str] = []
        preview = ""
        ready = not errors
        if ready:
            command_args = [str(Path(fastboot_path).resolve()), "-s", serial,
                            "flash", target_partition, resolved_image]
            preview = subprocess.list2cmdline(command_args)
            checks.append("Plán je připraven. Zápis se spustí až po potvrzení operátorem.")
        else:
            checks.append("Flash plán nebyl připraven, protože některá kontrola neprošla.")

        return FlashPlan(
            ready=ready, serial=serial, mode=device_mode,
            image_path=resolved_image or str(image_path), partition=target_partition,
            image_size=image_size, partition_size=partition_size,
            image_sha256=image_sha256, command_args=command_args,
            command_preview=preview, checks=checks, warnings=warnings, errors=errors,
        )


class FlashExecutor:
    """Execute a prepared Fastboot flash only after explicit UI/operator consent."""

    def __init__(self, runner: Callable | None = None) -> None:
        self._runner = runner or subprocess.run

    def _run(self, args: list[str], timeout: int) -> tuple[str, str, int]:
        try:
            result = self._runner(
                args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise FlashExecutionError(
                f"Fastboot překročil časový limit {timeout} s. Zařízení může být stále v režimu Fastboot; neodpojuj kabel, dokud není ověřen stav."
            ) from exc
        except OSError as exc:
            raise FlashExecutionError(f"Fastboot nelze spustit: {exc}") from exc
        stdout, stderr = result.stdout or "", result.stderr or ""
        return stdout, stderr, int(result.returncode or 0)

    def execute(self, plan: FlashPlan, *, confirmed: bool = False, timeout: int = 1800) -> FlashExecutionResult:
        if not confirmed:
            raise FlashExecutionError("Flash vyžaduje výslovné potvrzení operátorem.")
        if not plan.ready or len(plan.command_args) != 6 or plan.command_args[3] != "flash":
            raise FlashExecutionError("Flash plán není platný nebo nebyl úspěšně připraven.")
        fastboot, _dash_s, serial, _verb, partition, image_path = plan.command_args
        if serial != plan.serial or partition != plan.partition or image_path != plan.image_path:
            raise FlashExecutionError("Data příkazu neodpovídají připravenému plánu.")

        image = Path(image_path)
        if not image.is_file() or image.stat().st_size != plan.image_size:
            raise FlashExecutionError("Obraz byl od přípravy změněn nebo odstraněn. Proveď novou kontrolu.")
        digest = FlashPlanner._sha256(image)
        if digest != plan.image_sha256:
            raise FlashExecutionError("SHA-256 obrazu se změnil. Flash byl zastaven.")

        # Revalidate serial, bootloader state, mode and partition capacity immediately
        # before the write, since the user may have changed/reconnected devices.
        devices_out, devices_err, devices_code = self._run([fastboot, "devices", "-l"], timeout=20)
        if devices_code != 0 or not any(line.split() and line.split()[0] == serial for line in devices_out.splitlines()):
            raise FlashExecutionError("Vybrané Fastboot zařízení už není v seznamu připojených zařízení.")

        def query(variable: str) -> str:
            out, err, code = self._run([fastboot, "-s", serial, "getvar", variable], timeout=20)
            value = FlashPlanner._parse_fastboot_value("\n".join((out, err)), variable)
            if code != 0 and value == "unknown":
                raise FlashExecutionError(f"Nelze znovu ověřit Fastboot proměnnou {variable}: {(out + err).strip()}")
            return value

        unlocked = query("unlocked").lower()
        if unlocked not in {"yes", "true", "1"}:
            raise FlashExecutionError("Bootloader už není potvrzen jako odemčený. Flash se nespustil.")
        userspace = query("is-userspace").lower()
        current_mode = "FastbootD" if userspace in {"yes", "true", "1"} else "Fastboot" if userspace in {"no", "false", "0"} else "unknown"
        if current_mode != plan.mode:
            raise FlashExecutionError(f"Režim zařízení se změnil ({plan.mode} → {current_mode}). Proveď novou kontrolu.")
        variable = f"partition-size:{partition}"
        current_size_value = query(variable)
        if current_size_value == "unknown":
            raise FlashExecutionError("Fastboot už nevrací velikost cílového oddílu. Proveď novou kontrolu.")
        try:
            current_size = int(current_size_value, 0)
        except ValueError:
            current_size = 0
        if current_size <= 0 or plan.image_size > current_size:
            raise FlashExecutionError("Velikost cílového oddílu se změnila nebo obraz už do oddílu nevejde.")

        stdout, stderr, code = self._run(plan.command_args, timeout=timeout)
        if code != 0:
            raise FlashExecutionError((stdout + "\n" + stderr).strip() or f"Fastboot flash selhal (kód {code}).")
        return FlashExecutionResult(
            serial=serial, partition=partition, image_path=image_path,
            image_size=plan.image_size, image_sha256=digest,
            stdout=stdout, stderr=stderr, command=plan.command_preview,
        )
