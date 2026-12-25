"""Read-only firmware analysis orchestration using existing ACID FLASH inspectors."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import hashlib
import json


@dataclass(frozen=True)
class FirmwareLabReport:
    path: str
    sha256: str
    size: int
    kind: str
    details: dict
    warnings: tuple[str, ...] = ()

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, indent=2)


class FirmwareLab:
    """Coordinates payload/IMG inspection and computes a stable input fingerprint."""
    def __init__(self, payload_dumper=None, image_analyzer=None, boot_inspector=None,
                 dynamic_inspector=None):
        self.payload_dumper = payload_dumper
        self.image_analyzer = image_analyzer
        self.boot_inspector = boot_inspector
        self.dynamic_inspector = dynamic_inspector

    @staticmethod
    def _hash(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(4 * 1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def inspect(self, source: str | Path, source_images: dict | None = None) -> FirmwareLabReport:
        raw_path = Path(source).expanduser()
        if raw_path.is_symlink():
            raise FileNotFoundError("Firmware soubor nesmí být symlink.")
        path = raw_path.resolve()
        if not path.is_file():
            raise FileNotFoundError("Firmware soubor nebyl nalezen.")
        suffix = path.suffix.casefold()
        if path.name.casefold() == "payload.bin" or suffix == ".zip":
            if self.payload_dumper is None:
                raise RuntimeError("PayloadDumper není dostupný.")
            report = self.payload_dumper.inspect(path, source_images=source_images)
            details = {
                "major_version": report.major_version,
                "minor_version": report.minor_version,
                "block_size": report.block_size,
                "partition_count": len(report.partitions),
                "extractable_count": report.extractable_count,
                "partitions": [{"name": p.name, "size_bytes": p.size_bytes,
                                "old_size_bytes": p.old_size_bytes,
                                "operations": [op.name for op in p.operations],
                                "extractable": p.extractable, "reason": p.reason}
                               for p in report.partitions],
            }
            warnings = tuple(report.warnings)
            kind = "Android OTA payload"
        elif suffix == ".img":
            if self.image_analyzer is None:
                raise RuntimeError("ImageAnalyzer není dostupný.")
            result = self.image_analyzer.analyze(path)
            details = asdict(result) if hasattr(result, "__dataclass_fields__") else vars(result)
            warnings = ("IMG analýza neurčuje sama o sobě kompatibilitu s cílovým zařízením.",)
            kind = "Android partition image"
        else:
            raise ValueError("Firmware Lab podporuje payload.bin, OTA ZIP a IMG soubory.")
        return FirmwareLabReport(str(path), self._hash(path), path.stat().st_size, kind,
                                 details, warnings)

    @staticmethod
    def compare(first: FirmwareLabReport, second: FirmwareLabReport) -> dict:
        return {
            "same_file": first.sha256 == second.sha256,
            "first": {"path": first.path, "sha256": first.sha256, "kind": first.kind},
            "second": {"path": second.path, "sha256": second.sha256, "kind": second.kind},
            "note": "Hashová shoda potvrzuje totožnost souborů, nikoli kompatibilitu firmware.",
        }
