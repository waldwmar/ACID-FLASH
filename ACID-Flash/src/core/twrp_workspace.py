"""TWRP manifest analysis, device recovery layout checks and build-plan generation."""
from __future__ import annotations

import re
import subprocess
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


class TWRPWorkspaceError(RuntimeError):
    pass


@dataclass(frozen=True)
class TWRPManifestReport:
    source_path: str
    branch: str
    revision: str
    project_count: int
    project_paths: tuple[str, ...]
    has_recovery_project: bool
    notes: tuple[str, ...]


@dataclass(frozen=True)
class TWRPBuildPlan:
    codename: str
    branch: str
    target: str
    workspace: str
    commands: tuple[str, ...]
    script: str


@dataclass(frozen=True)
class TWRPPartitionReport:
    serial: str
    present: tuple[str, ...]
    unavailable: tuple[str, ...]
    note: str


class TWRPWorkspace:
    CODENAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")
    SERIAL_RE = re.compile(r"[A-Za-z0-9._:-]{1,128}\Z")
    TARGETS = {
        "recovery": "recoveryimage",
        "boot": "bootimage",
        "vendor_boot": "vendorbootimage",
    }
    DEFAULT_REPO = "https://github.com/minimal-manifest-twrp/platform_manifest_twrp_aosp.git"

    @staticmethod
    def inspect_manifest(path: str | Path) -> TWRPManifestReport:
        source = Path(path).expanduser().resolve()
        if not source.is_file() or source.stat().st_size > 64 * 1024 * 1024:
            raise TWRPWorkspaceError("Manifest nebyl nalezen nebo je příliš velký.")
        try:
            if source.suffix.casefold() == ".zip":
                with zipfile.ZipFile(source) as zf:
                    candidates = [n for n in zf.namelist() if Path(n).name in {"default.xml", "twrp-default.xml"}]
                    if not candidates:
                        raise TWRPWorkspaceError("ZIP neobsahuje default.xml ani twrp-default.xml.")
                    preferred = next((n for n in candidates if Path(n).name == "default.xml"), candidates[0])
                    raw = zf.read(preferred)
            else:
                raw = source.read_bytes()
            root = ET.fromstring(raw)
        except (OSError, zipfile.BadZipFile, ET.ParseError) as exc:
            raise TWRPWorkspaceError(f"Nelze přečíst Android Repo manifest: {exc}") from exc
        projects = root.findall(".//project")
        default = root.find("./default")
        revision = default.attrib.get("revision", "") if default is not None else ""
        branch = source.stem
        if source.suffix.casefold() == ".zip":
            branch = "twrp-12.1" if "12.1" in source.name else branch
        project_paths = tuple(
            p.attrib.get("path", p.attrib.get("name", "")) for p in projects
        )
        notes = [
            "Manifest popisuje zdrojové repozitáře; není to hotový recovery.img.",
            "Build musí používat přesný device tree a konfiguraci pro konkrétní codename.",
            "V přiložené větvi twrp-12.1 je podle README uvedeno, že FDE dešifrování není podporováno.",
        ]
        return TWRPManifestReport(
            str(source), branch, revision, len(projects), project_paths,
            any(path.endswith("bootable/recovery") for path in project_paths),
            tuple(notes),
        )

    @classmethod
    def build_plan(
        cls,
        codename: str,
        target: str = "recovery",
        branch: str = "twrp-12.1",
        workspace: str = "twrp-build",
        shallow: bool = True,
    ) -> TWRPBuildPlan:
        device = str(codename or "").strip()
        if not cls.CODENAME_RE.fullmatch(device):
            raise TWRPWorkspaceError("Neplatný codename zařízení.")
        if target not in cls.TARGETS:
            raise TWRPWorkspaceError("Cíl musí být recovery, boot nebo vendor_boot.")
        if not re.fullmatch(r"[A-Za-z0-9._/-]{1,80}", str(branch or "")) or ".." in str(branch):
            raise TWRPWorkspaceError("Neplatné jméno větve manifestu.")
        if not re.fullmatch(r"[A-Za-z0-9._/-]{1,80}", str(workspace or "")) or ".." in str(workspace):
            raise TWRPWorkspaceError("Neplatný název pracovní složky.")
        shallow_arg = " --depth=1" if shallow else ""
        init = f"repo init{shallow_arg} -u {cls.DEFAULT_REPO} -b {branch}"
        commands = (
            f"mkdir -p {workspace}",
            f"cd {workspace}",
            init,
            "repo sync",
            "export ALLOW_MISSING_DEPENDENCIES=true",
            "source build/envsetup.sh",
            f"lunch twrp_{device}-eng",
            f"mka {cls.TARGETS[target]}",
        )
        script = "#!/usr/bin/env bash\nset -euo pipefail\n\n" + "\n".join(commands) + "\n"
        return TWRPBuildPlan(device, branch, target, workspace, commands, script)

    def __init__(self, fastboot_path: str | None, runner: Callable | None = None):
        self.fastboot_path = fastboot_path
        self._runner = runner or subprocess.run

    @staticmethod
    def _run(runner: Callable, command: list[str], timeout: int = 20):
        if not command or not command[0]:
            raise TWRPWorkspaceError("Není nastaven fastboot.exe.")
        try:
            return runner(command, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired as exc:
            raise TWRPWorkspaceError("Fastboot kontrola překročila časový limit.") from exc
        except OSError as exc:
            raise TWRPWorkspaceError(f"Fastboot nelze spustit: {exc}") from exc

    def inspect_fastboot_layout(self, serial: str) -> TWRPPartitionReport:
        serial = str(serial or "").strip()
        if not self.SERIAL_RE.fullmatch(serial):
            raise TWRPWorkspaceError("Neplatné sériové číslo zařízení.")
        devices = self._run(self._runner, [self.fastboot_path or "", "devices", "-l"], 15)
        if devices.returncode != 0 or not any(
            row.split() and row.split()[0] == serial for row in (devices.stdout or "").splitlines()
        ):
            raise TWRPWorkspaceError("Vybrané zařízení není připojeno ve Fastboot režimu.")
        present, unavailable = [], []
        for partition in ("recovery", "boot", "vendor_boot"):
            proc = self._run(self._runner, [self.fastboot_path or "", "-s", serial, "getvar", f"partition-size:{partition}"], 12)
            output = (proc.stdout or "") + "\n" + (proc.stderr or "")
            match = re.search(r"partition-size:" + re.escape(partition) + r"\s*:\s*0x([0-9a-f]+)", output, re.I)
            if match and int(match.group(1), 16) > 0:
                present.append(partition)
            else:
                unavailable.append(partition)
        note = (
            "Výpis Fastboot proměnných je orientační. U A/B zařízení, recovery-as-boot a dynamických oddílů je nutné "
            "ověřit konkrétní device tree a dokumentaci výrobce. Nepoužívej recovery image určený pro jiný codename."
        )
        return TWRPPartitionReport(serial, tuple(present), tuple(unavailable), note)
