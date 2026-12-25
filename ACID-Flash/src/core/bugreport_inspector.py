"""Safe offline inspection of Android bugreport ZIP archives."""
from __future__ import annotations

import hashlib
import re
import stat
import zipfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Mapping


class BugreportInspectorError(RuntimeError):
    """The bugreport archive is invalid, unsupported or exceeds configured limits."""


@dataclass(frozen=True)
class BugreportFinding:
    category: str
    severity: str
    count: int
    evidence: tuple[str, ...]


@dataclass(frozen=True)
class ANRTimelineEvent:
    timestamp: str
    package: str
    pid: int | None
    reason: str
    stack_excerpt: str = ""
    source: str = "logcat"


@dataclass(frozen=True)
class BugreportReport:
    archive_name: str
    text_member: str
    archive_size: int
    text_size: int
    archive_sha256: str
    metadata: tuple[tuple[str, str], ...]
    sections: tuple[str, ...]
    issue_counts: tuple[tuple[str, int], ...]
    warnings: tuple[str, ...]
    findings: tuple[BugreportFinding, ...] = ()
    anr_events: tuple[ANRTimelineEvent, ...] = ()

    @property
    def issue_total(self) -> int:
        return sum(count for _name, count in self.issue_counts)

    def render_text(self) -> str:
        lines = [
            "ACID FLASH | ANDROID BUGREPORT INSPECTION",
            "=" * 68,
            f"Archiv: {self.archive_name}",
            f"Textový report: {self.text_member}",
            f"Velikost ZIP: {self.archive_size:,} B | text: {self.text_size:,} B",
            f"SHA-256 ZIP: {self.archive_sha256}",
            "",
            "ZAŘÍZENÍ A BUILD:",
        ]
        lines.extend(f"{key}: {value}" for key, value in self.metadata)
        lines.extend(["", "OBSAŽENÉ DIAGNOSTICKÉ SEKCE:"])
        lines.extend(f"• {section}" for section in self.sections)
        if not self.sections:
            lines.append("• Rozpoznatelné sekce nebyly nalezeny.")
        lines.extend(["", "HEURISTICKÉ POČTY UDÁLOSTÍ:"])
        lines.extend(f"{name}: {count}" for name, count in self.issue_counts)
        lines.append(f"Celkem rozpoznaných výskytů: {self.issue_total}")
        lines.extend(["", "DŮKAZY A ROZŠÍŘENÉ NÁLEZY:"])
        if self.findings:
            for finding in self.findings:
                lines.append(f"[{finding.severity}] {finding.category}: {finding.count} výskytů")
                lines.extend(f"  • {evidence}" for evidence in finding.evidence)
        else:
            lines.append("Další rozšířené vzory nebyly rozpoznány.")
        lines.extend(["", "ANR ČASOVÁ OSA A STACK ASOCIACE:"])
        if self.anr_events:
            for index, event in enumerate(self.anr_events, 1):
                lines.append(
                    f"{index}. {event.timestamp or 'čas nezjištěn'} | {event.package} | "
                    f"PID {event.pid if event.pid is not None else 'nezjištěn'} | {event.source}"
                )
                lines.append(f"   Důvod: {event.reason or 'nezjištěn'}")
                if event.stack_excerpt:
                    lines.append("   Přidružený stack (PID / package match):")
                    lines.extend(f"      {line}" for line in event.stack_excerpt.splitlines())
                else:
                    lines.append("   Stack pro tento PID nebyl jednoznačně nalezen.")
        else:
            lines.append("Strukturované ANR události nebyly rozpoznány.")
        if self.warnings:
            lines.extend(["", "UPOZORNĚNÍ:"])
            lines.extend(f"• {item}" for item in self.warnings)
        lines.extend([
            "",
            "Analýza je orientační. Počty výskytů nejsou potvrzením příčiny a mohou zahrnovat opakované řádky.",
            "Bugreport může obsahovat citlivé údaje; před sdílením jej zkontroluj a případně rediguj.",
        ])
        return "\n".join(lines)


class BugreportInspector:
    """Read one bugreport text member from a ZIP without extracting archive contents."""

    MAX_ARCHIVE_BYTES = 512 * 1024 * 1024
    MAX_TOTAL_UNCOMPRESSED_BYTES = 256 * 1024 * 1024
    MAX_TEXT_BYTES = 100 * 1024 * 1024
    MAX_MEMBERS = 20_000

    METADATA_KEYS: Mapping[str, tuple[str, ...]] = {
        "Model": ("ro.product.model", "Device model:"),
        "Výrobce": ("ro.product.manufacturer", "Manufacturer:"),
        "Codename": ("ro.product.device", "ro.build.product"),
        "Android": ("ro.build.version.release", "Android version:"),
        "SDK": ("ro.build.version.sdk",),
        "Build fingerprint": ("Build fingerprint", "ro.build.fingerprint"),
        "Bezpečnostní záplata": ("ro.build.version.security_patch",),
        "Build ID": ("ro.build.id",),
    }
    ISSUE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
        ("Java FATAL EXCEPTION", re.compile(r"FATAL EXCEPTION", re.I)),
        ("ANR", re.compile(r"\bANR in\b|Application Not Responding", re.I)),
        ("Nativní pád / Fatal signal", re.compile(r"Fatal signal\s+\d+|tombstoned.*crash", re.I)),
        ("OutOfMemoryError", re.compile(r"OutOfMemoryError|Failed to allocate .* bytes", re.I)),
        ("Odmítnutí oprávnění", re.compile(r"Permission Denial|SecurityException", re.I)),
        ("Watchdog", re.compile(r"WATCHDOG.*(?:KILL|TIMEOUT|HANG)|Watchdog.*(?:killing|timed out)", re.I)),
    )
    SECTION_MARKERS: tuple[tuple[str, str], ...] = (
        ("SYSTEM LOG", "Systémový Logcat"),
        ("EVENT LOG", "Event Log"),
        ("DUMP OF SERVICE battery", "Baterie"),
        ("DUMP OF SERVICE thermalservice", "Tepelný management"),
        ("DUMP OF SERVICE meminfo", "Paměť RAM"),
        ("DUMP OF SERVICE diskstats", "Diskové statistiky"),
        ("DUMP OF SERVICE connectivity", "Konektivita"),
        ("DUMP OF SERVICE device_policy", "Device Policy / správa zařízení"),
        ("DUMP OF SERVICE activity", "Procesy a ActivityManager"),
        ("DUMP OF SERVICE procstats", "Statistiky procesů"),
        ("DUMP OF SERVICE batterystats", "Batterystats / spotřeba"),
        ("DUMP OF SERVICE broadcast", "Historie broadcastů"),
        ("DUMP OF SERVICE jobscheduler", "JobScheduler"),
        ("VM TRACES", "VM stack traces"),
        ("WATCHDOG", "Watchdog / systémové zablokování"),
    )
    ADVANCED_FINDING_PATTERNS: tuple[tuple[str, str, re.Pattern[str]], ...] = (
        ("ANR / nereagující aplikace", "Vysoká", re.compile(r"\bam_anr\b|\bANR in\b|Application Not Responding", re.I)),
        ("Deadlock / čekání zámků", "Vysoká", re.compile(r"\bdeadlock\b|waiting to lock|blocked waiting for", re.I)),
        ("Nízká paměť / ukončování procesů", "Varování", re.compile(r"Killing .* to free|lowmemorykiller.*kill|low memory kill", re.I)),
        ("Životní cyklus procesů", "Informace", re.compile(r"am_proc_start|am_proc_bound|am_proc_died|Start proc", re.I)),
        ("Spotřeba / wakelocky", "Varování", re.compile(r"wake.?lock|Estimated power use|Power use item", re.I)),
        ("Tepelný stav", "Varování", re.compile(r"thermal throttling|Thermal Status|skin temperature|thermal state", re.I)),
        ("Síťová konektivita", "Informace", re.compile(r"ConnectivityService|NetworkMonitor|DnsResolver|NetworkStatsService", re.I)),
        ("Broadcasty", "Informace", re.compile(r"BroadcastQueue|BroadcastRecord|historical broadcasts|broadcast timeout", re.I)),
    )
    MAX_EVIDENCE_PER_FINDING = 3
    MAX_EVIDENCE_CHARS = 320
    ANR_HEADER_RE = re.compile(r"\bANR in\s+([A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+)", re.I)
    AM_ANR_RE = re.compile(r"\bam_anr\s*:\s*\[([^\]]+)\]", re.I)
    ANR_PID_RE = re.compile(r"\bPID\s*:\s*(\d{1,10})", re.I)
    ANR_REASON_RE = re.compile(r"\bReason\s*:\s*(.+?)\s*$", re.I)
    PID_STACK_RE = re.compile(r"^\s*-{2,}\s*pid\s+(\d{1,10})\b", re.I)
    CMD_LINE_RE = re.compile(r"^\s*Cmd line:\s*(\S+)", re.I)
    TIMESTAMP_RE = re.compile(r"^\s*(?P<ts>(?:\d{4}-\d{2}-\d{2}\s+)?\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}\.\d{3}|\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?)")
    MAX_ANR_EVENTS = 500
    MAX_STACK_LINES = 10

    @staticmethod
    def _safe_member(info: zipfile.ZipInfo) -> None:
        normalized = info.filename.replace("\\", "/")
        path = PurePosixPath(normalized)
        if path.is_absolute() or ".." in path.parts or any(":" in part for part in path.parts):
            raise BugreportInspectorError(f"Archiv obsahuje nebezpečnou cestu: {info.filename}")
        mode = (info.external_attr >> 16) & 0xFFFF
        kind = stat.S_IFMT(mode)
        if kind == stat.S_IFLNK or kind not in (0, stat.S_IFREG, stat.S_IFDIR):
            raise BugreportInspectorError(f"Archiv obsahuje nepovolený speciální soubor: {info.filename}")

    @staticmethod
    def _property_value(text: str, keys: tuple[str, ...]) -> str:
        lower_keys = tuple(key.casefold() for key in keys)
        for line in text.splitlines():
            stripped = line.strip()
            folded = stripped.casefold()
            for key, folded_key in zip(keys, lower_keys):
                if folded_key not in folded:
                    continue
                if "]: [" in stripped and stripped.startswith("["):
                    _name, value = stripped[1:].split("]: [", 1)
                    candidate = value.rstrip("] \t\r\n\"'")
                else:
                    match = re.search(re.escape(key) + r"\s*[:=]\s*[\[\{\"']?([^\]\}\r\n\"']+)", stripped, re.I)
                    candidate = match.group(1).strip() if match else ""
                if candidate and candidate.casefold() not in {"unknown", "null", "none"}:
                    return candidate[:300]
        return "Nezjištěno"

    @classmethod
    def _advanced_findings(cls, text: str) -> tuple[BugreportFinding, ...]:
        counters = {label: 0 for label, _severity, _pattern in cls.ADVANCED_FINDING_PATTERNS}
        evidence: dict[str, list[str]] = {label: [] for label in counters}
        for raw_line in text.splitlines():
            line = raw_line.replace("\x00", " ").strip()
            if not line:
                continue
            for label, _severity, pattern in cls.ADVANCED_FINDING_PATTERNS:
                if pattern.search(line):
                    counters[label] += 1
                    if len(evidence[label]) < cls.MAX_EVIDENCE_PER_FINDING:
                        evidence[label].append(line[:cls.MAX_EVIDENCE_CHARS])
        return tuple(
            BugreportFinding(label, severity, counters[label], tuple(evidence[label]))
            for label, severity, _pattern in cls.ADVANCED_FINDING_PATTERNS
            if counters[label]
        )

    @classmethod
    def _extract_anr_timeline(cls, text: str) -> tuple[ANRTimelineEvent, ...]:
        """Extract explicit ANR anchors and associate stack dumps by exact PID.

        The parser does not infer a root cause. It records source evidence and
        leaves stack association empty when the PID/package match is ambiguous.
        """
        lines = text.splitlines()
        anchors: list[dict[str, object]] = []

        def timestamp_for(line: str) -> str:
            match = cls.TIMESTAMP_RE.match(line or "")
            return match.group("ts") if match else ""

        def valid_package(value: str) -> str:
            candidate = value.strip().strip('"\'')
            return candidate[:200] if re.fullmatch(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+", candidate) else ""

        for index, line in enumerate(lines):
            if len(anchors) >= cls.MAX_ANR_EVENTS:
                break
            am_match = cls.AM_ANR_RE.search(line)
            if am_match:
                fields = [part.strip().strip('"\'') for part in am_match.group(1).split(",")]
                pid = None
                package = ""
                reason = ""
                if len(fields) >= 3:
                    try:
                        pid = int(fields[1])
                    except ValueError:
                        pid = None
                    package = valid_package(fields[2])
                if len(fields) >= 5:
                    reason = ",".join(fields[4:])[:500]
                if package:
                    anchors.append({
                        "index": index, "timestamp": timestamp_for(line), "package": package,
                        "pid": pid, "reason": reason, "source": "am_anr",
                    })

            header = cls.ANR_HEADER_RE.search(line)
            if header:
                package = valid_package(header.group(1))
                if not package:
                    continue
                block: list[str] = []
                for candidate in lines[index:index + 100]:
                    if len(block) and cls.ANR_HEADER_RE.search(candidate):
                        break
                    block.append(candidate)
                block_text = "\n".join(block)
                pid_match = cls.ANR_PID_RE.search(block_text)
                reason_match = next((cls.ANR_REASON_RE.search(item) for item in block if cls.ANR_REASON_RE.search(item)), None)
                anchors.append({
                    "index": index, "timestamp": timestamp_for(line), "package": package,
                    "pid": int(pid_match.group(1)) if pid_match else None,
                    "reason": reason_match.group(1)[:500] if reason_match else "",
                    "source": "ANR in",
                })

        # Merge duplicate logcat presentations of the same event when they
        # share a package/PID and timestamp or occur close together in source.
        merged: list[dict[str, object]] = []
        for anchor in anchors:
            duplicate = next((item for item in reversed(merged)
                if item["package"] == anchor["package"]
                and item.get("pid") == anchor.get("pid")
                and (item.get("timestamp") == anchor.get("timestamp")
                     or abs(int(item["index"]) - int(anchor["index"])) <= 12)), None)
            if duplicate is None:
                merged.append(anchor)
            else:
                if not duplicate.get("timestamp") and anchor.get("timestamp"):
                    duplicate["timestamp"] = anchor["timestamp"]
                # Prefer the fuller Reason line from the ActivityManager ANR
                # block over the compact am_anr event-log payload.
                if anchor.get("reason") and anchor.get("source") == "ANR in":
                    duplicate["reason"] = anchor["reason"]
                elif not duplicate.get("reason") and anchor.get("reason"):
                    duplicate["reason"] = anchor["reason"]
                if duplicate.get("source") != anchor.get("source"):
                    duplicate["source"] = "am_anr + ANR in"

        stacks_by_pid: dict[int, list[str]] = {}
        stacks_by_package: dict[str, list[str]] = {}
        for index, line in enumerate(lines):
            pid_match = cls.PID_STACK_RE.match(line)
            if not pid_match:
                continue
            pid = int(pid_match.group(1))
            block: list[str] = []
            package = ""
            for candidate in lines[index:min(len(lines), index + 100)]:
                if len(block) and re.match(r"^\s*-{2,}\s*(?:end\b|pid\b)", candidate, re.I):
                    break
                block.append(candidate.rstrip())
                cmd_match = cls.CMD_LINE_RE.match(candidate)
                if cmd_match:
                    package = valid_package(cmd_match.group(1))
                if len(block) >= 100:
                    break
            # Keep the main-thread stack when present; otherwise a short
            # beginning of the exact-PID block is retained as raw evidence.
            main_index = next((i for i, item in enumerate(block) if re.search(r"(?:\"main\"|\bmain\b).*prio", item, re.I)), None)
            excerpt = block[main_index:main_index + cls.MAX_STACK_LINES] if main_index is not None else block[:cls.MAX_STACK_LINES]
            compact = "\n".join(item[:240] for item in excerpt if item.strip())[:1800]
            if compact:
                stacks_by_pid[pid] = compact
                if package:
                    stacks_by_package.setdefault(package, []).append(compact)

        results: list[ANRTimelineEvent] = []
        for anchor in sorted(merged, key=lambda item: int(item["index"])):
            pid = anchor.get("pid")
            stack = stacks_by_pid.get(pid) if isinstance(pid, int) else None
            if not stack:
                package_stacks = stacks_by_package.get(str(anchor["package"]), [])
                if len(package_stacks) == 1:
                    stack = package_stacks[0]
            results.append(ANRTimelineEvent(
                timestamp=str(anchor.get("timestamp") or ""),
                package=str(anchor["package"]),
                pid=pid if isinstance(pid, int) else None,
                reason=str(anchor.get("reason") or ""),
                stack_excerpt=stack or "",
                source=str(anchor.get("source") or "logcat"),
            ))
        return tuple(results)

    @classmethod
    def _analyze_text(cls, text: str):
        metadata = tuple(
            (label, cls._property_value(text, keys))
            for label, keys in cls.METADATA_KEYS.items()
        )
        folded = text.casefold()
        sections = tuple(label for marker, label in cls.SECTION_MARKERS if marker.casefold() in folded)
        counts = tuple((label, len(pattern.findall(text))) for label, pattern in cls.ISSUE_PATTERNS)
        findings = cls._advanced_findings(text)
        anr_events = cls._extract_anr_timeline(text)
        return metadata, sections, counts, findings, anr_events

    def inspect(self, archive_path: str | Path) -> BugreportReport:
        path = Path(archive_path).expanduser().resolve()
        if not path.is_file():
            raise BugreportInspectorError(f"Bugreport ZIP nebyl nalezen: {path}")
        if path.suffix.casefold() != ".zip":
            raise BugreportInspectorError("Vybraný bugreport musí mít příponu .zip.")
        archive_size = path.stat().st_size
        if archive_size <= 0 or archive_size > self.MAX_ARCHIVE_BYTES:
            raise BugreportInspectorError("ZIP je prázdný nebo překračuje limit 512 MB.")
        if not zipfile.is_zipfile(path):
            raise BugreportInspectorError("Vybraný soubor není platný ZIP archiv.")

        try:
            with zipfile.ZipFile(path, "r") as archive:
                infos = archive.infolist()
                if len(infos) > self.MAX_MEMBERS:
                    raise BugreportInspectorError("ZIP obsahuje více než 20 000 položek.")
                total_uncompressed = 0
                text_candidates: list[zipfile.ZipInfo] = []
                for info in infos:
                    self._safe_member(info)
                    if info.is_dir():
                        continue
                    total_uncompressed += info.file_size
                    if total_uncompressed > self.MAX_TOTAL_UNCOMPRESSED_BYTES:
                        raise BugreportInspectorError("Rozbalený obsah ZIP překračuje limit 256 MB.")
                    if Path(info.filename).suffix.casefold() == ".txt" and info.file_size > 0:
                        if info.file_size > self.MAX_TEXT_BYTES:
                            continue
                        text_candidates.append(info)
                if not text_candidates:
                    raise BugreportInspectorError("Archiv neobsahuje podporovaný textový bugreport do 100 MB.")
                preferred = [item for item in text_candidates if Path(item.filename).name.casefold().startswith("bugreport")]
                selected = max(preferred or text_candidates, key=lambda item: item.file_size)
                digest = hashlib.sha256()
                with path.open("rb") as source:
                    for chunk in iter(lambda: source.read(1024 * 1024), b""):
                        digest.update(chunk)
                with archive.open(selected, "r") as member:
                    raw = member.read(self.MAX_TEXT_BYTES + 1)
                if len(raw) > self.MAX_TEXT_BYTES or len(raw) != selected.file_size:
                    raise BugreportInspectorError("Textový report má neočekávanou velikost nebo překračuje limit 100 MB.")
                text = raw.decode("utf-8-sig", errors="replace")
        except BugreportInspectorError:
            raise
        except (OSError, zipfile.BadZipFile, zipfile.LargeZipFile, RuntimeError) as exc:
            raise BugreportInspectorError(f"Bugreport ZIP se nepodařilo bezpečně přečíst: {exc}") from exc

        metadata, sections, counts, findings, anr_events = self._analyze_text(text)
        warnings = (
            "Report byl načten pouze pro čtení; žádný obsah archivu nebyl extrahován na disk ani spuštěn.",
            "Některé informace mohou chybět podle verze Androidu a výrobce.",
        )
        return BugreportReport(
            archive_name=path.name,
            text_member=selected.filename,
            archive_size=archive_size,
            text_size=len(raw),
            archive_sha256=digest.hexdigest(),
            metadata=metadata,
            sections=sections,
            issue_counts=counts,
            warnings=warnings,
            findings=findings,
            anr_events=anr_events,
        )
