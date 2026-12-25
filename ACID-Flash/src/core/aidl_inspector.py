"""Static AIDL / Stable AIDL source audit."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


class AIDLInspectorError(RuntimeError):
    pass


@dataclass(frozen=True)
class AIDLFinding:
    severity: str
    file_path: str
    message: str


@dataclass(frozen=True)
class AIDLReport:
    root_path: str
    files_scanned: int
    interfaces: int
    stable_markers: int
    findings: tuple[AIDLFinding, ...]


class AIDLInspector:
    MAX_FILE_BYTES = 2 * 1024 * 1024
    MAX_FILES = 4000

    @staticmethod
    def _read(path: Path) -> str:
        try:
            if path.stat().st_size > AIDLInspector.MAX_FILE_BYTES:
                raise AIDLInspectorError(f"Soubor je příliš velký: {path}")
            return path.read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            raise AIDLInspectorError(f"Soubor nelze číst: {path}: {exc}") from exc

    @classmethod
    def inspect(cls, path: str | Path) -> AIDLReport:
        root = Path(path).expanduser().resolve()
        if not root.exists():
            raise AIDLInspectorError("Vybraný soubor nebo složka neexistuje.")
        if root.is_file():
            if root.suffix == ".aidl":
                aidl_files = [root]
                bp_files = []
            elif root.name == "Android.bp":
                aidl_files = list(root.parent.rglob("*.aidl"))
                bp_files = [root]
            else:
                raise AIDLInspectorError("Vyber .aidl, Android.bp nebo složku zdrojového projektu.")
            base = root.parent
        else:
            base = root
            aidl_files, bp_files = [], []
            for item in root.rglob("*"):
                if item.is_symlink() or not item.is_file():
                    continue
                parts = {p.casefold() for p in item.parts}
                if parts & {".git", "out", "build", ".repo", "node_modules"}:
                    continue
                if item.suffix == ".aidl":
                    aidl_files.append(item)
                elif item.name == "Android.bp":
                    bp_files.append(item)
                if len(aidl_files) + len(bp_files) > cls.MAX_FILES:
                    raise AIDLInspectorError("Projekt obsahuje více než 4000 AIDL/Android.bp souborů.")
        findings: list[AIDLFinding] = []
        interface_count = 0
        stable_count = 0
        bp_texts: dict[Path, str] = {}
        for bp in bp_files:
            bp_texts[bp] = cls._read(bp)
        all_bp = "\n".join(bp_texts.values())
        for aidl in aidl_files:
            content = cls._read(aidl)
            rel = str(aidl.relative_to(base)) if aidl.is_relative_to(base) else aidl.name
            if re.search(r"\b(interface|parcelable|enum|union)\s+[A-Za-z_]\w*", content):
                interface_count += 1
            stable = "@VintfStability" in content
            local_bp = ""
            current = aidl.parent
            while current == base or base in current.parents:
                candidate = current / "Android.bp"
                if candidate.is_file():
                    local_bp = cls._read(candidate)
                    break
                if current == base:
                    break
                current = current.parent
            module_bp = local_bp or all_bp
            if stable:
                stable_count += 1
                if not re.search(r"\bstability\s*:\s*['\"]vintf['\"]", module_bp):
                    findings.append(AIDLFinding(
                        "VYSOKÉ", rel,
                        "AIDL deklaruje @VintfStability, ale ve zjištěných Android.bp nebylo nalezeno stability: \"vintf\".",
                    ))
                if not re.search(r"\bversions_with_info\s*:", module_bp) and not re.search(r"\bversions\s*:", module_bp):
                    findings.append(AIDLFinding(
                        "STŘEDNÍ", rel,
                        "Stabilní rozhraní nemá v načtených Android.bp rozpoznané verzování API.",
                    ))
            else:
                lower = aidl.as_posix().casefold()
                if any(token in lower for token in ("vendor", "hardware", "hal")):
                    findings.append(AIDLFinding(
                        "STŘEDNÍ", rel,
                        "AIDL leží v cestě připomínající HAL/vendor rozhraní, ale chybí @VintfStability. "
                        "Pokud překračuje hranici system/vendor, ověř Stable AIDL a VINTF.",
                    ))
        if not aidl_files:
            findings.append(AIDLFinding("INFO", str(root), "Nebyly nalezeny žádné .aidl soubory."))
        if not bp_files:
            findings.append(AIDLFinding("INFO", str(root), "Nebyly nalezeny žádné Android.bp soubory; stabilitu build modulu nelze vyhodnotit."))
        return AIDLReport(str(root), len(aidl_files) + len(bp_files), interface_count, stable_count, tuple(findings))
