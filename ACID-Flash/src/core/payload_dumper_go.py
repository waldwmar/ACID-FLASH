"""Optional wrapper for a user-supplied payload-dumper-go executable."""
from __future__ import annotations
import re
import shutil
import subprocess
from pathlib import Path

class PayloadDumperGoError(RuntimeError):
    pass

class PayloadDumperGo:
    def __init__(self, executable: str | None = None, runner=None):
        self.executable = str(Path(executable).expanduser().resolve()) if executable else None
        self.runner = runner or subprocess.run

    def set_executable(self, executable: str | None):
        self.executable = str(Path(executable).expanduser().resolve()) if executable else None

    def available(self) -> bool:
        return bool(self.executable and Path(self.executable).is_file())

    def _run(self, command: str, payload: str | Path, timeout: int = 120) -> str:
        if command not in {"list", "metadata"}:
            raise PayloadDumperGoError("Povolené jsou pouze read-only příkazy list a metadata.")
        if not self.available():
            raise PayloadDumperGoError("Nastav lokální payload-dumper-go executable.")
        raw_source = Path(payload).expanduser()
        if raw_source.is_symlink():
            raise PayloadDumperGoError("OTA payload nesmí být symlink.")
        source = raw_source.resolve()
        if not source.is_file():
            raise PayloadDumperGoError("OTA payload nebyl nalezen.")
        try:
            proc = self.runner([self.executable, command, str(source)], capture_output=True,
                               text=True, errors="replace", timeout=timeout,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired as exc:
            raise PayloadDumperGoError("payload-dumper-go překročil časový limit.") from exc
        except OSError as exc:
            raise PayloadDumperGoError(f"payload-dumper-go nelze spustit: {exc}") from exc
        output = "\n".join(x for x in (proc.stdout or "", proc.stderr or "") if x).strip()
        if proc.returncode != 0:
            raise PayloadDumperGoError(output or f"payload-dumper-go skončil s kódem {proc.returncode}.")
        return output[:2_000_000]

    def list_partitions(self, payload: str | Path) -> str:
        return self._run("list", payload)

    def metadata(self, payload: str | Path) -> str:
        return self._run("metadata", payload)
