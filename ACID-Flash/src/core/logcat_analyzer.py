"""Offline heuristic analysis of Android Logcat threadtime output."""
from __future__ import annotations

import re
from dataclasses import dataclass


class LogcatAnalysisError(ValueError):
    """The supplied log text exceeds supported bounds or has an invalid type."""


@dataclass(frozen=True)
class LogcatIssue:
    category: str
    severity: str
    title: str
    timestamp: str
    pid: str
    process: str
    tag: str
    message: str
    evidence: tuple[str, ...]


@dataclass(frozen=True)
class LogcatAnalysisReport:
    line_count: int
    parsed_line_count: int
    error_line_count: int
    issues: tuple[LogcatIssue, ...]

    @property
    def critical_count(self) -> int:
        return sum(issue.severity == "KRITICKÁ" for issue in self.issues)

    @property
    def warning_count(self) -> int:
        return sum(issue.severity == "UPOZORNĚNÍ" for issue in self.issues)

    def render_text(self) -> str:
        lines = [
            "ACID FLASH | ANALÝZA LOGCAT",
            "=" * 68,
            f"Celkem řádků: {self.line_count}",
            f"Rozpoznaných threadtime řádků: {self.parsed_line_count}",
            f"Řádků úrovně Error/Fatal: {self.error_line_count}",
            f"Rozpoznaných událostí: {len(self.issues)}",
            f"Kritické: {self.critical_count} | Upozornění: {self.warning_count}",
            "",
        ]
        if not self.issues:
            lines.append(
                "Nebyly nalezeny známé vzory pádu, ANR, nativního selhání, OOM ani odmítnutí oprávnění. "
                "Neznamená to, že je zařízení bez problémů."
            )
            return "\n".join(lines)
        for index, issue in enumerate(self.issues, 1):
            lines.extend([
                f"{index}. [{issue.severity}] {issue.title}",
                f"   Čas: {issue.timestamp or 'neuveden'} | PID: {issue.pid or 'neuvedeno'}",
                f"   Proces: {issue.process or 'nezjištěn'} | Tag: {issue.tag or 'nezjištěn'}",
                f"   Událost: {issue.message}",
            ])
            if issue.evidence:
                lines.append("   Důkazy:")
                lines.extend(f"     {item}" for item in issue.evidence)
            lines.append("")
        lines.append(
            "Analýza je heuristická. Potvrď závěr podle úplného bugreportu, reprodukce a dokumentace výrobce."
        )
        return "\n".join(lines)


class AndroidLogcatAnalyzer:
    """Find common crash and service failure patterns without executing log text."""

    MAX_INPUT_CHARS = 2_000_000
    MAX_LINES = 20_000
    MAX_EVIDENCE_PER_ISSUE = 16
    THREADTIME_RE = re.compile(
        r"^(?P<timestamp>\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}\.\d+)\s+"
        r"(?P<pid>\d+)\s+(?P<tid>\d+)\s+(?P<level>[VDIWEF])\s+"
        r"(?P<tag>[^:]{1,128}):\s?(?P<message>.*)$"
    )
    PROCESS_RE = re.compile(r"^Process:\s*([^,\s]+)", re.IGNORECASE)
    PATTERNS = (
        ("JAVA_CRASH", "KRITICKÁ", "Pád aplikace (FATAL EXCEPTION)", re.compile(r"FATAL EXCEPTION", re.I)),
        ("ANR", "KRITICKÁ", "Aplikace přestala odpovídat (ANR)", re.compile(r"\bANR in\b|Application Not Responding", re.I)),
        ("NATIVE_CRASH", "KRITICKÁ", "Nativní pád procesu", re.compile(r"Fatal signal\s+\d+|tombstoned.*crash|DEBUG\s*:\s*\*\*\*\s*\*\*\*", re.I)),
        ("WATCHDOG", "KRITICKÁ", "Systémový watchdog", re.compile(r"WATCHDOG.*(?:KILL|TIMEOUT|HANG)|Watchdog.*(?:killing|timed out)", re.I)),
        ("OUT_OF_MEMORY", "VYSOKÁ", "Nedostatek paměti (OOM)", re.compile(r"OutOfMemoryError|Failed to allocate .* bytes", re.I)),
        ("PERMISSION_DENIAL", "UPOZORNĚNÍ", "Odmítnutí oprávnění", re.compile(r"Permission Denial|SecurityException", re.I)),
    )

    def analyze(self, text: str) -> LogcatAnalysisReport:
        if not isinstance(text, str):
            raise LogcatAnalysisError("Vstupní Logcat musí být text.")
        if len(text) > self.MAX_INPUT_CHARS:
            raise LogcatAnalysisError("Logcat překračuje limit 2 MB. Zmenši výpis a analýzu opakuj.")
        raw_lines = text.splitlines()
        if len(raw_lines) > self.MAX_LINES:
            raise LogcatAnalysisError("Logcat překračuje limit 20 000 řádků. Zmenši výpis a analýzu opakuj.")

        parsed_count = 0
        error_count = 0
        issues: list[dict] = []
        last_java_issue_by_pid: dict[str, dict] = {}

        for raw in raw_lines:
            match = self.THREADTIME_RE.match(raw)
            if not match:
                continue
            parsed_count += 1
            timestamp = match.group("timestamp")
            pid = match.group("pid")
            level = match.group("level")
            tag = match.group("tag").strip()
            message = match.group("message").strip()
            if level in {"E", "F"}:
                error_count += 1

            detected = next((item for item in self.PATTERNS if item[3].search(message)), None)
            if detected:
                category, severity, title, _pattern = detected
                issue = {
                    "category": category,
                    "severity": severity,
                    "title": title,
                    "timestamp": timestamp,
                    "pid": pid,
                    "process": "",
                    "tag": tag,
                    "message": message[:500],
                    "evidence": [raw[:1000]],
                }
                issues.append(issue)
                if category == "JAVA_CRASH":
                    last_java_issue_by_pid[pid] = issue
                continue

            # AndroidRuntime usually emits process identity and stack frames
            # on subsequent lines after the FATAL EXCEPTION marker.
            previous = last_java_issue_by_pid.get(pid)
            if previous and tag.casefold() == "androidruntime":
                process_match = self.PROCESS_RE.match(message)
                if process_match:
                    previous["process"] = process_match.group(1)
                if len(previous["evidence"]) < self.MAX_EVIDENCE_PER_ISSUE:
                    previous["evidence"].append(raw[:1000])
                if message.startswith(("Caused by:", "Process:", "java.", "android.")) or message.startswith("at "):
                    continue
                last_java_issue_by_pid.pop(pid, None)
            elif previous:
                # A switch to another tag closes the immediately following stack block
                # so unrelated later AndroidRuntime lines are not attached by mistake.
                last_java_issue_by_pid.pop(pid, None)

        frozen = tuple(
            LogcatIssue(
                category=item["category"], severity=item["severity"], title=item["title"],
                timestamp=item["timestamp"], pid=item["pid"], process=item["process"],
                tag=item["tag"], message=item["message"], evidence=tuple(item["evidence"]),
            )
            for item in issues
        )
        return LogcatAnalysisReport(len(raw_lines), parsed_count, error_count, frozen)
