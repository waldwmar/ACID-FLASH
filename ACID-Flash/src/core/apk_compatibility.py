"""APK/device compatibility and signing preflight using Android SDK Build Tools.

This is a best-effort preflight, not a substitute for installing and testing on
real hardware. It reads device properties and APK metadata; it never changes the
connected device.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


_SERIAL_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
_PACKAGE_RE = re.compile(r"^[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+$")


class APKCompatibilityError(RuntimeError):
    """The APK or target could not be inspected safely."""


@dataclass(frozen=True)
class APKDeviceProfile:
    serial: str
    model: str
    manufacturer: str
    android_release: str
    sdk_level: int | None
    abis: tuple[str, ...]
    density: int | None
    features: tuple[str, ...]


@dataclass(frozen=True)
class APKCompatibilityReport:
    package: str
    min_sdk: int | None
    target_sdk: int | None
    apk_abis: tuple[str, ...]
    device: APKDeviceProfile
    missing_features: tuple[str, ...]
    signer_sha256: tuple[str, ...]
    signature_verified: bool | None
    errors: tuple[str, ...]
    warnings: tuple[str, ...]

    @property
    def compatible(self) -> bool:
        return not self.errors

    def to_text(self) -> str:
        state = "KOMPATIBILNÍ PODLE METADAT" if self.compatible else "MOŽNÁ NEKOMPATIBILNÍ"
        lines = [
            f"APK PREFLIGHT: {state}",
            f"Package: {self.package}",
            f"Min SDK: {self.min_sdk if self.min_sdk is not None else 'Nezjištěno'}",
            f"Target SDK: {self.target_sdk if self.target_sdk is not None else 'Nezjištěno'}",
            f"APK ABI: {', '.join(self.apk_abis) if self.apk_abis else 'bez deklarovaných nativních knihoven / nezjištěno'}",
            f"Zařízení: {self.device.manufacturer} {self.device.model} ({self.device.serial})",
            f"Android: {self.device.android_release or 'Nezjištěno'} (API {self.device.sdk_level if self.device.sdk_level is not None else 'Nezjištěno'})",
            f"ABI zařízení: {', '.join(self.device.abis) if self.device.abis else 'Nezjištěno'}",
            f"Hustota: {self.device.density or 'Nezjištěno'} dpi",
            f"Podpis APK: {'ověřen' if self.signature_verified is True else 'neověřen / neověřeno' if self.signature_verified is None else 'CHYBA OVĚŘENÍ'}",
        ]
        if self.signer_sha256:
            lines.append("SHA-256 certifikátu: " + ", ".join(self.signer_sha256))
        if self.errors:
            lines.append("\nBLOKUJÍCÍ PROBLÉMY:")
            lines.extend(f"- {item}" for item in self.errors)
        if self.warnings:
            lines.append("\nUPOZORNĚNÍ:")
            lines.extend(f"- {item}" for item in self.warnings)
        lines.append("\nTento preflight neověřuje všechny manifestové podmínky, OEM omezení ani běh aplikace. Definitivní výsledek dá až instalace a test na cílovém zařízení.")
        return "\n".join(lines)


class APKCompatibilityAnalyzer:
    def __init__(self, adb_path: str | None = None, sdk_root: str | Path | None = None,
                 runner=None) -> None:
        self.adb_path = adb_path
        self.sdk_root = Path(sdk_root).expanduser() if sdk_root else None
        self._runner = runner or subprocess.run

    @staticmethod
    def _executable(stem: str) -> tuple[str, ...]:
        return (f"{stem}.exe", stem) if os.name == "nt" else (stem,)

    def _find_build_tool(self, stem: str) -> Path | None:
        if self.sdk_root and (self.sdk_root / "build-tools").is_dir():
            versions = sorted(
                (p for p in (self.sdk_root / "build-tools").iterdir() if p.is_dir()),
                key=lambda p: tuple(int(x) if x.isdigit() else x for x in re.split(r"([0-9]+)", p.name)),
                reverse=True,
            )
            for version in versions:
                for name in self._executable(stem):
                    candidate = version / name
                    if candidate.is_file():
                        return candidate.resolve()
        found = shutil.which(stem)
        return Path(found).resolve() if found else None

    @staticmethod
    def _run(args: list[str], runner, timeout: int = 60):
        try:
            return runner(
                args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise APKCompatibilityError(f"Příkaz překročil časový limit {timeout} s: {Path(args[0]).name}") from exc
        except OSError as exc:
            raise APKCompatibilityError(f"Nástroj nelze spustit ({Path(args[0]).name}): {exc}") from exc

    def _adb(self) -> str:
        path = Path(self.adb_path).expanduser() if self.adb_path else None
        if path and path.is_file():
            return str(path.resolve())
        found = shutil.which("adb")
        if found:
            return str(Path(found).resolve())
        raise APKCompatibilityError("ADB nebylo nalezeno. Nainstaluj Android SDK Platform-Tools.")

    @staticmethod
    def _device_serial(serial: str) -> str:
        value = str(serial or "").strip()
        if not _SERIAL_RE.fullmatch(value):
            raise APKCompatibilityError("Neplatné sériové číslo ADB zařízení.")
        return value

    def inspect_device(self, serial: str) -> APKDeviceProfile:
        serial = self._device_serial(serial)
        adb = self._adb()
        state = self._run([adb, "-s", serial, "get-state"], self._runner, 20)
        if state.returncode != 0 or (state.stdout or "").strip() != "device":
            detail = "\n".join(x.strip() for x in (state.stdout or "", state.stderr or "") if x.strip())
            raise APKCompatibilityError(detail or "Zařízení není autorizované nebo online v ADB.")
        props = self._run([adb, "-s", serial, "shell", "getprop"], self._runner, 30)
        if props.returncode != 0:
            raise APKCompatibilityError((props.stdout or "") + (props.stderr or "") or "Nelze načíst systémové vlastnosti Androidu.")
        values: dict[str, str] = {}
        for line in (props.stdout or "").splitlines():
            match = re.match(r"\[([^]]+)\]: \[(.*)\]", line.strip())
            if match:
                values[match.group(1)] = match.group(2)
        raw_sdk = values.get("ro.build.version.sdk", "")
        sdk = int(raw_sdk) if raw_sdk.isdigit() else None
        raw_density = values.get("ro.sf.lcd_density", "")
        density = int(raw_density) if raw_density.isdigit() else None
        abi_text = values.get("ro.product.cpu.abilist", "") or values.get("ro.product.cpu.abi", "")
        abis = tuple(dict.fromkeys(x.strip() for x in abi_text.split(",") if re.fullmatch(r"[A-Za-z0-9_-]+", x.strip())))
        features_result = self._run([adb, "-s", serial, "shell", "pm", "list", "features"], self._runner, 30)
        features = tuple(sorted({
            line.strip().partition(":")[2].strip()
            for line in (features_result.stdout or "").splitlines()
            if line.strip().startswith("feature:") and line.strip().partition(":")[2].strip()
        }))
        return APKDeviceProfile(
            serial=serial,
            model=values.get("ro.product.model", "Unknown"),
            manufacturer=values.get("ro.product.manufacturer", "Unknown"),
            android_release=values.get("ro.build.version.release", ""),
            sdk_level=sdk,
            abis=abis,
            density=density,
            features=features,
        )

    @staticmethod
    def _parse_badging(output: str) -> dict:
        package = re.search(r"^package: name='([^']+)'", output, re.MULTILINE)
        if not package or not _PACKAGE_RE.fullmatch(package.group(1)):
            raise APKCompatibilityError("AAPT nevrátil platný package ID. Ověř AndroidManifest.xml v APK.")
        min_match = re.search(r"^sdkVersion:'(\d+)'", output, re.MULTILINE)
        target_match = re.search(r"^targetSdkVersion:'(\d+)'", output, re.MULTILINE)
        max_match = re.search(r"^maxSdkVersion:'(\d+)'", output, re.MULTILINE)
        native_match = re.search(r"^native-code:(.*)$", output, re.MULTILINE)
        abis = tuple(re.findall(r"'([A-Za-z0-9_-]+)'", native_match.group(1))) if native_match else ()
        required_features: list[str] = []
        for line in re.findall(r"^uses-feature:.*$", output, re.MULTILINE):
            name_match = re.search(r"name='([^']+)'", line)
            required_match = re.search(r"required='(true|false)'", line)
            if name_match and (not required_match or required_match.group(1) == "true"):
                required_features.append(name_match.group(1))
        return {
            "package": package.group(1),
            "min_sdk": int(min_match.group(1)) if min_match else None,
            "target_sdk": int(target_match.group(1)) if target_match else None,
            "max_sdk": int(max_match.group(1)) if max_match else None,
            "abis": tuple(dict.fromkeys(abis)),
            "features": tuple(sorted(set(required_features))),
        }

    def analyze(self, serial: str, apk_path: str | Path) -> APKCompatibilityReport:
        apk = Path(apk_path).expanduser()
        if not apk.is_file() or apk.suffix.casefold() != ".apk" or apk.stat().st_size <= 0:
            raise APKCompatibilityError("Vyber existující neprázdný soubor .apk.")
        if apk.stat().st_size > 8 * 1024**3:
            raise APKCompatibilityError("APK překračuje limit 8 GiB.")
        device = self.inspect_device(serial)
        aapt = self._find_build_tool("aapt")
        if not aapt:
            raise APKCompatibilityError("AAPT nebylo nalezeno. Nainstaluj Android SDK Build-Tools přes SDK Manager.")
        badging_result = self._run([str(aapt), "dump", "badging", str(apk.resolve())], self._runner, 90)
        if badging_result.returncode != 0:
            detail = "\n".join(x.strip() for x in (badging_result.stdout or "", badging_result.stderr or "") if x.strip())
            raise APKCompatibilityError(detail or "AAPT nedokázalo přečíst metadata APK.")
        info = self._parse_badging(badging_result.stdout or "")
        errors: list[str] = []
        warnings: list[str] = []
        if info["min_sdk"] is None:
            warnings.append("APK neuvádí minSdkVersion v očekávaném formátu; ověř instalaci ručně.")
        elif device.sdk_level is None:
            warnings.append("API Level zařízení se nepodařilo zjistit; kontrola minSdkVersion je neúplná.")
        elif device.sdk_level < info["min_sdk"]:
            errors.append(f"Zařízení má API {device.sdk_level}, ale APK vyžaduje minimálně API {info['min_sdk']}.")
        if info["max_sdk"] is not None and device.sdk_level is not None and device.sdk_level > info["max_sdk"]:
            warnings.append(f"APK deklaruje maxSdkVersion {info['max_sdk']}; instalace nebo chování na API {device.sdk_level} může být omezené.")
        if info["abis"]:
            if device.abis and not set(info["abis"]).intersection(device.abis):
                errors.append("APK obsahuje nativní kód pouze pro " + ", ".join(info["abis"]) + "; zařízení podporuje " + ", ".join(device.abis) + ".")
            elif not device.abis:
                warnings.append("ABI zařízení není dostupné; kompatibilitu nativních knihoven nelze potvrdit.")
        missing = tuple(sorted(set(info["features"]) - set(device.features)))
        if missing:
            errors.append("Zařízení nehlásí požadované hardwarové funkce: " + ", ".join(missing) + ".")
        if info["target_sdk"] is not None and device.sdk_level is not None and info["target_sdk"] < device.sdk_level - 4:
            warnings.append(f"APK cílí na starší API {info['target_sdk']}; Android může u starších target SDK měnit kompatibilní chování.")

        apksigner = self._find_build_tool("apksigner")
        signature_verified: bool | None = None
        signer_digests: tuple[str, ...] = ()
        if not apksigner:
            warnings.append("apksigner nebyl nalezen; podpis APK nebyl kryptograficky ověřen.")
        else:
            sign_result = self._run([str(apksigner), "verify", "--verbose", "--print-certs", str(apk.resolve())], self._runner, 90)
            sign_text = "\n".join(x for x in (sign_result.stdout or "", sign_result.stderr or "") if x)
            signature_verified = sign_result.returncode == 0 and "DOES NOT VERIFY" not in sign_text.upper()
            if not signature_verified:
                errors.append("apksigner ověření podpisu selhalo: " + (sign_text.strip() or f"návratový kód {sign_result.returncode}"))
            signer_digests = tuple(dict.fromkeys(re.findall(r"Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F:]+)", sign_text)))
            if signature_verified and not signer_digests:
                warnings.append("Podpis byl ověřen, ale apksigner neposkytl čitelný SHA-256 certifikátu.")
        return APKCompatibilityReport(
            package=info["package"], min_sdk=info["min_sdk"], target_sdk=info["target_sdk"],
            apk_abis=info["abis"], device=device, missing_features=missing,
            signer_sha256=signer_digests, signature_verified=signature_verified,
            errors=tuple(errors), warnings=tuple(warnings),
        )
